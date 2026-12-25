"""Đọc cấu hình của module matching từ các file YAML trong thư mục `config/`.

Mọi con số điều chỉnh được (ngưỡng, trọng số, số ứng viên giữ lại...) đều nằm trong YAML, không viết cứng
trong code. File `config/active.yaml` cho biết mỗi phần đang dùng file nào:

    prep       -> preprocess.yaml   (bước 1: chuẩn bị CV / JD)
    retrieve   -> retrieve.yaml     (bước 2: tìm ứng viên)
    rerank     -> rerank.yaml       (bước 3: chấm điểm, xếp hạng)
    bertscore  -> bertscore.yaml    (cách tính BERTScore)
    explain    -> explain.yaml      (bước 4: giải thích)
    models     -> models.yaml       (model bge-m3)

Mỗi class bên dưới mô tả một nhóm khoá trong YAML. Pydantic kiểm tra kiểu và báo lỗi ngay khi nạp nếu
YAML viết sai tên khoá (`extra="forbid"`), nên lỗi gõ nhầm không bị bỏ qua âm thầm.

Cách dùng:
    settings = get_settings()          # nạp một lần cho cả tiến trình
    settings.rerank.bands.high         # -> 70
"""

from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ai-service/matching/service/config
DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


class _StrictModel(BaseModel):
    """Lớp gốc: không cho khoá lạ trong YAML, và không cho sửa giá trị sau khi nạp."""

    model_config = ConfigDict(extra="forbid", frozen=True)


# =========================================================================== bước 1: chuẩn bị CV / JD (preprocess.yaml)


class SkillEvidenceWeights(_StrictModel):
    """Độ tin của một kỹ năng trong CV, tuỳ nó xuất hiện ở đâu."""

    in_description: float = 1.0      # nhắc trong mô tả công việc
    in_technologies: float = 0.8     # nằm trong danh sách công nghệ của công việc / dự án
    listed_only: float = 0.6         # chỉ liệt kê ở mục kỹ năng


class SkillImportanceWeights(_StrictModel):
    """Trọng số kỹ năng JD theo mức quan trọng recruiter đánh dấu."""

    core: float = 1.0
    medium: float = 0.7
    minor: float = 0.4
    default: float = 1.0


class BulletSettings(_StrictModel):
    min_words: int = 4               # gạch đầu dòng ngắn hơn thì gộp vào dòng trước


class NoDiacriticsSettings(_StrictModel):
    threshold: float = 0.05          # tỉ lệ chữ có dấu dưới mức này -> coi là CV tiếng Việt gõ không dấu


class JdPreprocessSettings(_StrictModel):
    min_query_words: int = 50
    # JD chỉ có 1 dòng trách nhiệm dài hơn số từ này (hoặc chỉ có đoạn mô tả) -> tách thành từng câu.
    # None = không tách.
    split_min_words: int | None = None


class UnknownSkillSettings(_StrictModel):
    warn_ratio: float = 0.30         # quá 30% kỹ năng JD không có trong knowledge base -> cảnh báo HR


class ExperienceSettings(_StrictModel):
    role_keyword_ratio: float = 2.0
    # Module bóc tách CV hay để `end_date = null`. "all": mọi mục có ngày bắt đầu đều coi là đang làm;
    # "latest": chỉ mục bắt đầu gần nhất là đang làm, các mục cũ hơn coi là không rõ ngày kết thúc.
    null_end_current: Literal["all", "latest"] = "all"


class EducationSettings(_StrictModel):
    """Học vấn thiếu ngày kết thúc nhưng ngày bắt đầu còn gần (<= max_study_years năm) -> đang học, dự kiến tốt
    nghiệp sau default_duration_years năm. Không khai báo khối này -> trạng thái `unknown`."""

    max_study_years: int = 5
    default_duration_years: int = 4


