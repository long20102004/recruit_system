"""Hình 4.4: tổ chức mã nguồn của HireLens."""
import sys
sys.path.insert(0, sys.path[0])
from svglib import Svg

W, H = 2200, 840
s = Svg(W, H)
BLUE, GREEN, PURPLE, ORANGE, GRAY = "#1f5fbf", "#2e7d32", "#7b3fa0", "#d35400", "#555555"

# root
s.box(900, 20, 400, 80, "recruit_system/", ["kho mã nguồn chung (monorepo)"], color="#222222", tsize=24, lsize=17)

COLS = [
    ("frontend/", "Giao diện web", BLUE, 30, [
        ("src/pages/", "màn hình theo nhóm người dùng"),
        ("src/components/", "thành phần giao diện dùng lại"),
        ("src/api/", "gọi API qua cổng 8080"),
        ("src/context/, hooks/", "trạng thái đăng nhập, quyền"),
        ("src/types/, utils/", "kiểu dữ liệu, tiện ích"),
    ]),
    ("backend/", "Dịch vụ nghiệp vụ (Maven)", GREEN, 470, [
        ("api-gateway/", "định tuyến, CORS, SSE"),
        ("common/", "JWT, phản hồi chung, outbox"),
        ("identity-service/", "tài khoản, RBAC"),
        ("recruitment-service/", "CV, tin, đơn, mẫu CV, tệp"),
        ("interview-service/", "phiên phỏng vấn, Deepgram"),
        ("notification-service/", "thông báo, email, SSE"),
    ]),
    ("ai-service/", "Các mô-đun AI (Python)", PURPLE, 910, [
        ("extraction/", "trích xuất CV: app, training, eval"),
        ("matching/service/", "cvmatch: ingest, retrieve, rerank"),
        ("matching/kb-builder/", "xây dựng tri thức kỹ năng"),
        ("interview/service/", "chấm câu trả lời"),
        ("interview/rubric-templates/", "bảng tiêu chí chấm"),
    ]),
    ("infra/ + docker-compose*.yml", "Cấu hình triển khai", ORANGE, 1350, [
        ("docker-compose.yml", "toàn bộ dịch vụ, profile AI"),
        ("docker-compose.gpu.yml", "bản dựng AI dùng GPU"),
        ("docker-compose.remote.yml", "cổng public trên máy GPU"),
        ("infra/gpu-remote/", "setup.sh, db-tunnel.sh"),
    ]),
    ("docs/, specs/, evidence/", "Tài liệu và minh chứng", GRAY, 1790, [
        ("docs/", "tài liệu kỹ thuật, báo cáo"),
        ("specs/", "đặc tả theo từng tính năng"),
        ("evidence/", "kết quả đánh giá AI"),
    ]),
]
CW = 380
for title, sub, color, x, items in COLS:
    # connector root -> column
    s.line([(1100, 100), (1100, 135), (x + CW / 2, 135), (x + CW / 2, 160)], "ext", arrow_end=True)
    s.box(x, 160, CW, 90, title, [sub], color=color, tsize=21, lsize=17)
    y = 290
    for name, desc in items:
        s.line([(x + 25, 250), (x + 25, y + 37), (x + 55, y + 37)], "ext", arrow_end=False)
        s.rect(x + 55, y, CW - 55, 74, fill="#fff", stroke=color, sw=1.8, rx=6)
        s.text(x + 70, y + 30, name, size=18, weight="bold", anchor="start")
        s.text(x + 70, y + 57, desc, size=16, fill="#333", anchor="start")
        y += 92

s.save(sys.argv[1])
