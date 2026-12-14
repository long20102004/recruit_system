"""Vẽ lại các hình mục 3.2 cho mô hình v9 (EX-1, EX-4, EX-9, EX-10, EX-12, EX-13, đuôi -v9).

    docs/_build/.plotenv/bin/python docs/reports/figures/src/extraction_charts_v9.py

Chỉ đọc evidence/ft-compare-v9/{chart_data,results}.json (xuất bởi chart_data_v9.py và eval/compare_v9.py); không chạy mô hình.
"""
import json
import statistics as st
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import FuncFormatter

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
EV = HERE.parents[3] / "evidence/ft-compare-v9"
C = json.loads((EV / "chart_data.json").read_text())
R = json.loads((EV / "results.json").read_text())["variants"]
W, TEAL, SEQ, VIO, INK, ORG = 6.1, "#00806f", "#55677d", "#8a5a9e", "#222222", "#c4631a"
plt.style.use(HERE / "thesis.mplstyle")
vn = lambda x, d=3: f"{x:.{d}f}".replace(".", ",")
th = lambda x, _=None: f"{int(round(x)):,}".replace(",", ".")
N = C["counts"]

# ---- EX-1 (Hình 3.5): thành phần và độ dài mẫu
comp = C["comp"]["train"]
groups = [("Ngôn ngữ", [("Tiếng Anh", comp["lang_en"]), ("Tiếng Việt", comp["lang_vi"])]),
          ("Dạng PDF", [("PDF văn bản", comp["fmt_pdf"]), ("PDF scan (OCR)", comp["fmt_scan"])]),
          ("Số trang", [("1 trang", comp["pages_1"]), ("2 trang", comp["pages_2"]), ("3 trang trở lên", comp["pages_3+"])])]
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.3))
labels, ns, cols, ys, y = [], [], [], [], 0
for gi, (g, items) in enumerate(groups):
    for name, n in items:
        labels.append(name); ns.append(n); cols.append([TEAL, SEQ, VIO][gi]); ys.append(y); y += 1
    y += 0.5
a.barh(ys, ns, color=cols, height=0.7); a.set_yticks(ys, labels); a.invert_yaxis()
for yy, n in zip(ys, ns):
    a.text(n + 6, yy, f"{n} ({vn(100 * n / N['train'], 1)}%)", va="center", fontsize=8.5)
a.set(xlim=(0, 560), xlabel="Số CV", title="a) Thành phần tập huấn luyện"); a.grid(axis="y", visible=False)
for k, name, c, ls in (("train", f"Huấn luyện ({N['train']})", TEAL, "-"), ("dev", f"Theo dõi ({N['dev']})", ORG, ":"), ("test", f"Đánh giá ({N['test']})", SEQ, "--")):
    b.hist(C["token"][k]["full"], bins=range(0, 6501, 500), histtype="step", linewidth=1.5, color=c, linestyle=ls, label=name, density=True)
b.axvline(6144, color=INK, lw=1, ls="--")
b.text(6100, b.get_ylim()[1] * 0.97, "giới hạn 6.144", ha="right", va="top", fontsize=8.5)
b.set(xlabel="Số token (lời nhắc + đầu ra)", ylabel="Tỉ lệ số mẫu", title="b) Độ dài mẫu", xlim=(0, 6500))
b.set_yticks([])
b.xaxis.set_major_formatter(FuncFormatter(th)); b.set_xticks([0, 2000, 4000, 6000]); b.grid(axis="x", visible=False)
b.legend(loc="upper right", bbox_to_anchor=(0.9, 0.8), fontsize=8.5)
fig.savefig(OUT / "EX-1-v9.png", metadata={"Software": None}); plt.close(fig)

# ---- EX-4 (Hình 3.10): F1 theo trường
rows = [("experience.company F1", "Công ty"), ("experience.job_title F1", "Chức danh"), ("education.school F1", "Trường học"),
        ("personal_projects.name F1", "Dự án"), ("skills F1", "Kỹ năng"), ("certificates F1", "Chứng chỉ"),
        ("honours F1", "Giải thưởng"), ("languages F1", "Ngoại ngữ"), ("F1 trung bình (macro)", "F1 trung bình")]
