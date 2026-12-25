"""Bước 8 của luồng CV: tính sẵn mọi thứ mà bước tìm ứng viên (2) và bước chấm điểm (3) cần đọc nhanh.

Chạy sau bước 7, không đụng database hay GPU. Kết quả:

- Mã câu (`span_id`) cho mỗi gạch đầu dòng: E{mục}-b{vị trí} (kinh nghiệm) / P{mục}-b{vị trí} (dự án), vd "E0-b2" là
  gạch thứ 3 của công việc gần nhất. Kèm danh sách kỹ năng nhắc trong gạch (`concepts`).
- Thẻ cho mỗi mục kinh nghiệm: `env_tags` (bối cảnh: production, startup...; dự án cá nhân -> "personal"; bài tập ->
  "course") và `domain` (miền nghiệp vụ: ngân hàng, thương mại điện tử...).
- `skill_evidence`: bằng chứng tốt nhất cho mỗi kỹ năng. 1,0 khi kỹ năng nằm trong gạch mô tả (câu không phủ định)
  hoặc danh sách công nghệ của mục; 0,6 khi chỉ ở mục kỹ năng / giới thiệu / chứng chỉ. (Mức 0,8 cho kỹ năng con được
  tính lúc tìm kiếm, không lưu.)
- `role_fit`: số tháng kinh nghiệm theo từng nhóm nghề đích, trên lưới tháng 120 tháng gần nhất (xem
  `shared/work_timeline.py`); chỉ tính việc làm và thực tập. Mục thiếu ngày tính tạm `undated_months` tháng.
- `text_search`: văn bản cho tìm kiếm toàn văn; `embed_text`: văn bản để tính vector cả CV.
"""

from __future__ import annotations

from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness
from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.shared.text_tools.word_lists import with_slash_parts
from cvmatch.shared.work_timeline import Period, union_months, weighted_months
from cvmatch.stage1_prepare_documents.cv.cv_record import (
    CvContext, CvRecord, ExperienceRow, RoleFitRow, SkillEvidenceRow,
)
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import SECTIONS, split_description

WORK_KINDS = ("job", "intern")                   # loại mục được tính là "đi làm"
_PREFIX = {"experience": "E", "project": "P"}


def span_id(section: str, item_idx: int, pos: int) -> str:
    """span_id("experience", 0, 2) -> "E0-b2"."""
    return f"{_PREFIX[section]}{item_idx}-b{pos}"


def _item(record: CvRecord, section: str, src: int, *, raw: bool = False) -> dict:
    """Mục kinh nghiệm / dự án ở vị trí gốc `src` (bản chuẩn hoá, hoặc bản giữ dấu nếu raw=True)."""
    key = dict(SECTIONS)[section]
    data = (record.anon_raw if raw else record.anon_json) or {}
    items = data.get(key) or []
    return items[src] if src < len(items) and isinstance(items[src], dict) else {}


def _tech_concepts(record: CvRecord, experience: ExperienceRow, context: CvContext) -> list[str]:
    """Mã KB của công nghệ khai cho cả một công việc / dự án: danh sách công nghệ, tên công nghệ trong chức danh
    ("Developer .NET, Angular") và trong gạch quá ngắn để làm câu bằng chứng ("Java, Spring")."""
    item = _item(record, experience.section, experience.src_index)
    found = [m.skill_id for tech in item.get("technologies") or [] if isinstance(tech, str)
             for m in context.matcher.match_list_item(tech)]
    description = _item(record, experience.section, experience.src_index, raw=True).get("description")
    short = [normalize(p.raw) for p in split_description(description, context.settings.prep.bullet.min_words)
             if not p.kept]
    for text in [normalize(experience.title_raw or ""), *(t for t in short if not context.patterns.has_negation(t))]:
        found += [i for i in context.matcher.find_ids(text) if context.snapshot.skills[i].type == "technology"]
    return list(dict.fromkeys(found))


def _item_skills(record: CvRecord, experience: ExperienceRow, bullets, context: CvContext) -> set[str]:
    """Kỹ năng của RIÊNG một mục: trong các gạch mô tả và danh sách công nghệ của mục đó."""
    skills = {concept for bullet in bullets if not bullet.has_negation for concept in (bullet.concepts or [])}
    skills.update(_tech_concepts(record, experience, context))
    return skills