class PatternFiles(_StrictModel):
    """Đường dẫn (tương đối thư mục config) tới các danh sách mẫu chữ."""

    negation: str                    # từ phủ định ("chưa từng", "not")
    coursework: str                  # dấu hiệu học tập (bài tập, môn học) để không tính là kinh nghiệm làm việc
    generic_resp: str                # trách nhiệm chung chung ("làm việc nhóm") không dùng để so khớp
    jd_noise: str | None = None      # câu quảng cáo trong JD ("môi trường năng động")
    injection: str                   # câu cố ý chèn lệnh cho AI
    locations: str
    role_keywords: str
    schools: str | None = None       # không khai báo -> không đọc tên trường / GPA / ngoại ngữ
    language_tests: str | None = None


class PreprocessSettings(_StrictModel):
    version: str
    doc_template_version: str
    ev: SkillEvidenceWeights
    w_imp: SkillImportanceWeights
    bullet: BulletSettings
    no_diacritics: NoDiacriticsSettings
    jd: JdPreprocessSettings
    unknown_skill: UnknownSkillSettings
    experience: ExperienceSettings
    education: EducationSettings | None = None
    # Chức danh bỏ từ cấp bậc mà vẫn không tra được (vd "Java Intern") -> thử thêm đuôi "developer" và từ khoá nhóm nghề.
    role_title_fallback: bool = False
    # Chức danh JD không ghi cấp nhưng có từ khoá này (đã bỏ dấu, chữ thường) -> cấp 1 (mới vào nghề).
    entry_level_keywords: list[str] = []
    # [(số năm tối thiểu, cấp)], sắp tăng theo số năm: suy cấp bậc từ số năm kinh nghiệm yêu cầu.
    level_from_years: list[tuple[float, int]]
    # Cấp bậc JD gửi riêng (trường `level`) mà knowledge base không có, vd "entry" -> 1.
    level_aliases: dict[str, int] = Field(default_factory=dict)
    protected_tokens: list[str]      # từ không được tách / bỏ dấu khi chuẩn hoá (vd "C++", "C#")
    patterns: PatternFiles
    segmenter: Literal["pyvi", "underthesea", "vncorenlp"] = "pyvi"

    @field_validator("level_from_years")
    @classmethod
    def _check_sorted(cls, value: list[tuple[float, int]]) -> list[tuple[float, int]]:
        if [row[0] for row in value] != sorted(row[0] for row in value):
            raise ValueError("level_from_years phải sắp tăng theo số năm")
        return value


# =========================================================================== bước 2: tìm ứng viên (retrieve.yaml)


class ModeSize(_StrictModel):
    """Số lượng ở từng chế độ tìm kiếm."""

    K: int                            # số ứng viên giữ lại sau khi gộp 3 nhánh (đưa sang bước chấm điểm)
    L: int                            # số kết quả mỗi nhánh lấy ra trước khi gộp
    bypass_max: int | None = None     # chỉ chế độ "applicant": nhóm đã nộp đơn <= số này -> bỏ qua tìm kiếm, chấm hết


class RetrieveModes(_StrictModel):
    sourcing: ModeSize                # HR tìm trong toàn bộ kho CV
    applicant: ModeSize               # HR xem những người đã nộp vào JD
    cv_to_jd: ModeSize                # gợi ý việc làm cho một CV


class FusionSettings(_StrictModel):
    """Gộp 3 nhánh bằng RRF (Reciprocal Rank Fusion): điểm = tổng trọng số / (k + thứ hạng trong nhánh)."""

    method: Literal["rrf"] = "rrf"
    k: int = 60
    weights: tuple[float, float, float] = (1.0, 1.0, 1.0)   # role, skill, semantic


class BackfillSettings(_StrictModel):
    """Khi gộp xong mà thiếu ứng viên, lấy thêm từ nhánh semantic (tối đa L_max kết quả)."""

    branch: Literal["semantic"] = "semantic"
    L_max: int = 1000


class RoleGroupMatch(_StrictModel):
    same: float = 1.0                 # cùng nhóm nghề
    adjacent: float = 0.6             # nhóm nghề kề cận (vd Backend và Fullstack)


