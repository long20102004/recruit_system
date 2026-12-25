"""`CvRecord`: "phiếu xử lý" của một CV trong bộ nhớ, đi qua từng bước của luồng nạp CV.

Mỗi bước (step01 ... step09) điền thêm vào phiếu; bước cuối (step10_save) chép cả phiếu vào PostgreSQL trong một
giao dịch. Các class `...Row` bên dưới ứng với một dòng của bảng cùng tên trong database (vd `ExperienceRow` ->
bảng `cv_experience`).

`CvContext` gom mọi thứ dùng chung (cấu hình, knowledge base, bộ tìm kỹ năng, bộ tách từ...): tạo một lần, dùng cho
cả lô CV.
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

# --------------------------------------------------------------------------- các phần của phiếu


class SkillFound(BaseModel):
    """Một kỹ năng tìm thấy trong CV (bảng `cv_skill`)."""

    skill_id: str
    ev: float                               # độ tin 0..1 theo nơi xuất hiện (mô tả 1,0 · công nghệ 0,8 · chỉ liệt kê 0,6)
    source_field: str                       # vd experiences[0].description[1]
    evidence_snippet: str | None
    bullet_ref: tuple[str, int, int] | None = None   # (mục, vị trí mục, vị trí gạch) -> nối với bảng cv_bullet khi lưu
    last_used: str | None = None


class UnknownSkill(BaseModel):
    text: str
    example: str | None = None


class ExperienceRow(BaseModel):
    """Một mục kinh nghiệm hoặc dự án (bảng `cv_experience`). `idx` = thứ tự từ mới tới cũ (0 = mới nhất)."""

    idx: int
    src_index: int                          # vị trí trong mảng JSON gốc
    section: Literal["experience", "project"]
    kind: Literal["job", "intern", "project_personal", "project_team"]
    title_raw: str | None
    role_group: str | None
    role_group_conf: float | None
    role_group_src: Literal["rule", "keyword", "embed", "skills", "text"] | None   # keyword: chỉ còn ở dữ liệu cũ
    title_role_groups: list[str] = Field(default_factory=list)   # chức danh ghép: mọi nhóm nghề được nêu
    title_generic: bool = False             # chức danh không tự nói nghề ("Developer") -> nghề đoán từ kỹ năng
    start_ym: str | None
    end_ym: str | None
    is_current: bool
    months: int | None
    dates_quality: Literal["ok", "partial", "missing"]
    # thẻ bối cảnh (env_tags.yaml) và miền nghiệp vụ (domains.yaml) của mục
    env_tags: list[str] | None = None
    domain: str | None = None
    tech_concepts: list[str] = Field(default_factory=list)   # mã KB của danh sách công nghệ khai riêng ở mục này


class EducationRow(BaseModel):
    idx: int
    level: str | None
    major_raw: str | None
    major_group: Literal["it", "related", "other"] | None
    status: Literal["graduated", "studying", "unknown"]
    end_year: int | None
    expected_end_ym: str | None
    # school_tags: None = CV không ghi trường; [] = trường ngoài danh mục. Không lưu tên trường (ẩn danh).
    school_tags: list[str] | None = None
    gpa: float | None = None                # quy về [0, 1]
    gpa_scale: float | None = None          # thang gốc (4, 10, 100), để hiển thị


class LanguageRow(BaseModel):
    """Một điểm ngoại ngữ đọc được từ `languages` / `certificates` (bảng `cv_language`)."""

    idx: int
    lang: str
    test: str
    score: float
    cefr: float
    text: str


class Meta(BaseModel):
    """Thông tin tổng quát của CV (bảng `cv_meta`)."""

    location: str | None = None
    years_experience: float | None = None
    intern_months: int | None = None
    level_rank: int | None = None
    level_source: Literal["title", "inferred"] | None = None
    role_group: str | None = None
    major_group: Literal["it", "related", "other"] | None = None
    n_bullets: int = 0
    # tổng số tháng đi làm (đã bỏ phần chồng nhau); dated = mọi mục đi làm đều đủ ngày
    total_exp_months: int | None = None
    total_exp_dated: bool | None = None


class Bullet(BaseModel):
    """Một gạch đầu dòng trong mục kinh nghiệm / dự án (bảng `cv_bullet`). `bullet_id` được cấp khi lưu."""

    section: Literal["experience", "project"]
    item_idx: int
    pos: int
    text: str
    text_raw: str
    context_text: str
    has_negation: bool = False
    is_coursework: bool = False
    # mã ổn định của câu: E{mục}-b{vị trí} cho kinh nghiệm, P{mục}-b{vị trí} cho dự án (vd "E0-b2")
    span_id: str | None = None
    concepts: list[str] | None = None


class SummarySentence(BaseModel):
    """Một câu trong phần giới thiệu bản thân (summary) của CV."""

    idx: int
    text: str
    text_raw: str
    has_negation: bool = False
    is_coursework: bool = False


class RoleFitRow(BaseModel):
    """Kinh nghiệm của CV tính cho MỘT nhóm nghề đích (bảng `cv_role_fit`, dùng ở nhánh Role của bước 2).

    Tính sẵn cho mọi nhóm nghề lúc nạp CV để lúc tìm ứng viên chỉ cần đọc bảng.
    """

    target_group: str
    relevant_months: float                  # số tháng có trọng số (cùng nhóm 1,0 · nhóm kề 0,6)
    last_relevant_ym: str | None = None
    has_undated: bool = False
    raw_months: float | None = None         # số tháng liên quan không trọng số (so với khoảng kinh nghiệm JD cần)
    work_months: float | None = None        # tổng số tháng đi làm trong cửa sổ xét (để tính tỉ lệ đúng nghề)


class SkillEvidenceRow(BaseModel):
    """Bằng chứng tốt nhất cho một kỹ năng (bảng `cv_skill_evidence`): 1,0 dùng trong công việc · 0,6 chỉ liệt kê."""

    concept_id: str
    level: float
    section: Literal["experience", "project", "skills", "summary"]
    span_id: str | None = None
    last_ym: str | None = None


class SpanTokens(BaseModel):
    """Vector token của một câu, đã nén (bảng `cv_span_tokens`)."""

    span_key: str
    part: int
    n_tokens: int
    tokens_json: str
    emb: bytes


class CvRecord(BaseModel):
    cv_id: str
    ingest_ym: str
    # bước 1: JSON gốc (đã đổi tên trường, ngày đã đưa về YYYY-MM)
    raw_json: dict[str, Any]
    flags: list[str] = Field(default_factory=list)            # cờ cảnh báo, vd "no_diacritics", "date_unparsed"
    date_year_only: list[str] = Field(default_factory=list)   # các ngày chỉ ghi năm -> chất lượng ngày "partial"
    # bước 2: chống trùng
    content_hash: str | None = None         # mã băm nội dung: hai CV giống hệt nhau có cùng mã
    candidate_key: str | None = None        # mã người (băm từ email / điện thoại): các bản CV của cùng một người
    version: int = 1
    is_latest: bool = True
    replaces_cv_id: str | None = None       # bản cũ của cùng người (khi lưu sẽ bị đánh dấu không còn mới nhất)
    # bước 3 + 4: ẩn danh và chuẩn hoá
    anon_json: dict[str, Any] | None = None  # đã ẩn danh + chuẩn hoá (chữ thường)
    anon_raw: dict[str, Any] | None = None   # đã ẩn danh, giữ dấu và chữ hoa (KHÔNG ghi DB)
    item_order: dict[str, list[int]] = Field(default_factory=dict)  # mục -> vị trí gốc, xếp từ mới tới cũ
    skills_found: list[SkillFound] = Field(default_factory=list)    # bước 5
    unknown_skills: list[UnknownSkill] = Field(default_factory=list)
    meta: Meta = Field(default_factory=Meta)                        # bước 6
    experiences: list[ExperienceRow] = Field(default_factory=list)
    education: list[EducationRow] = Field(default_factory=list)
    languages: list[LanguageRow] = Field(default_factory=list)
    bullets: list[Bullet] = Field(default_factory=list)             # bước 7
    summary_sentences: list[SummarySentence] = Field(default_factory=list)
    vectors: dict[str, Any] | None = None                           # bước 9
    # bước 8: dữ liệu tính sẵn cho tìm kiếm và chấm điểm
    role_fit: list[RoleFitRow] | None = None
    skill_evidence: list[SkillEvidenceRow] | None = None
    text_search: tuple[str, str] | None = None                      # văn bản tìm toàn văn (công việc, kỹ năng)
    embed_text: str | None = None                                   # văn bản dùng để tính vector cả CV
    span_tokens: list[SpanTokens] | None = None
    token_model_rev: str | None = None
    ontology_version: str | None = None
    pipeline_version: str | None = None

    def add_flag(self, flag: str) -> None:
        if flag not in self.flags:
            self.flags.append(flag)


# --------------------------------------------------------------------------- dừng sớm


class DuplicateCV(Exception):
    """CV giống hệt một CV đã có -> ghi nhật ký 'duplicate' rồi dừng, không xử lý tiếp."""

    def __init__(self, existing_cv_id: str, content_hash: str):
        super().__init__(f"CV trung voi {existing_cv_id}")
        self.existing_cv_id = existing_cv_id
        self.content_hash = content_hash


class DedupLookup(Protocol):
    """Nơi tra CV đã có (để chống trùng). Bản chạy thật tra bảng `cv` trong PostgreSQL."""

    def find_by_hash(self, content_hash: str) -> str | None: ...

    def latest_version(self, candidate_key: str) -> tuple[str, int] | None:
        """-> (cv_id, version) của bản mới nhất của cùng người, hoặc None."""
        ...


class InMemoryDedup:
    """Bản tra trong bộ nhớ (dùng cho test, nạp thử)."""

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


# --------------------------------------------------------------------------- ngữ cảnh dùng chung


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
    helpers: MatchingHelpers
    dedup: DedupLookup | None = None
    schools: SchoolCatalog | None = None          # None -> không đọc trường / GPA / ngoại ngữ
    language_tests: LanguageTests | None = None
    roles: Any = None                               # RoleClassifier: xếp nhóm nghề cho từng công việc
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
            # khoá bí mật để băm email / điện thoại thành mã người; thiếu thì không ẩn danh được
            raise ValueError("thiếu khoá HMAC cho candidate_key (biến môi trường CVMATCH_HMAC_KEY)")
        matcher = SkillMatcher(snapshot)
        protected = set(settings.prep.protected_tokens) | matcher.protected_tokens()
        with Path(settings.pattern_path("role_keywords")).open(encoding="utf-8") as f:
            role_keywords = {group: [normalize(k) for k in keywords]
                             for group, keywords in (yaml.safe_load(f) or {}).items()}
        from cvmatch.shared.knowledge_base.role_classifier import RoleClassifier

        lookup = TitleLookup(snapshot, fallback=settings.prep.role_title_fallback)
        return cls(
            settings=settings,
            snapshot=snapshot,
            matcher=matcher,
            lookup=lookup,
            roles=RoleClassifier.from_config(settings, lookup),
            patterns=Patterns.from_config(settings),
            segmenter=segmenter or make_segmenter(settings.prep.segmenter, protected),
            locations=LocationNormalizer.from_file(settings.pattern_path("locations")),
            role_keywords=role_keywords,
            hmac_key=key.encode("utf-8") if isinstance(key, str) else key,
            ingest_ym=ingest_ym or date.today().strftime("%Y-%m"),
            dedup=dedup,
            schools=SchoolCatalog.from_file(p) if (p := settings.pattern_path("schools")) else None,
            language_tests=LanguageTests.from_file(p) if (p := settings.pattern_path("language_tests")) else None,
            helpers=_matching_helpers(settings, snapshot),
        )


@dataclass(frozen=True)
class MatchingHelpers:
    """Từ điển và bảng độ gần nhóm nghề, tạo một lần cho cả lô."""

    lex: Any            # shared.text_tools.word_lists.Lexicons
    role_rel: Any       # shared.knowledge_base.relatedness.RoleGroupRelatedness


def _matching_helpers(settings: Settings, snapshot: KBSnapshot) -> MatchingHelpers:
    from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness
    from cvmatch.shared.text_tools.word_lists import Lexicons

    return MatchingHelpers(lex=Lexicons.from_config(settings),
                           role_rel=RoleGroupRelatedness.from_config(snapshot, settings.retrieve.role))
