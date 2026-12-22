"""Matching v2 (plan M02): span, the kinh nghiem, bang chung ky nang, thoi luong vai tro, full-text, ma tran token,
adapter bo du lieu reranking. Khong DB, khong GPU."""

import copy

import numpy as np
import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness
from cvmatch.shared.ai_models import FakeEncoder
from cvmatch.shared.work_timeline import Period, weighted_months
from cvmatch.shared.bertscore.stored_tokens import encode_token_matrices, pack_tokens, unpack_tokens
from cvmatch.stage1_prepare_documents.cv.step01_unwrap_input import adapt_cv
from cvmatch.stage1_prepare_documents.cv.step09_embed import embed_records
from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext

CV = {
    "full_name": "Trần Thị B",
    "email": "b@example.com",
    "summary": "Kỹ sư backend, chưa từng dùng Kubernetes",
    "skills": ["Java", "Docker", "C++"],
    "experiences": [
        {"title": "Senior Backend Engineer", "company": "Ngân hàng Số Một", "start": "2024-01", "end": None,
         "is_current": True,
         "description": ["Trực và xử lý sự cố cụm Kafka production cho hệ thống thanh toán",
                         "Hỗ trợ kiểm thử pipeline Kafka trước khi release",
                         "Chưa từng vận hành Kubernetes trên production"]},
        {"title": "Fullstack Developer", "company": "Công ty outsourcing ABC", "start": "2021-01", "end": "2023-12",
         "description": ["Xây dựng REST API bằng Spring Boot cho khách hàng Nhật"]},
        {"title": "Backend Developer", "company": "Công ty Y", "start": None, "end": None,
         "description": ["Phát triển dịch vụ đặt hàng bằng Java"]},
    ],
    "projects": [{"name": "Website cá nhân", "role": "Tác giả", "start": "2020-01", "end": "2020-06",
                  "description": ["Lập trình website bằng React và Node.js"], "kind": "personal"}],
}


@pytest.fixture(scope="module")
def context(kb_mini):
    return CvContext.create(load_settings(), kb_mini, hmac_key="k", ingest_ym="2026-12")


@pytest.fixture(scope="module")
def record(context):
    return build_cv_record(copy.deepcopy(CV), context)


def _bullet(record, start):
    return next(b for b in record.bullets if b.text_raw.startswith(start))


def test_span_labels(record):
    b = _bullet(record, "Trực và xử lý")
    assert b.span_id == "E0-b0" and not hasattr(b, "action") and not hasattr(b, "ownership")
    assert "S0021" in b.concepts                                   # Kafka
    b = _bullet(record, "Hỗ trợ kiểm thử")
    assert b.span_id == "E0-b1"
    assert _bullet(record, "Chưa từng").has_negation
    assert _bullet(record, "Lập trình website").span_id == "P0-b0"


def test_experience_tags(record):
    e0, e1 = record.experiences[0], record.experiences[1]
    assert "production" in e0.env_tags and e0.domain == "fintech"
    assert "outsourcing" in e1.env_tags
    proj = next(e for e in record.experiences if e.section == "project")
    assert "personal" in proj.env_tags


def test_skill_evidence(record):
    ev = {x.concept_id: x for x in record.skill_evidence}
    assert ev["S0021"].level == 1.0 and ev["S0021"].span_id == "E0-b0" and ev["S0021"].last_ym == "2026-12"
    assert ev["S0002"].level == 1.0                                # Spring Boot trong gach
    assert ev["S0019"].level == 0.6 and ev["S0019"].section == "skills"   # Docker chi liet ke
    assert "S0020" not in ev                                       # Kubernetes chi o gach / tom tat phu dinh


def test_role_fit(record):
    rf = {x.target_group: x for x in record.role_fit}
    # Backend: 2024-01..2026-11 = 35 thang (thang nap chua tron) + muc thieu ngay 6 thang; Fullstack ke Backend (0,6)
    assert rf["Backend"].relevant_months == pytest.approx(35 + 36 * 0.6 + 6)
    assert rf["Backend"].has_undated and rf["Backend"].last_relevant_ym == "2026-11"
    # nhom dich Fullstack: muc Fullstack 36 thang x 1,0 + Backend 35 thang x 0,6 + muc thieu ngay 6 x 0,6
    assert rf["Fullstack"].relevant_months == pytest.approx(36 + 35 * 0.6 + 6 * 0.6)
    # M12 D-2: thang lien quan khong trong so va tong thang di lam trong cua so (ti le pha hoa)
    assert rf["Backend"].raw_months == rf["Fullstack"].raw_months == 35 + 36 + 6
    assert rf["Backend"].work_months == 35 + 36 + 6
    assert record.meta.total_exp_months == 71 and record.meta.total_exp_dated is False


def test_timeline_overlap_counts_once():
    items = [Period("2025-01", "2025-06"), Period("2025-04", "2025-09")]
    res = weighted_months(items, lambda p: p, lambda p: 1.0, reference_month="2026-12")
    assert res.months == 9 and res.last_full_ym == "2025-09"


def test_timeline_window_and_weights():
    items = [(Period("2010-01", "2026-11"), 0.6), (Period("2026-01", "2026-06"), 1.0)]
    res = weighted_months(items, lambda x: x[0], lambda x: x[1], reference_month="2026-12", window_months=120)
    assert res.months == pytest.approx(114 * 0.6 + 6 * 1.0)


