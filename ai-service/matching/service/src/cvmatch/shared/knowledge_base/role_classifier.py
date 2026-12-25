"""Xếp nhóm nghề (Backend, Frontend, QA, Business...) cho một công việc / dự án trong CV hoặc cho chức danh JD.

Nhóm nghề quyết định "bao nhiêu tháng kinh nghiệm được tính là đúng nghề" (tiêu chí số năm đúng nghề, cấp bậc,
feature thời gian). Ba bước, bước trước ra kết quả thì dừng:

1. Tra bảng chức danh (`rule`): bảng của KB + bảng bổ sung `patterns/role_titles.yaml` (cách viết thật lấy từ CV:
   tiếng Việt, viết tắt). Chức danh được chuẩn hoá trước: bỏ cấp bậc, bỏ phần trong ngoặc, gạch nối -> dấu cách.
   Chức danh CHUNG CHUNG ("Developer", "Lập trình viên", "Software Engineer") không tự nói nghề -> sang bước 3.
2. Chức danh lạ: so vector chức danh với từng chức danh mẫu của bảng, lấy k mẫu gần nhất bỏ phiếu (`embed`).
   Chỉ dùng chức danh, không dùng câu mô tả: câu "làm việc với tester" không được lật nghề của người viết Java.
3. Chức danh chung chung, hoặc bước 2 không đủ chắc: các kỹ năng xuất hiện trong CHÍNH mục đó bỏ phiếu theo bảng
   `models/role-skill-votes-*.json` (mỗi kỹ năng nghiêng về nhóm nào, học từ dữ liệu) (`skills`).
   Vd "Lập trình viên" + Java, Spring Boot, Kafka -> Backend.

Không ra nhóm -> None. Nơi dùng phải hiểu None là "chưa rõ nghề", KHÔNG phải "khác nghề".
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

from cvmatch.shared.knowledge_base.title_lookup import TitleLookup
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics

_PAREN = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_JOINERS = re.compile(r"(?<=\w)[_‐‑–—-](?=\w)")
# "Developer | Leader", "Java BE, Angular FE": nhiều vai trong một chức danh -> tách thành từng phần
_PARTS = re.compile(r"\s*(?:[|,;/&+]|\b(?:and|và|kiêm|cum)\b|\s-\s)\s*")
_EDGE = " \t-–—|/,;:.()[]"
_ABBREVIATION_LEN = 4      # "SA", "BSE": chức danh chỉ có vài chữ cái viết tắt, model không hiểu được


def clean_title(title: str | None) -> str:
    """Chức danh dạng chuẩn để tra: chữ thường, gạch nối -> dấu cách, bỏ ngoặc, gộp dấu cách."""
    text = normalize(title or "")
    text = _JOINERS.sub(" ", text)
    text = _PAREN.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip(_EDGE)


@dataclass(frozen=True)
class RoleDecision:
    group: str | None
    confidence: float | None
    source: str | None          # rule | embed | skills | None
    generic: bool = False       # chức danh không tự nói nghề


@dataclass
class RoleClassifier:
    lookup: TitleLookup
    extra_titles: dict[str, str]                    # chức danh đã chuẩn hoá -> nhóm (bảng bổ sung)
    generic_titles: frozenset[str]                  # chức danh chung chung (đã chuẩn hoá, không dấu)
    skill_votes: dict[str, dict[str, float]]        # mã kỹ năng -> {nhóm: trọng số}
    manual_titles: dict[str, str] = field(default_factory=dict)   # bảng đặt tay, được tra trước
    knn_k: int = 5
    knn_min_cos: float = 0.75
    knn_min_share: float = 0.6
    skill_min_votes: float = 2.0
    skill_min_share: float = 0.5
    _examples: dict = field(default_factory=dict, repr=False)   # khoá encoder -> (chức danh, nhóm, ma trận)

    # ------------------------------------------------------------------ tạo

    @classmethod
    def from_config(cls, settings, lookup: TitleLookup) -> "RoleClassifier":
        cfg = settings.retrieve.role.classifier
        extra, generic = {}, set()
        if cfg.titles_file and (titles_path := settings.config_dir / cfg.titles_file).exists():
            data = yaml.safe_load(titles_path.read_text(encoding="utf-8")) or {}
            for group, titles in (data.get("titles") or {}).items():
                for title in titles or []:
                    extra[clean_title(title)] = group
            generic = {strip_diacritics(clean_title(t)) for t in data.get("generic") or []}
        manual = {}
        if cfg.manual_titles_file and (path := settings.config_dir / cfg.manual_titles_file).exists():
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            manual = {clean_title(t): group for group, titles in (data.get("titles") or {}).items() for t in titles or []}
        votes = {}
        if cfg.skill_votes and (path := settings.config_dir / "models" / cfg.skill_votes).exists():
            votes = json.loads(path.read_text(encoding="utf-8")).get("votes", {})
        return cls(lookup=lookup, extra_titles=extra, generic_titles=frozenset(generic), skill_votes=votes,
                   manual_titles=manual,
                   knn_k=cfg.knn_k, knn_min_cos=cfg.knn_min_cos, knn_min_share=cfg.knn_min_share,
                   skill_min_votes=cfg.skill_min_votes, skill_min_share=cfg.skill_min_share)

    # ------------------------------------------------------------------ bước 1: tra bảng

    def is_generic(self, title: str | None) -> bool:
        """Chức danh trống hoặc nằm trong danh sách chung chung (so cả bản đã bỏ cấp bậc)."""
        text = clean_title(title)
        if not text:
            return True
        _, base = self.lookup.split_title(text)
        return any(strip_diacritics(t) in self.generic_titles for t in (text, clean_title(base)) if t) or not base

    def _exact(self, text: str) -> str | None:
        if not text:
            return None
        if text in self.manual_titles:
            return self.manual_titles[text]
        if text in self.extra_titles:
            return self.extra_titles[text]
        folded = strip_diacritics(text)
        for alias, group in self.extra_titles.items():
            if strip_diacritics(alias) == folded:
                return group
        return self.lookup.title_map.get(text)

    def _partial(self, text: str) -> str | None:
        for alias in sorted(self.manual_titles, key=len, reverse=True):
            if " " in alias and re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", text):
                return self.manual_titles[alias]
        return self.lookup.role_group_of(text)

    def _table(self, text: str) -> str | None:
        return self._exact(text) or self._partial(text)

    def by_title(self, title: str | None) -> RoleDecision:
        """Bước 1. Chức danh chung chung -> RoleDecision(None, generic=True) để nơi gọi sang bước 3."""
        if self.is_generic(title):
            return RoleDecision(None, None, None, generic=True)
        text = clean_title(title)
        _, base = self.lookup.split_title(text)
        base = clean_title(base)
        for candidate in (text, base):
            if group := self._exact(candidate):
                return RoleDecision(group, 1.0, "rule")
        # nhiều vai trong một chức danh ("Java BE, Angular FE", "Developer | Leader"): mỗi phần tra riêng
        parts = [clean_title(p) for p in _PARTS.split(base) if p.strip(_EDGE)]
        if len(parts) > 1:
            groups = [g for p in parts if not self.is_generic(p) and (g := self._table(self.lookup.split_title(p)[1]
                                                                                       .strip(_EDGE) or p))]
            if groups:
                group = _merge(groups)
                return RoleDecision(group, 1.0 if len(set(groups)) == 1 else 0.8, "rule")
            if all(self.is_generic(p) for p in parts):
                return RoleDecision(None, None, None, generic=True)
        for candidate in (text, base):
            if group := self._partial(candidate):
                return RoleDecision(group, 1.0, "rule")
        # tên nghề nằm trong ngoặc: "chuyên gia tư vấn phân tích kinh doanh (business analyst)"
        for inside in _PAREN.findall(normalize(title or "")):
            inside = clean_title(inside.strip("()[]"))
            if inside and not self.is_generic(inside) and (group := self._table(inside)):
                return RoleDecision(group, 1.0, "rule")
        return RoleDecision(None, None, None)

    def groups_in_title(self, title: str | None) -> list[str]:
        """Mọi nhóm nghề nêu trong chức danh ghép: "System Engineer and Business Analyst" -> [DevOps, Business].

        Chức danh một nghề, hoặc Backend + Frontend (đã gộp thành Fullstack) -> [].
        """
        groups = []
        for part in _PARTS.split(clean_title(title)):
            part = clean_title(part)
            if part and not self.is_generic(part):
                groups.append(self._table(clean_title(self.lookup.split_title(part)[1]) or part))
        unique = list(dict.fromkeys(g for g in groups if g))
        if len(unique) < 2 or "Fullstack" in unique or {"Backend", "Frontend"} <= set(unique):
            return []
        return unique

    @staticmethod
    def is_abbreviation(title: str | None) -> bool:
        """Chức danh chỉ là một từ viết tắt lạ ("SA"): để "chưa rõ nghề", không đoán bằng vector."""
        text = clean_title(title)
        return bool(text) and " " not in text and len(text) <= _ABBREVIATION_LEN

    # ------------------------------------------------------------------ bước 2: chức danh mẫu gần nhất

    def _example_matrix(self, encoder):
        key = encoder.key()
        if key not in self._examples:
            pairs = sorted({**self.lookup.title_map, **self.extra_titles, **self.manual_titles}.items())
            pairs = [(t, g) for t, g in pairs if strip_diacritics(t) not in self.generic_titles]
            titles = [t for t, _ in pairs]
            dense = np.asarray(encoder.encode(titles, max_tokens=64).dense, dtype=np.float32)
            dense /= np.maximum(np.linalg.norm(dense, axis=1, keepdims=True), 1e-12)
            self._examples[key] = (titles, [g for _, g in pairs], dense)
        return self._examples[key]

    def by_similar_titles(self, titles: list[str], encoder) -> list[RoleDecision]:
        """Bước 2 cho nhiều chức danh một lượt (encoder giả -> bỏ qua, trả toàn None)."""
        if not titles or encoder is None or encoder.key().startswith("fake-"):
            return [RoleDecision(None, None, None) for _ in titles]
        names, groups, matrix = self._example_matrix(encoder)
        query = np.asarray(encoder.encode([clean_title(t) for t in titles], max_tokens=64).dense, dtype=np.float32)
        query /= np.maximum(np.linalg.norm(query, axis=1, keepdims=True), 1e-12)
        out = []
        for row in query @ matrix.T:
            top = np.argsort(-row)[: self.knn_k]
            near = [(groups[i], float(row[i])) for i in top if row[i] >= self.knn_min_cos]
            if not near:
                out.append(RoleDecision(None, None, None))
                continue
            votes = Counter()
            for group, cos in near:
                votes[group] += cos
            group, score = votes.most_common(1)[0]
            share = score / sum(votes.values())
            ok = share >= self.knn_min_share and len(near) >= min(2, self.knn_k)
            out.append(RoleDecision(group, round(share, 3), "embed") if ok else RoleDecision(None, None, None))
        return out

    # ------------------------------------------------------------------ bước 3: kỹ năng trong mục

    def by_skills(self, skill_ids) -> RoleDecision:
        """Bước 3: cộng phiếu của các kỹ năng (mỗi kỹ năng đếm một lần); nhóm dẫn đầu cần đủ phiếu và đủ tỉ lệ."""
        votes = Counter()
        for skill_id in set(skill_ids or ()):
            for group, weight in self.skill_votes.get(skill_id, {}).items():
                votes[group] += weight
        if not votes:
            return RoleDecision(None, None, None)
        group, score = votes.most_common(1)[0]
        share = score / sum(votes.values())
        if score >= self.skill_min_votes and share >= self.skill_min_share:
            return RoleDecision(group, round(share, 3), "skills")
        # Backend và Frontend gần ngang nhau -> Fullstack
        ranked = votes.most_common(2)
        if len(ranked) == 2 and {ranked[0][0], ranked[1][0]} == {"Backend", "Frontend"} \
                and ranked[0][1] + ranked[1][1] >= self.skill_min_votes:
            return RoleDecision("Fullstack", round((ranked[0][1] + ranked[1][1]) / sum(votes.values()), 3),
                                "skills")
        return RoleDecision(None, None, None)


def _merge(groups: list[str]) -> str:
    """Nhiều vai trong một chức danh: Backend + Frontend -> Fullstack; còn lại lấy vai đầu tiên."""
    unique = list(dict.fromkeys(groups))
    if {"Backend", "Frontend"} <= set(unique):
        return "Fullstack"
    return unique[0]


def make_consistent(items: list[tuple[str | None, object]]) -> None:
    """Cùng một chức danh (đã chuẩn hoá) trong một CV -> cùng nhóm: lấy nhóm của mục được tra bằng bảng, không có
    thì nhóm xuất hiện nhiều nhất. `items` = [(chức danh, mục có role_group/role_group_conf/role_group_src)]."""
    by_title: dict[str, list] = {}
    for title, experience in items:
        key = strip_diacritics(clean_title(title))
        if key:
            by_title.setdefault(key, []).append(experience)
    rank = {"rule": 4, "embed": 3, "skills": 2, "text": 1}
    for experiences in by_title.values():
        decided = [e for e in experiences if e.role_group]
        if len(experiences) < 2 or not decided:
            continue
        best = max(decided, key=lambda e: (rank.get(e.role_group_src or "", 0),
                                           sum(x.role_group == e.role_group for x in decided)))
        for e in experiences:
            if e.role_group != best.role_group:
                e.role_group, e.role_group_conf, e.role_group_src = (best.role_group, best.role_group_conf,
                                                                     best.role_group_src)


def load_skill_votes(path: Path) -> dict[str, dict[str, float]]:
    return json.loads(path.read_text(encoding="utf-8")).get("votes", {})
