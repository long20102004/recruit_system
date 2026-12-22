"""Matching v2 (plan M02): gan nhan span, the kinh nghiem, bang chung ky nang, thoi luong vai tro, van ban
full-text va van ban vector tai lieu. Ham thuan (khong DB, khong GPU), chay sau A7.

Thiet ke: retrieval muc 4, 6.1-6.3, 9; rerank muc 5, 8.

- Span = moi gach kinh nghiem / du an. `span_id` = E{item_idx}-b{pos} (kinh nghiem) / P{item_idx}-b{pos} (du an),
  on dinh theo phien ban CV. `concepts` (SkillMatcher), phu dinh = `has_negation` da co. Khong gan dong tu /
  muc so huu (plan F02: phu thuoc cach viet).
- Muc kinh nghiem: `env_tags` (env_tags.yaml + kind: project_personal -> personal, gach hoc tap -> course),
  `domain` (domains.yaml, khop som nhat tren cong ty / mo ta > chuc danh > gach).
- `cv_skill_evidence`: 1,0 khi concept nam trong gach (khong phu dinh) hoac `technologies` cua muc kinh nghiem /
  du an; 0,6 khi chi o ky nang / tom tat / chung chi. Muc 0,8 (concept con) tinh luc truy van.
- `cv_role_fit`: rm(cv, g*) tren luoi 120 thang (core/timeline), chi muc job / intern; muc thieu ngay dong gop
  `undated_months` x rel + co `has_undated`.
"""

from __future__ import annotations

from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.shared.work_timeline import Period, union_months, weighted_months
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import SECTIONS
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord, ExperienceRow, RoleFitRow, SkillEvidenceRow

WORK_KINDS = ("job", "intern")
_PREFIX = {"experience": "E", "project": "P"}


def span_id(section: str, item_idx: int, pos: int) -> str:
    return f"{_PREFIX[section]}{item_idx}-b{pos}"


def _item(record: CvRecord, section: str, src: int, *, raw: bool = False) -> dict:
    key = dict(SECTIONS)[section]
    data = (record.anon_raw if raw else record.anon_json) or {}
    items = data.get(key) or []
    return items[src] if src < len(items) and isinstance(items[src], dict) else {}


def _period(e: ExperienceRow) -> Period:
    return Period(e.start_ym, e.end_ym, e.is_current)


def annotate_cv_for_matching(record: CvRecord, context: CvContext) -> CvRecord:
    lex = context.helpers.lex
    m = context.matcher

    # ---- span
    for b in record.bullets:
        b.span_id = span_id(b.section, b.item_idx, b.pos)
        b.concepts = list(dict.fromkeys(m.find_ids(b.text)))

    # ---- the cua muc
    by_item: dict[tuple[str, int], list] = {}
    for b in record.bullets:
        by_item.setdefault((b.section, b.item_idx), []).append(b)
    for e in record.experiences:
        it = _item(record, e.section, e.src_index)
        bl = by_item.get((e.section, e.idx), [])
        head = " . ".join(str(it.get(k) or "") for k in ("company", "context", "name") if it.get(k))
        text = " . ".join([head, e.title_raw or "", *(b.text for b in bl)])
        tags = lex.env.find(text)
        if e.kind == "project_personal":
            tags.append("personal")
        if bl and any(b.is_coursework for b in bl):
            tags.append("course")
        e.env_tags = list(dict.fromkeys(tags))
        dom = lex.domains.find(head) or lex.domains.find(text)
        e.domain = dom[0] if dom else None

    record.skill_evidence = _skill_evidence(record, context)
    record.role_fit = _role_fit(record, context)
    jobs = [e for e in record.experiences if e.kind == "job"]
    n, dated = union_months((_period(e) for e in jobs), record.ingest_ym)
    record.meta.total_exp_months, record.meta.total_exp_dated = n, dated
    record.text_search = _text_search(record, context)
    record.embed_text = build_embed_text(record)
    return record


