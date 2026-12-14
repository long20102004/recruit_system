"""Vẽ hai hình mới cho mục 3.2 (tổng quan phương pháp, cấu trúc một mẫu dữ liệu) và in thống kê token.

    docs/_build/.plotenv/bin/python docs/reports/figures/src/extraction_method_v8.py

Chỉ đọc dữ liệu có sẵn trong repo, không chạy mô hình. Thống kê token đếm bằng tokenizer Qwen3 đã có trong bộ nhớ đệm
Hugging Face (cần transformers; chạy bằng ai-service/extraction/.venv nếu muốn in thống kê: thêm đối số --tokens).
"""
import json
import sys
from pathlib import Path
HERE0 = Path(__file__).resolve().parent
DATA0 = HERE0.parents[3] / "ai-service/extraction/data/retrain_v8"
if "--tokens" in sys.argv:
    def jl(p):
        return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    DATA = DATA0
    import statistics as st
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("unsloth/Qwen3-1.7B", local_files_only=True)
    n = lambda s: len(tok.encode(s, add_special_tokens=False))
    train = jl(DATA / "full/train.jsonl")
    dev = jl(DATA / "full/dev.jsonl")
    cases = jl(DATA / "test50/cases.jsonl")
    def grp(rows):
        full = [n(x["prompt"] + x["completion"]) for x in rows]
        return dict(n=len(rows), total=sum(full), mean=st.mean(full), mn=min(full), mx=max(full))
    src = lambda x: "real" if x["source"] == "real" else "synth" if x["source"] == "synth" else "aug"
    res = {"train": grp(train), "dev": grp(dev)}
    for k in ("real", "aug", "synth"):
        res[k] = grp([x for x in train if src(x) == k])
    for name, key in (("cv", "input"), ("out", "completion")):
        v = [n(x[key]) for x in train]
        res[name] = dict(n=len(v), total=sum(v), mean=st.mean(v), mn=min(v), mx=max(v))
    v = [n(x["input"]) for x in cases]
    res["test_cv"] = dict(n=len(v), total=sum(v), mean=st.mean(v), mn=min(v), mx=max(v))
    res["sys_prompt"] = n(train[0]["prompt"].split("<|im_start|>user")[0])
    print(json.dumps(res, ensure_ascii=False, indent=1))

    sys.exit(0)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = HERE.parents[3]
DATA = ROOT / "ai-service/extraction/data/retrain_v8"
W, TEAL, SEQ, INK = 6.1, "#00806f", "#55677d", "#222222"
plt.style.use(HERE / "thesis.mplstyle")


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


# ---------------------------------------------------------------- EX-13: tổng quan phương pháp
steps = [("1. Yêu cầu dữ liệu", "đầu vào, đầu ra,\nchia tập, tình huống khó"),
         ("2. Xây dựng dữ liệu", "325 mẫu tinh chỉnh,\n15 theo dõi, 50 đánh giá"),
         ("3. Chọn mô hình nền", "đo 12 mô hình nhỏ\n→ Qwen3-1.7B"),
         ("4. Tinh chỉnh QLoRA", "3 epoch, chọn checkpoint\ntheo F1 tập theo dõi"),
         ("5. Đánh giá", "F1 theo trường, thông tin\nngoài nguồn, thời gian"),
         ("6. Tích hợp", "GGUF Q4_K_M, hậu kiểm\nvà lưu hồ sơ")]
fig, ax = plt.subplots(figsize=(W, 2.6))
ax.set_xlim(0, 6.0); ax.set_ylim(-0.05, 2.7); ax.axis("off"); ax.grid(False)
pos = [(0.05, 1.7), (2.05, 1.7), (4.05, 1.7), (0.05, 0.0), (2.05, 0.0), (4.05, 0.0)]
for (t, s_), (x, y) in zip(steps, pos):
    ax.add_patch(FancyBboxPatch((x, y), 1.75, 0.95, boxstyle="round,pad=0.02,rounding_size=0.06",
                                fc="#dff0ec" if t.startswith("6") else "#eef5f3", ec=TEAL, lw=1.1))
    ax.text(x + 0.875, y + 0.68, t, ha="center", va="center", fontsize=8.5, fontweight="bold")
    ax.text(x + 0.875, y + 0.28, s_, ha="center", va="center", fontsize=7.5, color="#333333")
arrow = dict(arrowstyle="-|>", color="#555555", lw=1.1, mutation_scale=12)
line = dict(arrowstyle="-", color="#555555", lw=1.1)
for x0 in (1.83, 3.83):
    ax.annotate("", (x0 + 0.2, 2.175), (x0, 2.175), arrowprops=arrow)
    ax.annotate("", (x0 + 0.2, 0.475), (x0, 0.475), arrowprops=arrow)
ax.annotate("", (4.925, 1.3), (4.925, 1.68), arrowprops=line)
ax.annotate("", (0.925, 1.3), (4.925, 1.3), arrowprops=line)
ax.annotate("", (0.925, 0.97), (0.925, 1.3), arrowprops=arrow)
fig.savefig(OUT / "EX-13-v8.png", metadata={"Software": None}); plt.close(fig)

# ---------------------------------------------------------------- EX-14: cấu trúc một mẫu dữ liệu
train = jl(DATA / "full/train.jsonl")
r = next(x for x in train if x["id"] == "v8-s8-046")  # CV tổng hợp, danh tính hư cấu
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
panel("c) JSON đầu ra (nhãn, TB 722 token)", out_show, "#fbf3ea", "#c4631a", 3.2, hb + 0.38 + ha - hc, 3.07, hc)
panel("b) Văn bản CV (đầu vào, TB 733 token)", cv_show, "#f1f3f6", SEQ, 0.03, 0.03, 3.07, hb)
panel("a) Lời nhắc hệ thống (cố định, 755 token)", sys_show, "#eef5f3", TEAL, 0.03, hb + 0.38, 3.07, ha)
print("EX-14 cao", hb + 0.38 + ha + 0.25, hc + 0.25)
fig.savefig(OUT / "EX-14-v8.png", metadata={"Software": None}); plt.close(fig)
print("ok")

