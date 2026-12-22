"""S09: truong / GPA / ngoai ngu tu Luong A, B den Rerank va Explain tren Postgres that (FakeEncoder + KB mini).

Hai CV giong het nhau tru truong, GPA, ngoai ngu. JD "ưu tiên Bách khoa, GPA >= 3.0/4, TOEIC 550" -> CV Bach khoa,
GPA 3,2, IELTS 6.0 phai dung tren va C4 = 1 (IELTS 6.0 dat yeu cau TOEIC 550 khi quy doi CEFR).
"""

import copy
from pathlib import Path

import pytest

from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.knowledge_base.database_store import import_snapshot

pytestmark = pytest.mark.db
FIX = Path(__file__).resolve().parents[1] / "fixtures"


def _cv(email, school, gpa, note):
    return {"full_name": email.split("@")[0], "email": email, "location": "TP.HCM",
            "skills": ["Java", "Spring Boot", "PostgreSQL"],
            "experiences": [{"title": "Java Developer", "start": "2021-01", "is_current": True,
                             "description": ["Thiết kế và phát triển REST API cho hệ thống thanh toán bằng Spring Boot",
                                             "Tối ưu truy vấn PostgreSQL cho báo cáo doanh thu"]}],
            "education": [{"school": school, "major": "Khoa học máy tính", "start": "2016", "end": "2020", "gpa": gpa}],
            "languages": [{"language": "Tiếng Anh", "note": note}]}


JD = {"jd_id": "CRED-1", "title": "Java Developer", "location": "TP.HCM", "min_years": 2,
      "skills": [{"name": "Java", "required": True}, {"name": "PostgreSQL", "required": True}],
      "requirements": ["Ưu tiên ứng viên tốt nghiệp các trường Bách Khoa", "GPA từ 3.0/4 trở lên",
                       "Tiếng Anh: TOEIC 550 trở lên"],
      "responsibilities": ["Thiết kế và phát triển REST API cho hệ thống thanh toán",
                           "Tối ưu hiệu năng truy vấn cơ sở dữ liệu PostgreSQL"]}
JD_PLAIN = {**JD, "jd_id": "CRED-0", "requirements": ["Có kinh nghiệm làm việc nhóm"]}


@pytest.fixture()
def svc(fresh_db_url):
    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        version = import_snapshot(db_connection, FIX / "kb_mini")
    settings, enc = config_and_encoder(fake=True, overrides={"ontology_version": version})
    with MatchingService(settings, url=fresh_db_url, encoder=enc, hmac_key="k") as s:
        s.ingest_cvs([("bk.json", _cv("bk@example.com", "Đại học Bách khoa Hà Nội", "3.2/4", "IELTS 6.0")),
                      ("x.json", _cv("x@example.com", "Đại học Kinh tế Quốc dân", "2.6/4", "TOEIC 400"))])
        assert s.ingest_jd(copy.deepcopy(JD)).status == "ok"
        assert s.ingest_jd(copy.deepcopy(JD_PLAIN)).status == "ok"
        yield s


def _ids(svc):
    with svc.connect() as db_connection:
        rows = db_connection.execute("SELECT c.cv_id::text AS id, e.school_tags FROM cv c JOIN cv_education e USING (cv_id)"
                            " WHERE c.is_latest").fetchall()
    return {("bk" if "hust" in (r["school_tags"] or []) else "x"): r["id"] for r in rows}


def test_stored_without_school_name(svc):
    with svc.connect() as db_connection:
        edu = db_connection.execute("SELECT school_tags, gpa, gpa_scale FROM cv_education ORDER BY gpa DESC").fetchall()
        langs = db_connection.execute("SELECT lang, test, score, text FROM cv_language ORDER BY score").fetchall()
        anon = db_connection.execute("SELECT anon_json FROM cv").fetchall()
        meta = db_connection.execute("SELECT school_tags, gpa_min, lang_req FROM jd_meta WHERE jd_id = 'CRED-1'").fetchone()
    assert [r["school_tags"] for r in edu] == [["hust", "bach_khoa"], []]
    assert [round(r["gpa"], 3) for r in edu] == [0.8, 0.65]
    assert [(r["test"], r["text"]) for r in langs] == [("ielts", "IELTS 6.0"), ("toeic", "TOEIC 400")]
    assert all("school" not in e for r in anon for e in r["anon_json"]["education"])
    assert meta["school_tags"] == ["bach_khoa"] and meta["gpa_min"] == pytest.approx(0.75)
    assert meta["lang_req"] == [{"lang": "en", "cefr": 3.0, "text": "TOEIC 550"}]
