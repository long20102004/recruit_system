"""Các từ điển nhỏ dùng khi đọc CV / JD:

- `ActionLexicon`: động từ đầu câu ("xây dựng", "thiết kế", "kiểm thử"...) xếp theo loại hành động. Chỉ dùng để tách
  câu trách nhiệm trong JD, không dùng để chấm điểm CV.
- `TagLexicon`: thẻ bối cảnh (môi trường production, startup...) và miền nghiệp vụ (ngân hàng, thương mại điện tử...).
- `TechSymbols`: đổi tên công nghệ có ký hiệu thành một từ ("C++" -> "cplusplus") để tìm kiếm toàn văn của
  PostgreSQL không cắt mất ký hiệu.

Mỗi từ điển là một file YAML trong `config/patterns/`. So khớp trên văn bản đã `normalize`, khớp trọn từ, nhận cả
dạng có dấu và không dấu.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics

# Các loại hành động (LEAD: dẫn dắt, DESIGN: thiết kế, BUILD: xây dựng, OPERATE: vận hành, TEST: kiểm thử,
# ANALYZE: phân tích, SUPPORT: hỗ trợ)
ACTIONS = ("LEAD", "DESIGN", "BUILD", "OPERATE", "TEST", "ANALYZE", "SUPPORT")


def _read(path: str | Path) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: nội dung YAML phải là mapping")
    return data


def _forms(phrases: list[str]) -> list[str]:
    """Mỗi cụm thành hai dạng (có dấu, không dấu), sắp cụm dài trước."""
    forms = {form for p in phrases for form in (normalize(p), strip_diacritics(normalize(p))) if form}
    return sorted(forms, key=lambda form: (-len(form), form))


def _regex(phrases: list[str]) -> re.Pattern | None:
    forms = _forms(phrases)
    if not forms:
        return None
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(f) for f in forms) + r")(?!\w)")


class _MultiClass:
    """Nhiều nhóm, mỗi nhóm một danh sách cụm từ. Cho biết nhóm nào xuất hiện và xuất hiện sớm nhất ở đâu."""

    def __init__(self, classes: dict[str, list[str]]):
        self.res = {name: _regex(phrases) for name, phrases in classes.items()}

    def first_matches(self, text: str) -> dict[str, tuple[int, int]]:
        """{nhóm: (vị trí khớp đầu tiên, -độ dài cụm)}; cùng vị trí thì cụm dài hơn thắng."""
        normalized = normalize(text or "")
        without_diacritics = strip_diacritics(normalized)
        result: dict[str, tuple[int, int]] = {}
        for name, pattern in self.res.items():
            if pattern is None:
                continue
            hits = [(m.start(), -len(m.group())) for form in (normalized, without_diacritics)
                    if (m := pattern.search(form))]
            if hits:
                result[name] = min(hits)
        return result

    def first_positions(self, text: str) -> dict[str, int]:
        return {name: match[0] for name, match in self.first_matches(text).items()}


class ActionLexicon:
    def __init__(self, classes: dict[str, list[str]], priority: list[str], window_words: int,
                 modifier: str | None = None, standalone: list[str] | None = None,
                 head_classes: dict[str, list[str]] | None = None):
        unknown = (set(classes) | set(head_classes or {})) - set(ACTIONS)
        if unknown or set(priority) != set(ACTIONS):
            raise ValueError(f"action_lexicon: các nhóm phải đúng {ACTIONS} (thừa {sorted(unknown)})")
        self.priority = priority
        self.window_words = window_words
        self.modifier = modifier
        self._mc = _MultiClass(classes)
        self._standalone = _MultiClass({modifier: standalone or []})
        self._head = _MultiClass(head_classes or {})

    @classmethod
    def from_file(cls, path: str | Path) -> "ActionLexicon":
        data = _read(path)
        return cls(data["classes"], data["priority"], int(data.get("window_words", 8)), data.get("modifier"),
                   data.get("standalone"), data.get("head_classes"))

    def classify(self, text: str) -> str:
        """Loại hành động của một câu: dấu hiệu xuất hiện sớm nhất trong `window_words` từ đầu câu; 'none' nếu không có.

        classify("Xây dựng REST API cho hệ thống thanh toán") -> "BUILD"
        """
        head = " ".join(normalize(text or "").split()[: self.window_words])
        if self.modifier and self._standalone.first_positions(head).get(self.modifier) == 0:
            return self.modifier
        positions = self._mc.first_matches(head)
        for name, match in self._head.first_matches(head).items():
            if match[0] == 0:
                positions[name] = min(positions.get(name, match), match)
        if not positions:
            return "none"
        # nhóm `modifier` (SUPPORT: "hỗ trợ", "tham gia") đứng trước động từ của nhóm khác chỉ là từ bổ nghĩa:
        # "Hỗ trợ kiểm thử ..." -> TEST, không phải SUPPORT
        if self.modifier and len(positions) > 1:
            positions.pop(self.modifier, None)
        return min(positions, key=lambda name: (*positions[name], self.priority.index(name)))


class TagLexicon:
    """Thẻ bối cảnh (env_tags.yaml, khoá `tags`) hoặc miền nghiệp vụ (domains.yaml, khoá `domains` và `adjacent`)."""

    def __init__(self, tags: dict[str, list[str]], adjacent: list[list[str]] | None = None):
        self.names = list(tags)
        self._mc = _MultiClass(tags)
        self.adjacent = {frozenset(p) for p in (adjacent or [])}
        for pair in self.adjacent:
            if not pair <= set(self.names) or len(pair) != 2:
                raise ValueError(f"adjacent không hợp lệ: {sorted(pair)}")

    @classmethod
    def from_file(cls, path: str | Path, key: str) -> "TagLexicon":
        data = _read(path)
        return cls(data[key], data.get("adjacent"))

    def find(self, text: str) -> list[str]:
        """Mọi thẻ khớp, theo thứ tự xuất hiện."""
        positions = self._mc.first_positions(text)
        return sorted(positions, key=lambda name: (positions[name], self.names.index(name)))

    def is_adjacent(self, a: str, b: str) -> bool:
        return frozenset((a, b)) in self.adjacent


def with_slash_parts(text: str) -> str:
    """Thêm bản đã tách dấu "/" vào cuối văn bản: tìm kiếm toàn văn coi "Bloc/Provider" là MỘT từ, hỏi "provider" không ra.

    Giữ cả bản gốc để "CI/CD" vẫn tìm được.
    """
    parts = [" ".join(token.split("/")) for token in text.split() if re.search(r"\w/\w", token) and "//" not in token]
    return " . ".join([text, *parts])


class TechSymbols:
    """Đổi tên công nghệ có ký hiệu thành một từ ("C++" -> "cplusplus") trước khi đưa vào tìm kiếm toàn văn."""

    def __init__(self, pairs: list[list[str]]):
        self.pairs = sorted(((normalize(a), b) for a, b in pairs), key=lambda p: len(p[0]), reverse=True)
        self._re = re.compile("|".join(r"(?<![\w.+#])" + re.escape(a) + r"(?![\w+#])" for a, _ in self.pairs))
        self._map = dict(self.pairs)

    @classmethod
    def from_file(cls, path: str | Path) -> "TechSymbols":
        return cls(_read(path)["symbols"])

    def apply(self, text: str) -> str:
        return self._re.sub(lambda m: self._map[m.group(0)], normalize(text or ""))


@dataclass(frozen=True)
class Lexicons:
    """Gom các từ điển để truyền đi một lần."""

    action: ActionLexicon       # chỉ dùng lúc nạp JD: nhận câu bắt đầu bằng động từ để tách trách nhiệm
    env: TagLexicon
    domains: TagLexicon
    symbols: TechSymbols

    @classmethod
    def from_config(cls, settings) -> "Lexicons":
        folder = settings.config_dir
        rerank = settings.rerank
        return cls(
            action=ActionLexicon.from_file(folder / rerank.responsibility.action_lexicon_file),
            env=TagLexicon.from_file(folder / rerank.context.env_tags_file, "tags"),
            domains=TagLexicon.from_file(folder / rerank.context.domains_file, "domains"),
            symbols=TechSymbols.from_file(folder / settings.retrieve.skill.symbols_file),
        )
