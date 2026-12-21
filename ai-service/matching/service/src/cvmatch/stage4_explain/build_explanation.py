"""Build criterion records and render validated deterministic explanations."""

from copy import deepcopy

from cvmatch.stage4_explain import safety_checks as checks
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, StrictUndefined
from cvmatch.stage4_explain.highlight_words import highlight_alignment, prepare_text
from cvmatch.stage3_score_and_rank.criteria import CriterionStatus

VERSION = "explain-2.3"

# Nhom nghe bao trum nhom khac: Fullstack lam ca Backend lan Frontend.
_COVERS = {"Fullstack": {"Backend", "Frontend"}}


def title_status(criterion, experiences, role_rel) -> CriterionStatus | None:
    """Trang thai dong chuc danh JD cho phan giai thich (rerank khong cham dong nay, chi dung title_match).

    So nhom nghe cua cong viec / du an trong CV voi nhom nghe JD: cung nhom (hoac nhom bao trum, vd Fullstack voi
    Backend) -> met; nhom ke can -> partial; khong co cong viec / du an nao co nhom nghe -> khong ket luan (None).
    """
    targets = [g["group"] for g in criterion.fields.get("target_groups", [])]
    if not targets:
        return None
    best = None
    for exp in experiences:
        group = exp.role_group
        if not group:
            continue
        if group in targets or any(t in _COVERS.get(group, ()) for t in targets):
            weight = 1.0
        else:
            weight = max((role_rel(t, group) for t in targets), default=0.0)
            weight = 0.5 if weight > 0 else 0.0
        if best is None or weight > best[0]:
            best = (weight, exp)
    if best is None:
        return None
    weight, exp = best
    status = "met" if weight >= 1.0 else "partial" if weight > 0 else "unknown"
    evidence = [{"span_id": b.span_id} for b in exp.bullets[:1] if b.span_id] if status != "unknown" else []
    return CriterionStatus(criterion.criterion_id, status,
                           {"role_group": exp.role_group, "target_groups": targets, "title": exp.title_raw,
                            "kind": exp.kind}, evidence)


def criterion_rows(settings, criteria, statuses, spans, *, scores=None, jd_tokens=None, cv_tokens=None,
                   matcher=None, degraded=False, hr=False, jobs=None, relevance=None):
    """Use persisted evidence first, with the winning alignment as a fallback."""
    jd_tokens, cv_tokens = jd_tokens or {}, cv_tokens or {}
    limits = settings.rerank.bertscore.highlight
    rows = []
    for c in criteria:
        if degraded and c.type in {"responsibility", "title_level"}:
            continue
        st = statuses.get(c.criterion_id, CriterionStatus(c.criterion_id, "unknown"))
        best = scores.best.get(c.criterion_id, {}) if scores is not None else {}
        value = deepcopy(st.value)
        items = st.evidence
        if hr and c.type == "domain" and best.get("span_id") in spans:
            items = [best]
            value["R"] = round(best["R"], 4)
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
            if hr and c.type == "responsibility" and jobs and (job := jobs.get(span_id)) is not None:
                rel = (relevance or {}).get(job.idx)
                ev["job"] = {"idx": job.idx, "title": job.title_raw,
                             "relevance": round(rel, 4) if rel is not None else None}
            align = item.get("align")
            if align is None and best.get("span_id") == span_id:
                align = best.get("align")
            jd, cv = jd_tokens.get(c.criterion_id), cv_tokens.get(span_id)
            if align is not None and jd and cv and not {"highlight", "uncovered_jd_terms"} <= item.keys():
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
        rows.append({"criterion_id": c.criterion_id, "text": c.text_raw, "type": c.type, "required": c.required,
                     "critical": c.critical, "status": st.status, "value": value,
                     "evidence": evidence, **deepcopy(first)})
    return rows


def legacy_sections(rows, *, hr=False):
    """Keep the v1 section names and project met criteria and gaps into them."""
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
    ec = settings.explain
    path = ec.template_file if audience == "hr" else ec.candidate_template_file
    tpl = _template(settings.config_dir / path)
    context = dict(sections=sections, criteria=rows, contributions=contributions)
    text = tpl.render(**context, masked=False).strip() + "\n"
    masked = tpl.render(**context, masked=True).strip()
    cited = [ev["span_id"] for row in rows for ev in row["evidence"]]
    cited += [row["span_id"] for row in sections.get("off_topic", [])]
    allowed = None
    if matcher is not None:
        source = [r["text"] for r in rows] + [s.text_raw for s in spans.values()]
        source += [ev["job"]["title"] for row in rows for ev in row["evidence"]
                   if ev.get("job") and ev["job"]["title"]]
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
