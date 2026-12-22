"""Tìm kỹ năng trong văn bản bằng từ điển tên gọi của knowledge base.

Quy tắc khớp:
- cụm dài khớp trước: "spring boot" trước "spring", "react native" trước "react";
- khớp trọn từ: "java" không khớp trong "javascript", ".net" không khớp trong "asp.net";
- tên gọi dễ nhầm (vd "go" là ngôn ngữ Go hay động từ "go"?, và mọi tên 1 ký tự như "c", "r") KHÔNG tự khớp
  trong câu văn, chỉ khớp khi đứng NGUYÊN một mục trong danh sách kỹ năng của CV / JD;
- kỹ năng loại khái niệm (concept) chỉ khớp trong câu văn bằng tên đủ dài (nhiều từ, hoặc >= `concept_min_len`
  ký tự): chữ "api" đứng một mình không bị hiểu là kỹ năng "REST API".

Cách làm cho nhanh: gom mọi tên gọi thành MỘT biểu thức chính quy dạng cây tiền tố (trie), vd "java", "javascript",
"jenkins" thành `j(?:ava(?:script)?|enkins)`; quét văn bản một lượt là đủ, nhanh với 100.000 CV.
Văn bản đưa vào phải đã qua `normalize` (chữ thường, chuẩn hoá ký tự).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.text_tools.normalize import normalize

# Ký tự ngăn cách ở đầu / cuối một mục danh sách, bỏ đi trước khi tra nguyên mục
_ITEM_STRIP = " \t\n,;:()[]{}\"'`*-–—•"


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
    def __init__(self, snapshot: KBSnapshot, *, concept_min_len: int = 5):
        self.snapshot = snapshot
        self.alias_to_skill = snapshot.alias_map()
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
        # (?<![\w.#+]) và (?![\w+#]|\.\w): trước / sau tên không được dính chữ, để khớp trọn từ
        # (".net" không khớp trong "asp.net", "java" không khớp trong "javascript")
        self._pattern = (
            re.compile(r"(?<![\w.#+])(" + _trie_regex(sorted(free_text_aliases)) + r")(?![\w+#]|\.\w)")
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
        return self.find(normalized)

    # ----------------------------------------------------------------- tiện ích

    def canonical_name(self, skill_id: str) -> str:
        """Tên chuẩn của kỹ năng (dùng khi đổi tên gọi khác về tên chuẩn trước BERTScore)."""
        return self.snapshot.skills[skill_id].name

    def protected_tokens(self) -> set[str]:
        """Các từ trong tên kỹ năng có ký tự đặc biệt (# + . / -), không được tách khi tách từ tiếng Việt.

        Vd "asp.net core" -> giữ nguyên "asp.net" (nếu không công cụ tách từ có thể cắt thành "asp" và "net").
        """
        return {word for alias in self.alias_to_skill for word in alias.split() if re.search(r"[#+./\-]", word)}