def test_role_rel_adjacency(kb_mini):
    rel = RoleGroupRelatedness(kb_mini)
    assert rel("Backend", "Backend") == 1.0 and rel("Backend", "Fullstack") == 0.6
    assert rel("DevOps", "Security") == 0.6 and rel("Backend", "DevOps") == 0.0     # m = 0,4 < 0,5


def test_text_search_symbols(record):
    work, skills = record.text_search
    assert "kafka" in work and "spring boot" in work
    assert "cplusplus" in skills and "c++" not in skills


def test_embed_text_layout(record):
    t = record.embed_text
    assert t.splitlines()[0] == "Senior Backend Engineer (2024-01 – hiện tại)"
    assert t.index("Fullstack Developer") < t.index("Dự án: Website cá nhân") < t.index("Kỹ năng:")
    assert "Trần" not in t and "b@example.com" not in t and "Kubernetes" not in t.split("Kỹ năng:")[1]


def test_span_tokens_written(record, context):
    r = copy.deepcopy(record)
    embed_records([r], FakeEncoder(), settings=context.settings, matcher=context.matcher)
    keys = {t.span_key for t in r.span_tokens}
    assert {b.span_id for b in r.bullets} <= keys
    assert {"title:E0", "title:E1", "title:E2"} <= keys
    assert r.token_model_rev.startswith("fake@0/L24/512/")
    t = next(x for x in r.span_tokens if x.span_key == "E0-b0")
    emb = unpack_tokens(t.n_tokens, t.tokens_json, t.emb)
    assert emb.emb.shape == (t.n_tokens, 1024)
    assert np.allclose(np.linalg.norm(emb.emb, axis=1), 1.0, atol=1e-2)


def test_long_span_split_into_parts():
    enc = FakeEncoder()
    long = ". ".join(f"Câu số {i} " + "từ " * 60 for i in range(12)) + "."
    out = encode_token_matrices(enc, [("E0-b0", long), ("E0-b1", "ngắn")], layer=24, max_tokens=512)
    parts = [x for x in out if x.key == "E0-b0"]
    assert len(parts) == 12 and [p.part for p in parts] == list(range(12))
    p3 = parts[3]
    a, b = p3.emb.offsets[0]
    assert long[a:b] == p3.emb.tokens[0]          # offset doi ve van ban day du


def test_pack_roundtrip():
    e = FakeEncoder().token_embeddings(["Vận hành Kafka"])[0]
    n, toks, blob = pack_tokens(e)
    back = unpack_tokens(n, toks, blob)
    assert back.tokens == e.tokens and back.offsets == e.offsets
    assert np.abs(back.emb - e.emb).max() < 1e-3


# --------------------------------------------------------------------------- adapter reranking-dataset

BULK = {"id": "bulk03-cv-x-01", "kind": "cv", "language": "vi", "sections": {
    "title": "Kỹ sư Backend", "summary": "Tóm tắt.",
    "e01": "Kỹ sư Backend | 2024-03 – present | Công ty fintech quy mô vừa",
    "e01b01": "Vận hành cụm Kafka production.", "e01b02": "Viết API bằng Java.",
    "e02": "Đồ án tốt nghiệp — Hệ thống đặt vé | 2023-01 – 2023-06 | Phòng lab trường",
    "e02b01": "Xây dựng ứng dụng đặt vé bằng React.",
    "skills": "Java, Kafka, React"}}
DEV = {"id": "cv-abc", "language": "en", "sections": {
    "summary": "S.", "skills": "Java, Spring Boot.",
    "experience": "Backend Software Engineer, Northstar Commerce (2024–Present): Owned the checkout API. "
                  "Java Developer, Acme Corp (Jan 2022 – Dec 2023): Built reporting endpoints."}}


def test_adapter_bulk():
    cv = adapt_cv(copy.deepcopy(BULK))
    assert cv["source_id"] == "bulk03-cv-x-01" and cv["skills"] == ["Java", "Kafka", "React"]
    (e,), (p,) = cv["experiences"], cv["projects"]
    assert (e["title"], e["start"], e["end"], e.get("is_current")) == ("Kỹ sư Backend", "2024-03", None, True)
    assert e["company"] == "Công ty fintech quy mô vừa" and len(e["description"]) == 2
    assert p["role"].startswith("Đồ án") and p["end"] == "2023-06"


def test_adapter_dev01():
    cv = adapt_cv(copy.deepcopy(DEV))
    a, b = cv["experiences"]
    assert (a["title"], a["company"], a["start"], a.get("is_current")) == \
        ("Backend Software Engineer", "Northstar Commerce", "2024", True)
    assert (b["start"], b["end"], b["description"]) == ("2022-01", "2023-12", "Built reporting endpoints.")


def test_dataset_cv_builds(context):
    r = build_cv_record(copy.deepcopy(BULK), context)
    assert r.raw_json["source_id"] == "bulk03-cv-x-01"
    assert [b.span_id for b in r.bullets] == ["E0-b0", "E0-b1", "P0-b0"]
    assert _bullet(r, "Vận hành cụm Kafka").span_id == "E0-b0"
