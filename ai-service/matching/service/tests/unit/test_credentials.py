"""S09: truong (C2), GPA (C3), ngoai ngu (C4) - doc tu CV / JD, feature, diem, loi giai thich. Khong DB, khong GPU."""

import pytest

from cvmatch.core.config import DEFAULT_CONFIG_DIR, load_config
from cvmatch.core.contracts import CredentialFacts, Features, FinalItem, LanguageFact
from cvmatch.core.text.credentials import (
    LanguageTests, SchoolCatalog, cv_language_scores, format_gpa, gpa_requirement, language_requirements, parse_gpa,
)
from cvmatch.explain.service import TemplateExplainer
from cvmatch.ingest.cv.pipeline import build_cv_record
from cvmatch.ingest.cv.record import CvContext
from cvmatch.ingest.jd.pipeline import build_jd_record
from cvmatch.rerank.features.credentials import CvLang, EduCred, c2_school, c3_gpa, c4_language, credential_facts
from cvmatch.rerank.scoring import Scored, finalize

PAT = DEFAULT_CONFIG_DIR / "patterns"


@pytest.fixture(scope="module")
def schools():
    return SchoolCatalog.from_file(PAT / "schools.yaml")


@pytest.fixture(scope="module")
def tests_():
    return LanguageTests.from_file(PAT / "language_tests.yaml")


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def ctx(cfg, kb_mini):
    return CvContext.create(cfg, kb_mini, hmac_key="k", ingest_ym="2026-11")


# --------------------------------------------------------------------------- truong


@pytest.mark.parametrize("text, tags", [
    ("Đại học Bách khoa Hà Nội", ["hust", "bach_khoa"]),
    ("Hanoi University of Science and Technology", ["hust", "bach_khoa"]),
    ("Trường ĐH Bách Khoa", ["bach_khoa"]),                       # khong noi ro co so -> chi nhom
    ("ĐH Bách khoa TP.HCM", ["hcmut", "bach_khoa", "dhqg_hcm"]),
    ("Ho Chi Minh City University of Technology and Education", ["hcmute"]),   # khong nham voi hcmut
    ("Dai hoc Bach khoa Ha Noi", ["hust", "bach_khoa"]),           # CV go khong dau
    ("Đại học Kinh tế Quốc dân", []),
    ("Tốt nghiệp đại học công nghệ thông tin", []),                # nganh, khong phai truong
])
def test_school_tags(schools, text, tags):
    assert schools.tags(text) == tags


def test_school_alias_not_major_or_skill(schools):
    """Ten nganh / linh vuc / ky nang khong bi doc thanh truong."""
    for text in ["Kinh nghiệm trong lĩnh vực bưu chính viễn thông", "Hiểu biết kỹ thuật mật mã",
                 "Tốt nghiệp chuyên ngành Khoa học tự nhiên"]:
        assert schools.tags(text) == [], text
    assert schools.tags("University of Engineering and Technology, VNU") == ["uet", "dhqg_hn"]
    assert schools.tags("Trường Đại học Khoa học Tự nhiên - ĐHQG HCM")[0] == "hcmus"


def test_jd_school_side_does_not_expand_groups(schools):
    """JD ghi ten TRUONG -> chi truong do; CV Bach khoa TP.HCM khong dat yeu cau 'Bách khoa Hà Nội'."""
    jd = schools.tags("Ưu tiên tốt nghiệp ĐH Bách khoa Hà Nội", expand_groups=False)
    assert jd == ["hust"]
    hcmut = EduCred(schools.tags("Đại học Bách khoa TP.HCM"), None, None)
    assert c2_school([hcmut], jd, load_config().rerank.c2) == (0.0, None)
    assert c2_school([hcmut], schools.tags("Ưu tiên Bách khoa", expand_groups=False),
                     load_config().rerank.c2) == (1.0, None)


# --------------------------------------------------------------------------- GPA