class RoleTargetRange(_StrictModel):
    """Khoảng số tháng kinh nghiệm phù hợp [thấp, cao] của JD, dùng cho nhánh Role."""

    # cấp bậc -> (thấp, cao); cao = None là không giới hạn trên
    level_months: dict[int, tuple[float, float | None]] = Field(default_factory=lambda: {
        0: (0, 6), 1: (0, 12), 2: (6, 36), 3: (24, 60), 4: (48, None), 5: (72, None)})
    span_if_no_max: float = 36        # JD có số năm tối thiểu mà không có tối đa -> cao = thấp + 36 tháng
    saturate_months: float = 24       # JD không ghi năm lẫn cấp bậc -> khoảng [24, vô cùng)
    over_floor: float = 0.6           # vượt mức cao thì điểm giảm dần, thấp nhất còn 0,6
    over_decay_months: float = 60     # vượt mức cao bao nhiêu tháng thì chạm mức thấp nhất


class RoleEmbeddingFallback(_StrictModel):
    """Đoán nhóm nghề bằng độ giống (cosine bge-m3) với "tâm" mỗi nhóm, khi chức danh và từ khoá đều không khớp."""

    centroids: str | None = None      # file tâm nhóm trong config/models/; None = tắt
    min_cos: float = 0.6              # giống ít hơn mức này thì không đoán
    second_margin: float = 0.02       # nhóm thứ hai sát nhóm thứ nhất trong khoảng này -> nhận cả hai nhóm
    min_margin: float = 0.0           # CV: nhóm thứ nhất phải hơn nhóm thứ hai ít nhất ngần này, không thì để "chưa rõ"


class RoleClassifierSettings(_StrictModel):
    """Xếp nhóm nghề (shared/knowledge_base/role_classifier.py): bảng chức danh -> chức danh mẫu gần nhất -> kỹ năng."""

    manual_titles_file: str | None = None   # chức danh đặt tay, ghi đè mọi bảng khác (patterns/)
    titles_file: str | None = None    # bảng chức danh bổ sung + danh sách chức danh chung chung (patterns/)
    skill_votes: str | None = None    # bảng phiếu kỹ năng -> nhóm nghề trong config/models/
    knn_k: int = 5                    # số chức danh mẫu gần nhất được bỏ phiếu
    knn_min_cos: float = 0.75         # mẫu giống ít hơn mức này không được bỏ phiếu
    knn_min_share: float = 0.6        # nhóm dẫn đầu phải chiếm ít nhất tỉ lệ này tổng phiếu
    skill_min_votes: float = 2.0      # bước kỹ năng: nhóm dẫn đầu cần ít nhất ngần này phiếu
    skill_min_share: float = 0.5      # ... và chiếm ít nhất tỉ lệ này


class RoleBranchSettings(_StrictModel):
    rel: RoleGroupMatch = RoleGroupMatch()
    adjacent_min_m: float = 0.5
    window_months: int = 120          # chỉ xét kinh nghiệm trong 10 năm gần nhất
    undated_months: int = 6           # kinh nghiệm thiếu ngày được tính tạm 6 tháng
    min_group_confidence: float = 0.5
    target_range: RoleTargetRange = RoleTargetRange()
    embed_fallback: RoleEmbeddingFallback = RoleEmbeddingFallback()
    classifier: RoleClassifierSettings = RoleClassifierSettings()


class SkillEvidenceLevels(_StrictModel):
    work: float = 1.0                 # kỹ năng có trong mô tả công việc
    kb_child_work: float = 0.8        # công việc dùng kỹ năng con (vd JD cần Spring, CV có Spring Boot)
    listed_only: float = 0.6          # chỉ liệt kê


class SkillBranchSettings(_StrictModel):
    evidence_level: SkillEvidenceLevels = SkillEvidenceLevels()
    ts_config: str = "simple"         # cấu hình tìm kiếm toàn văn của PostgreSQL
    symbols_file: str = "patterns/tech_symbols.yaml"


class HnswSettings(_StrictModel):
    """Chỉ mục HNSW của pgvector: tìm vector gần nhất nhanh mà không phải so với mọi CV."""

    m: int = 16
    ef_construction: int = 200
    ef_search: int = 400
    iterative_scan: Literal["off", "relaxed_order", "strict_order"] = "relaxed_order"


class SemanticBranchSettings(_StrictModel):
    max_tokens: int = 2048
    hnsw: HnswSettings = HnswSettings()
    exact_below: int = 20000          # kho ít hơn số CV này thì so chính xác với từng CV, không dùng HNSW


