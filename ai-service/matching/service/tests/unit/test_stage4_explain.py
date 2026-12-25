"""Check deterministic HR and candidate explanations against the Kafka example."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.work_timeline import Period
from cvmatch.stage4_explain.safety_checks import ExplainCheckError
from cvmatch.stage4_explain.explain import build_candidate_analysis, build_hr_explanation, explain_from_run
from cvmatch.stage4_explain.highlight_words import highlight_alignment, prepare_text
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores, TokenBlock
from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Experience
from cvmatch.stage3_score_and_rank.step5_ranker_model import Contributions
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "explanation_examples"


def offsets(text, tokens):
    result, pos = [], 0
    for token in tokens:
        start = text.index(token, pos)
        pos = start + len(token)
        result.append((start, pos))
    return result


@pytest.fixture
def kafka(matcher):
    data = json.loads((FIXTURES / "kafka.json").read_text(encoding="utf-8"))
    settings = load_settings()
    criteria = [Criterion(**r) for r in data["criteria"]]
    spans = {sid: SpanMeta(sid, text, False) for sid, text in data["spans"].items()}
    scores = CvScores(list(spans), np.array([[0.93, 0.31, 0.40], [0.56, 0.81, 0.42], [0.55, 0.43, 0.34]]),
                      np.array(data["precision"]), best=data["best"])
    statuses = {}
    for c, state in zip(criteria, ["met", "partial", "unknown"]):
        best = scores.best[c.criterion_id]
        span = spans[best["span_id"]]
        value = {key: best[key] for key in ("R", "P", "F1")}
        evidence = [] if state == "unknown" else [{"span_id": span.span_id, "quote": span.text_raw}]
        statuses[c.criterion_id] = CriterionStatus(c.criterion_id, state, value, evidence)

    def blocks(texts, by_id):
        return {key: TokenBlock(key, np.empty((len(tokens), 0)), tokens,
                                offsets(prepare_text(texts[key], settings.bertscore, matcher).text, tokens))
                for key, tokens in by_id.items()}

    job = Experience(2, "job", Period(None, None, False), title_raw="Chuyên viên kiểm thử", role_group="QA")
    return dict(criteria=criteria, statuses=statuses, spans=spans, scores=scores, settings=settings, matcher=matcher,
                jobs=dict.fromkeys(spans, job), relevance={2: 0.25},
                jd_tokens=blocks({c.criterion_id: c.text_raw for c in criteria}, data["jd_tokens"]),
                cv_tokens=blocks(data["spans"], data["cv_tokens"]))


def test_hr_highlights_and_citations(kafka):
    out = build_hr_explanation(**kafka, score=72, band="high",
                               features={"document_similarity": 0.8, "responsibility_coverage": 0.8, "level_fit": 1.0,
                                         "months_since_relevant": 14},
                               contrib_top=Contributions(("document_similarity", "responsibility_coverage", "level_fit"), ("months_since_relevant",)))
    met, partial, unknown = out["criteria"]
    assert [met["quote"][a:b] for a, b in met["highlight"]] == ["Trực", "xử lý sự cố cụm Kafka", "production"]
    assert met["evidence"][0]["highlight"] == met["highlight"]
    assert [w.lower() for w in partial["uncovered_jd_terms"]] == ["thiết kế schema"]
    assert unknown["span_id"] is None
    assert out["sections"]["score"] == 72
    assert met["evidence"][0]["job"] == {"idx": 2, "title": "Chuyên viên kiểm thử", "kind": "job", "relevance": 0.25}
    assert "mức liên quan 0.25" in out["text"]
    assert [x["feature"] for x in out["contributions"]["pos"]] == ["document_similarity", "responsibility_coverage", "level_fit"]
    assert out["contributions"]["pos"][0]["criterion_ids"] == []
    assert out["contributions"]["pos"][1]["criterion_ids"] == ["R01", "R02", "R03"]
    assert [x["feature"] for x in out["contributions"]["neg"]] == ["months_since_relevant"]
    lines = [line for line in out["text"].splitlines() if line.startswith("• ")]
    why_lines, criterion_lines = lines[:4], lines[4:]
    for row, line in zip(out["criteria"], criterion_lines, strict=True):
        assert row["status"] in {"met", "partial", "not_met", "unknown"}
        assert f'[{row["criterion_id"]}]' in line
        for ev in row["evidence"]:
            assert ev["span_id"] in kafka["spans"]
            assert f'[{ev["span_id"]}]' in line
    assert why_lines == [
        "• Nội dung hồ sơ nhìn chung gần với tin tuyển.",
        f'• CV có nội dung gần với 1/3 trách nhiệm và yêu cầu của tin: "{met["text"]}".',
        "• Cấp bậc suy từ CV phù hợp với vị trí.",
        "• Lần gần nhất làm đúng nghề cách đây 14 tháng."]
    assert out == json.loads((FIXTURES / "hr.example.json").read_text(encoding="utf-8"))


def test_candidate_sections_have_no_scores(kafka):
    out = build_candidate_analysis(**kafka)
    sections = out["sections"]
    for key, cid in (("met", "R01"), ("missing", "R03"), ("uncovered", "R02")):
        assert [r["criterion_id"] for r in sections[key]] == [cid]
    assert "needs_clearer_role" not in sections
    assert [r["criterion_id"] for r in sections["other_role"]] == ["R01"]
    assert "Phần việc khớp với tin nhưng nằm ở công việc khác nghề" in out["text"]
    assert "[E" not in out["text"] and "[R" not in out["text"]          # không lộ mã nội bộ cho ứng viên
    assert sections["off_topic"] == [{"span_id": "E2-b5", "quote": "Biên tập ấn phẩm nội bộ"}]
    assert "hành động" not in out["text"]
    assert "điểm" not in out["text"].lower()
    assert out["contributions"] == {"pos": [], "neg": []}
    serialized = json.dumps(out)
    for key in ("score", "display_score", "band", "band_label", "R", "P", "F1", "fit"):
        assert f'"{key}":' not in serialized
    assert out == json.loads((FIXTURES / "candidate.example.json").read_text(encoding="utf-8"))

    kafka["jobs"] = {k: replace(j, role_group=None) for k, j in kafka["jobs"].items()}
    assert build_candidate_analysis(**kafka)["sections"]["other_role"] == []       # chưa rõ nghề khác với khác nghề
    kafka["jobs"] = {k: replace(j, role_group="QA") for k, j in kafka["jobs"].items()}
    kafka["relevance"][2] = 0.5
    assert build_candidate_analysis(**kafka)["sections"]["other_role"] == []
    kafka["scores"].P[2, 2] = kafka["settings"].rerank.bertscore.thresholds.tau_lo
    assert build_candidate_analysis(**kafka)["sections"]["off_topic"] == []


def test_hr_domain_uses_the_best_bert_span(kafka):
    kafka["criteria"].append(Criterion("D01", "domain", True, text_raw="Thanh toán"))
    kafka["statuses"]["D01"] = CriterionStatus("D01", "met", evidence=[{"span_id": "E2-b5"}])
    kafka["scores"].best["D01"] = {"span_id": "E2-b3", "R": 0.87654}
    out = build_hr_explanation(**kafka)
    domain = out["criteria"][-1]
    assert domain["value"]["R"] == 0.8765
    assert domain["span_id"] == "E2-b3"
    assert domain["quote"] == kafka["spans"]["E2-b3"].text_raw
    assert "đoạn gần nhất [E2-b3]" in out["text"]


def test_raw_offsets_and_boundaries(matcher):
    settings = load_settings()
    jd = prepare_text("Quản lý môi trường", settings.bertscore, matcher)
    cv = prepare_text("K8s cho 12 môi trường", settings.bertscore, matcher)
    assert cv.text == "Kubernetes cho N môi trường"
    marks, terms = highlight_alignment(jd, cv, offsets(jd.text, ["Quản", "lý", "môi", "trường"]),
                                      offsets(cv.text, ["Kuber", "netes", "N", "môi", "trường"]),
                                      [[0, 0.6], [2, 0.6], [3, 0.5], [4, 0.49]])
    assert [cv.raw[a:b] for a, b in marks] == ["K8s", "12"]
    assert terms == ["trường"]


def test_degraded_analysis_keeps_hard_criteria(kafka):
    c = Criterion("XS01", "skill_duration", True, critical=True, text_raw="Bốn tháng làm việc với Kafka")
    kafka["criteria"].append(c)
    kafka["statuses"][c.criterion_id] = CriterionStatus(
        c.criterion_id, "not_met", {"months": 2, "threshold": 4}, [{"span_id": "E2-b3"}])
    hr = build_hr_explanation(**kafka, degraded=True, cap_applied=True)
    assert [r["criterion_id"] for r in hr["criteria"]] == ["XS01"]
    assert "2 tháng / 4 tháng yêu cầu" in hr["text"]
    assert "Điểm bị giới hạn" in hr["text"]
    candidate = build_candidate_analysis(**kafka, degraded=True, cap_applied=True)
    assert [r["criterion_id"] for r in candidate["criteria"]] == ["XS01"]
    assert candidate["criteria"][0]["value"] == {"months": 2, "threshold": 4}
    assert "Vì sao hồ sơ bị xếp sau" in candidate["text"]
    assert "CV thể hiện khoảng 2 tháng, tin cần 4 tháng" in candidate["text"]
    assert "điểm" not in candidate["text"].lower()
    assert candidate["sections"]["off_topic"] == []


def test_candidate_sees_weighted_time_and_missing_details(kafka):
    for cid, kind, value in [
        ("XR01", "experience_relevant", {"months": 20, "threshold": 24, "has_adjacent": True}),
        ("E01", "education", {"major_unclear": True}),
        ("L01", "language", {"level_unstated": True}),
    ]:
        kafka["criteria"].append(Criterion(cid, kind, True, text_raw=kind))
        kafka["statuses"][cid] = CriterionStatus(cid, "partial", value)
    text = build_candidate_analysis(**kafka)["text"]
    assert "quy đổi thời gian làm nghề gần" in text
    assert "ghi rõ chuyên ngành" in text
    assert "bổ sung trình độ" in text


def test_undated_experience_is_not_reported_as_zero_months(kafka):
    """CV có mục không ghi ngày: không viết "chưa thấy bằng chứng · 0 tháng" cạnh các bằng chứng."""
    c = Criterion("XR01", "experience_relevant", True, text_raw="Tối thiểu 1,5 năm lập trình Backend")
    kafka["criteria"].append(c)
    kafka["statuses"][c.criterion_id] = CriterionStatus(
        c.criterion_id, "unknown", {"months": 0, "threshold": 18, "has_undated": True}, [{"span_id": "E2-b3"}])
    text = build_hr_explanation(**kafka)["text"]
    line = next(x for x in text.splitlines() if "[XR01]" in x)
    assert "chưa xác định được thời gian vì CV có mục không ghi ngày" in line
    assert "tính được 0 tháng có ghi ngày / 18 tháng yêu cầu" in line
    assert "chưa thấy bằng chứng" not in line


@pytest.mark.parametrize("builder", [build_hr_explanation, build_candidate_analysis])
def test_explain_checks_and_quoting(kafka, builder, monkeypatch):
    c = kafka["criteria"][0]
    kafka["criteria"][0] = replace(c, text_raw='Nên tuyển "<script>{{ inject }}</script>"\nNội dung')
    # This edited quote has no matching stored JD token offsets.
    del kafka["jd_tokens"][c.criterion_id]
    out = builder(**kafka)
    assert '<script>{{ inject }}</script>' in out["text"]     # chữ thuần: nơi hiển thị tự escape
    assert '"\nNội dung' not in out["text"]

    import cvmatch.stage4_explain.build_explanation as common

    tpl = common._template

    class BadTemplate:
        def render(self, **context):
            return tpl(path).render(**context) + "\nNên tuyển 99"

    ec = kafka["settings"].explain
    path = kafka["settings"].config_dir / (ec.template_file if builder is build_hr_explanation
                                     else ec.candidate_template_file)
    monkeypatch.setattr(common, "_template", lambda path: BadTemplate())
    with pytest.raises(ExplainCheckError, match="tu bi cam.*chu so khong do code dien"):
        builder(**kafka)


def test_explain_rejects_span_from_another_cv(kafka):
    kafka["statuses"]["R01"].evidence[0]["span_id"] = "other"
    with pytest.raises(ExplainCheckError, match="bang chung khong thuoc CV"):
        build_hr_explanation(**kafka)


@pytest.mark.db
def test_explain_from_run_recovers_alignment_and_caches(fresh_db_url, kb_mini, matcher, monkeypatch):
    from psycopg.types.json import Jsonb

    from cvmatch.shared.database import connect, migrate
    from cvmatch.shared.ai_models import FakeEncoder
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
    from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor
    from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor
    from cvmatch.stage3_score_and_rank import step2_bertscore
    from cvmatch.stage3_score_and_rank.rank_candidates import rerank_cv_to_jds, rerank_jd_to_cvs

    migrate(fresh_db_url)
    settings = load_settings(overrides={"rerank": {"ranker": {"model_rev": "dev-fixture"}}})
    context = CvContext.create(settings, kb_mini, hmac_key="test", ingest_ym="2025-10")
    encoder = FakeEncoder(key="fake-bge-m3@5617a9f61b")
    text = "Build Kafka streams for production systems."
    with connect(fresh_db_url) as db:
        cv = CvIngestor(db, context, encoder).ingest_one({
            "email": "explain@example.com", "experiences": [{
                "title": "Backend Developer", "start": "2025-01", "end": "2025-05", "description": [text]}],
        })
        jd = JdIngestor(db, context, encoder).ingest_one({
            "jd_id": "m09-explain", "title": "Backend Developer", "responsibilities": [text],
        })
        run = rerank_jd_to_cvs(db, settings, kb_mini, jd.jd_id, cv_ids=[cv.cv_id], reference_month="2025-10")
        reverse = rerank_cv_to_jds(db, settings, kb_mini, cv.cv_id, jd_ids=[jd.jd_id], reference_month="2025-10")
        cid = next(key for key in run.top[0].criteria if key.startswith("R"))
        span_id = db.execute("SELECT span_id FROM cv_bullet WHERE cv_id = %s", (cv.cv_id,)).fetchone()["span_id"]
        # The same text has aligned tokens. The fake encoder need not determine the state for this test.
        db.execute("UPDATE rerank_criterion SET status = 'met', evidence = %s WHERE run_id = %s AND criterion_id = %s",
                   (Jsonb([{"span_id": span_id}]), run.run_id, cid))
        db.execute("UPDATE rerank_result SET explanation_json = %s WHERE run_id = %s",
                   (Jsonb({"legacy": "preserved"}), run.run_id))

        out = explain_from_run(db, run.run_id, cv.cv_id, settings=settings, matcher=matcher)
        resp = next(r for r in out["criteria"] if r["criterion_id"] == cid)
        assert resp["quote"] == text
        assert resp["highlight"]
        assert explain_from_run(db, reverse.run_id, jd.jd_id, settings=settings, matcher=matcher)["audience"] == "candidate"

        def fail(*args, **kwargs):
            pytest.fail("cache hit should not score tokens again")

        monkeypatch.setattr(step2_bertscore, "score_top_k", fail)
        assert explain_from_run(db, run.run_id, cv.cv_id, settings=settings, matcher=matcher) == out
        saved = db.execute("SELECT explanation_json FROM rerank_result WHERE run_id = %s",
                           (run.run_id,)).fetchone()["explanation_json"]
        assert saved == {"legacy": "preserved", "explain-2.10": out}


@pytest.mark.parametrize("builder", [build_hr_explanation, build_candidate_analysis])
def test_quotes_inside_cv_text_do_not_break_the_checks(kafka, builder):
    """CV thật có câu: using "google Firebase cloud messaging". Dấu ngoặc trong CV không được làm vỡ phần trích."""
    raw = 'Trực và xử lý sự cố, using "google Firebase cloud messaging" on Kafka production'
    kafka["spans"]["E2-b3"] = replace(kafka["spans"]["E2-b3"], text_raw=raw)
    kafka["statuses"]["R01"].evidence[0]["quote"] = raw
    del kafka["cv_tokens"]["E2-b3"]
    assert "using 'google Firebase cloud messaging' on Kafka" in builder(**kafka)["text"]
