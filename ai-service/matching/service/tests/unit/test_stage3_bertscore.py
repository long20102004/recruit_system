"""Plan M05: loi BERTScore tren token luu san + trang thai tieu chi trach nhiem. Khong DB, khong GPU."""

import numpy as np
import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.shared.ai_models.encoder_interface import TokenEmb
from cvmatch.shared.bertscore.stored_tokens import pack_tokens, unpack_tokens
from cvmatch.evaluation.golden.reference import ReferenceBertScorer
from cvmatch.stage3_score_and_rank.criteria import Criterion, CriterionStatus, gated
from cvmatch.stage3_score_and_rank.step2_bertscore import CvScores, TokenBlock, _merge, criteria_f1, score_top_k
from cvmatch.stage3_score_and_rank.step3_responsibility_status import SpanMeta, responsibility_status

ENC = FakeEncoder()


def block(key, text):
    e = ENC.token_embeddings([text])[0]
    return TokenBlock(key, e.emb, e.tokens, e.offsets)


@pytest.fixture(scope="module")
def settings():
    return load_settings()


def test_matches_v1_engine(settings):
    jd = ["Vận hành pipeline Kafka trên production", "Thiết kế schema dữ liệu cho luồng sự kiện"]
    cv = ["Trực và xử lý sự cố cụm Kafka production", "Viết test cho API thanh toán", "Thiết kế schema sự kiện"]
    jd_b = {f"R0{i}": block(f"R0{i}", t) for i, t in enumerate(jd)}
    cvs = {"cvA": {f"E0-b{j}": block(f"E0-b{j}", t) for j, t in enumerate(cv)}}
    sc = score_top_k(jd_b, list(jd_b), cvs)["cvA"]
    ref = ReferenceBertScorer(ENC, settings.bertscore)
    embs_j = ENC.token_embeddings(jd)
    embs_c = ENC.token_embeddings(cv)
    R, P = ref.score_embs(embs_j, embs_c, precision=True)
    assert np.allclose(sc.R, R, atol=1e-5) and np.allclose(sc.P, P, atol=1e-5)
    assert sc.best["R00"]["span_id"] == f"E0-b{int(R[0].argmax())}"
    assert len(sc.best["R00"]["align"]) == len(embs_j[0].tokens)


def test_many_cvs_one_matmul_equals_separate():
    jd_b = {"R01": block("R01", "Vận hành Kafka production"), "R02": block("R02", "Kiểm thử API")}
    cvs = {f"cv{i}": {f"E0-b{j}": block(f"E0-b{j}", f"câu {i} số {j} Kafka API") for j in range(i + 1)}
           for i in range(4)}
    allsc = score_top_k(jd_b, ["R01", "R02"], cvs)
    for cv, spans in cvs.items():
        one = score_top_k(jd_b, ["R01", "R02"], {cv: spans})[cv]
        # bat bien theo pool phai trung tung bit, ke ca cau bang chung duoc chon
        assert np.array_equal(allsc[cv].R, one.R) and np.array_equal(allsc[cv].P, one.P)
        assert allsc[cv].span_ids == one.span_ids and allsc[cv].best == one.best


def test_duplicate_spans_pick_is_pool_and_order_invariant():
    """Cau giong het nhau o hai cong viec (E0, E1): j* khong duoc doi theo pool hay thu tu CV (van de 4)."""
    rng = np.random.default_rng(0)
    jd_b = {f"R0{i}": block(f"R0{i}", t) for i, t in enumerate(
        ["Tích hợp cổng thanh toán cho hệ thống đơn hàng", "Viết tác vụ nền xử lý dữ liệu với Redis"])}
    dup = ["Tích hợp cổng thanh toán và dịch vụ gửi email", "Viết tác vụ nền xử lý dữ liệu với Celery và Redis"]
    target = {"E0-b0": block("E0-b0", dup[0]), "E0-b1": block("E0-b1", dup[1]), "E0-b2": block("E0-b2", "Tối ưu SQL"),
              "E1-b0": block("E1-b0", dup[0]), "E1-b1": block("E1-b1", dup[1])}
    others = {f"cv{i}": {f"E0-b{j}": block(f"E0-b{j}", f"câu đệm {i} {j} thanh toán dữ liệu") for j in range(i % 5 + 1)}
              for i in range(30)}
    ids = list(jd_b)
    ref = score_top_k(jd_b, ids, {"t": target})["t"]
    assert {ref.best[c]["span_id"] for c in ids} <= {"E0-b0", "E0-b1"}       # hoa -> span dau theo thu tu
    names = list(others)
    for _ in range(20):
        pool = {k: others[k] for k in rng.choice(names, int(rng.integers(0, 30)), replace=False)}
        items = list(pool.items()) + [("t", target)]
        rng.shuffle(items)
        got = score_top_k(jd_b, ids, dict(items))["t"]
        assert got.best == ref.best and np.array_equal(got.R, ref.R)