class RetrieveSettings(_StrictModel):
    """Bước 2: ba nhánh Role / Skill / Semantic rồi gộp bằng RRF."""

    version: str
    modes: RetrieveModes
    fusion: FusionSettings = FusionSettings()
    backfill: BackfillSettings = BackfillSettings()
    role: RoleBranchSettings = RoleBranchSettings()
    skill: SkillBranchSettings = SkillBranchSettings()
    semantic: SemanticBranchSettings = SemanticBranchSettings()


# =========================================================================== BERTScore (bertscore.yaml)


class BertScoreSettings(_StrictModel):
    """Cách tính BERTScore bằng bge-m3. Đổi bất kỳ giá trị nào -> ma trận token lưu sẵn phải tính lại."""

    model: str
    revision: str
    model_short: str
    layer: int = 24                   # lấy vector token ở tầng thứ 24 của model
    idf: bool = False
    rescale_baseline: bool = False
    score: Literal["recall", "precision", "f1"] = "recall"
    split: Literal["S1", "S2", "S3"] = "S2"
    max_len: int = 2048
    dtype: Literal["fp32", "fp16"] = "fp32"
    input: Literal["text_raw", "text"] = "text_raw"
    canonicalize_aliases: bool = True  # đổi tên gọi khác về tên chuẩn trước khi so (vd "ReactJS" -> "React")
    mask_numbers: bool = True          # thay con số bằng ký hiệu chung để "3 năm" và "5 năm" không làm lệch điểm

    def key(self) -> str:
        """Chuỗi mô tả cấu hình, ghi kèm mỗi ma trận token để biết nó được tính theo cấu hình nào.

        Ví dụ: `bge-m3@5617a9f61b/L24/noidf/norescale/2048/mask1/alias1/text_raw/fp32`.
        """
        parts = [
            f"{self.model_short}@{self.revision[:10]}",
            f"L{self.layer}",
            "idf" if self.idf else "noidf",
            "rescale" if self.rescale_baseline else "norescale",
            str(self.max_len),
            f"mask{int(self.mask_numbers)}",
            f"alias{int(self.canonicalize_aliases)}",
            self.input,
            self.dtype,
        ]
        return "/".join(parts)


# =========================================================================== bước 3: chấm điểm, xếp hạng (rerank.yaml)


class EvidenceThresholds(_StrictModel):
    """Ngưỡng BERTScore cho câu "có hỗ trợ yêu cầu không": dùng để chọn bằng chứng và tô màu chữ."""

    tau_hi: float                     # từ mức này: câu CV hỗ trợ rõ
    tau_lo: float                     # dưới mức này: không liên quan

    @model_validator(mode="after")
    def _check_order(self) -> "EvidenceThresholds":
        if not self.tau_lo < self.tau_hi:
            raise ValueError("rerank.bertscore.thresholds: cần tau_lo < tau_hi")
        return self


class HighlightSettings(_StrictModel):
    cv_token_min: float = 0.6         # chữ CV giống chữ JD từ mức này thì tô màu
    jd_uncovered_max: float = 0.5     # chữ JD giống dưới mức này thì coi là CV chưa nhắc tới


class RerankBertScoreSettings(_StrictModel):
    max_tokens: int = 512
    span_scope: list[Literal["experience", "project"]] = ["experience", "project"]  # chỉ so với câu ở các mục này
    thresholds: EvidenceThresholds
    criterion_dedup_f1: float = 0.92  # hai tiêu chí JD giống nhau từ mức này thì gộp làm một
    highlight: HighlightSettings = HighlightSettings()
    timeout_s: float = 10             # quá thời gian -> bỏ BERTScore, chấm bằng model dự phòng L


class StatusThresholds(_StrictModel):
    """Ngưỡng Recall để gắn trạng thái cho một trách nhiệm JD: dưới `partial` là "chưa thấy", từ `partial` là
    "một phần", từ `met` là "đạt". Khác với tau_hi / tau_lo ở trên (hai ngưỡng đó chọn bằng chứng và tô màu)."""

    partial: float = 0.775
    met: float = 0.805

    @model_validator(mode="after")
    def _check_order(self):
        if not self.partial < self.met:
            raise ValueError("status_thresholds: cần partial < met")
        return self