def _roles_from_skills(record: CvRecord, context: CvContext, bullets_by_item, *, only_generic: bool = True) -> None:
    """Bước 3 của xếp nhóm nghề cho mục chưa có nhóm: kỹ năng trong chính mục đó bỏ phiếu.

    Mặc định chỉ cho chức danh chung chung ("Lập trình viên" + Java, Spring, Kafka -> Backend). Chức danh lạ nhưng có
    nghĩa ("Kỹ sư tích hợp hệ thống") chờ bước 9 so với chức danh mẫu trước; bước 9 không ra mới quay lại đây
    (only_generic=False). Xong thì làm cho cùng chức danh trong CV cùng nhóm.
    """
    from cvmatch.shared.knowledge_base.role_classifier import make_consistent

    for experience in record.experiences:
        if experience.role_group or (only_generic and not experience.title_generic):
            continue
        bullets = bullets_by_item.get((experience.section, experience.idx), [])
        decision = context.roles.by_skills(_item_skills(record, experience, bullets, context))
        if decision.group:
            experience.role_group, experience.role_group_conf, experience.role_group_src = (
                decision.group, decision.confidence, decision.source)
    make_consistent([(e.title_raw, e) for e in record.experiences])
    recent = next((x for x in record.experiences if x.section == "experience"), None)
    if recent is not None and record.meta.role_group is None:
        record.meta.role_group = recent.role_group


def _period(experience: ExperienceRow) -> Period:
    return Period(experience.start_ym, experience.end_ym, experience.is_current)


def annotate_cv_for_matching(record: CvRecord, context: CvContext) -> CvRecord:
    lexicons = context.helpers.lex
    matcher = context.matcher

    # ---- mã câu và kỹ năng trong từng gạch
    for bullet in record.bullets:
        bullet.span_id = span_id(bullet.section, bullet.item_idx, bullet.pos)
        bullet.concepts = list(dict.fromkeys(matcher.find_ids(bullet.text)))

    # ---- thẻ của từng mục kinh nghiệm
    bullets_by_item: dict[tuple[str, int], list] = {}
    for bullet in record.bullets:
        bullets_by_item.setdefault((bullet.section, bullet.item_idx), []).append(bullet)
    for experience in record.experiences:
        item = _item(record, experience.section, experience.src_index)
        bullets = bullets_by_item.get((experience.section, experience.idx), [])
        head = " . ".join(str(item.get(k) or "") for k in ("company", "context", "name") if item.get(k))
        text = " . ".join([head, experience.title_raw or "", *(b.text for b in bullets)])
        tags = lexicons.env.find(text)
        if experience.kind == "project_personal":
            tags.append("personal")
        if bullets and any(b.is_coursework for b in bullets):
            tags.append("course")
        experience.env_tags = list(dict.fromkeys(tags))
        experience.tech_concepts = _tech_concepts(record, experience, context)
        # miền nghiệp vụ: ưu tiên tên công ty / bối cảnh, không thấy mới tìm trong toàn bộ mô tả
        domains = lexicons.domains.find(head) or lexicons.domains.find(text)
        experience.domain = domains[0] if domains else None

    _roles_from_skills(record, context, bullets_by_item)
    record.skill_evidence = _skill_evidence(record, context)
    record.role_fit = _role_fit(record, context)
    jobs = [e for e in record.experiences if e.kind == "job"]
    total_months, all_dated = union_months((_period(e) for e in jobs), record.ingest_ym)
    record.meta.total_exp_months, record.meta.total_exp_dated = total_months, all_dated
    record.text_search = _text_search(record, context)
    record.embed_text = build_embed_text(record)
    return record


# --------------------------------------------------------------------------- bằng chứng kỹ năng


