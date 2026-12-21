"""Doc cau hinh co phien ban (thiet ke 11) va sinh bo khoa phien ban (thiet ke 00 muc 3.4).

Moi tham so (UL) nam trong file YAML o `ai-service/matching/service/config/`, khong viet cung trong code.
`active.yaml` chon file nao dang dung cho tung tang.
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

DEFAULT_CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"



class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --------------------------------------------------------------------------- prep (11 muc 1.1)


class EvConfig(_Strict):
    in_description: float = 1.0
    in_technologies: float = 0.8
    listed_only: float = 0.6


class WImpConfig(_Strict):
    core: float = 1.0
    medium: float = 0.7
    minor: float = 0.4
    default: float = 1.0


class BulletConfig(_Strict):
    min_words: int = 4


class NoDiacriticsConfig(_Strict):
    threshold: float = 0.05


class JdPrepConfig(_Strict):
    min_query_words: int = 50
    # S04 / V-05: `responsibilities` chi co 1 dong dai hon muc nay (hoac khong co ma co `description`) -> tach cau.
    # None = khong tach (prep-1.0, 1.1).
    split_min_words: int | None = None


class UnknownSkillConfig(_Strict):
    warn_ratio: float = 0.30


class ExperienceConfig(_Strict):
    role_keyword_ratio: float = 2.0
    # S03 / V-06: Module 1 de `end_date = null`. "all" (cu): moi muc co start la dang lam; "latest": chi muc co start
    # moi nhat, muc cu hon -> end khong ro (date_unparsed).
    null_end_current: Literal["all", "latest"] = "all"


class EducationConfig(_Strict):
    """S03 / V-07: thieu `end` nhung `start` gan (<= max_study_years) -> dang hoc, du kien tot nghiep sau
    default_duration_years. Khong khai bao (prep-1.0, 1.1) -> `unknown` nhu cu."""

    max_study_years: int = 5
    default_duration_years: int = 4


class PatternFiles(_Strict):
    negation: str
    coursework: str
    generic_resp: str
    jd_noise: str | None = None
    injection: str
    locations: str
    role_keywords: str
    # S09 (prep-1.3): khong khai bao -> khong doc truong / GPA / ngoai ngu (C2, C3, C4 luon thieu)
    schools: str | None = None
    language_tests: str | None = None


class PrepConfig(_Strict):
    version: str
    doc_template_version: str
    ev: EvConfig
    w_imp: WImpConfig
    bullet: BulletConfig
    no_diacritics: NoDiacriticsConfig
    jd: JdPrepConfig
    unknown_skill: UnknownSkillConfig
    experience: ExperienceConfig
    education: EducationConfig | None = None
    # S04 / V-02: chuc danh bo tu cap bac ma khong tra duoc (vd "Java Intern") -> thu them duoi "developer" va tu khoa
    # nhom vai tro. False = nhu prep-1.0, 1.1.
    role_title_fallback: bool = False
    # F04: chuc danh JD khong ghi cap ma co tu khoa nay (da bo dau, chu thuong) -> cap 1
    entry_level_keywords: list[str] = []
    level_from_years: list[tuple[float, int]]
    # M12 D-2: cap bac JD gui rieng (truong `level` / `seniority`) ma KB khong co alias, vd "entry" -> 1
    level_aliases: dict[str, int] = Field(default_factory=dict)
    protected_tokens: list[str]
    patterns: PatternFiles
    segmenter: Literal["pyvi", "underthesea", "vncorenlp"] = "pyvi"

    @field_validator("level_from_years")
    @classmethod
    def _sorted(cls, v: list[tuple[float, int]]) -> list[tuple[float, int]]:
        if [x[0] for x in v] != sorted(x[0] for x in v):
            raise ValueError("level_from_years phai sap tang theo so nam")
        return v


# --------------------------------------------------------------------------- retrieve (11 muc 1.2)


class ModeSize(_Strict):
    K: int
    L: int
    bypass_max: int | None = None     # chi applicant: pool da nop <= nguong -> bo qua retrieval, cham toan bo


class RetrieveModes(_Strict):
    sourcing: ModeSize
    applicant: ModeSize
    cv_to_jd: ModeSize


class FusionV2(_Strict):
    method: Literal["rrf"] = "rrf"
    k: int = 60
    weights: tuple[float, float, float] = (1.0, 1.0, 1.0)   # role, skill, semantic


class BackfillV2(_Strict):
    branch: Literal["semantic"] = "semantic"
    L_max: int = 1000


class RoleRelV2(_Strict):
    same: float = 1.0
    adjacent: float = 0.6


class RoleTargetRange(_Strict):
    """M12 D-2 (doi thiet ke retrieval 6.1): khoang thang kinh nghiem muc tieu [lo, hi] cua JD."""

    # level_rank -> [lo, hi]; hi = None la khong gioi han tren
    level_months: dict[int, tuple[float, float | None]] = Field(default_factory=lambda: {
        0: (0, 6), 1: (0, 12), 2: (6, 36), 3: (24, 60), 4: (48, None), 5: (72, None)})
    span_if_no_max: float = 36        # co min_years, thieu max_years -> hi = lo + span
    saturate_months: float = 24       # khong co nam lan cap bac -> [saturate, inf)
    over_floor: float = 0.6           # tren hi giam tuyen tinh toi san nay
    over_decay_months: float = 60     # so thang vuot hi de cham san


class RoleEmbedFallback(_Strict):
    """M12 D-2 buoc 5: gan nhom nghe bang cosine bge-m3 voi tam nhom khi tu khoa truot."""

    centroids: str | None = None      # file trong config/models/, None = tat
    min_cos: float = 0.6
    second_margin: float = 0.02       # JD lai: nhom nhi trong khoang margin cua nhom nhat


class RoleBranchV2(_Strict):
    rel: RoleRelV2 = RoleRelV2()
    adjacent_min_m: float = 0.5
    window_months: int = 120
    undated_months: int = 6
    min_group_confidence: float = 0.5
    target_range: RoleTargetRange = RoleTargetRange()
    embed_fallback: RoleEmbedFallback = RoleEmbedFallback()


class SkillEvidenceLevels(_Strict):
    work: float = 1.0
    kb_child_work: float = 0.8
    listed_only: float = 0.6


class SkillBranchV2(_Strict):
    evidence_level: SkillEvidenceLevels = SkillEvidenceLevels()
    ts_config: str = "simple"
    symbols_file: str = "patterns/tech_symbols.yaml"


class HnswV2(_Strict):
    m: int = 16
    ef_construction: int = 200
    ef_search: int = 400
    iterative_scan: Literal["off", "relaxed_order", "strict_order"] = "relaxed_order"


class SemanticBranchV2(_Strict):
    max_tokens: int = 2048
    hnsw: HnswV2 = HnswV2()
    exact_below: int = 20000


class RetrieveConfig(_Strict):
    """Matching v2 - thiet ke retrieval chot (ba nhanh Role / Skill / Semantic + RRF)."""

    version: str
    modes: RetrieveModes
    fusion: FusionV2 = FusionV2()
    backfill: BackfillV2 = BackfillV2()
    role: RoleBranchV2 = RoleBranchV2()
    skill: SkillBranchV2 = SkillBranchV2()
    semantic: SemanticBranchV2 = SemanticBranchV2()


# --------------------------------------------------------------------------- bertscore (07 muc 2)


class BertScoreConfig(_Strict):
    model: str
    revision: str
    model_short: str
    layer: int = 24
    idf: bool = False
    rescale_baseline: bool = False
    score: Literal["recall", "precision", "f1"] = "recall"
    split: Literal["S1", "S2", "S3"] = "S2"
    max_len: int = 2048
    dtype: Literal["fp32", "fp16"] = "fp32"
    input: Literal["text_raw", "text"] = "text_raw"
    canonicalize_aliases: bool = True
    mask_numbers: bool = True

    def key(self) -> str:
        """Khoa `bertscore_config` (thiet ke 00 muc 3.4, 07 muc 2).

        Mau trong thiet ke: `bge-m3@5617a9f61b/L24/noidf/norescale/2048/mask1`.
        Bo sung them co doi alias, dau vao va kieu so vi ca ba deu doi embedding/diem
        nen phai nam trong khoa cache.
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