@pytest.mark.parametrize("raw, out", [
    ("3.2/4", (0.8, 4.0)), ("8,5", (0.85, 10.0)), (3.6, (0.9, 4.0)), ("85/100", (0.85, 100.0)),
    ("7.5 trên 10", (0.7125, 10.0)),            # thang 10 doi theo moc xep loai: 7,5 -> 2,85/4
    ("8/10", (0.8, 10.0)), ("7/10", (0.625, 10.0)), ("9/10", (0.9, 10.0)),   # Gioi = 3,2 · Kha = 2,5 · XS = 3,6
    (None, None), ("giỏi", (0.8, 0.0)), ("Very good", (0.8, 0.0)), ("Trung bình khá", (0.5625, 0.0)), ("5/4", None),
])
def test_parse_gpa(raw, out):
    assert parse_gpa(raw) == out


def test_gpa_ten_scale_follows_grade_bands():
    """6,5/10 (TB kha) khong con dat yeu cau 'Kha' 2,5/4 nhu khi chia tuyen tinh."""
    assert parse_gpa("6.5/10")[0] < parse_gpa("2.5/4")[0] <= parse_gpa("7.0/10")[0]


def test_gpa_requirement_and_format():
    assert gpa_requirement("GPA từ 3.0/4 trở lên") == (0.75, 4.0)
    assert gpa_requirement("Điểm trung bình tích lũy >= 7.0") == (0.625, 10.0)
    assert gpa_requirement("Tốt nghiệp loại Khá trở lên") == (0.625, 0.0)
    assert gpa_requirement("Có 3 năm kinh nghiệm Java") is None
    assert gpa_requirement("Tiếng Anh khá, giao tiếp tốt") is None        # "khá" khong co "loại" / "bằng"
    assert format_gpa(0.8, 4.0) == "3,2/4" and format_gpa(0.85, 10.0) == "8,5/10"
    assert format_gpa(0.7125, 10.0) == "7,5/10" and format_gpa(0.625, 0.0) == "loại Khá"


# --------------------------------------------------------------------------- ngoai ngu


def test_language_scores_share_cefr_scale(tests_):
    toeic = tests_.scores("TOEIC 550+")[0]
    ielts = tests_.scores("IELTS 6.0")[0]
    assert (toeic.lang, toeic.cefr) == ("en", 3.0)                 # B1
    assert ielts.lang == "en" and ielts.cefr == pytest.approx(4.333, abs=1e-3)   # giua B2 va C1
    assert ielts.cefr >= toeic.cefr                                # IELTS 6.0 dat yeu cau TOEIC 550
    assert tests_.scores("ielts 6.5")[0].score == 6.5              # giu dau thap phan
    assert tests_.scores("Tiếng Nhật N2")[0].text == "JLPT N2"
    assert tests_.scores("Tiếng Anh tương đương B2")[0].cefr == 4.0
    assert tests_.scores("IELTS 2020") == [] and tests_.scores("Tiếng Anh giao tiếp tốt") == []
    assert [s.text for s in tests_.scores("TOEIC 2023: 750")] == ["TOEIC 750"]      # nam truoc diem -> bo nam
    assert [s.text for s in tests_.scores("IELTS (2022) 7.0")] == ["IELTS 7.0"]


@pytest.mark.parametrize("line, alt", [
    ("Tiếng Anh TOEIC 600 hoặc tiếng Nhật N3", True),
    ("Tiếng Anh hoặc tiếng Nhật (TOEIC 600 / N3)", True),
    ("TOEIC 550 hoặc IELTS 5.0, tiếng Nhật N3 là lợi thế", False),       # "hoặc" giua hai ky thi tieng Anh
    ("TOEIC 600; tiếng Nhật N3 hoặc tương đương", False),
])
def test_language_requirements_alternatives_across_languages(tests_, line, alt):
    req = language_requirements([line], tests_)
    assert {r["lang"] for r in req} == {"en", "ja"}
    assert all(("alt" in r) == alt for r in req)


