"""Vẽ Hình 3.3 (cấu trúc một mẫu dữ liệu, CV minh họa với danh tính hư cấu) với số token của tập huấn luyện v9.

    docs/_build/.plotenv/bin/python docs/reports/figures/src/extraction_method_v9.py

Nội dung CV minh họa giữ nguyên như bản v8; chỉ đổi số token trung bình theo evidence/ft-compare-v9/chart_data.json.
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
C = json.loads((HERE.parents[3] / "evidence/ft-compare-v9/chart_data.json").read_text())
W, TEAL, SEQ, INK = 6.1, "#00806f", "#55677d", "#222222"
plt.style.use(HERE / "thesis.mplstyle")
th = lambda x: f"{int(round(x)):,}".replace(",", ".")
import statistics as st
CVT, JST = th(st.mean(C["token"]["train"]["cv"])), th(st.mean(C["token"]["train"]["json"]))

# ---------------------------------------------------------------- EX-14: cấu trúc một mẫu dữ liệu
cv_show = ["Do Hai Khue", "dohaikhue4480@gmail.com", "0910802402", "github.com/dohaikhue4480", "…",
           "Technical skills: Spring Boot, Spring", "Security, Spring Data JPA/Hibernate,", "…", "Projects",
           "Fast English ~ Full-Stack", "E-Leaming Platform", "Tech: Nextjs, Spring Boot, MySQL, MinlO", "…",
           "Languages", "English (IELTS 55)"]
out_show = ['{', ' "personal_info": {', '  "full_name": "Do Hai Khue",', '  "email": "dohaikhue4480@gmail.com",',
            '  "phone": "0910802402",', '  "github_url": "github.com/dohaikhue4480"', ' },', ' "objective": null,',
            ' "education": [], "experience": [],', ' "personal_projects": [{', '  "name": "Fast English ~ Full-Stack',
            '           E-Leaming Platform",', '  "tech_stack": ["Nextjs", "Spring Boot",', '                "MySQL", "MinlO"] }],',
            ' "skills": ["Spring Boot", "Spring Security",', '           "Spring Data JPA/Hibernate", …],',
            ' "certificates": [], "honours": [ … ],', ' "languages": [{"language": "English",', '               "note": "IELTS 55"}]', '}']
sys_show = ["Trích xuất CV thành MỘT object JSON đúng", "schema bên dưới, giữ đúng thứ tự khóa,", "không viết gì ngoài JSON.",
            "Nguyên tắc: chỉ dùng thông tin có trong CV;", "chép nguyên văn, kể cả lỗi OCR; trường đơn", "không có → null, mục không có → [].",
            "Từng trường: personal_info, objective, ...", 'Schema: {"personal_info": {...}, ...}']
FW, FH, FS, LH = 6.3, 3.72, 6.8, 0.122  # inch, inch, pt, inch mỗi dòng
fig = plt.figure(figsize=(FW, FH))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, FW); ax.set_ylim(0, FH); ax.axis("off"); ax.grid(False)
def panel(title, lines, fc, ec, x0, y0, w, h):
    ax.add_patch(FancyBboxPatch((x0, y0), w, h, boxstyle="round,pad=0.0,rounding_size=0.05", fc=fc, ec=ec, lw=1.1))
    ax.text(x0 + w / 2, y0 + h + 0.04, title, ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    for i, l in enumerate(lines):
        ax.text(x0 + 0.06, y0 + h - 0.06 - i * LH, l, fontsize=FS, family="DejaVu Sans Mono", va="top", color=INK)
hb = len(cv_show) * LH + 0.12; ha = len(sys_show) * LH + 0.12; hc = len(out_show) * LH + 0.12
panel(f"c) JSON đầu ra (nhãn, TB {JST} token)", out_show, "#fbf3ea", "#c4631a", 3.2, hb + 0.38 + ha - hc, 3.07, hc)
panel(f"b) Văn bản CV (đầu vào, TB {CVT} token)", cv_show, "#f1f3f6", SEQ, 0.03, 0.03, 3.07, hb)
panel("a) Lời nhắc hệ thống (cố định, 750 token)", sys_show, "#eef5f3", TEAL, 0.03, hb + 0.38, 3.07, ha)
print("EX-14 cao", hb + 0.38 + ha + 0.25, hc + 0.25)
fig.savefig(OUT / "EX-14-v9.png", metadata={"Software": None}); plt.close(fig)
print("ok")

