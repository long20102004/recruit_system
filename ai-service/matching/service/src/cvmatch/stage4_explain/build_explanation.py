"""Bước 4: dựng các dòng tiêu chí của lời giải thích và render mẫu Jinja2.

Mỗi dòng tiêu chí: chữ tiêu chí, trạng thái, số liệu, câu CV làm bằng chứng (kèm vị trí chữ được tô màu và các từ của
JD chưa thấy trong CV). Sau khi render, kết quả qua `safety_checks` rồi mới trả về.
"""

from copy import deepcopy

from cvmatch.stage4_explain import safety_checks as checks
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, StrictUndefined
from cvmatch.stage4_explain.highlight_words import highlight_alignment, prepare_text
from cvmatch.stage3_score_and_rank.criteria import CriterionStatus

VERSION = "explain-2.10"     # đổi khi đổi cách dựng / mẫu: lời giải thích đã lưu đệm sẽ được dựng lại

# Nhóm nghề bao trùm nhóm khác: Fullstack làm cả Backend lẫn Frontend.
_COVERS = {"Fullstack": {"Backend", "Frontend"}}


def title_status(criterion, experiences, role_rel, missing_skill=None) -> CriterionStatus | None:
    """Trạng thái dòng chức danh JD cho lời giải thích (bước 3 không chấm dòng này, chỉ dùng title_match).

    So nhóm nghề của công việc / dự án trong CV với nhóm nghề JD: cùng nhóm (hoặc nhóm bao trùm, vd Fullstack với
    Backend) -> đạt; nhóm kề cận -> một phần; không công việc / dự án nào có nhóm nghề -> không kết luận (None).
    `missing_skill`: công nghệ nêu trong chức danh mà CV không có. Cùng nghề nhưng khác công nghệ (lập trình viên iOS với
    tin "Lập trình viên Flutter") thì chỉ là một phần.
    """
    targets = [g["group"] for g in criterion.fields.get("target_groups", [])]
    if not targets:
        return None
    best = None
    for exp in experiences:
        group = exp.role_group
        if not group:
            continue
        groups = (group, *exp.title_role_groups)       # chức danh ghép: lấy nghề gần JD nhất
        if any(g in targets or any(t in _COVERS.get(g, ()) for t in targets) for g in groups):
            weight = 1.0
        else:
            weight = max((role_rel(t, g) for t in targets for g in groups), default=0.0)
            weight = 0.5 if weight > 0 else 0.0
        if best is None or weight > best[0]:
            best = (weight, exp)
    if best is None:
        return None
    weight, exp = best
    status = "met" if weight >= 1.0 else "partial" if weight > 0 else "unknown"
    if missing_skill and status == "met":
        status = "partial"
    evidence = [{"span_id": b.span_id} for b in exp.bullets[:1] if b.span_id] if status != "unknown" else []
    return CriterionStatus(criterion.criterion_id, status,
                           {"role_group": exp.role_group, "target_groups": targets, "title": exp.title_raw,
                            "kind": exp.kind, **({"missing_skill": missing_skill} if missing_skill else {})}, evidence)


def _nearest(criterion, best, spans, minimum):
    """Câu CV gần nhất với một phần việc của tin mà bước 3 chưa coi là bằng chứng; [] khi quá xa hoặc không có câu nào."""
    if criterion.type != "responsibility" or best.get("span_id") not in spans or best["R"] < minimum:
        return []
    return [{"span_id": best["span_id"], "uncovered_jd_terms": []}]