class ResponsibilitySettings(_StrictModel):
    preferred_weight: float = 0.5     # trách nhiệm "ưu tiên" chỉ nặng bằng nửa trách nhiệm bắt buộc
    status_thresholds: StatusThresholds = StatusThresholds()
    # chỉ dùng lúc nạp JD (tách câu trách nhiệm bắt đầu bằng động từ), không dùng để chấm CV
    action_lexicon_file: str = "patterns/action_lexicon.yaml"


class ContextFiles(_StrictModel):
    env_tags_file: str = "patterns/env_tags.yaml"
    domains_file: str = "patterns/domains.yaml"


class TimelineSettings(_StrictModel):
    recency_window_months: int = 36   # kinh nghiệm trong 36 tháng gần nhất tính đủ, cũ hơn tính một nửa
    role_window_years: int = 5
    never_relevant_months: int = 120  # chưa từng làm đúng nghề -> "số tháng từ lần cuối" = 120
    title_last_n: int = 3             # so chức danh JD với 3 công việc gần nhất


class JobRelevanceSettings(_StrictModel):
    """Mức liên quan của một công việc trong CV với JD (0..1), tính từ BERTScore F1 giữa hai chức danh và giữa mô tả
    công việc với trách nhiệm của JD (công thức ở `step4_job_relevance.py`).

    Mỗi phần: F1 = baseline -> 0, F1 = full -> 1, ở giữa thì nội suy tuyến tính.
    """

    baseline_f1: float = 0.6672       # trung vị F1 của hai chức danh KHÁC nhóm nghề
    full_f1: float = 0.7290           # trung vị F1 của hai chức danh CÙNG nhóm nghề
    # Bỏ từ cấp bậc ("Senior", "Fresher"...) trước khi so chức danh; cấp bậc đã có feature level_fit lo.
    title_drop_level: bool = False
    content_weight: float = Field(0.0, ge=0, le=1)   # phần của nội dung công việc; 0 = chỉ so chức danh
    content_baseline_f1: float = 0.60
    content_full_f1: float = 0.66
    # Phần của nhóm nghề KB (1,0 / 0,6 / 0) trong điểm chức danh: BERTScore so chữ nên "Android Developer" và "Lập trình
    # viên Flutter" gần như bằng 0 dù cùng nghề Mobile. 0 = chỉ BERTScore.
    title_group_weight: float = Field(0.0, ge=0, le=1)
    # Tin tuyển cấp bậc <= `entry_level_max` (thực tập, fresher): dự án có ghi thời gian được tính như việc làm với
    # trọng số này. 0 = không tính dự án.
    entry_project_weight: float = Field(0.0, ge=0, le=1)
    entry_level_max: int = 1

    @model_validator(mode="after")
    def _check_order(self):
        if not self.baseline_f1 < self.full_f1 or not self.content_baseline_f1 < self.content_full_f1:
            raise ValueError("relevance: cần baseline < full")
        return self
    tau_rel: float = 0.5              # công việc có mức liên quan từ 0,5 coi là "đúng nghề"


class EvidenceLocationWeights(_StrictModel):
    """Feature responsibility_in_role: câu bằng chứng nằm ngoài công việc chính thức thì nhân trọng số nhỏ hơn."""

    project: float = 0.6              # nằm trong dự án cá nhân / đồ án
    other: float = 0.5                # nằm ở mục khác


class EducationScoring(_StrictModel):
    equivalent_default_months: int = 36  # "hoặc kinh nghiệm tương đương" không ghi số -> 36 tháng


class RankerSettings(_StrictModel):
    """Model LightGBM xếp hạng. File model: config/<model_dir>/lgbm-<F hoặc L>-<model_rev>.txt."""

    family: Literal["lightgbm_lambdarank"] = "lightgbm_lambdarank"
    model_dir: str = "models"         # tương đối thư mục config
    model_rev: str
    fallback: Literal["L"] = "L"      # model F dùng BERTScore; khi BERTScore lỗi dùng model L (không cần BERTScore)


