"""`cv_record`: phieu xu ly trong RAM (thiet ke 03 muc "`cv_record` la gi").

Moi buoc A1-A10 dien them o; A11 (T05) chep vao Postgres trong mot giao dich.
`CvContext` gom moi thu dung chung (config, KB, matcher, segmenter...) - tao mot lan, dung cho ca lo.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal, Protocol

import yaml
from pydantic import BaseModel, Field

from cvmatch.shared.settings import Settings
from cvmatch.shared.knowledge_base.title_lookup import TitleLookup
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
from cvmatch.shared.text_tools.education_and_languages import LanguageTests, SchoolCatalog
from cvmatch.shared.text_tools.normalize import LocationNormalizer, normalize
from cvmatch.shared.text_tools.pattern_lists import Patterns
from cvmatch.shared.text_tools.word_segmentation import Segmenter, make_segmenter

# --------------------------------------------------------------------------- cac o cua phieu


class SkillFound(BaseModel):
    """Mot dong `cv_skill` (A5)."""

    skill_id: str
    ev: float
    source_field: str                       # vd experiences[0].description[1]
    evidence_snippet: str | None
    bullet_ref: tuple[str, int, int] | None = None   # (section, item_idx, pos) -> bullet_id o A11
    last_used: str | None = None


class UnknownSkill(BaseModel):
    text: str
    example: str | None = None


class ExperienceRow(BaseModel):
    """Mot dong `cv_experience` (A6). `idx` = thu tu do moi (0 = moi nhat)."""

    idx: int
    src_index: int                          # vi tri trong mang JSON goc
    section: Literal["experience", "project"]
    kind: Literal["job", "intern", "project_personal", "project_team"]
    title_raw: str | None
    role_group: str | None
    role_group_conf: float | None
    role_group_src: Literal["rule", "keyword", "embed"] | None
    start_ym: str | None
    end_ym: str | None
    is_current: bool
    months: int | None
    dates_quality: Literal["ok", "partial", "missing"]
    # matching v2 (M02): the boi canh (env_tags.yaml) va mien nghiep vu (domains.yaml) cua muc
    env_tags: list[str] | None = None
    domain: str | None = None


class EducationRow(BaseModel):
    idx: int
    level: str | None
    major_raw: str | None
    major_group: Literal["it", "related", "other"] | None
    status: Literal["graduated", "studying", "unknown"]
    end_year: int | None
    expected_end_ym: str | None
    # S09 (prep-1.3). school_tags: None = CV khong ghi truong; [] = truong ngoai danh muc. Khong luu ten truong.
    school_tags: list[str] | None = None
    gpa: float | None = None                # quy ve [0, 1]
    gpa_scale: float | None = None          # thang goc (4, 10, 100) - de hien thi


class LanguageRow(BaseModel):
    """Mot dong `cv_language` (S09): mot diem ngoai ngu doc duoc tu `languages` / `certificates`."""

    idx: int
    lang: str
    test: str
    score: float
    cefr: float
    text: str


class Meta(BaseModel):
    """`cv_meta` (A6, A7)."""

    location: str | None = None
    years_experience: float | None = None
    intern_months: int | None = None
    level_rank: int | None = None
    level_source: Literal["title", "inferred"] | None = None
    role_group: str | None = None
    major_group: Literal["it", "related", "other"] | None = None
    n_bullets: int = 0
    # matching v2 (M02): tong thang di lam (job) da khu chong lan; dated = moi muc job du ngay (loc cung)
    total_exp_months: int | None = None
    total_exp_dated: bool | None = None


class Bullet(BaseModel):
    """Mot dong `cv_bullet` (A7). `bullet_id` cap o A11."""

    section: Literal["experience", "project"]
    item_idx: int
    pos: int
    text: str
    text_raw: str
    context_text: str
    has_negation: bool = False
    is_coursework: bool = False
    # matching v2 (M02, thiet ke rerank muc 5): span_id on dinh E{item_idx}-b{pos} / P{item_idx}-b{pos}
    span_id: str | None = None
    concepts: list[str] | None = None


class SummarySentence(BaseModel):
    """Mot cau cua `summary` (A7, prep-1.1): ung vien phia CV cua B5 (thiet ke 07 muc 5.4)."""

    idx: int
    text: str
    text_raw: str
    has_negation: bool = False
    is_coursework: bool = False


class RoleFitRow(BaseModel):
    """Mot dong `cv_role_fit` (nhanh Role, thiet ke retrieval muc 6.1)."""

    target_group: str
    relevant_months: float                  # thang co trong so rel (cung nhom 1, ke 0,6)
    last_relevant_ym: str | None = None
    has_undated: bool = False
    raw_months: float | None = None         # M12 D-2: thang lien quan khong trong so -> fit theo khoang muc tieu
    work_months: float | None = None        # M12 D-2: tong thang di lam trong cua so -> ti le pha hoa


class SkillEvidenceRow(BaseModel):
    """Mot dong `cv_skill_evidence`: muc bang chung tot nhat cua mot concept (1,0 lam viec | 0,6 chi liet ke)."""

    concept_id: str
    level: float
    section: Literal["experience", "project", "skills", "summary"]
    span_id: str | None = None
    last_ym: str | None = None


class SpanTokens(BaseModel):
    """Mot dong `cv_span_tokens` (da nen)."""

    span_key: str
    part: int
    n_tokens: int
    tokens_json: str
    emb: bytes


class CvRecord(BaseModel):
    cv_id: str
    ingest_ym: str
    raw_json: dict[str, Any]                # A1: JSON goc (da adapter, ngay da sua ve YYYY-MM)
    flags: list[str] = Field(default_factory=list)
    date_year_only: list[str] = Field(default_factory=list)  # A1: duong dan ngay chi co nam -> dates_quality partial
    content_hash: str | None = None         # A2
    candidate_key: str | None = None
    version: int = 1
    is_latest: bool = True
    replaces_cv_id: str | None = None       # ban cu cung candidate_key (A11 dat is_latest=false)
    anon_json: dict[str, Any] | None = None  # A3 + A4 (da chuan hoa)
    anon_raw: dict[str, Any] | None = None   # A3 + to_raw (giu dau, hoa/thuong) - KHONG ghi DB
    item_order: dict[str, list[int]] = Field(default_factory=dict)  # section -> src_index theo thu tu moi->cu
    skills_found: list[SkillFound] = Field(default_factory=list)    # A5
    unknown_skills: list[UnknownSkill] = Field(default_factory=list)
    meta: Meta = Field(default_factory=Meta)                        # A6
    experiences: list[ExperienceRow] = Field(default_factory=list)
    education: list[EducationRow] = Field(default_factory=list)
    languages: list[LanguageRow] = Field(default_factory=list)      # S09
    bullets: list[Bullet] = Field(default_factory=list)             # A7
    summary_sentences: list[SummarySentence] = Field(default_factory=list)  # A7 (prep-1.1)
    vectors: dict[str, Any] | None = None                           # A10 (T05)
    # Matching v2 (M02).
    role_fit: list[RoleFitRow] | None = None
    skill_evidence: list[SkillEvidenceRow] | None = None
    text_search: tuple[str, str] | None = None                      # (van ban tsv_work, tsv_skills) da doi ky hieu
    embed_text: str | None = None                                   # van ban vector tai lieu (thiet ke retrieval 6.3)
    span_tokens: list[SpanTokens] | None = None
    token_model_rev: str | None = None
    ontology_version: str | None = None
    pipeline_version: str | None = None

    def add_flag(self, flag: str) -> None:
        if flag not in self.flags:
            self.flags.append(flag)


# --------------------------------------------------------------------------- dung som


class DuplicateCV(Exception):
    """A2: trung hash voi CV da co -> ghi ingest_log status='duplicate' roi dung."""

    def __init__(self, existing_cv_id: str, content_hash: str):
        super().__init__(f"CV trung voi {existing_cv_id}")
        self.existing_cv_id = existing_cv_id
        self.content_hash = content_hash


class DedupLookup(Protocol):
    """Kho tra cuu cho A2. T05 cai tren Postgres (bang `cv`)."""

    def find_by_hash(self, content_hash: str) -> str | None: ...

    def latest_version(self, candidate_key: str) -> tuple[str, int] | None:
        """-> (cv_id, version) cua ban moi nhat cung nguoi, hoac None."""
        ...


class InMemoryDedup:
    """Cai DedupLookup trong RAM (test, nap thu)."""

    def __init__(self) -> None:
        self.by_hash: dict[str, str] = {}
        self.by_key: dict[str, tuple[str, int]] = {}

    def find_by_hash(self, content_hash: str) -> str | None:
        return self.by_hash.get(content_hash)

    def latest_version(self, candidate_key: str) -> tuple[str, int] | None:
        return self.by_key.get(candidate_key)

    def add(self, record: CvRecord) -> None:
        if record.content_hash:
            self.by_hash[record.content_hash] = record.cv_id
        if record.candidate_key:
            self.by_key[record.candidate_key] = (record.cv_id, record.version)


# --------------------------------------------------------------------------- ngu canh


@dataclass
class CvContext:
    settings: Settings
    snapshot: KBSnapshot
    matcher: SkillMatcher
    lookup: TitleLookup
    patterns: Patterns
    segmenter: Segmenter
    locations: LocationNormalizer
    role_keywords: dict[str, list[str]]
    hmac_key: bytes
    ingest_ym: str
    v2: MatchingV2Context
    dedup: DedupLookup | None = None
    schools: SchoolCatalog | None = None          # S09: None (prep < 1.3) -> khong doc truong / GPA / ngoai ngu
    language_tests: LanguageTests | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        settings: Settings,
        snapshot: KBSnapshot,
        *,
        hmac_key: str | bytes | None = None,
        ingest_ym: str | None = None,
        dedup: DedupLookup | None = None,
        segmenter: Segmenter | None = None,
    ) -> "CvContext":
        key = hmac_key if hmac_key is not None else os.environ.get("CVMATCH_HMAC_KEY")
        if not key:
            raise ValueError("thieu khoa HMAC cho candidate_key (CVMATCH_HMAC_KEY), xem A2")
        matcher = SkillMatcher(snapshot)
        protected = set(settings.prep.protected_tokens) | matcher.protected_tokens()
        with Path(settings.pattern_path("role_keywords")).open(encoding="utf-8") as f:
            rk = {g: [normalize(k) for k in kws] for g, kws in (yaml.safe_load(f) or {}).items()}
        return cls(
            settings=settings,
            snapshot=snapshot,
            matcher=matcher,
            lookup=TitleLookup(snapshot, fallback=settings.prep.role_title_fallback),
            patterns=Patterns.from_config(settings),
            segmenter=segmenter or make_segmenter(settings.prep.segmenter, protected),
            locations=LocationNormalizer.from_file(settings.pattern_path("locations")),
            role_keywords=rk,
            hmac_key=key.encode("utf-8") if isinstance(key, str) else key,
            ingest_ym=ingest_ym or date.today().strftime("%Y-%m"),
            dedup=dedup,
            schools=SchoolCatalog.from_file(p) if (p := settings.pattern_path("schools")) else None,
            language_tests=LanguageTests.from_file(p) if (p := settings.pattern_path("language_tests")) else None,
            v2=_v2_context(settings, snapshot),
        )


@dataclass(frozen=True)
class MatchingV2Context:
    """Tu dien + he so rel cua matching v2, tao mot lan cho ca lo."""

    lex: Any            # core.text.lexicons.LexiconsV2
    role_rel: Any       # core.kb.rel.RoleRelV2


def _v2_context(settings: Settings, snapshot: KBSnapshot) -> MatchingV2Context:
    from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness
    from cvmatch.shared.text_tools.word_lists import LexiconsV2

    return MatchingV2Context(lex=LexiconsV2.from_config(settings), role_rel=RoleGroupRelatedness.from_config(snapshot, settings.retrieve.role))
