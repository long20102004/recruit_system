"""Plan M05: loi BERTScore tren token luu san + trang thai tieu chi trach nhiem. Khong DB, khong GPU."""

import numpy as np
import pytest

from cvmatch.core.config import load_config
from cvmatch.core.models import FakeEncoder
from cvmatch.core.models.base import TokenEmb
from cvmatch.core.tokens import pack, unpack
from cvmatch.evaluation.golden.reference import ReferenceBertScorer
from cvmatch.rerank.v2 import Criterion, CriterionStatus, gated
from cvmatch.rerank.v2.bertscore_core import CvScores, TokenBlock, _merge, criteria_f1, score_top_k
from cvmatch.rerank.v2.responsibility import SpanMeta, responsibility_status

ENC = FakeEncoder()


def block(key, text):
    e = ENC.token_embeddings([text])[0]
    return TokenBlock(key, e.emb, e.tokens, e.offsets)


@pytest.fixture(scope="module")
def cfg():
    return load_config()


def test_matches_v1_engine(cfg):
    jd = ["Vận hành pipeline Kafka trên production", "Thiết kế schema dữ liệu cho luồng sự kiện"]
    cv = ["Trực và xử lý sự cố cụm Kafka production", "Viết test cho API thanh toán", "Thiết kế schema sự kiện"]
    jd_b = {f"R0{i}": block(f"R0{i}", t) for i, t in enumerate(jd)}
    cvs = {"cvA": {f"E0-b{j}": block(f"E0-b{j}", t) for j, t in enumerate(cv)}}
    sc = score_top_k(jd_b, list(jd_b), cvs)["cvA"]
    ref = ReferenceBertScorer(ENC, cfg.bertscore)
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
        assert np.allclose(allsc[cv].R, one.R) and allsc[cv].span_ids == one.span_ids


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
    back = unpack(*pack(e))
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


def test_status_uses_only_recall_not_verbs(cfg):
    """rr-4.0: cung R thi cung trang thai, bat ke dong tu / muc so huu cua cau bang chung."""
    a = SpanMeta("s", "Trực và xử lý sự cố cụm Kafka production", False)
    b = SpanMeta("s", "Hỗ trợ kiểm thử pipeline Kafka trước khi release", False)
    sa = responsibility_status(R2, _scores(0.91), {"s": a}, cfg=cfg)["R2"]
    sb = responsibility_status(R2, _scores(0.91), {"s": b}, cfg=cfg)["R2"]
    assert sa.status == sb.status == "met"
    assert set(sa.value) == {"R", "P", "F1"} and sa.evidence[0]["span_id"] == "s"


def test_thresholds_and_negation(cfg):
    th = cfg.rerank.responsibility.status_thresholds
    assert (th.partial, th.met) == (0.71, 0.775)                   # chon tren E-dev (F02)
    sp = SpanMeta("s", "Vận hành Kafka", False)
    neg = SpanMeta("s", "Chưa từng vận hành Kafka", True)
    st = lambda r, s: responsibility_status(R2, _scores(r), {"s": s}, cfg=cfg)["R2"].status  # noqa: E731
    assert st(th.met, sp) == "met"
    assert st(th.met - 1e-6, sp) == "partial"
    assert st(th.partial, sp) == "partial"
    assert st(th.partial - 1e-6, sp) == "unknown"
    assert st(th.partial, neg) == "not_met"
    assert st(th.partial - 1e-6, neg) == "unknown"
    unknown = responsibility_status(R2, _scores(th.partial - 0.01), {"s": sp}, cfg=cfg)["R2"]
    assert unknown.evidence == []                                    # unknown: khong trich dan
    assert responsibility_status(R2, None, {}, cfg=cfg)["R2"].status == "unknown"


def test_gate():
    cs = [Criterion("S01", "skill_group", True, critical=True), Criterion("R01", "responsibility", True, critical=True),
          Criterion("R02", "responsibility", True)]
    st = {"S01": CriterionStatus("S01", "not_met"), "R01": CriterionStatus("R01", "unknown"),
          "R02": CriterionStatus("R02", "not_met")}
    assert gated(cs, st) == (True, ["R01"])
    st["S01"] = CriterionStatus("S01", "met")
    assert gated(cs, st) == (False, ["R01"])


def test_soft_gate_for_required_hard_criteria(cfg):
    """M15 cach B mem: yeu cau cung bat buoc not_met -> chan mem (band <= mid); thieu <= 12 thang -> xac minh."""
    from cvmatch.rerank.v2.scoring import Isotonic, score

    gate = cfg.rerank.gate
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
    s = score("cv", 0.92, iso, cs, st, gate=gate)
    assert (s.display_score, s.band, s.cap_applied, s.flags) == (92, "mid", True, ("critical_not_met",))
    st["C01"] = CriterionStatus("C01", "met")
    assert score("cv", 0.92, iso, cs, st, gate=gate).band == "high"