def test_language_requirements_take_easiest_alternative(tests_):
    req = language_requirements(["Tiếng Anh: TOEIC từ 550 trở lên hoặc IELTS 5.0", "Tiếng Nhật N3 là lợi thế"], tests_)
    assert req == [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}, {"lang": "ja", "cefr": 3.0, "text": "JLPT N3"}]


def test_cv_language_scores(tests_):
    cv = {"languages": [{"language": "Tiếng Anh", "note": "IELTS 6.0"}, {"language": "English", "note": "B2"}],
          "certificates": ["TOEIC 750", "AWS Certified Developer"]}
    assert [s.text for s in cv_language_scores(cv, tests_)] == ["IELTS 6.0", "B2", "TOEIC 750"]


# --------------------------------------------------------------------------- Luong A / B


def _cv(school="Đại học Bách khoa Hà Nội", gpa="3.2/4", note="IELTS 6.0"):
    return {"personal_info": {"email": "a@example.test"},
            "education": [{"school": school, "major": "Khoa học máy tính", "start_year": "2015", "end_year": "2019",
                           "gpa": gpa}],
            "languages": [{"language": "Tiếng Anh", "note": note}] if note else [], "skills": ["Java"]}


def test_cv_ingest_keeps_tags_not_school_name(ctx):
    rec = build_cv_record(_cv(), ctx)
    e = rec.education[0]
    assert e.school_tags == ["hust", "bach_khoa"] and (e.gpa, e.gpa_scale) == (0.8, 4.0)
    assert [(x.lang, x.test, x.text) for x in rec.languages] == [("en", "ielts", "IELTS 6.0")]
    assert "school" not in rec.anon_json["education"][0] and "gpa" not in rec.anon_json["education"][0]
    no_school = build_cv_record(_cv(school=None, gpa=None, note=None), ctx)
    assert no_school.education[0].school_tags is None and no_school.education[0].gpa is None
    assert no_school.languages == []


def test_cv_ingest_old_prep_reads_nothing(cfg, kb_mini):
    old = CvContext.create(load_config(overrides={"prep": {"patterns": {"schools": None, "language_tests": None}}}),
                           kb_mini, hmac_key="k", ingest_ym="2026-11")
    rec = build_cv_record(_cv(), old)
    assert rec.education[0].school_tags is None and rec.languages == []


def _jd(reqs, **kw):
    return {"jd_id": "J1", "title": "Java Developer", "skills": [{"name": "Java", "required": True}],
            "responsibilities": ["Phát triển REST API bằng Spring Boot cho hệ thống thanh toán"],
            "requirements": reqs, **kw}


def test_jd_reads_requirements(ctx):
    m = build_jd_record(_jd(["Ưu tiên ứng viên tốt nghiệp các trường Bách Khoa", "GPA từ 3.0/4 trở lên",
                             "Tiếng Anh: TOEIC 550 trở lên"]), ctx).meta
    assert m.school_tags == ["bach_khoa"] and (m.gpa_min, m.gpa_min_scale) == (0.75, 4.0)
    assert m.lang_req == [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}]
    none = build_jd_record(_jd(["Có 2 năm kinh nghiệm Java"]), ctx).meta
    assert none.school_tags is None and none.gpa_min is None and none.lang_req is None


def test_jd_explicit_fields_win(ctx):
    m = build_jd_record(_jd(["Ưu tiên Bách khoa"], school_required=["hust", "Đại học FPT"], gpa_min="7/10",
                            language_required="IELTS 6.5"), ctx).meta
    assert m.school_tags == ["hust", "fpt"] and m.gpa_min == 0.625
    assert m.lang_req[0]["text"] == "IELTS 6.5"