def criterion_rows(settings, criteria, statuses, spans, *, scores=None, jd_tokens=None, cv_tokens=None,
                   matcher=None, degraded=False, hr=False, jobs=None, relevance=None):
    """Các dòng tiêu chí của lời giải thích.

    Trách nhiệm: BERTScore chỉ đo độ gần nghĩa, nên dòng nào cũng kèm câu CV gần nhất (kể cả khi trạng thái là không rõ)
    để người đọc tự đối chiếu; phần chữ không nói "đã đáp ứng" hay "chưa".
    Dòng "có dự án / đồ án" đã kiểm bằng mục Dự án (`project_status`) thì đổi loại thành "project".
    Bằng chứng: ưu tiên bằng chứng đã lưu ở bước 3; tô màu dùng bảng ghép token (token JD -> token CV giống nhất) của
    câu bằng chứng. Kiểm luôn: câu trích phải thuộc CV và khớp đúng chữ đã lưu, sai thì ném ExplainCheckError.
    `degraded`: chế độ dự phòng (không có BERTScore) -> bỏ các dòng trách nhiệm và chức danh.
    """
    jd_tokens, cv_tokens = jd_tokens or {}, cv_tokens or {}
    limits = settings.rerank.bertscore.highlight
    rows = []
    for c in criteria:
        if degraded and c.type in {"responsibility", "title_level"}:
            continue
        st = statuses.get(c.criterion_id, CriterionStatus(c.criterion_id, "unknown"))
        best = scores.best.get(c.criterion_id, {}) if scores is not None else {}
        value = deepcopy(st.value)
        if value.get("via") and matcher is not None:      # mã kỹ năng con -> tên, để viết "suy từ ..."
            skill = matcher.snapshot.skills.get(value["via"])
            value["via"] = skill.name if skill is not None else None
        items = st.evidence
        if hr and c.type == "domain" and best.get("span_id") in spans:   # miền nghiệp vụ: trích câu khớp nhất
            items = [best]
            value["R"] = round(best["R"], 4)
        is_project = value.pop("check", None) == "project"
        if not items and not is_project:
            items = _nearest(c, best, spans, settings.explain.nearest_min_recall)
        evidence = []
        for item in items:
            span_id = item.get("span_id")
            if not span_id:
                continue
            if span_id not in spans:
                raise checks.ExplainCheckError([f"bang chung khong thuoc CV: {span_id}"])
            quote = spans[span_id].text_raw
            if item.get("quote") not in (None, quote):
                raise checks.ExplainCheckError([f"trich dan khong khop bang chung: {span_id}"])
            ev = {"span_id": span_id, "quote": quote, "highlight": deepcopy(item.get("highlight", [])),
                  "uncovered_jd_terms": list(item.get("uncovered_jd_terms", []))}
            # HR: kèm công việc chứa câu bằng chứng và mức liên quan của công việc đó
            if hr and c.type == "responsibility" and jobs and (job := jobs.get(span_id)) is not None:
                rel = (relevance or {}).get(job.idx)
                if not rel and not job.role_group:
                    rel = None                    # chưa rõ nghề khác với không liên quan
                ev["job"] = {"idx": job.idx, "title": job.title_raw, "kind": job.kind,
                             "relevance": round(rel, 4) if rel is not None else None}
            align = item.get("align")
            if align is None and best.get("span_id") == span_id:
                align = best.get("align")
            jd, cv = jd_tokens.get(c.criterion_id), cv_tokens.get(span_id)
            if align is not None and jd and cv and not is_project \
                    and not {"highlight", "uncovered_jd_terms"} <= item.keys():
                jd_prep = prepare_text(c.text_raw, settings.bertscore, matcher)
                cv_prep = prepare_text(quote, settings.bertscore, matcher)
                if cv_prep.raw == quote:
                    marks, uncovered = highlight_alignment(
                        jd_prep, cv_prep, jd.offsets, cv.offsets, align, **limits.model_dump())
                    ev.update(highlight=deepcopy(item.get("highlight", marks)),
                              uncovered_jd_terms=list(item.get("uncovered_jd_terms", uncovered)))
            evidence.append(ev)
        first = evidence[0] if evidence else {"quote": None, "span_id": None, "highlight": [],
                                               "uncovered_jd_terms": []}
        rows.append({"criterion_id": c.criterion_id, "text": c.text_raw, "type": "project" if is_project else c.type, "required": c.required,
                     "critical": c.critical, "status": st.status, "value": value,
                     "evidence": evidence, **deepcopy(first)})
    return rows