def test_parts_merged_and_title_f1():
    a, b = ENC.token_embeddings(["Vận hành Kafka.", "Giám sát cụm."])
    m = _merge([(1, b), (0, a)], "E0-b0")
    assert m.tokens == a.tokens + b.tokens and m.emb.shape[0] == len(m.tokens)
    jd = {"T": block("T", "Backend Developer")}
    cvs = {"cv": {"title:E0": block("title:E0", "Backend Developer"), "title:E5": block("x", "Thợ hàn")}}
    assert score_top_k(jd, [], cvs)["cv"].title_f1 == pytest.approx(1.0, abs=1e-5)
    assert criteria_f1(block("a", "Vận hành Kafka"), block("b", "Vận hành Kafka")) == pytest.approx(1.0, abs=1e-5)


def test_pack_unpack_through_block():
    e = ENC.token_embeddings(["Vận hành Kafka"])[0]
    back = unpack_tokens(*pack_tokens(e))
    assert isinstance(back, TokenEmb) and back.tokens == e.tokens
    merged = _merge([(0, back)], "E0-b0")
    assert np.linalg.norm(merged.emb, axis=1) == pytest.approx(np.ones(len(e.tokens)), abs=5e-7)


def test_evidence_exact_recall_tie_prefers_focused_nonempty_bullet():
    def tokens(key, rows):
        return TokenBlock(key, np.asarray(rows, dtype=np.float32).reshape(-1, 2), ["x"] * len(rows), [])

    jd = {"R01": tokens("R01", [[1, 0]])}
    cvs = {"cv": {
        "E0-b0": tokens("E0-b0", [[0.8, 0.6], [0, 1]]),
        "E0-b1": tokens("E0-b1", [[0.8, 0.6]]),
        "E0-b2": tokens("E0-b2", []),
        "E0-b3": tokens("E0-b3", [[0.799, 0.601]]),
        "title:E0": tokens("title:E0", [[1, 0]]),
    }}
    scores = score_top_k(jd, ["R01"], cvs)["cv"]
    assert scores.span_ids == ["E0-b0", "E0-b1", "E0-b3"]
    assert scores.best["R01"]["span_id"] == "E0-b1"
    assert scores.best["R01"]["R"] == pytest.approx(0.8)


# --------------------------------------------------------------------------- trang thai (vi du muc 6.4 design)


def _scores(r: float, span: str = "s") -> CvScores:
    return CvScores([span], np.array([[r]]), np.array([[r]]),
                    best={"R2": {"span_id": span, "R": r, "P": r, "F1": r}})


R2 = [Criterion("R2", "responsibility", True, text_raw="Vận hành Kafka production")]


def test_status_uses_only_recall_not_verbs(settings):
    """rr-4.0: cung R thi cung trang thai, bat ke dong tu / muc so huu cua cau bang chung."""
    a = SpanMeta("s", "Trực và xử lý sự cố cụm Kafka production", False)
    b = SpanMeta("s", "Hỗ trợ kiểm thử pipeline Kafka trước khi release", False)
    sa = responsibility_status(R2, _scores(0.91), {"s": a}, settings=settings)["R2"]
    sb = responsibility_status(R2, _scores(0.91), {"s": b}, settings=settings)["R2"]
    assert sa.status == sb.status == "met"
    assert set(sa.value) == {"R", "P", "F1"} and sa.evidence[0]["span_id"] == "s"