def _skill_evidence(record: CvRecord, context: CvContext) -> list[SkillEvidenceRow]:
    levels = context.settings.retrieve.skill.evidence_level
    matcher = context.matcher
    best: dict[str, SkillEvidenceRow] = {}

    def add(concept_id: str, level: float, section: str, span: str | None, last_ym: str | None) -> None:
        """Giữ bằng chứng có mức cao nhất; cùng mức thì giữ lần dùng gần nhất."""
        current = best.get(concept_id)
        if current is None or level > current.level:
            best[concept_id] = SkillEvidenceRow(concept_id=concept_id, level=level, section=section, span_id=span,
                                                last_ym=last_ym)
        elif level == current.level and last_ym and (current.last_ym is None or last_ym > current.last_ym):
            current.last_ym = last_ym

    end_of_item = {(e.section, e.idx): e.end_ym for e in record.experiences}
    for bullet in record.bullets:
        if bullet.has_negation:          # "chưa từng dùng Kafka" không phải bằng chứng
            continue
        for concept_id in bullet.concepts or []:
            add(concept_id, levels.work, bullet.section, bullet.span_id, end_of_item.get((bullet.section, bullet.item_idx)))
    for experience in record.experiences:  # công nghệ của mục: có ngày, gắn với công việc -> mức "đã làm"
        for concept_id in _tech_concepts(record, experience, context):
            add(concept_id, levels.work, experience.section, None, experience.end_ym)

    cv = record.anon_json or {}
    for skill_text in cv.get("skills") or []:
        if isinstance(skill_text, str):
            for match in matcher.match_list_item(skill_text):
                add(match.skill_id, levels.listed_only, "skills", None, None)
    for language in cv.get("languages") or []:       # mục Ngoại ngữ: JD đòi kỹ năng "Tiếng Anh" thì đây là bằng chứng
        # chỉ đọc TÊN ngôn ngữ: ghi chú "giao tiếp cơ bản" không phải kỹ năng Giao tiếp
        name = (language.get("language") or language.get("name")) if isinstance(language, dict) else language
        if isinstance(name, str):
            for match in matcher.match_list_item(name)[:1]:
                add(match.skill_id, levels.listed_only, "skills", None, None)
    for certificate in cv.get("certificates") or []:
        if isinstance(certificate, str):
            text = certificate
        else:
            text = " ".join(str(v) for v in (certificate or {}).values() if isinstance(v, str))
        for concept_id in matcher.find_ids(normalize(text)):
            add(concept_id, levels.listed_only, "skills", None, None)
    if isinstance(cv.get("summary"), str) and not context.patterns.has_negation(cv["summary"]):
        for concept_id in matcher.find_ids(cv["summary"]):
            add(concept_id, levels.listed_only, "summary", None, None)
    return sorted(best.values(), key=lambda row: row.concept_id)


# --------------------------------------------------------------------------- kinh nghiệm theo nhóm nghề


def _role_fit(record: CvRecord, context: CvContext) -> list[RoleFitRow]:
    """Với mỗi nhóm nghề đích có liên quan tới CV: số tháng kinh nghiệm có trọng số theo độ phù hợp nhóm.

    Vd CV có 24 tháng Backend và 12 tháng Fullstack (kề Backend, trọng số 0,6):
        đích Backend   -> 24 x 1,0 + 12 x 0,6 = 31,2 tháng (nếu hai việc không trùng thời gian)
        đích Fullstack -> 12 x 1,0 + 24 x 0,6 = 26,4 tháng
    """
    role_settings = context.settings.retrieve.role
    relatedness = context.helpers.role_rel
    work = [e for e in record.experiences if e.kind in WORK_KINDS and e.role_group]

    def weight(target, e):
        """Chức danh ghép nhiều nghề: lấy nghề gần nhóm đích nhất."""
        return max(relatedness(target, group) for group in (e.role_group, *e.title_role_groups))

    targets = sorted({related for e in work for group in (e.role_group, *e.title_role_groups)
                      for related in relatedness.related(group)})
    if not targets:
        return []
    all_work = [e for e in record.experiences if e.kind in WORK_KINDS]
    total = weighted_months(all_work, _period, lambda e: 1.0, reference_month=record.ingest_ym,
                            window_months=role_settings.window_months)
    work_months = total.dated_months + role_settings.undated_months * len(total.undated)
    rows = []
    for target in targets:
        result = weighted_months(work, _period, lambda e, target=target: weight(target, e),
                                 reference_month=record.ingest_ym, window_months=role_settings.window_months)
        months = result.months + sum(role_settings.undated_months * weight(target, e)
                                     for e in result.undated)
        if months > 0:
            raw_months = result.dated_months + role_settings.undated_months * len(result.undated)
            rows.append(RoleFitRow(target_group=target, relevant_months=round(months, 2),
                                   last_relevant_ym=result.last_full_ym, has_undated=bool(result.undated),
                                   raw_months=float(raw_months), work_months=float(max(work_months, raw_months))))
    return rows