def test_jd_school_needs_context_and_grade_requirement(ctx):
    m = build_jd_record(_jd(["Có kinh nghiệm trong lĩnh vực bưu chính viễn thông",
                             "Tốt nghiệp loại Khá trở lên"]), ctx).meta
    assert m.school_tags is None and (m.gpa_min, m.gpa_min_scale) == (0.625, 0.0)


def test_cv_grade_from_education_text(ctx):
    cv = _cv(gpa=None)
    cv["education"][0]["description"] = "Tốt nghiệp loại Giỏi"
    e = build_cv_record(cv, ctx).education[0]
    assert (e.gpa, e.gpa_scale) == (0.8, 0.0)


# --------------------------------------------------------------------------- feature


HUST = EduCred(["hust", "bach_khoa"], 0.8, 4.0)
OTHER = EduCred([], 0.65, 4.0)
UNKNOWN = EduCred(None, None, None)
IELTS6 = CvLang("en", 4.3333, "IELTS 6.0")


def test_c2_school(cfg):
    c = cfg.rerank.c2
    assert c2_school([HUST], ["bach_khoa"], c) == (1.0, None)
    assert c2_school([OTHER], ["bach_khoa"], c) == (0.0, None)
    assert c2_school([UNKNOWN], ["bach_khoa"], c) == (None, "cv_side")
    assert c2_school([HUST], None, c) == (None, "jd_side")


def test_c3_gpa(cfg):
    c = cfg.rerank.c3
    assert c3_gpa([HUST], 0.75, c) == (1.0, None)
    v, _ = c3_gpa([OTHER], 0.75, c)                     # 2,6/4 so voi 3,0/4: thieu 0,1 / 0,125
    assert v == pytest.approx(0.2)
    assert c3_gpa([UNKNOWN], 0.75, c) == (None, "cv_side") and c3_gpa([HUST], None, c) == (None, "jd_side")


def test_c4_toeic_requirement_met_by_ielts(cfg):
    c = cfg.rerank.c4
    req = [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}]
    assert c4_language([IELTS6], req, c) == (1.0, None)
    v, _ = c4_language([CvLang("en", 2.5, "TOEIC 400")], req, c)
    assert v == pytest.approx(0.5)
    two = req + [{"lang": "ja", "cefr": 3.0, "text": "JLPT N3"}]
    # co tieng Anh, khong ghi tieng Nhat -> tieng Nhat = lang_missing (0,3), khong phai 0
    assert c4_language([IELTS6], two, c) == (pytest.approx((1.0 + c.lang_missing) / 2), None)
    assert c4_language([], req, c) == (None, "cv_side") and c4_language([IELTS6], None, c) == (None, "jd_side")


def test_c4_other_language_not_worse_than_nothing(cfg):
    """CV chi co JLPT N2, JD can TOEIC 550 -> bang CV khong ghi ngoai ngu nao (gia tri dien thieu)."""
    req = [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}]
    v, _ = c4_language([CvLang("ja", 4.0, "JLPT N2")], req, cfg.rerank.c4)
    assert v == cfg.rerank.missing.cv_side_fixed["C4"]


def test_c4_alternatives_across_languages(cfg, schools, tests_):
    """'TOEIC 600 hoặc tiếng Nhật N3': dat mot trong hai la du."""
    req = [{"lang": "en", "cefr": 3.2, "text": "TOEIC 600", "alt": 0}, {"lang": "ja", "cefr": 3.0, "text": "JLPT N3", "alt": 0}]
    assert c4_language([IELTS6], req, cfg.rerank.c4) == (1.0, None)
    f = credential_facts([], [IELTS6], {"lang_req": req}, schools.name, tests_.name)
    assert f.languages == [LanguageFact(lang="en", lang_name="Tiếng Anh", required="TOEIC 600 hoặc JLPT N3",
                                        cv="IELTS 6.0", met=True)]
    g = credential_facts([], [], {"lang_req": req}, schools.name, tests_.name)
    assert g.languages[0].lang_name == "Tiếng Anh / Tiếng Nhật" and not g.languages[0].met


