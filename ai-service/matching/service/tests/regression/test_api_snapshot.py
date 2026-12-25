"""Kiểm tra hồi quy: toàn bộ đầu ra HTTP API phải giống hệt ảnh chụp đã lưu.

Test này chạy đủ luồng như backend gọi thật: nạp CV, nạp JD, xem tiêu chí JD, tìm và xếp hạng ứng viên
cho JD, tìm việc phù hợp cho CV, xem trước CV tạm, và lấy lời giải thích cho cả HR lẫn ứng viên.
Dùng encoder giả (không cần GPU) và knowledge base thu nhỏ nên kết quả luôn như nhau giữa các lần chạy.

Khi nào dùng:
- Sửa code mà KHÔNG muốn đổi kết quả (đổi tên, chuyển file, tách hàm): chạy test, phải xanh.
- Cố ý đổi kết quả (sửa thuật toán, đổi ngưỡng): chạy lại với biến môi trường
  `CVMATCH_UPDATE_SNAPSHOT=1` để ghi ảnh chụp mới, rồi xem diff của file JSON trước khi commit.

Cần PostgreSQL (giống các test trong tests/integration).
"""

import json
import os
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cvmatch.web_api.app import create_app
from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
from cvmatch.shared.database import connect, migrate
from cvmatch.shared.knowledge_base.database_store import import_snapshot

pytestmark = pytest.mark.db

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SNAPSHOT_FILE = Path(__file__).resolve().parent / "snapshots" / "api_outputs.json"
REFERENCE_MONTH = "2026-11"

# Các trường thay đổi mỗi lần chạy (mã lượt chạy, thời gian đo), thay bằng chữ cố định trước khi so.
VOLATILE_KEYS = {"cache_key", "run_id", "retrieve_run_id", "job_id", "timings", "created_at", "finished_at", "started_at",
                 "elapsed_ms", "elapsed_s", "latency_ms"}
UUID_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

# JD giống cách HireLens gửi thật: có đoạn "Mô tả công việc" riêng và yêu cầu tiếng Việt.
HIRELENS_STYLE_JD = {
    "jd_id": "E2E-HIRELENS",
    "title": "Fresher Java Backend Developer",
    "location": "Hà Nội",
    "description": "Tham gia phát triển hệ thống thương mại điện tử cùng đội ngũ có mentor giàu kinh nghiệm.",
    "skills": [{"name": "Java", "required": True, "importance": "core"},
               {"name": "Spring Boot", "required": True},
               {"name": "MySQL", "required": False}],
    "requirements": ["Tốt nghiệp đại học chuyên ngành Công nghệ thông tin",
                     "Có dự án cá nhân hoặc đồ án backend là lợi thế"],
    "responsibilities": ["Xây dựng REST API bằng Spring Boot",
                         "Thiết kế truy vấn cơ sở dữ liệu hiệu quả"],
    "status": "open",
}


def _load_all(folder: Path) -> list[dict]:
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.json"))]


def _stabilize(value, uuid_names: dict[str, str]):
    """Đổi đầu ra API thành dạng so được giữa các lần chạy.

    - Bỏ giá trị của các trường thay đổi mỗi lần (VOLATILE_KEYS).
    - Mã UUID đổi thành tên dễ đọc: mã CV thành "cv:<tên file fixture>", mã khác thành "<id-1>", "<id-2>"...
    - Số thực làm tròn 9 chữ số để tránh khác biệt vô nghĩa ở chữ số cuối.
    - Danh sách chỉ gồm chữ (vd tên kỹ năng) được sắp xếp: code dựng chúng từ `set` của Python, thứ tự đổi
      theo từng lần chạy.
    - Danh sách kết quả xếp hạng: các CV bằng điểm hiển thị được xếp theo mã UUID ngẫu nhiên, nên thứ tự
      giữa chúng không cố định. Giữ riêng "dáng" bảng xếp hạng (điểm, nhóm, bị chặn theo đúng thứ tự trả
      về) để vẫn bắt được lỗi sắp xếp, còn từng dòng thì sắp theo (điểm, tên) và bỏ cột rank.
    """
    if isinstance(value, dict):
        return {key: ("<volatile>" if key in VOLATILE_KEYS else _stabilize(item, uuid_names))
                for key, item in value.items()}
    if isinstance(value, list):
        items = [_stabilize(item, uuid_names) for item in value]
        if items and all(isinstance(item, str) for item in items):
            return sorted(items)
        if items and all(isinstance(item, dict) and "rank" in item for item in items):
            shape = [[item.get("band"), item.get("gated"), item.get("score")] for item in items]
            rows = sorted(({k: v for k, v in item.items() if k != "rank"} for item in items),
                          key=lambda row: (-(row.get("score") or 0), str(row.get("cv_id") or row.get("jd_id"))))
            return {"ranking_shape": shape, "rows": rows}
        return items
    if isinstance(value, float):
        return round(value, 9)
    if isinstance(value, str):
        return UUID_PATTERN.sub(lambda m: uuid_names.setdefault(m.group(0), f"<id-{len(uuid_names) + 1}>"), value)
    return value


