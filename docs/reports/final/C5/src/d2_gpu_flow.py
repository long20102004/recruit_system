"""Hình 5.4: quy trình triển khai dịch vụ AI lên máy GPU (infra/gpu-remote/setup.sh)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svglib import Svg

W, H = 2200, 760
s = Svg(W, H)
BLUE, PURPLE, GRAY = "#1f5fbf", "#7b3fa0", "#333333"

# lanes
LX = 20
s.rect(LX, 20, W - 40, 340, fill="#f4f7fc", stroke=BLUE, sw=2, rx=6)
s.rect(LX, 370, W - 40, 370, fill="#f7f1fb", stroke=PURPLE, sw=2, rx=6)
s.rect(LX, 20, 60, 340, fill=BLUE, stroke=BLUE, sw=0, rx=6)
s.rect(LX, 370, 60, 370, fill=PURPLE, stroke=PURPLE, sw=0, rx=6)
s.items.append(f'<text x="58" y="190" transform="rotate(-90 58 190)" font-family="Liberation Sans, Arial" '
               f'font-size="22" font-weight="bold" fill="#fff" text-anchor="middle">Máy chủ ứng dụng (local)</text>')
s.items.append(f'<text x="58" y="555" transform="rotate(-90 58 555)" font-family="Liberation Sans, Arial" '
               f'font-size="22" font-weight="bold" fill="#fff" text-anchor="middle">Máy GPU thuê</text>')

BW, BH = 170, 130
YL, YG = 125, 470          # top of boxes in each lane


def step(cx, y, n, lines, color, bw=BW):
    s.box(cx - bw / 2, y, bw, BH, f"{n}", lines, color=color, tsize=22, lsize=17)


# start / end
s.items.append(f'<circle cx="130" cy="{YL + BH / 2}" r="20" fill="#222"/>')
s.text(130, YL + BH / 2 + 50, "Bắt đầu", size=17)

X = [255, 445, 635, 825, 1015, 1210, 1210, 1460, 1650, 1840, 2030]
step(X[0], YL, "1", ["Kết nối SSH,", "cài khóa của nhóm", "(team_keys)"], BLUE)
step(X[1], YL, "2", ["Kiểm tra tệp:", "mô hình GGUF,", "snapshot tri thức"], BLUE)
step(X[2], YL, "3", ["Bật cvmatch-db", "(PostgreSQL +", "pgvector) tại local"], BLUE)
step(X[3], YG, "4", ["Kiểm tra GPU,", "Docker và", "NVIDIA runtime"], PURPLE)
step(X[4], YG, "5", ["Đồng bộ mã nguồn,", "compose, mô hình", "(rsync qua SSH)"], PURPLE)
# decision diamond
dx, dy = X[5], YG + BH / 2
s.items.append(f'<polygon points="{dx},{dy - 62} {dx + 82},{dy} {dx},{dy + 62} {dx - 82},{dy}" '
               f'fill="#fff" stroke="{PURPLE}" stroke-width="2.4"/>')
s.text(dx, dy - 4, "6. Ghi .env;", size=17, weight="bold")
s.text(dx, dy + 18, "build image?", size=17, weight="bold")
step(X[7], YL, "8", ["Mở reverse SSH", "tunnel: GPU:15433", "→ local:5433"], BLUE)
step(X[8], YG, "9", ["Khởi động", "3 dịch vụ AI", "(docker compose up)"], PURPLE)
s.box(X[9] - 92, YG, 184, BH, "10", ["Chờ /health của", "từng dịch vụ", "(tối đa 80 lần/dịch vụ)"], color=PURPLE, tsize=22, lsize=16)
s.box(X[10] - 100, YL, 200, BH, "11", ["In cấu hình cho", "backend: AI_URL,", "CV_EXTRACTION_URL,", "CVMATCH_URL"], color=BLUE, tsize=22, lsize=16)
# build step under the diamond
s.box(X[6] - 100, 618, 200, 110, "7. Build image", ["llama.cpp CUDA,", "lần đầu 10–20 phút"], color=PURPLE, tsize=19, lsize=16)

# end marker
ex, ey = X[10], YL + BH + 90
s.items.append(f'<circle cx="{ex}" cy="{ey}" r="20" fill="#fff" stroke="#222" stroke-width="3"/>'
               f'<circle cx="{ex}" cy="{ey}" r="12" fill="#222"/>')
s.text(ex + 32, ey + 6, "Kết thúc", size=17, anchor="start")

# arrows
c = "http"
s.line([(150, YL + BH / 2), (X[0] - BW / 2, YL + BH / 2)], c)
s.line([(X[0] + BW / 2, YL + BH / 2), (X[1] - BW / 2, YL + BH / 2)], c)
s.line([(X[1] + BW / 2, YL + BH / 2), (X[2] - BW / 2, YL + BH / 2)], c)
s.line([(X[2] + BW / 2, YL + BH / 2), (X[3], YL + BH / 2), (X[3], YG)], c)
s.label(X[3], 300, "SSH", c)
s.line([(X[3] + BW / 2, YG + BH / 2), (X[4] - BW / 2, YG + BH / 2)], c)
s.line([(X[4] + BW / 2, YG + BH / 2), (dx - 82, dy)], c)
# decision: yes -> build -> tunnel ; no (--no-build) -> tunnel
s.line([(dx, dy + 62), (dx, 618)], c)
s.label(dx + 22, 610, "có", c)
s.line([(X[6] + 100, 673), (1335, 673), (1335, YL + BH / 2), (X[7] - BW / 2, YL + BH / 2)], c)
s.line([(dx, dy - 62), (dx, YL + BH / 2), (1335, YL + BH / 2)], c, arrow_end=False)
s.label(dx, 330, "không (--no-build)", c)
s.line([(X[7], YL + BH), (X[7], YG + BH / 2), (X[8] - BW / 2, YG + BH / 2)], c)
s.label(X[7], 420, "tunnel sẵn sàng", c)
s.line([(X[8] + BW / 2, YG + BH / 2), (X[9] - 92, YG + BH / 2)], c)
s.line([(X[9], YG), (X[9], YL + BH / 2), (X[10] - 100, YL + BH / 2)], c)
s.label(X[9], 420, "đạt hoặc hết lượt", c)
s.line([(X[10], YL + BH), (ex, ey - 20)], c)

if len(sys.argv) >= 3:
    s.save(sys.argv[1], sys.argv[2])
else:
    s.save(sys.argv[1])