def test_thresholds_and_negation(settings):
    th = settings.rerank.responsibility.status_thresholds
    assert (th.partial, th.met) == (0.775, 0.805)                  # chọn trên cặp trách nhiệm của CV thật (2026-12-24)
    sp = SpanMeta("s", "Vận hành Kafka", False)
    neg = SpanMeta("s", "Chưa từng vận hành Kafka", True)
    st = lambda r, s: responsibility_status(R2, _scores(r), {"s": s}, settings=settings)["R2"].status  # noqa: E731
    assert st(th.met, sp) == "met"
    assert st(th.met - 1e-6, sp) == "partial"
    assert st(th.partial, sp) == "partial"
    assert st(th.partial - 1e-6, sp) == "unknown"
    assert st(th.partial, neg) == "not_met"
    assert st(th.partial - 1e-6, neg) == "unknown"
    unknown = responsibility_status(R2, _scores(th.partial - 0.01), {"s": sp}, settings=settings)["R2"]
    assert unknown.evidence == []                                    # unknown: khong trich dan
    assert responsibility_status(R2, None, {}, settings=settings)["R2"].status == "unknown"


def test_gate():
    cs = [Criterion("S01", "skill_group", True, critical=True), Criterion("R01", "responsibility", True, critical=True),
          Criterion("R02", "responsibility", True)]
    st = {"S01": CriterionStatus("S01", "not_met"), "R01": CriterionStatus("R01", "unknown"),
          "R02": CriterionStatus("R02", "not_met")}
    assert gated(cs, st) == (True, ["R01"])
    st["S01"] = CriterionStatus("S01", "met")
    assert gated(cs, st) == (False, ["R01"])


def test_soft_gate_for_required_hard_criteria(settings):
    """M15 cach B mem: yeu cau cung bat buoc not_met -> chan mem (band <= mid); thieu <= 12 thang -> xac minh."""
    from cvmatch.stage3_score_and_rank.step6_final_score import Isotonic, final_score

    gate = settings.rerank.gate
    cs = [Criterion("E01", "education", True), Criterion("C01", "experience_total", True),
          Criterion("L01", "language", False)]
    st = {"E01": CriterionStatus("E01", "not_met"),
          "C01": CriterionStatus("C01", "not_met", {"months": 30, "threshold": 36}),
          "L01": CriterionStatus("L01", "not_met")}
    assert gated(cs, st, gate) == (True, ["C01"])                 # ngoai ngu chi uu tien -> bo qua
    assert gated(cs, st) == (False, [])                           # khong co cau hinh cong -> nhu cu
    st["E01"] = CriterionStatus("E01", "met")
    st["C01"] = CriterionStatus("C01", "not_met", {"months": 6, "threshold": 36})
    assert gated(cs, st, gate) == (True, [])                      # thieu 30 thang > 12 -> chan
    iso = Isotonic((0.0, 1.0), (0.0, 1.0))
    s = final_score("cv", 0.92, iso, cs, st, gate=gate)
    # yeu cau cung thuong (khong do recruiter danh dau critical) -> co rieng, khong mang ten critical
    assert (s.display_score, s.band, s.cap_applied, s.flags) == (92, "mid", True, ("requirement_not_met",))
    st["C01"] = CriterionStatus("C01", "met")
    assert final_score("cv", 0.92, iso, cs, st, gate=gate).band == "high"


def test_critical_skill_not_found_blocks_sparse_only_verifies(settings):
    """Ky nang critical: CV du thong tin ma khong thay -> chan mem; CV so sai -> chi xac minh; khong critical -> nhu cu."""
    from cvmatch.stage3_score_and_rank.step6_final_score import Isotonic, final_score

    gate = settings.rerank.gate
    iso = Isotonic((0.0, 1.0), (0.0, 1.0))
    crit = [Criterion("S01", "skill_group", True, critical=True)]
    found = {"S01": CriterionStatus("S01", "unknown", {"level": 0.0, "reason": "not_found"})}
    sparse = {"S01": CriterionStatus("S01", "unknown", {"level": 0.0, "reason": "sparse"})}
    s = final_score("cv", 0.9, iso, crit, found, gate=gate)
    assert (s.band, s.gated, s.flags, s.display_score) == ("mid", True, ("critical_not_found",), 90)
    s = final_score("cv", 0.9, iso, crit, sparse, gate=gate)
    assert (s.band, s.gated, s.flags) == ("high", False, ("critical_needs_verification",))
    plain = [Criterion("S01", "skill_group", True)]
    s = final_score("cv", 0.9, iso, plain, found, gate=gate)
    assert (s.band, s.gated, s.flags) == ("high", False, ())
    off = gate.model_copy(update={"critical_not_found_blocks": False})
    assert final_score("cv", 0.9, iso, crit, found, gate=off).gated is False