# --------------------------------------------------------------------------- rerank (11 muc 1.3)


class BertThresholds(_Strict):
    tau_hi: float
    tau_lo: float

    @model_validator(mode="after")
    def _order(self) -> "BertThresholds":
        if not self.tau_lo < self.tau_hi:
            raise ValueError("rerank.bertscore.thresholds: can tau_lo < tau_hi")
        return self


class HighlightV2(_Strict):
    cv_token_min: float = 0.6
    jd_uncovered_max: float = 0.5


class BertScoreV2(_Strict):
    max_tokens: int = 512
    span_scope: list[Literal["experience", "project"]] = ["experience", "project"]
    thresholds: BertThresholds
    criterion_dedup_f1: float = 0.92
    highlight: HighlightV2 = HighlightV2()
    timeout_s: float = 10


class StatusThresholds(_Strict):
    """Nguong R cho trang thai tieu chi trach nhiem (khac tau_hi / tau_lo: hai nguong do la 'cau co ho tro yeu cau
    khong', chon cho bang chung va to sang)."""
    partial: float = 0.71
    met: float = 0.775

    @model_validator(mode="after")
    def _order(self):
        if not self.partial < self.met:
            raise ValueError("status_thresholds: partial < met")
        return self


class ResponsibilityV2(_Strict):
    preferred_weight: float = 0.5
    status_thresholds: StatusThresholds = StatusThresholds()
    # chi ingest JD dung (tach / nhan cau trach nhiem bat dau bang dong tu); khong dung de cham diem CV
    action_lexicon_file: str = "patterns/action_lexicon.yaml"