class CalibrationSettings(_StrictModel):
    """Đổi điểm thô của LightGBM thành điểm 0–100 bằng hồi quy isotonic (đơn điệu tăng)."""

    method: Literal["isotonic"] = "isotonic"
    target: Literal["grade_ge_2"] = "grade_ge_2"


class BandSettings(_StrictModel):
    """Chia điểm 0–100 thành 3 nhóm: high (>= 70), mid (>= 40), low."""

    high: int = 70
    mid: int = 40

    @model_validator(mode="after")
    def _check_order(self) -> "BandSettings":
        if not 0 <= self.mid < self.high <= 100:
            raise ValueError("rerank.bands: cần 0 <= mid < high <= 100")
        return self


class HardRequirementGate(_StrictModel):
    """Cổng yêu cầu bắt buộc, áp SAU model.

    Tiêu chí bắt buộc thuộc `hard_types` (hoặc được đánh dấu critical) mà CV "không đạt" -> CV bị chặn mềm: nhóm
    điểm tối đa là `band_cap` và xếp sau mọi CV qua cổng. Thiếu thời gian <= `duration_tolerance_months` tháng,
    hoặc trạng thái "một phần" / "không rõ" -> không chặn, chỉ gắn cờ "cần xác minh".
    """

    hard_types: list[str] = Field(default_factory=lambda: [
        "education", "certification", "language", "experience_total", "experience_relevant", "skill_duration"])
    band_cap: Literal["mid", "low"] = "mid"
    duration_tolerance_months: float = 12
    # Kỹ năng recruiter đánh dấu critical: CV đủ thông tin (>= informative_min_bullets gạch mô tả) mà không thấy kỹ
    # năng ở đâu cả -> chặn mềm như "không đạt". CV quá sơ sài -> chỉ gắn cờ xác minh.
    critical_not_found_blocks: bool = True
    informative_min_bullets: int = Field(default=2, ge=1)


class FeatureOptions(_StrictModel):
    # core_tech_evidence chỉ chọn công nghệ chủ đạo trong các loại khái niệm này (trường `type` của KB); rỗng = mọi loại.
    core_tech_types: list[str] = Field(default_factory=list)


class RerankSettings(_StrictModel):
    """Bước 3: BERTScore, 12 feature, LightGBM và cổng yêu cầu bắt buộc."""

    version: str
    N: int = 30                       # số CV trả về cho HR
    reverse_N: int = 10               # số JD gợi ý cho một CV
    bertscore: RerankBertScoreSettings
    responsibility: ResponsibilitySettings = ResponsibilitySettings()
    context: ContextFiles = ContextFiles()
    timeline: TimelineSettings = TimelineSettings()
    relevance: JobRelevanceSettings = JobRelevanceSettings()
    features: FeatureOptions = FeatureOptions()
    b_role: EvidenceLocationWeights = EvidenceLocationWeights()
    education: EducationScoring = EducationScoring()
    ranker: RankerSettings
    calibration: CalibrationSettings = CalibrationSettings()
    bands: BandSettings = BandSettings()
    gate: HardRequirementGate = HardRequirementGate()


# =========================================================================== bước 4: giải thích (explain.yaml)


class BandLabels(_StrictModel):
    high: str
    mid: str
    low: str


class ExplainSettings(_StrictModel):
    version: str
    mode: Literal["template", "llm"] = "template"
    lazy: bool = True
    template_version: str
    max_questions: int = 3
    band_labels: BandLabels
    template_file: str = "templates/explain-tpl.j2"         # mẫu lời giải thích cho HR (tương đối thư mục config)
    forbidden_file: str = "patterns/explain_forbidden.txt"  # từ nhạy cảm / lời khuyên tuyển-loại không được xuất hiện
    max_examples: int = 3                                   # số trách nhiệm ví dụ ở phần "Điểm mạnh"
    nearest_min_recall: float = Field(0.71, ge=0, le=1)     # BERTScore Recall từ mức này mới hiện "câu gần nhất"
    # Lời giải thích cho ứng viên: không hiện điểm số
    candidate_template_file: str = "templates/explain-candidate.j2"
    candidate_template_version: str = "cand-1.1"