@pytest.fixture()
def api_client(fresh_db_url):
    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        kb_version = import_snapshot(db_connection, FIXTURES / "kb_mini")
    settings, encoder = config_and_encoder(fake=True, overrides={"ontology_version": kb_version})
    with MatchingService(settings, url=fresh_db_url, encoder=encoder, hmac_key="snapshot-key") as services:
        with TestClient(create_app(services)) as client:
            yield client


def _collect_outputs(client, uuid_names: dict[str, str]) -> dict:
    """Gọi lần lượt các endpoint như backend, gom mọi câu trả lời vào một dict có thứ tự cố định."""
    outputs = {}

    cv_ids = []
    for cv_file in sorted((FIXTURES / "e2e" / "cv").glob("*.json")):
        response = client.post("/cv", json=json.loads(cv_file.read_text(encoding="utf-8")))
        outputs.setdefault("post_cv", []).append(response.json())
        cv_ids.append(response.json()["cv_id"])
        uuid_names[response.json()["cv_id"]] = f"cv:{cv_file.stem}"

    jds = _load_all(FIXTURES / "e2e" / "jd") + [HIRELENS_STYLE_JD]
    for jd in jds:
        outputs.setdefault("post_jd", []).append(client.post("/jd", json=jd).json())
        outputs.setdefault("jd_criteria", []).append(client.get(f"/jd/{jd['jd_id']}/criteria").json())

    for jd in jds:
        match = client.post(f"/match/jd/{jd['jd_id']}", json={"N": 100, "ref_ym": REFERENCE_MONTH}).json()
        explanations = [client.get(f"/match/{match['run_id']}/cv/{cv_id}/explain").json()
                        for cv_id in cv_ids[::3] if cv_id in {item["cv_id"] for item in match["items"]}]
        outputs.setdefault("match_jd", []).append({"jd_id": jd["jd_id"], "match": match,
                                                    "explanations": explanations})

    # Ứng viên chỉ nộp vào một nhóm CV cố định (đường "applicant", chấm toàn bộ nhóm).
    applicants = client.post("/match/jd/E2E-JAVA", json={"include_cv_ids": cv_ids[:8], "ref_ym": REFERENCE_MONTH})
    outputs["match_jd_applicants"] = applicants.json()

    for cv_id in cv_ids[:: max(1, len(cv_ids) // 6)]:
        match = client.post(f"/match/cv/{cv_id}", json={"ref_ym": REFERENCE_MONTH}).json()
        explanations = [client.get(f"/match/{match['run_id']}/jd/{item['jd_id']}/explain").json()
                        for item in match["items"]]
        outputs.setdefault("match_cv", []).append({"match": match, "explanations": explanations})

    preview_cv = _load_all(FIXTURES / "e2e" / "cv")[0] | {"email": "preview@example.com"}
    outputs["preview_cv"] = client.post("/match/cv:preview", json={"cv": preview_cv, "ref_ym": REFERENCE_MONTH}).json()
    return outputs


def test_api_outputs_unchanged(api_client):
    uuid_names = {}
    outputs = _collect_outputs(api_client, uuid_names)
    actual = _stabilize(outputs, uuid_names)
    actual_text = json.dumps(actual, ensure_ascii=False, indent=1, sort_keys=True)

    if os.environ.get("CVMATCH_UPDATE_SNAPSHOT") == "1" or not SNAPSHOT_FILE.exists():
        SNAPSHOT_FILE.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_FILE.write_text(actual_text + "\n", encoding="utf-8")
        pytest.skip(f"đã ghi ảnh chụp mới: {SNAPSHOT_FILE}")

    expected_text = SNAPSHOT_FILE.read_text(encoding="utf-8").rstrip("\n")
    assert actual_text == expected_text, (
        "Đầu ra API khác ảnh chụp đã lưu. Nếu thay đổi là cố ý, chạy lại với CVMATCH_UPDATE_SNAPSHOT=1 "
        "rồi xem diff của tests/regression/snapshots/api_outputs.json."
    )