class ContextV2(_Strict):
    env_tags_file: str = "patterns/env_tags.yaml"
    domains_file: str = "patterns/domains.yaml"


class TimelineV2(_Strict):
    recency_window_months: int = 36
    role_window_years: int = 5
    never_relevant_months: int = 120
    title_last_n: int = 3


class RelevanceV2(_Strict):
    """rel(job) bang BERTScore chuc danh (plan F03)."""
    baseline_f1: float = 0.6672         # trung vi F1 chuc danh khac nhom nghe (train-dev v4) -> rel 0
    full_f1: float = 0.7290             # trung vi F1 chuc danh cung nhom nghe -> rel 1
    # Bo token tu cap bac ("Senior", "Fresher"...) truoc khi so chuc danh (title_match, rel(job)); cap do level_fit lo.
    title_drop_level: bool = False

    @model_validator(mode="after")
    def _order(self):
        if not self.baseline_f1 < self.full_f1:
            raise ValueError("relevance: baseline_f1 < full_f1")
        return self
    tau_rel: float = 0.5                # months_since_relevant: cong viec "dung nghe" khi rel >= tau_rel


class BRoleV2(_Strict):
    """responsibility_in_role: trong so khi cau bang chung nam ngoai cong viec / thuc tap."""
    project: float = 0.6
    other: float = 0.5


class EducationV2(_Strict):
    equivalent_default_months: int = 36


class RankerV2(_Strict):
    family: Literal["lightgbm_lambdarank"] = "lightgbm_lambdarank"
    model_dir: str = "models"            # tuong doi thu muc config
    model_rev: str
    fallback: Literal["L"] = "L"


class CalibrationV2(_Strict):
    method: Literal["isotonic"] = "isotonic"
    target: Literal["grade_ge_2"] = "grade_ge_2"


class BandsV2(_Strict):
    high: int = 70
    mid: int = 40

    @model_validator(mode="after")
    def _order(self) -> "BandsV2":
        if not 0 <= self.mid < self.high <= 100:
            raise ValueError("rerank.bands: can 0 <= mid < high <= 100")
        return self


class GateV2(_Strict):
    """M15 (chot 2026-12-11, cach B mem): yeu cau cung bat buoc xu ly bang cong tat dinh sau model.

    Tieu chi `required` thuoc `hard_types` (hoac `critical`) o trang thai not_met -> chan mem: band toi da `band_cap`,
    xep sau CV qua cong. Thieu thoi luong <= `duration_tolerance_months` hoac partial / unknown -> chi gan co xac minh.
    """

    hard_types: list[str] = Field(default_factory=lambda: [
        "education", "certification", "language", "experience_total", "experience_relevant", "skill_duration"])
    band_cap: Literal["mid", "low"] = "mid"
    duration_tolerance_months: float = 12
    # Ky nang recruiter danh dau critical, CV du thong tin (>= informative_min_bullets gach mo ta kinh nghiem / du an)
    # ma khong thay ky nang o dau ca (not_found) -> chan mem nhu not_met. CV so sai -> chi xac minh.
    critical_not_found_blocks: bool = True
    informative_min_bullets: int = Field(default=2, ge=1)


class FeaturesV2(_Strict):
    """Tuy chon dinh nghia feature (plan V02)."""
    # core_tech_evidence chi chon cong nghe chu dao trong concept loai nay (KB `type`); rong = moi loai (6.0).
    core_tech_types: list[str] = Field(default_factory=list)