# --------------------------------------------------------------------------- bang chung ky nang


def _skill_evidence(record: CvRecord, context: CvContext) -> list[SkillEvidenceRow]:
    lv = context.settings.retrieve.skill.evidence_level
    m = context.matcher
    best: dict[str, SkillEvidenceRow] = {}

    def add(cid: str, level: float, section: str, sid: str | None, last: str | None) -> None:
        cur = best.get(cid)
        if cur is None or level > cur.level:
            best[cid] = SkillEvidenceRow(concept_id=cid, level=level, section=section, span_id=sid, last_ym=last)
        elif level == cur.level and last and (cur.last_ym is None or last > cur.last_ym):
            cur.last_ym = last

    end_of = {(e.section, e.idx): e.end_ym for e in record.experiences}
    for b in record.bullets:
        if b.has_negation:
            continue
        for cid in b.concepts or []:
            add(cid, lv.work, b.section, b.span_id, end_of.get((b.section, b.item_idx)))
    for e in record.experiences:  # technologies cua muc: co ngay, gan voi cong viec -> muc lam viec
        for tech in _item(record, e.section, e.src_index).get("technologies") or []:
            if isinstance(tech, str):
                for mt in m.match_list_item(tech):
                    add(mt.skill_id, lv.work, e.section, None, e.end_ym)

    cv = record.anon_json or {}
    for s in cv.get("skills") or []:
        if isinstance(s, str):
            for mt in m.match_list_item(s):
                add(mt.skill_id, lv.listed_only, "skills", None, None)
    for c in cv.get("certificates") or []:
        text = c if isinstance(c, str) else " ".join(str(v) for v in (c or {}).values() if isinstance(v, str))
        for cid in m.find_ids(normalize(text)):
            add(cid, lv.listed_only, "skills", None, None)
    if isinstance(cv.get("summary"), str) and not context.patterns.has_negation(cv["summary"]):
        for cid in m.find_ids(cv["summary"]):
            add(cid, lv.listed_only, "summary", None, None)
    return sorted(best.values(), key=lambda r: r.concept_id)


# --------------------------------------------------------------------------- thoi luong vai tro


def _role_fit(record: CvRecord, context: CvContext) -> list[RoleFitRow]:
    settings = context.settings.retrieve.role
    rel = context.helpers.role_rel
    work = [e for e in record.experiences if e.kind in WORK_KINDS and e.role_group]
    targets = sorted({g for e in work for g in rel.related(e.role_group)})
    if not targets:
        return []
    every = [e for e in record.experiences if e.kind in WORK_KINDS]
    total = weighted_months(every, _period, lambda e: 1.0, reference_month=record.ingest_ym, window_months=settings.window_months)
    work_months = total.dated_months + settings.undated_months * len(total.undated)
    rows = []
    for g in targets:
        res = weighted_months(work, _period, lambda e, g=g: rel(g, e.role_group),
                              reference_month=record.ingest_ym, window_months=settings.window_months)
        months = res.months + sum(settings.undated_months * rel(g, e.role_group) for e in res.undated)
        if months > 0:
            raw = res.dated_months + settings.undated_months * len(res.undated)
            rows.append(RoleFitRow(target_group=g, relevant_months=round(months, 2),
                                   last_relevant_ym=res.last_full_ym, has_undated=bool(res.undated),
                                   raw_months=float(raw), work_months=float(max(work_months, raw))))
    return rows