# =========================================================================== model AI (models.yaml)


class EmbeddingModelSettings(_StrictModel):
    model: str
    revision: str
    key: str
    dim: int = 1024
    device: Literal["cuda", "cpu"] = "cuda"
    dtype: Literal["fp32", "fp16"] = "fp32"
    batch_size: int = 16
    max_len: int = 8192


class ModelsSettings(_StrictModel):
    embed: EmbeddingModelSettings


# =========================================================================== gộp lại


class Versions(_StrictModel):
    """Bộ khoá phiên bản ghi kèm mỗi CV / JD đã xử lý.

    Khi một trong các giá trị này đổi (vd nạp knowledge base mới), dữ liệu cũ được coi là lỗi thời và phải xử lý lại.
    """

    ontology_version: str | None
    pipeline_version: str
    embed_model: str
    bertscore_config: str
    rerank_config_version: str


class Settings(_StrictModel):
    """Toàn bộ cấu hình đã nạp."""

    config_dir: Path
    files: dict[str, str] = Field(description="tên file đã nạp cho từng phần")
    ontology_version: str | None
    prep: PreprocessSettings
    retrieve: RetrieveSettings
    rerank: RerankSettings
    bertscore: BertScoreSettings
    explain: ExplainSettings
    models: ModelsSettings

    @property
    def versions(self) -> Versions:
        return Versions(
            ontology_version=self.ontology_version,
            pipeline_version=self.prep.version,
            embed_model=self.models.embed.key,
            bertscore_config=self.bertscore.key(),
            rerank_config_version=self.rerank.version,
        )

    def pattern_path(self, name: str) -> Path | None:
        relative_path = getattr(self.prep.patterns, name)
        return self.config_dir / relative_path if relative_path else None

    def to_json_dict(self) -> dict:
        """Bản dump ổn định để ghi vào cột config_json của match_run / rerank_run."""
        return self.model_dump(mode="json", exclude={"config_dir"})

    def config_hash(self) -> str:
        return config_hash(self.to_json_dict())


def config_hash(data: dict) -> str:
    """Mã băm SHA-256 của cấu hình: hai lần chạy cùng mã băm thì chắc chắn dùng cùng cấu hình."""
    canonical = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: nội dung YAML phải là mapping")
    return data


# Tên phần trong active.yaml, cũng là tên thuộc tính của Settings.
SECTIONS = ["prep", "retrieve", "rerank", "bertscore", "explain", "models"]


def load_settings(config_dir: str | Path | None = None, overrides: dict | None = None) -> Settings:
    """Nạp cấu hình theo `active.yaml`.

    `overrides`: dict lồng nhau ghi đè lên giá trị đã nạp, dùng trong test và thí nghiệm,
    vd `{"rerank": {"bands": {"mid": 42}}}`.

    Biến môi trường:
        CVMATCH_CONFIG_DIR        dùng thư mục config khác
        CVMATCH_DEVICE            ghi đè models.embed.device (cuda / cpu)
        CVMATCH_ONTOLOGY_VERSION  ghi đè phiên bản knowledge base trong active.yaml
    """
    config_folder = Path(config_dir or os.environ.get("CVMATCH_CONFIG_DIR") or DEFAULT_CONFIG_DIR)
    active = _read_yaml(config_folder / "active.yaml")
    raw = {section: _read_yaml(config_folder / active[section]) for section in SECTIONS}

    device = os.environ.get("CVMATCH_DEVICE")
    if device:
        raw["models"].setdefault("embed", {})["device"] = device
    if overrides:
        raw = _deep_merge(raw, overrides)

    return Settings(
        config_dir=config_folder,
        files={section: active[section] for section in SECTIONS},
        ontology_version=(overrides or {}).get(
            "ontology_version", os.environ.get("CVMATCH_ONTOLOGY_VERSION") or active.get("ontology_version")),
        **{section: raw[section] for section in SECTIONS},
    )


def _deep_merge(base: dict, override: dict) -> dict:
    """Gộp hai dict lồng nhau; giá trị trong `override` thắng."""
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cấu hình mặc định của tiến trình (nạp một lần, các lần sau dùng lại)."""
    return load_settings()
