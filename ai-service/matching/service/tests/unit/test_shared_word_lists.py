"""Matching v2: cau hinh `v2` va tu dien dong tu dau cau (tach trach nhiem JD) / boi canh / mien / ky hieu."""

import pytest

from cvmatch.shared.settings import load_settings
from cvmatch.shared.text_tools.word_lists import LexiconsV2


@pytest.fixture(scope="module")
def settings():
    return load_settings()


@pytest.fixture(scope="module")
def lex(settings):
    return LexiconsV2.from_config(settings)


def test_v2_config_loaded(settings):
    r, rr = settings.retrieve, settings.rerank
    assert r.version == "retrieve-2.1" and rr.version == "rr-4.0"
    assert (r.modes.sourcing.K, r.modes.sourcing.L) == (200, 200)
    assert r.modes.applicant.bypass_max == 300
    assert r.fusion.k == 60 and r.fusion.weights == (1.0, 1.0, 1.0)
    assert r.semantic.hnsw.ef_search == 400
    assert rr.bertscore.thresholds.tau_lo < rr.bertscore.thresholds.tau_hi
    assert not hasattr(rr.responsibility, "ownership")
    assert (rr.bands.high, rr.bands.mid) == (70, 40)


@pytest.mark.parametrize("text,expected", [
    ("Trực và xử lý sự cố cụm Kafka production", "OPERATE"),
    ("Kiểm thử pipeline Kafka trước khi release", "TEST"),
    ("Thiết kế và xây dựng REST API cho hệ thống thanh toán", "DESIGN"),
    ("Xây dựng luồng đồng bộ dữ liệu theo sự kiện", "BUILD"),
    ("Hỗ trợ đội vận hành theo dõi DAG", "OPERATE"),      # M02: SUPPORT chi bo nghia khi co lop khac
    ("Hỗ trợ kiểm thử pipeline Kafka trước khi release", "TEST"),
    ("Tham gia các buổi họp sprint với khách hàng", "SUPPORT"),
    ("Dẫn dắt nhóm 5 kỹ sư backend", "LEAD"),
    ("Built and monitored streaming jobs for order events", "BUILD"),
    ("Monitored Airflow DAGs and handled incidents", "OPERATE"),
    ("Kafka, Spring Boot, PostgreSQL", "none"),
    ("Truc va xu ly su co cum Kafka", "OPERATE"),          # CV go khong dau
    ("Chủ trì rà soát API hàng tuần với nhóm backend", "LEAD"),
    ("Facilitated sprint planning with four engineering teams", "LEAD"),
    ("Draft clear functional specifications for the billing workflow", "DESIGN"),
    ("Cấu hình GitHub Actions để đóng gói dịch vụ", "BUILD"),
    ("Experience integrating payment gateways with internal tools", "BUILD"),
    ("Automating nightly exports with Python", "BUILD"),
    ("Quan ly may chu Linux va sao luu dinh ky", "OPERATE"),
    ("Experience debugging intermittent production timeouts", "OPERATE"),
    ("Kiểm tra tính nhất quán của bản ghi giữa hai kho", "TEST"),
    ("Partner with QA to verify payload fixtures", "TEST"),
    ("Tổng hợp dữ liệu bán hàng theo quý", "ANALYZE"),
    ("Audited data access logs across three teams", "ANALYZE"),
    ("Collaborated with backend engineers during sprint reviews", "SUPPORT"),
    ("Kinh nghiệm quản lý", "none"),
    ("Observe design reviews led by the frontend team", "SUPPORT"),
    ("Xem kết quả thử nghiệm tải của hệ thống", "SUPPORT"),
    ("Theo dõi quá trình triển khai của nhóm hạ tầng", "SUPPORT"),
    ("Theo dõi hệ thống cảnh báo và xử lý sự cố", "OPERATE"),
    ("Reviewed incident logs to identify recurring faults", "ANALYZE"),
    ("Author reusable infrastructure modules", "BUILD"),
    ("Track expiring certificates for internal services", "OPERATE"),
    ("Track record of turning ambiguous questions into scoped deliverables", "none"),
    ("Viet kich ban kiem thu cho API", "TEST"),
])
def test_action_classify(lex, text, expected):
    assert lex.action.classify(text) == expected


def test_env_and_domain(lex):
    assert "production" in lex.env.find("Vận hành hệ thống trên môi trường production cho ngân hàng")
    assert "enterprise" in lex.env.find("Vận hành hệ thống trên môi trường production cho ngân hàng")
    assert lex.domains.find("Xây dựng cổng thanh toán cho ví điện tử")[0] == "fintech"
    assert lex.domains.is_adjacent("fintech", "insurance")
    assert not lex.domains.is_adjacent("fintech", "gaming")


@pytest.mark.parametrize("text,expected", [
    ("Phát triển C++ / .NET và Node.js, CI/CD", "phát triển cplusplus / dotnet và nodejs, cicd"),
    ("ASP.NET Core", "aspdotnet core"),
    ("C# và F#", "csharp và fsharp"),
    ("JavaScript", "javascript"),
])
def test_tech_symbols(lex, text, expected):
    assert lex.symbols.apply(text) == expected