def role_fallback(records: list[CvRecord], encoder, context: CvContext) -> int:
    """M12 D-2 buoc 5: muc di lam chua co nhom (chuc danh + tu khoa truot) -> cosine bge-m3 voi tam nhom nghe.
    Tinh lai `cv_role_fit` va nhom vai tro gan nhat cua CV co muc doi. Tra ve so muc duoc gan."""
    from cvmatch.shared.knowledge_base.role_group_by_embedding import experience_text, load_centroids

    cents = load_centroids(context.settings, encoder.key())
    if cents is None:
        return 0
    todo = []
    for r in records:
        lines = {}
        for b in r.bullets:
            lines.setdefault((b.section, b.item_idx), []).append(b.text_raw)
        for e in r.experiences:
            if e.kind in WORK_KINDS and not e.role_group:
                text = experience_text(e.title_raw, lines.get((e.section, e.idx), []))
                if text:
                    todo.append((r, e, text))
    if not todo:
        return 0
    dense = encoder.encode([t for *_, t in todo], max_tokens=512).dense
    changed, n = set(), 0
    for (r, e, _), row in zip(todo, cents.scores(dense)):
        top = cents.top(row)
        if top:
            e.role_group, e.role_group_conf, e.role_group_src = top[0][0], top[0][1], "embed"
            changed.add(id(r))
            n += 1
    for r in records:
        if id(r) in changed and r.role_fit is not None:
            r.role_fit = _role_fit(r, context)
            recent = next((x for x in r.experiences if x.section == "experience"), None)
            if recent is not None and r.meta.role_group is None:
                r.meta.role_group = recent.role_group
    return n


# --------------------------------------------------------------------------- full-text + vector tai lieu


def _text_search(record: CvRecord, context: CvContext) -> tuple[str, str]:
    sym = context.helpers.lex.symbols
    work: list[str] = []
    for e in record.experiences:
        it = _item(record, e.section, e.src_index)
        work.append(e.title_raw or "")
        work.extend(t for t in it.get("technologies") or [] if isinstance(t, str))
    work.extend(b.text_raw for b in record.bullets if not b.has_negation)
    cv = record.anon_json or {}
    skills = [s for s in cv.get("skills") or [] if isinstance(s, str)]
    if isinstance(cv.get("summary"), str) and not context.patterns.has_negation(cv["summary"]):
        skills.append(cv["summary"])
    skills.extend(c for c in cv.get("certificates") or [] if isinstance(c, str))
    return sym.apply(" . ".join(x for x in work if x)), sym.apply(" . ".join(skills))


def _when(e: ExperienceRow) -> str:
    if not e.start_ym and not e.end_ym:
        return ""
    end = "hiện tại" if e.is_current else (e.end_ym or "?")
    return f" ({e.start_ym or '?'} – {end})"


def build_embed_text(record: CvRecord) -> str:
    """Van ban vector tai lieu (thiet ke retrieval 6.3): kinh nghiem moi -> cu (chuc danh, khoang thoi gian, gach),
    roi du an, cuoi cung muc ky nang. Bo ho ten, lien he, truong hoc, tom tat. Cat token o encoder (2.048)."""
    by_item: dict[tuple[str, int], list[str]] = {}
    for b in record.bullets:
        by_item.setdefault((b.section, b.item_idx), []).append(b.text_raw)
    lines: list[str] = []
    for section in ("experience", "project"):
        for e in sorted((x for x in record.experiences if x.section == section), key=lambda x: x.idx):
            it = _item(record, section, e.src_index, raw=True)
            if section == "experience":
                head = it.get("title") or ""
            else:
                head = " – ".join(str(x) for x in (it.get("name"), it.get("role")) if x)
                head = f"Dự án: {head}" if head else "Dự án"
            lines.append(f"{head}{_when(e)}".strip())
            lines.extend(f"- {t}" for t in by_item.get((section, e.idx), []))
            techs = [t for t in it.get("technologies") or [] if isinstance(t, str) and t]
            if techs:
                lines.append(f"Công nghệ: {', '.join(techs)}")
    skills = [s for s in ((record.anon_raw or {}).get("skills") or []) if isinstance(s, str) and s]
    if skills:
        lines.append(f"Kỹ năng: {', '.join(skills)}")
    return "\n".join(x for x in lines if x)