fig, axes = plt.subplots(1, 2, figsize=(W, 3.95), sharey=True)
ypos = [i + (0.4 if i == 8 else 0) for i in range(9)]
for ax, v, t in zip(axes, "AB", ("a) Trước hậu kiểm", "b) Sau hậu kiểm")):
    for m, dy, name, s in (("base", -0.2, "Mô hình nền", dict(color="#f47230", hatch="////", edgecolor="white", linewidth=0)),
                           ("v9", 0.2, "Mô hình sau tinh chỉnh", dict(color="#257de0", edgecolor="white", linewidth=0))):
        xs = [R[v]["values"][m][k] for k, _ in rows]
        ax.barh([y + dy for y in ypos], xs, height=0.37, label=name, **s)
        for y, x in zip(ypos, xs): ax.text(x + 0.015, y + dy, vn(x), va="center", fontsize=8.5)
    ax.axhline(7.7, color="#b0b0b0", lw=0.8)
    ax.set(xlim=(0, 1.17), xlabel="F1", title=t); ax.set_xticks([0, .2, .4, .6, .8, 1])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: vn(x, 1))); ax.grid(axis="y", visible=False)
axes[0].set_yticks(ypos, [n for _, n in rows]); axes[0].invert_yaxis()
h, l = axes[0].get_legend_handles_labels(); fig.legend(h, l, loc="outside upper center", ncols=2)
fig.savefig(OUT / "EX-4-v9.png", metadata={"Software": None}); plt.close(fig)

# ---- EX-9 (Hình 3.9): đường cong mất mát
tr = [(r["step"], r["loss"]) for r in C["train_curve"]]
ev = [(r["step"], r["eval_loss"]) for r in C["eval_curve"]]
fig, ax = plt.subplots(figsize=(W, 3.2))
ax.plot(*zip(*tr), color=TEAL, lw=1.6, marker="o", ms=3, label="Mất mát huấn luyện")
ax.plot(*zip(*ev), color=VIO, lw=1.6, ls="--", marker="s", ms=3, label=f"Mất mát trên {N['dev']} CV theo dõi")
for s in (60, 120, 180):
    ax.axvline(s, color="#bbbbbb", lw=0.8, ls=":"); ax.text(s, 0.325, str(s), ha="center", va="bottom", fontsize=8, color="#555555")
ax.text(4, 0.325, "checkpoint:", ha="left", va="bottom", fontsize=8, color="#555555")
low = min(ev, key=lambda e: e[1])
ax.annotate(f"thấp nhất {vn(low[1], 4)}\n(bước {low[0]})", xy=low, xytext=(128, 0.14), fontsize=8.5, arrowprops=dict(arrowstyle="-", color="#777777", lw=0.8))
ax.set(xlabel="Bước huấn luyện", ylabel="Giá trị mất mát", xlim=(-2, 186), ylim=(0, 0.35))
ax.set_yticks([0, 0.1, 0.2, 0.3], ["0", "0,1", "0,2", "0,3"])
ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.9))
fig.savefig(OUT / "EX-9-v9.png", metadata={"Software": None}); plt.close(fig)

# ---- EX-10 (Hình 3.6): phân bố các tập
F = [("experience", "Kinh nghiệm"), ("education", "Học vấn"), ("personal_projects", "Dự án"),
     ("certificates", "Chứng chỉ"), ("honours", "Giải thưởng"), ("languages", "Ngoại ngữ")]
sets = [(f"Huấn luyện ({N['train']})", "train", TEAL), (f"Theo dõi ({N['dev']})", "dev", ORG), (f"Đánh giá ({N['test']})", "test", SEQ)]
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.5))
h = 0.26
for j, (name, k, c) in enumerate(sets):
    ys = [i + (j - 1) * h for i in range(len(F))]
    a.barh(ys, [C["fields"][k][f]["mean"] for f, _ in F], height=h * 0.9, color=c, label=name)
    b.barh(ys, [100 * C["fields"][k][f]["empty_frac"] for f, _ in F], height=h * 0.9, color=c)
