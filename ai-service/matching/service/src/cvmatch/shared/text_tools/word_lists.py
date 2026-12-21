"""Tu dien cua matching v2: dong tu dau cau (chi de tach cau trach nhiem JD), the boi canh, mien nghiep vu, ky hieu
cong nghe. Khong con lop / muc so huu de cham diem CV (plan F02).

Moi tu dien la mot file YAML trong `config/patterns/` (duong dan trong `retrieve` / `rerank`). So khop tren
van ban da `normalize` (chu thuong, NFC), theo ranh gioi tu, ca dang co dau va bo dau - giong `PatternList`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics

ACTIONS = ("LEAD", "DESIGN", "BUILD", "OPERATE", "TEST", "ANALYZE", "SUPPORT")


def _read(path: str | Path) -> dict:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: noi dung YAML phai la mapping")
    return data


def _forms(phrases: list[str]) -> list[str]:
    out = {f for p in phrases for f in (normalize(p), strip_diacritics(normalize(p))) if f}
    return sorted(out, key=lambda form: (-len(form), form))


def _regex(phrases: list[str]) -> re.Pattern | None:
    forms = _forms(phrases)
    if not forms:
        return None
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(f) for f in forms) + r")(?!\w)")


class _MultiClass:
    """Nhieu lop, moi lop mot danh sach cum. `find_all` tra ve (vi tri dau tien, lop) cua moi lop khop."""

    def __init__(self, classes: dict[str, list[str]]):
        self.res = {name: _regex(phrases) for name, phrases in classes.items()}

    def first_matches(self, text: str) -> dict[str, tuple[int, int]]:
        t = normalize(text or "")
        alt = strip_diacritics(t)
        out: dict[str, tuple[int, int]] = {}
        for name, rx in self.res.items():
            if rx is None:
                continue
            hits = [(m.start(), -len(m.group())) for s in (t, alt) if (m := rx.search(s))]
            if hits:
                out[name] = min(hits)
        return out

    def first_positions(self, text: str) -> dict[str, int]:
        return {name: match[0] for name, match in self.first_matches(text).items()}


class ActionLexicon:
    def __init__(self, classes: dict[str, list[str]], priority: list[str], window_words: int,
                 modifier: str | None = None, standalone: list[str] | None = None,
                 head_classes: dict[str, list[str]] | None = None):
        unknown = (set(classes) | set(head_classes or {})) - set(ACTIONS)
        if unknown or set(priority) != set(ACTIONS):
            raise ValueError(f"action_lexicon: lop phai dung {ACTIONS} (thua {sorted(unknown)})")
        self.priority = priority
        self.window_words = window_words
        self.modifier = modifier
        self._mc = _MultiClass(classes)
        self._standalone = _MultiClass({modifier: standalone or []})
        self._head = _MultiClass(head_classes or {})

    @classmethod
    def from_file(cls, path: str | Path) -> "ActionLexicon":
        d = _read(path)
        return cls(d["classes"], d["priority"], int(d.get("window_words", 8)), d.get("modifier"),
                   d.get("standalone"), d.get("head_classes"))

    def classify(self, text: str) -> str:
        """Lop hanh dong cua mot cau / gach: dau hieu xuat hien som nhat trong `window_words` tu dau; 'none' neu khong co."""
        head = " ".join(normalize(text or "").split()[: self.window_words])
        if self.modifier and self._standalone.first_positions(head).get(self.modifier) == 0:
            return self.modifier
        pos = self._mc.first_matches(head)
        for name, match in self._head.first_matches(head).items():
            if match[0] == 0:
                pos[name] = min(pos.get(name, match), match)
        if not pos:
            return "none"
        # lop `modifier` (SUPPORT: "hỗ trợ", "tham gia") dung truoc dong tu cua lop khac chi muc so huu:
        # "Hỗ trợ kiểm thử ..." -> TEST, khong phai SUPPORT
        if self.modifier and len(pos) > 1:
            pos.pop(self.modifier, None)
        return min(pos, key=lambda c: (*pos[c], self.priority.index(c)))


class TagLexicon:
    """The boi canh (env_tags.yaml: khoa `tags`) hoac mien nghiep vu (domains.yaml: khoa `domains`, `adjacent`)."""

    def __init__(self, tags: dict[str, list[str]], adjacent: list[list[str]] | None = None):
        self.names = list(tags)
        self._mc = _MultiClass(tags)
        self.adjacent = {frozenset(p) for p in (adjacent or [])}
        for p in self.adjacent:
            if not p <= set(self.names) or len(p) != 2:
                raise ValueError(f"adjacent khong hop le: {sorted(p)}")

    @classmethod
    def from_file(cls, path: str | Path, key: str) -> "TagLexicon":
        d = _read(path)
        return cls(d[key], d.get("adjacent"))

    def find(self, text: str) -> list[str]:
        """Moi the khop, theo vi tri xuat hien."""
        pos = self._mc.first_positions(text)
        return sorted(pos, key=lambda n: (pos[n], self.names.index(n)))

    def is_adjacent(self, a: str, b: str) -> bool:
        return frozenset((a, b)) in self.adjacent


class TechSymbols:
    """Doi ten cong nghe co ky hieu thanh mot token (C++ -> cplusplus) truoc khi dung tsvector."""

    def __init__(self, pairs: list[list[str]]):
        self.pairs = sorted(((normalize(a), b) for a, b in pairs), key=lambda p: len(p[0]), reverse=True)
        self._re = re.compile("|".join(r"(?<![\w.+#])" + re.escape(a) + r"(?![\w+#])" for a, _ in self.pairs))
        self._map = dict(self.pairs)

    @classmethod
    def from_file(cls, path: str | Path) -> "TechSymbols":
        return cls(_read(path)["symbols"])

    def apply(self, text: str) -> str:
        t = normalize(text or "")
        return self._re.sub(lambda m: self._map[m.group(0)], t)


@dataclass(frozen=True)
class LexiconsV2:
    action: ActionLexicon       # chi ingest JD dung: nhan cau bat dau bang dong tu de tach / nhan trach nhiem
    env: TagLexicon
    domains: TagLexicon
    symbols: TechSymbols

    @classmethod
    def from_config(cls, settings) -> "LexiconsV2":
        """`cfg`: AppConfig co `retrieve` va `rerank`."""
        d = settings.config_dir
        r = settings.rerank
        return cls(
            action=ActionLexicon.from_file(d / r.responsibility.action_lexicon_file),
            env=TagLexicon.from_file(d / r.context.env_tags_file, "tags"),
            domains=TagLexicon.from_file(d / r.context.domains_file, "domains"),
            symbols=TechSymbols.from_file(d / settings.retrieve.skill.symbols_file),
        )