def legacy_sections(rows, *, hr=False):
    """Các mục theo tên cũ (skills, resp, req) mà mẫu và backend đang dùng: tiêu chí đạt làm ví dụ, chưa đạt làm "thiếu"."""
    skills = [r for r in rows if r["type"] == "skill_group" and r["required"]]
    skill_section = {"met": [r["text"] for r in skills if r["status"] == "met"],
                     "partial": [{"required": r["text"], "found": r["quote"], "relation": None}
                                 for r in skills if r["status"] == "partial"],
                     "missing": [r["text"] for r in skills if r["status"] in {"unknown", "not_met"}]}
    if hr:
        skill_section.update(n_req=len(skills), n_met=len(skill_section["met"]))

    def examples(group, prefix):
        result = {"examples": [], "gaps": []}
        for r in group:
            identity = {f"{prefix}_id": r["criterion_id"], f"{prefix}_text": r["text"]}
            if r["status"] == "met" and r["span_id"]:
                result["examples"].append(dict(identity, evidence_id=r["span_id"], evidence_text=r["quote"],
                                               matched=[], highlight=[], flags=[]))
            elif r["status"] != "met":
                result["gaps"].append(dict(identity, level=r["status"], evidence_id=r["span_id"],
                                           missing_words=r["uncovered_jd_terms"]))
        if hr:
            result.update(n_total=len(group), n_met=sum(r["status"] == "met" for r in group))
        return result

    resp = examples([r for r in rows if r["type"] == "responsibility"], "resp")
    req = examples([r for r in rows if r["required"] and r["type"] != "responsibility"], "req")
    return {"skills": skill_section, "resp": resp, "req": req, "experience": {}, "cred": {},
            "notes": [], "questions": []}


@lru_cache(maxsize=8)
def _template(path: Path):
    env = Environment(trim_blocks=True, lstrip_blocks=True, undefined=StrictUndefined, autoescape=False)
    return env.from_string(path.read_text(encoding="utf-8"))


def render(settings, *, audience, sections, rows, contributions, spans, matcher=None):
    """Render mẫu cho `audience` ("hr" hoặc "candidate"), kiểm an toàn, trả về payload của API."""
    ec = settings.explain
    path = ec.template_file if audience == "hr" else ec.candidate_template_file
    tpl = _template(settings.config_dir / path)
    context = dict(sections=sections, criteria=rows, contributions=contributions)
    text = tpl.render(**context, masked=False).strip() + "\n"
    # bản "che": mọi chỗ code điền dữ liệu được thay bằng ký hiệu, để kiểm phần chữ cố định của mẫu
    masked = tpl.render(**context, masked=True).strip()
    cited = [ev["span_id"] for row in rows for ev in row["evidence"]]
    cited += [row["span_id"] for row in sections.get("off_topic", [])]
    allowed = None
    if matcher is not None:       # kỹ năng được phép nhắc = kỹ năng có trong JD hoặc CV
        source = [r["text"] for r in rows] + [s.text_raw for s in spans.values()]
        source += [ev["job"]["title"] for row in rows for ev in row["evidence"]
                   if ev.get("job") and ev["job"]["title"]]
        source += [name for row in rows for name in row["value"].get("projects", [])]
        source += [ev["job_title"] for ev in sections.get("other_role", []) if ev["job_title"]]
        allowed = {sid for line in source for sid in matcher.find_ids(line)}
    problems = checks.find_problems(
        text, masked, cited_evidence=cited, cv_evidence=set(spans),
        cap_applied=sections.get("cap_applied", False), forbidden=checks.load_forbidden(
            settings.config_dir / ec.forbidden_file), matcher=matcher, allowed_skills=allowed)
    if problems:
        raise checks.ExplainCheckError(problems)
    return {"template_version": VERSION, "mode": "template", "audience": audience, "text": text,
            "sections": sections, "criteria": rows, "contributions": contributions}
