"""Bước 3.1: đọc dữ liệu có cấu trúc của một lô CV từ database (đã tính sẵn ở bước 1) thành `CvFacts`.

Mỗi CV: các công việc / dự án (kèm gạch đầu dòng), bằng chứng kỹ năng, học vấn, ngoại ngữ, chứng chỉ. Các bước chấm
điểm sau chỉ làm việc trên `CvFacts`, không đọc database nữa.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.word_lists import TechSymbols, with_slash_parts
from cvmatch.shared.work_timeline import Period
from cvmatch.stage3_score_and_rank.criteria import Criterion


@dataclass
class Bullet:
    span_id: str | None
    text_raw: str = ""
    has_negation: bool = False
    concepts: list[str] = field(default_factory=list)
    raw_terms: set[str] = field(default_factory=set)


@dataclass
class Experience:
    idx: int
    kind: str
    period: Period
    role_group: str | None = None
    role_group_src: str | None = None    # "text": chỉ đoán từ phần mô tả, chưa chắc
    dates_quality: str = "ok"
    env_tags: list[str] = field(default_factory=list)
    domain: str | None = None
    title_raw: str | None = None
    tech_concepts: list[str] = field(default_factory=list)   # công nghệ khai riêng ở mục này
    title_role_groups: list[str] = field(default_factory=list)   # chức danh ghép: mọi nhóm nghề được nêu
    bullets: list[Bullet] = field(default_factory=list)


@dataclass
class SkillEvidence:
    concept_id: str
    level: float
    section: str
    span_id: str | None = None
    last_ym: str | None = None


@dataclass
class Education:
    level: str | None
    major_group: str | None
    status: str = "unknown"
    school_tags: list[str] = field(default_factory=list)   # mã trường trong schools.yaml (đều là đại học / học viện)
    expected_end_ym: str | None = None
    major_raw: str | None = None


@dataclass
class Language:
    lang: str
    cefr: float
    text: str = ""


@dataclass
class CvFacts:
    total_exp_months: int | None = None
    total_exp_dated: bool | None = None
    level_rank: int | None = None
    experiences: list[Experience] = field(default_factory=list)
    skill_evidence: list[SkillEvidence] = field(default_factory=list)
    education: list[Education] = field(default_factory=list)
    languages: list[Language] = field(default_factory=list)
    certificates: list[str | dict] = field(default_factory=list)
    raw_skill_levels: dict[str, float] = field(default_factory=dict)   # kỹ năng ngoài KB -> 1,0 (công việc) / 0,6
    level_source: str | None = None


def raw_terms_for(criteria: Iterable[Criterion]) -> set[str]:
    """Các tên kỹ năng ngoài KB (đã chuẩn hoá) trong tiêu chí, cần tra bằng tìm kiếm toàn văn trên chữ của CV."""
    terms = set()
    for criterion in criteria:
        options = criterion.fields.get("options", []) if criterion.type == "skill_group" else [criterion.fields]
        terms.update(o["raw_term"] for o in options if o.get("raw_term"))
    return terms


def load_cv_facts(db_connection, cv_ids: Iterable[str], *, raw_terms: Iterable[str] = (), settings=None) -> dict[str, CvFacts]:
    """Đọc các CV của lô (CV không tồn tại thì bỏ qua). Truyền `raw_terms_for(criteria)` để tra kỹ năng ngoài KB."""
    ids = list(dict.fromkeys(map(str, cv_ids)))
    if not ids:
        return {}

    out = {}
    # 1) thông tin tổng quát
    for row in db_connection.execute("""
        SELECT cv.cv_id::text AS cv_id, total_exp_months, total_exp_dated, level_rank, level_source,
               COALESCE(NULLIF(anon_json->'certificates', 'null'::jsonb),
                        NULLIF(raw_json->'certificates', 'null'::jsonb)) AS certificates
        FROM cv LEFT JOIN cv_meta USING (cv_id)
        WHERE cv.cv_id = ANY(%s::uuid[])
        """, (ids,)):
        cv_id = row.pop("cv_id")
        row["certificates"] = row["certificates"] or []
        out[cv_id] = CvFacts(**row)
    if not out:
        return out
    ids = list(out)

    # 2) công việc / dự án
    by_item = {}
    exp_counts = dict.fromkeys(out, 0)
    for row in db_connection.execute("""
        SELECT cv_id::text AS cv_id, idx, kind, start_ym, end_ym, is_current,
               role_group, role_group_src, dates_quality, env_tags, domain, title_raw, tech_concepts, title_role_groups
        FROM cv_experience WHERE cv_id = ANY(%s::uuid[]) ORDER BY cv_id, idx
        """, (ids,)):
        cv_id = row.pop("cv_id")
        row["env_tags"] = row["env_tags"] or []
        period = Period(row.pop("start_ym"), row.pop("end_ym"), row.pop("is_current"))
        experience = Experience(period=period, **row)
        out[cv_id].experiences.append(experience)
        # Khi lưu, kinh nghiệm được xếp trước dự án và đánh idx liền nhau; nhưng item_idx của gạch đầu dòng đếm lại
        # từ 0 cho dự án -> trừ số kinh nghiệm để ghép đúng gạch với dự án.
        if experience.kind in ("job", "intern"):
            by_item[cv_id, "experience", experience.idx] = experience
            exp_counts[cv_id] += 1
        else:
            by_item[cv_id, "project", experience.idx - exp_counts[cv_id]] = experience

    # 3) gạch đầu dòng, gắn vào công việc / dự án chứa nó
    bullets = []
    for row in db_connection.execute("""
        SELECT cv_id::text AS cv_id, section, item_idx, span_id, text_raw,
               has_negation, concepts
        FROM cv_bullet WHERE cv_id = ANY(%s::uuid[]) ORDER BY cv_id, section, item_idx, pos
        """, (ids,)):
        item = by_item.get((row.pop("cv_id"), row.pop("section"), row.pop("item_idx")))
        if item is not None:
            row["concepts"] = row["concepts"] or []
            bullet = Bullet(**row)
            item.bullets.append(bullet)
            bullets.append(bullet)

    # 4) bằng chứng kỹ năng, học vấn, ngoại ngữ
    for row in db_connection.execute("""
        SELECT cv_id::text AS cv_id, concept_id, level, section, span_id, last_ym
        FROM cv_skill_evidence WHERE cv_id = ANY(%s::uuid[]) ORDER BY cv_id, concept_id
        """, (ids,)):
        out[row.pop("cv_id")].skill_evidence.append(SkillEvidence(**row))
    for row in db_connection.execute("""
        SELECT cv_id::text AS cv_id, level, major_raw, major_group, status, COALESCE(school_tags, '{}') AS school_tags, expected_end_ym
        FROM cv_education WHERE cv_id = ANY(%s::uuid[]) ORDER BY cv_id, idx
        """, (ids,)):
        out[row.pop("cv_id")].education.append(Education(**row))
    for row in db_connection.execute("""
        SELECT cv_id::text AS cv_id, lang, cefr, text
        FROM cv_language WHERE cv_id = ANY(%s::uuid[]) ORDER BY cv_id, idx
        """, (ids,)):
        out[row.pop("cv_id")].languages.append(Language(**row))

    if terms := sorted(set(raw_terms) - {""}):
        _load_raw_hits(db_connection, ids, terms, out, bullets, settings)
    return out


def _load_raw_hits(db_connection, ids, terms, facts, bullets, settings) -> None:
    """Tra kỹ năng ngoài KB bằng tìm kiếm toàn văn: theo cả CV (mức 1,0 / 0,6) và theo từng gạch đầu dòng."""
    for row in db_connection.execute("""
        WITH queries AS (
            SELECT term, phraseto_tsquery('simple', term) AS query
            FROM unnest(%s::text[]) AS terms(term)
        )
        SELECT cv_id::text AS cv_id, term, tsv_work @@ query AS work
        FROM cv_text_search CROSS JOIN queries
        WHERE cv_id = ANY(%s::uuid[]) AND (tsv_work @@ query OR tsv_skills @@ query)
        """, (terms, ids)):
        facts[row["cv_id"]].raw_skill_levels[row["term"]] = 1.0 if row["work"] else 0.6

    if bullets:
        settings = settings or load_settings()
        symbols = TechSymbols.from_file(settings.config_dir / settings.retrieve.skill.symbols_file)
        texts = [with_slash_parts(symbols.apply(b.text_raw)) for b in bullets]
        # Tra trên từng gạch để gắn bằng chứng, biết câu phủ định và tính thời gian theo công việc chứa gạch.
        for row in db_connection.execute("""
            WITH queries AS (
                SELECT term, phraseto_tsquery('simple', term) AS query
                FROM unnest(%s::text[]) AS terms(term)
            ), spans AS (
                SELECT pos, to_tsvector('simple', body) AS tsv
                FROM unnest(%s::text[]) WITH ORDINALITY AS texts(body, pos)
            )
            SELECT pos, term FROM spans JOIN queries ON tsv @@ query
            """, (terms, texts)):
            bullets[row["pos"] - 1].raw_terms.add(row["term"])