def role_fallback(records: list[CvRecord], encoder, context: CvContext) -> int:
    """Bước 2 của xếp nhóm nghề (cần model): mục chưa có nhóm mà chức danh có nghĩa -> so vector chức danh với các
    chức danh mẫu gần nhất. Vẫn không ra -> kỹ năng trong mục bỏ phiếu -> cuối cùng so (chức danh + mô tả) với tâm
    nhóm. Tính lại `role_fit`.

    Trả về số mục được gán nhóm ở bước này.
    """
    todo = [(record, experience) for record in records for experience in record.experiences
            if not experience.role_group and not experience.title_generic and experience.title_raw
            and not context.roles.is_abbreviation(experience.title_raw)]
    decisions = context.roles.by_similar_titles([e.title_raw for _, e in todo], encoder) if todo else []
    changed, assigned = set(), 0
    for (record, experience), decision in zip(todo, decisions):
        if decision.group:
            experience.role_group, experience.role_group_conf, experience.role_group_src = (
                decision.group, decision.confidence, decision.source)
            assigned += 1
        changed.add(id(record))
    for record in records:
        if id(record) not in changed:
            continue
        bullets_by_item: dict[tuple[str, int], list] = {}
        for bullet in record.bullets:
            bullets_by_item.setdefault((bullet.section, bullet.item_idx), []).append(bullet)
        _roles_from_skills(record, context, bullets_by_item, only_generic=False)
    assigned += _roles_from_centroids(records, encoder, context)
    for record in records:
        if record.role_fit is not None:
            record.role_fit = _role_fit(record, context)
    return assigned


def _roles_from_centroids(records: list[CvRecord], encoder, context: CvContext) -> int:
    """Bước cuối: mục đi làm vẫn chưa có nhóm -> so vector (chức danh + mô tả) với tâm từng nhóm (có cả nhóm Other =
    ngoài CNTT). Chỉ nhận khi đủ gần (`min_cos`) VÀ bỏ xa nhóm thứ hai (`min_margin`); sát nhau thì để "chưa rõ" vì
    đoán sai nghề gây hại hơn để trống."""
    from cvmatch.shared.knowledge_base.role_group_by_embedding import experience_text, load_centroids

    centroids = load_centroids(context.settings, encoder.key())
    if centroids is None:
        return 0
    margin = context.settings.retrieve.role.embed_fallback.min_margin
    related = RoleGroupRelatedness.from_config(context.snapshot, context.settings.retrieve.role)
    todo = []
    for record in records:
        lines: dict[tuple[str, int], list[str]] = {}
        for bullet in record.bullets:
            lines.setdefault((bullet.section, bullet.item_idx), []).append(bullet.text_raw)
        for experience in record.experiences:
            if experience.kind in WORK_KINDS and not experience.role_group \
                    and not context.roles.is_abbreviation(experience.title_raw):
                text = experience_text(experience.title_raw, lines.get((experience.section, experience.idx), []))
                if text:
                    todo.append((record, experience, text))
    if not todo:
        return 0
    assigned = 0
    scores = centroids.scores(encoder.encode([text for *_, text in todo], max_tokens=512).dense)
    for (record, experience, _), row in zip(todo, scores):
        order = row.argsort()[::-1]
        best, second = float(row[order[0]]), float(row[order[1]]) if len(order) > 1 else -1.0
        group = centroids.groups[order[0]]
        # Không có chức danh thì chỉ còn mô tả, dễ đoán sai: các mục khác của CV ghi rõ nghề khác -> để "chưa rõ"
        # (kỳ thực tập không phủ quyết việc làm chính thức)
        stated = {e.role_group for e in record.experiences if e.role_group_src == "rule"
                  and not (e.kind == "intern" and experience.kind == "job")}
        if not experience.title_raw and stated and all(related(group, g) == 0 for g in stated):
            continue
        if best >= centroids.min_cos and best - second >= margin:
            experience.role_group, experience.role_group_conf, experience.role_group_src = (
                group, round(best, 3), "text")
            assigned += 1
    for record in records:
        recent = next((x for x in record.experiences if x.section == "experience"), None)
        if recent is not None and record.meta.role_group is None:
            record.meta.role_group = recent.role_group
    return assigned