def test_skill_unknown_reason_and_equivalent_position(settings, kb_mini):
    """reason not_found / sparse; 'N nam o vi tri tuong duong' (role_groups rong) dung nhom nghe cua chuc danh JD."""
    from cvmatch.shared.work_timeline import Period
    from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria
    from cvmatch.stage3_score_and_rank.step1_load_cv_facts import Bullet, CvFacts, Experience

    def cv(n_bullets, group="Backend", start="2023-01"):
        bullets = [Bullet(f"E0-b{i}", f"Viết API số {i}") for i in range(n_bullets)]
        return CvFacts(experiences=[Experience(0, "job", Period(start, None, True), role_group=group,
                                               title_raw="Backend Developer", bullets=bullets)])

    group = next(iter(kb_mini.role_groups()))
    crit = [Criterion("T", "title_level", True, fields={"target_groups": [{"group": group, "conf": 1.0}]}),
            Criterion("S01", "skill_group", True, fields={"options": [{"concept_id": "NOT-IN-CV"}]}),
            Criterion("XR01", "experience_relevant", True, text_raw="Tối thiểu 4 năm kinh nghiệm ở vị trí tương đương",
                      fields={"min_months": 48, "max_months": None, "role_groups": []}),
            Criterion("XR02", "experience_relevant", True, text_raw="At least 2 years of experience in a Steward role.",
                      fields={"min_months": 24, "max_months": None, "role_groups": []})]
    st = status_of_structured_criteria(crit, cv(3, group), settings=settings, snapshot=kb_mini, reference_month="2026-12")
    assert st["S01"].status == "unknown" and st["S01"].value["reason"] == "not_found"
    assert status_of_structured_criteria(crit, cv(1, group), settings=settings, snapshot=kb_mini, reference_month="2026-12")["S01"].value["reason"] == "sparse"
    assert st["XR01"].status == "not_met" and st["XR01"].value["months"] == 47     # truoc day: unknown, months 0
    assert st["XR02"].status == "unknown"            # vai tro ghi rieng nhung chua phan loai -> khong doan
    long = status_of_structured_criteria(crit, cv(3, group, "2020-01"), settings=settings, snapshot=kb_mini, reference_month="2026-12")
    assert long["XR01"].status == "met"


def test_title_level_words_are_dropped():
    """title_drop_level: bo token tu cap bac truoc khi so chuc danh (Senior QA khong con khop Senior Java nho chu Senior)."""
    from cvmatch.stage3_score_and_rank.step2_bertscore import level_phrases, without_phrases

    toks = ["▁Senior", "▁Java", "▁Develop", "er"]
    blk = TokenBlock("T", np.eye(4, 8, dtype=np.float32), toks, [(0, 6), (7, 11), (12, 19), (19, 21)])
    phrases = level_phrases(None, type("P", (), {"level_aliases": {"senior": 4}, "entry_level_keywords": ["thuc tap sinh"]})())
    out = without_phrases(blk, phrases)
    assert out.tokens == ["▁Java", "▁Develop", "er"] and out.emb.shape == (3, 8)
    only = TokenBlock("T", np.eye(1, 8, dtype=np.float32), ["▁Senior"], [(0, 6)])
    assert without_phrases(only, phrases).tokens == ["▁Senior"]               # bo het -> giu nguyen
    vi = TokenBlock("T", np.eye(4, 8, dtype=np.float32), ["▁Thực", "▁tập", "▁sinh", "▁Java"], [])
    assert without_phrases(vi, phrases).tokens == ["▁Java"]                    # cum nhieu tu, co dau


def test_core_tech_types_skip_concepts():
    from cvmatch.stage3_score_and_rank.step4_features import _core_option

    t = Criterion("T", "title_level", True, object_concepts=["EN"])
    s1 = Criterion("S01", "skill_group", True, object_concepts=["EN"], fields={"options": [{"concept_id": "EN"}]})
    s2 = Criterion("S02", "skill_group", True, object_concepts=["JAVA"], fields={"options": [{"concept_id": "JAVA"}]})
    types = {"EN": "concept", "JAVA": "technology"}
    assert _core_option([t, s1, s2], [s1, s2])["concept_id"] == "EN"                      # 6.0: moi loai
    assert _core_option([t, s1, s2], [s1, s2], types, ["technology"])["concept_id"] == "JAVA"