def test_jd_without_requirements_scores_like_rr12(cfg):
    """JD khong nhac truong / GPA / ngoai ngu -> C2-C4 bi bo -> cung diem nhu rr-1.2."""
    rr12 = load_config(overrides={"rerank": {"features_enabled": ["A1", "B4", "B1", "B2"]}}).rerank
    raw = dict(A1=0.8, B4=0.6, B1=1.0, B2=0.5)
    miss = {"C2": "jd_side", "C3": "jd_side", "C4": "jd_side"}
    a, b = Scored("cv", dict(raw), dict(miss)), Scored("cv", dict(raw), {})
    finalize([a], cfg.rerank)
    finalize([b], rr12)
    assert a.score == b.score and a.s_raw == pytest.approx(b.s_raw)


def test_school_requirement_ranks_matching_school_higher(cfg):
    raw = dict(A1=0.8, B4=0.6, B1=1.0, B2=0.5)
    jd = {"C3": "jd_side", "C4": "jd_side"}
    bk = Scored("cv-bk", {**raw, "C2": 1.0}, dict(jd))
    other = Scored("cv-x", {**raw, "C2": 0.0}, dict(jd))
    ordered = finalize([other, bk], cfg.rerank)
    assert [r.item_id for r in ordered] == ["cv-bk", "cv-x"] and bk.score - other.score >= 7
    missing_school = Scored("cv-none", dict(raw), {**jd, "C2": "cv_side"})
    finalize([missing_school], cfg.rerank)
    assert missing_school.score == other.score and "low_data_quality" not in missing_school.flags


# --------------------------------------------------------------------------- Explain


def _facts(schools, tests_, edus, langs):
    jd_meta = {"school_tags": ["bach_khoa"], "gpa_min": 0.75, "gpa_min_scale": 4.0,
               "lang_req": [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}]}
    return credential_facts(edus, langs, jd_meta, schools.name, tests_.name)


def test_credential_facts(schools, tests_):
    f = _facts(schools, tests_, [HUST], [IELTS6])
    assert f.school_required == ["các trường Bách khoa"] and f.school_cv == "Đại học Bách khoa Hà Nội" and f.school_met
    assert (f.gpa_min, f.gpa_cv, f.gpa_met) == ("3/4", "3,2/4", True)
    assert f.languages == [LanguageFact(lang="en", lang_name="Tiếng Anh", required="TOEIC 550", cv="IELTS 6.0",
                                        met=True)]
    g = _facts(schools, tests_, [UNKNOWN], [])
    assert g.school_met is None and g.gpa_cv is None and g.languages[0].cv is None and not g.languages[0].met


def _item(cf: CredentialFacts) -> FinalItem:
    return FinalItem(cv_id="cv-1", rank=1, score=70, score_raw=0.7, gate_cap=100, cap_applied=False,
                     features=Features(A1=0.8, C2=1.0, C3=1.0, C4=1.0), credential_facts=cf)


@pytest.mark.parametrize("audience", ["hr", "candidate"])
def test_explain_shows_credentials(schools, tests_, kb_mini, audience):
    """explain() tu chay EX4 (tu cam, chu so trong mau, ky nang bia) - loi thi raise."""
    ex = TemplateExplainer(load_config(), kb_mini, audience=audience)
    met = ex.explain(_item(_facts(schools, tests_, [HUST], [IELTS6])))["text"]
    assert "IELTS 6.0" in met and "TOEIC 550" in met and "CEFR" in met and "3,2/4" in met
    assert "Đại học Bách khoa Hà Nội" in met
    gap = ex.explain(_item(_facts(schools, tests_, [OTHER], [CvLang("en", 2.5, "TOEIC 400")])))["text"]
    assert "TOEIC 550" in gap and "các trường Bách khoa" in gap and "3/4" in gap
    none = ex.explain(_item(CredentialFacts()))["text"]
    assert "CEFR" not in none and "GPA" not in none