# --------------------------------------------------------------------------- văn bản tìm kiếm + vector cả CV


def _text_search(record: CvRecord, context: CvContext) -> tuple[str, str]:
    """(văn bản công việc, văn bản kỹ năng) cho tìm kiếm toàn văn; ký hiệu công nghệ đã đổi ("C++" -> "cplusplus")."""
    symbols = context.helpers.lex.symbols
    work: list[str] = []
    for experience in record.experiences:
        item = _item(record, experience.section, experience.src_index)
        work.append(experience.title_raw or "")
        work.extend(t for t in item.get("technologies") or [] if isinstance(t, str))
    work.extend(b.text_raw for b in record.bullets if not b.has_negation)
    cv = record.anon_json or {}
    skills = [s for s in cv.get("skills") or [] if isinstance(s, str)]
    if isinstance(cv.get("summary"), str) and not context.patterns.has_negation(cv["summary"]):
        skills.append(cv["summary"])
    skills.extend(c for c in cv.get("certificates") or [] if isinstance(c, str))
    return (with_slash_parts(symbols.apply(" . ".join(x for x in work if x))),
            with_slash_parts(symbols.apply(" . ".join(skills))))


def _when(experience: ExperienceRow) -> str:
    """ " (2022-03 – hiện tại)" hoặc "" nếu không có ngày."""
    if not experience.start_ym and not experience.end_ym:
        return ""
    end = "hiện tại" if experience.is_current else (experience.end_ym or "?")
    return f" ({experience.start_ym or '?'} – {end})"


def build_embed_text(record: CvRecord) -> str:
    """Văn bản để tính vector cả CV: kinh nghiệm mới -> cũ (chức danh, thời gian, các gạch), rồi dự án, cuối cùng kỹ năng.

    Bỏ họ tên, liên hệ, trường học, phần giới thiệu. Encoder cắt ở 2.048 token, nên việc gần nhất (đứng đầu) luôn được
    giữ. Ví dụ:
        Backend Developer (2022-03 – hiện tại)
        - Xây dựng REST API bằng Spring Boot
        Công nghệ: Java, MySQL
        Kỹ năng: Docker, Kafka
    """
    bullets_by_item: dict[tuple[str, int], list[str]] = {}
    for bullet in record.bullets:
        bullets_by_item.setdefault((bullet.section, bullet.item_idx), []).append(bullet.text_raw)
    lines: list[str] = []
    for section in ("experience", "project"):
        for experience in sorted((x for x in record.experiences if x.section == section), key=lambda x: x.idx):
            item = _item(record, section, experience.src_index, raw=True)
            if section == "experience":
                head = item.get("title") or ""
            else:
                head = " – ".join(str(x) for x in (item.get("name"), item.get("role")) if x)
                head = f"Dự án: {head}" if head else "Dự án"
            lines.append(f"{head}{_when(experience)}".strip())
            lines.extend(f"- {text}" for text in bullets_by_item.get((section, experience.idx), []))
            technologies = [t for t in item.get("technologies") or [] if isinstance(t, str) and t]
            if technologies:
                lines.append(f"Công nghệ: {', '.join(technologies)}")
    skills = [s for s in ((record.anon_raw or {}).get("skills") or []) if isinstance(s, str) and s]
    if skills:
        lines.append(f"Kỹ năng: {', '.join(skills)}")
    return "\n".join(x for x in lines if x)