for ax_, t in ((a, "a) Số mục trung bình mỗi CV"), (b, "b) Tỉ lệ CV không có mục (%)")):
    ax_.set_yticks(range(len(F)), [n for _, n in F] if ax_ is a else []); ax_.invert_yaxis(); ax_.grid(axis="y", visible=False); ax_.set_title(t)
b.set_xlabel("Tỉ lệ (%)")
sk = [C["fields"][k]["skills"]["mean"] for _, k, _ in sets]
a.set_xlabel("Số mục (kỹ năng, không vẽ: " + " / ".join(vn(x, 1) for x in sk) + ")", fontsize=8.5)
a.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: vn(v, 1)))
a.legend(loc="lower right", bbox_to_anchor=(1.0, 0.08), fontsize=8)
fig.savefig(OUT / "EX-10-v9.png", metadata={"Software": None}); plt.close(fig)

# ---- EX-12 (Hình 3.4) và EX-13 (Hình 3.2): sơ đồ các bước
def flow(steps, last, name):
    fig, ax = plt.subplots(figsize=(W, 2.6))
    ax.set_xlim(0, 6.0); ax.set_ylim(-0.05, 2.7); ax.axis("off"); ax.grid(False)
    pos = [(0.05, 1.7), (2.05, 1.7), (4.05, 1.7), (0.05, 0.0), (2.05, 0.0), (4.05, 0.0)]
    for (t, s_), (x, y) in zip(steps, pos):
        ax.add_patch(FancyBboxPatch((x, y), 1.75, 0.95, boxstyle="round,pad=0.02,rounding_size=0.06", fc="#dff0ec" if t == last else "#eef5f3", ec=TEAL, lw=1.1))
        ax.text(x + 0.875, y + 0.68, t, ha="center", va="center", fontsize=8.5, fontweight="bold")
        ax.text(x + 0.875, y + 0.28, s_, ha="center", va="center", fontsize=7.5, color="#333333")
    arrow = dict(arrowstyle="-|>", color="#555555", lw=1.1, mutation_scale=12); line = dict(arrowstyle="-", color="#555555", lw=1.1)
    for x0 in (1.83, 3.83):
        ax.annotate("", (x0 + 0.2, 2.175), (x0, 2.175), arrowprops=arrow); ax.annotate("", (x0 + 0.2, 0.475), (x0, 0.475), arrowprops=arrow)
    ax.annotate("", (4.925, 1.3), (4.925, 1.68), arrowprops=line); ax.annotate("", (0.925, 1.3), (4.925, 1.3), arrowprops=line); ax.annotate("", (0.925, 0.97), (0.925, 1.3), arrowprops=arrow)
    fig.savefig(OUT / name, metadata={"Software": None}); plt.close(fig)

flow([("Gộp CV thật (PDF)", "693 CV, lọc còn 667"),
      ("Làm sạch", "loại trùng người, ngoài\nngành IT → 582 CV"),
      ("Lấy văn bản", "bộ đọc PDF của\nhệ thống"),
      ("Gán nhãn JSON", "mô hình gán,\nkiểm tự động"),
      ("Chia tập", "479 / 30 / 60,\nphân tầng"),
      ("Rà nhãn đánh giá", "người rà 60 CV\nđánh giá, sửa 8 CV")], "Rà nhãn đánh giá", "EX-12-v9.png")
flow([("1. Yêu cầu dữ liệu", "đầu vào, đầu ra,\nloại trùng, chia tập"),
      ("2. Xây dựng dữ liệu", f"{N['train']} mẫu tinh chỉnh,\n{N['dev']} theo dõi, {N['test']} đánh giá"),
      ("3. Chọn mô hình nền", "đo 12 mô hình nhỏ\n→ Qwen3-1.7B"),
      ("4. Tinh chỉnh QLoRA", "3 epoch, chọn checkpoint\ntheo F1 tập theo dõi"),
      ("5. Đánh giá", "F1 theo trường, thông tin\nngoài nguồn, thời gian"),
      ("6. Tích hợp", "GGUF Q4_K_M, hậu kiểm\nvà lưu hồ sơ")], "6. Tích hợp", "EX-13-v9.png")
print("ok")
