"""Tìm kỹ năng trong văn bản bằng từ điển tên gọi của knowledge base.

Quy tắc khớp:
- cụm dài khớp trước: "spring boot" trước "spring", "react native" trước "react";
- khớp trọn từ: "java" không khớp trong "javascript", ".net" không khớp trong "asp.net";
- tên gọi dễ nhầm (vd "go" là ngôn ngữ Go hay động từ "go"?, và mọi tên 1 ký tự như "c", "r") KHÔNG tự khớp
  trong câu văn, chỉ khớp khi đứng NGUYÊN một mục trong danh sách kỹ năng của CV / JD;
- kỹ năng loại khái niệm (concept) khớp trong câu văn bằng tên nhiều từ hoặc từ `concept_min_len` ký tự ("ETL", "SIEM").
  Tên ngắn trùng từ thường ("port", "man", "test") phải được đánh dấu dễ nhầm trong KB.
- mục danh sách nhiều từ khác dạng từ tiếng Anh ("manual test" / "manual testing") coi là một (`_same_word_form`).
- mục danh sách gõ sai nhẹ (JD / CV thật hay có: "spring boots", "spring sercuity", "boostrap") khớp tên gọi gần
  nhất, luật ở `_word_typos`; chỉ dùng khi tra thẳng không ra gì.

Cách làm cho nhanh: gom mọi tên gọi thành MỘT biểu thức chính quy dạng cây tiền tố (trie), vd "java", "javascript",
"jenkins" thành `j(?:ava(?:script)?|enkins)`; quét văn bản một lượt là đủ, nhanh với 100.000 CV.
Văn bản đưa vào phải đã qua `normalize` (chữ thường, chuẩn hoá ký tự).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.text_tools.normalize import normalize

# Ký tự ngăn cách ở đầu / cuối một mục danh sách, bỏ đi trước khi tra nguyên mục
_ITEM_STRIP = " \t\n,;:()[]{}\"'`*-–—•"

# Khớp gần đúng mục gõ sai: mục ngắn hơn 5 ký tự không sửa (quá dễ nhầm: "java" / "lava"), dài hơn 40 ký tự là câu
_FUZZY_MIN_LEN, _FUZZY_MAX_LEN = 5, 40


def _edit_distance(a: str, b: str, limit: int) -> int:
    """Số phép thêm / xoá / thay ký tự để biến a thành b; dừng sớm, trả limit + 1 khi chắc chắn vượt `limit`.

    Vd "sercuity" -> "security": xoá "r" sau "e", thêm "r" sau "u" -> 2.
    """
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        current = [i]
        for j, char_b in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (char_a != char_b)))
        if min(current) > limit:
            return limit + 1
        previous = current
    return previous[-1]


def _same_word_form(a: str, b: str) -> bool:
    """Hai dạng của cùng một từ tiếng Anh, khác nhau chỉ ở đuôi "-ing": "test" / "testing", "manage" / "managing".

    Không áp dụng cho danh từ chỉ người ("engineer" / "engineering", "tester" / "testing" là chức danh và lĩnh vực).
    """
    base, inflected = sorted((a, b), key=len)
    if not inflected.endswith("ing") or len(base) < 4 or base.endswith(("er", "or", "ing")):
        return False
    stem = inflected[:-3]
    return stem == base or stem + "e" == base


def _word_typos(typed: str, known: str) -> int | None:
    """Số ký tự lệch giữa một từ gõ và một từ trong tên gọi; None nếu lệch quá mức cho phép.

    - từ dưới 5 ký tự: phải trùng ("ux" / "ui", "gin" / "guna" là khác kỹ năng);
    - từ 5-7 ký tự: lệch 1 ký tự, và chỉ do thiếu / thừa một ký tự ("jenkin" -> "jenkins"); thay ký tự thì không
      ("stripe" / "stride", "models" / "modems" là từ khác);
    - từ từ 8 ký tự: lệch tối đa 2, ký tự cuối phải giống ("sercuity" -> "security"; "illustration" / "illustrator" thì
      không); cùng độ dài mà lệch 2 thì chỉ nhận khi là đổi chỗ chữ ("computer" / "composer" thì không);
    - thêm "s" số nhiều luôn được ("spring boots" -> "spring boot");
    - khác nhau chỉ ở chữ số thì không ("html3" / "html5", "unity2d" / "unity3d").
    """
    if typed == known:
        return 0
    if typed == known + "s" and len(known) >= 3:  # số nhiều: "boots" -> "boot"
        return 1
    shortest = min(len(typed), len(known))
    if shortest < 5 or re.sub(r"\d", "", typed) == re.sub(r"\d", "", known):
        return None
    if shortest < 8:
        if abs(len(typed) - len(known)) != 1:
            return None
        return 1 if _edit_distance(typed, known, 1) == 1 else None
    if typed[-1] != known[-1]:
        return None
    distance = _edit_distance(typed, known, 2)
    if distance == 2 and len(typed) == len(known) and sorted(typed) != sorted(known):
        return None  # hai ký tự bị thay là từ khác ("computer" / "composer"), trừ khi chỉ đổi chỗ chữ ("sercuity")
    return distance if distance <= 2 else None


def _typos(typed: str, known: str) -> int | None:
    """So mục gõ với tên gọi: chỉ khác dấu cách -> 0,5 ("tailwindcss" / "tailwind css"); còn lại so từng từ, cùng số từ."""
    if typed.replace(" ", "") == known.replace(" ", ""):
        return 0 if typed == known else 0.5
    typed_words, known_words = typed.split(), known.split()
    if len(typed_words) != len(known_words):
        return None
    total = 0
    for a, b in zip(typed_words, known_words):
        # một từ đứng riêng thì không ("market" / "marketing" là khác nghĩa), phải có từ khác đi cùng làm rõ
        typos = 1 if len(typed_words) > 1 and _same_word_form(a, b) else _word_typos(a, b)
        if typos is None:
            return None
        total += typos
    return total


# Tên gọi trong KB là từ thường, gần như không bao giờ chỉ kỹ năng đó: "perfect" là cách gõ sai của Prefect trong một
# nguồn dữ liệu, nhưng CV viết "pixel perfect".
_NOT_AN_ALIAS = frozenset({"perfect"})


@lru_cache(maxsize=1)
def _false_friends() -> re.Pattern | None:
    """Các cụm chữ trùng tên kỹ năng nhưng nói chuyện khác ("hệ thống SWIFT" của ngân hàng)."""
    path = Path(__file__).resolve().parents[4] / "config" / "patterns" / "skill_false_friends.yaml"
    patterns = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None
    return re.compile(r"(?<!\w)(?:" + "|".join(patterns) + r")(?!\w)") if patterns else None


@dataclass(frozen=True)
class Match:
    skill_id: str
    start: int
    end: int
    alias: str


def _trie_regex(words: list[str]) -> str:
    """Biểu thức chính quy dạng cây tiền tố cho danh sách chuỗi.

    Bước 1: dựng cây, mỗi nút là một ký tự; khoá "" đánh dấu "một tên kết thúc ở đây".
    Bước 2: đổi cây thành regex. Nhánh dài được thử trước (regex ưu tiên khớp dài), không khớp thì lùi về tên ngắn.
    """
    trie: dict = {}
    for word in words:
        node = trie
        for char in word:
            node = node.setdefault(char, {})
        node[""] = True

    def build(node: dict) -> str:
        word_ends_here = "" in node
        branches = [re.escape(char) + build(child) for char, child in sorted(node.items()) if char != ""]
        if not branches:
            return ""
        body = branches[0] if len(branches) == 1 else "(?:" + "|".join(branches) + ")"
        if word_ends_here:
            # có tên kết thúc ở nút này: phần sau là tuỳ chọn (thử dài trước, không được thì dừng ở đây)
            return "(?:" + body + ")?"
        return body

    return build(trie)


class SkillMatcher:
    def __init__(self, snapshot: KBSnapshot, *, concept_min_len: int = 3):
        self.snapshot = snapshot
        self.alias_to_skill = {a: s for a, s in snapshot.alias_map().items() if a not in _NOT_AN_ALIAS}
        self.ambiguous = set(snapshot.ambiguous)

        # Tên gọi được phép khớp trong câu văn tự do (bỏ tên dễ nhầm, tên 1 ký tự, tên khái niệm quá ngắn)
        free_text_aliases: list[str] = []
        for alias, skill_id in self.alias_to_skill.items():
            if alias in self.ambiguous or len(alias) <= 1:
                continue
            skill = snapshot.skills[skill_id]
            if skill.type == "concept" and not self._concept_alias_ok(alias, concept_min_len):
                continue
            free_text_aliases.append(alias)
        self.free_aliases = frozenset(free_text_aliases)
        # Chỉ mục cho khớp gần đúng: (chữ cái đầu) -> các tên gọi đủ dài, để không phải so với cả từ điển
        self._fuzzy_index: dict[str, list[str]] = {}
        for alias in free_text_aliases:
            if _FUZZY_MIN_LEN <= len(alias) <= _FUZZY_MAX_LEN:
                self._fuzzy_index.setdefault(alias[0], []).append(alias)
        # Dấu + đơn giữa hai tên là dấu nối, dấu + cuối tên vẫn thuộc tên (C++, Security+).
        # (".net" không khớp trong "asp.net", "java" không khớp trong "javascript")
        self._pattern = (
            re.compile(r"(?:(?<![\w.#+])|(?<=[\w#]\+))(" + _trie_regex(sorted(free_text_aliases))
                       + r")(?![\w#]|\.\w|\+(?![\w.]))")
            if free_text_aliases else None
        )

    @staticmethod
    def _concept_alias_ok(alias: str, min_len: int) -> bool:
        return len(re.findall(r"\w+", alias)) >= 2 or len(alias) >= min_len

    # ----------------------------------------------------------------- khớp

    def find(self, text_norm: str) -> list[Match]:
        """Tìm mọi kỹ năng trong câu văn tự do (đã normalize). Kết quả không chồng nhau, theo thứ tự trái sang phải."""
        if not text_norm or self._pattern is None:
            return []
        false_friends = _false_friends()
        if false_friends is not None:     # thay bằng dấu cách cùng độ dài để giữ nguyên vị trí chữ
            text_norm = false_friends.sub(lambda m: " " * len(m.group()), text_norm)
        return [
            Match(self.alias_to_skill[m.group(1)], m.start(1), m.end(1), m.group(1))
            for m in self._pattern.finditer(text_norm)
        ]

    def find_ids(self, text_norm: str) -> list[str]:
        return list(dict.fromkeys(m.skill_id for m in self.find(text_norm)))

    def match_list_item(self, item: str) -> list[Match]:
        """Một mục trong danh sách `skills` / `technologies` của CV / JD.

        Nguyên mục trùng một tên gọi (kể cả tên dễ nhầm, vd "Go") -> khớp kỹ năng đó.
        Không thì tìm như câu văn tự do (mục kiểu "Java, Spring Boot"). Kết quả rỗng -> kỹ năng lạ, nơi gọi ghi
        `unknown_skill`.
        """
        normalized = normalize(item)
        core = normalized.strip(_ITEM_STRIP)
        skill_id = self.alias_to_skill.get(core)
        if skill_id is not None:
            start = normalized.find(core)
            return [Match(skill_id, start, start + len(core), core)]
        found = self.find(normalized)
        if found:
            return found
        alias = self.closest_alias(core)
        if alias is None:
            return []
        start = normalized.find(core)
        return [Match(self.alias_to_skill[alias], start, start + len(core), core)]

    def closest_alias(self, core: str) -> str | None:
        """Tên gọi gần nhất cho một mục gõ sai nhẹ (luật ở `_word_typos`); hai tên cùng gần nhất mà khác kỹ năng ->
        không chọn (None)."""
        if not (_FUZZY_MIN_LEN <= len(core) <= _FUZZY_MAX_LEN) or not core[0].isalnum() or "…" in core or ".." in core:
            return None
        best, best_typos, tie = None, None, False
        for alias in self._fuzzy_index.get(core[0], ()):
            if abs(len(alias) - len(core)) > 4:
                continue
            typos = _typos(core, alias)
            if typos is None:
                continue
            if best_typos is None or typos < best_typos:
                best, best_typos, tie = alias, typos, False
            elif typos == best_typos and self.alias_to_skill[alias] != self.alias_to_skill[best]:
                tie = True
        return None if best is None or tie else best

    # ----------------------------------------------------------------- tiện ích

    def canonical_name(self, skill_id: str) -> str:
        """Tên chuẩn của kỹ năng (dùng khi đổi tên gọi khác về tên chuẩn trước BERTScore)."""
        return self.snapshot.skills[skill_id].name

    def protected_tokens(self) -> set[str]:
        """Các từ trong tên kỹ năng có ký tự đặc biệt (# + . / -), không được tách khi tách từ tiếng Việt.

        Vd "asp.net core" -> giữ nguyên "asp.net" (nếu không công cụ tách từ có thể cắt thành "asp" và "net").
        """
        return {word for alias in self.alias_to_skill for word in alias.split() if re.search(r"[#+./\-]", word)}