class RerankConfig(_Strict):
    """Cau hinh BERTScore, feature, LambdaMART va cong mem cua rerank."""

    version: str
    N: int = 30
    reverse_N: int = 10
    bertscore: BertScoreV2
    responsibility: ResponsibilityV2 = ResponsibilityV2()
    context: ContextV2 = ContextV2()
    timeline: TimelineV2 = TimelineV2()
    relevance: RelevanceV2 = RelevanceV2()
    features: FeaturesV2 = FeaturesV2()
    b_role: BRoleV2 = BRoleV2()
    education: EducationV2 = EducationV2()
    ranker: RankerV2
    calibration: CalibrationV2 = CalibrationV2()
    bands: BandsV2 = BandsV2()
    gate: GateV2 = GateV2()


# --------------------------------------------------------------------------- explain (11 muc 1.4)


class BandLabels(_Strict):
    high: str
    mid: str
    low: str


class ExplainConfig(_Strict):
    version: str
    mode: Literal["template", "llm"] = "template"
    lazy: bool = True
    template_version: str
    max_questions: int = 3
    band_labels: BandLabels
    template_file: str = "templates/explain-tpl.j2"     # tuong doi thu muc config
    forbidden_file: str = "patterns/explain_forbidden.txt"  # tu nhay cam / loi khuyen tuyen-loai (EX4)
    max_examples: int = 3                                   # so trach nhiem vi du o "Diem manh"
    # Luong D (08 muc 5): giong huong ung vien, khong hien diem so / diem feature tho
    candidate_template_file: str = "templates/explain-candidate.j2"
    candidate_template_version: str = "cand-1.1"


# --------------------------------------------------------------------------- models


class EmbedConfig(_Strict):
    model: str
    revision: str
    key: str
    dim: int = 1024
    device: Literal["cuda", "cpu"] = "cuda"
    dtype: Literal["fp32", "fp16"] = "fp32"
    batch_size: int = 16
    max_len: int = 8192


class ModelsConfig(_Strict):
    embed: EmbedConfig


# --------------------------------------------------------------------------- tong hop


class Versions(_Strict):
    """Bo khoa phien ban ghi vao moi ban ghi (thiet ke 00 muc 3.4)."""

    ontology_version: str | None
    pipeline_version: str
    embed_model: str
    bertscore_config: str
    rerank_config_version: str


class AppConfig(_Strict):
    config_dir: Path
    files: dict[str, str] = Field(description="ten file da nap cho tung tang")
    ontology_version: str | None
    prep: PrepConfig
    retrieve: RetrieveConfig
    rerank: RerankConfig
    bertscore: BertScoreConfig
    explain: ExplainConfig
    models: ModelsConfig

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
        rel = getattr(self.prep.patterns, name)
        return self.config_dir / rel if rel else None

    def to_json_dict(self) -> dict:
        """Ban dump on dinh de ghi vao match_run.config_json / rerank_run.config_json."""
        d = self.model_dump(mode="json", exclude={"config_dir"})
        return d

    def config_hash(self) -> str:
        return config_hash(self.to_json_dict())


def config_hash(obj: dict) -> str:
    canonical = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _read_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: noi dung YAML phai la mapping")
    return data


def load_config(config_dir: str | Path | None = None, overrides: dict | None = None) -> AppConfig:
    """Nap cau hinh tu `active.yaml`.

    `overrides`: dict long nhau ghi de len gia tri da nap (dung cho ablation, vd
    `{"rerank": {"bands": {"mid": 42}}}`).
    Bien moi truong: CVMATCH_CONFIG_DIR (thu muc), CVMATCH_DEVICE (ghi de models.embed.device),
    CVMATCH_ONTOLOGY_VERSION (ghi de `ontology_version` cua active.yaml; nam trong bo khoa phien ban).
    """
    cdir = Path(config_dir or os.environ.get("CVMATCH_CONFIG_DIR") or DEFAULT_CONFIG_DIR)
    active = _read_yaml(cdir / "active.yaml")
    sections = ["prep", "retrieve", "rerank", "bertscore", "explain", "models"]
    raw: dict = {s: _read_yaml(cdir / active[s]) for s in sections}

    device = os.environ.get("CVMATCH_DEVICE")
    if device:
        raw["models"].setdefault("embed", {})["device"] = device
    if overrides:
        raw = _deep_merge(raw, overrides)

    return AppConfig(
        config_dir=cdir,
        files={s: active[s] for s in sections},
        ontology_version=(overrides or {}).get(
            "ontology_version", os.environ.get("CVMATCH_ONTOLOGY_VERSION") or active.get("ontology_version")),
        **{s: raw[s] for s in sections},
    )


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Cau hinh mac dinh cua tien trinh (nap mot lan)."""
    return load_config()
