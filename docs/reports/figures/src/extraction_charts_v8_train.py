"""Vẽ các hình bổ sung cho mục 3.2 (huấn luyện, phân bố tập dữ liệu, so sánh mô hình nền, quy trình dữ liệu).

    docs/_build/.plotenv/bin/python docs/reports/figures/src/extraction_charts_v8_train.py

Chỉ đọc số liệu có sẵn trong repo, không chạy mô hình:
  evidence/ft-compare-v8/training/train_log.json, checkpoint_selection.json
  ai-service/extraction/data/retrain_v8/full/{train,dev}.jsonl và test50/human_review/gold_human.jsonl
  evidence/ft-compare-v8/base_compare_human_labels.json (chấm lại bằng nhãn người rà)
"""
import json
import statistics as st
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = HERE.parents[3]
EV = ROOT / "evidence/ft-compare-v8"
DATA = ROOT / "ai-service/extraction/data/retrain_v8"
W, TEAL, SEQ, VIO, INK, ORG = 6.1, "#00806f", "#55677d", "#8a5a9e", "#222222", "#c4631a"
plt.style.use(HERE / "thesis.mplstyle")
vn = lambda x, d=1: f"{x:.{d}f}".replace(".", ",")


def jl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


# ---------------------------------------------------------------- EX-9: đường cong loss
log = json.loads((EV / "training/train_log.json").read_text())
sel = json.loads((EV / "training/checkpoint_selection.json").read_text())
tr = [(r["step"], r["loss"]) for r in log if "loss" in r]
ev = [(r["step"], r["eval_loss"]) for r in log if "eval_loss" in r]
fig, ax = plt.subplots(figsize=(W, 3.2))
ax.plot(*zip(*tr), color=TEAL, lw=1.6, marker="o", ms=3, label="Mất mát huấn luyện")
ax.plot(*zip(*ev), color=VIO, lw=1.6, ls="--", marker="s", ms=3, label="Mất mát trên 15 CV theo dõi")
for s, name in ((40, "40"), (70, "70"), (80, "80"), (123, "123")):
    ax.axvline(s, color="#bbbbbb", lw=0.8, ls=":")
    ax.text(s, 0.405, name, ha="center", va="bottom", fontsize=8, color="#555555")
ax.text(5, 0.405, "checkpoint:", ha="left", va="bottom", fontsize=8, color="#555555")
i70 = [e for e in ev if e[0] == 70][0]
ax.annotate("thấp nhất 0,0675\n(bước 70)", xy=i70, xytext=(88, 0.19), fontsize=8.5,
            arrowprops=dict(arrowstyle="-", color="#777777", lw=0.8))
ax.set(xlabel="Bước huấn luyện", ylabel="Giá trị mất mát", xlim=(-2, 127), ylim=(0, 0.44))
ax.set_yticks([0, 0.1, 0.2, 0.3, 0.4], ["0", "0,1", "0,2", "0,3", "0,4"])
ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.9))
fig.savefig(OUT / "EX-9-v8.png", metadata={"Software": None}); plt.close(fig)

# ---------------------------------------------------------------- EX-10: phân bố các tập
train = jl(DATA / "full/train.jsonl")
dev = jl(DATA / "full/dev.jsonl")
gold = jl(DATA / "test50/human_review/gold_human.jsonl")
rec = lambda r: json.loads(r["output"]) if isinstance(r["output"], str) else r["output"]
F = [("experience", "Kinh nghiệm"), ("education", "Học vấn"), ("personal_projects", "Dự án"),
     ("certificates", "Chứng chỉ"), ("honours", "Giải thưởng"), ("languages", "Ngoại ngữ")]
sets = [("CV thật (114)", [r for r in train if r["source"] == "real"], TEAL),
        ("Tổng hợp (97)", [r for r in train if r["source"] == "synth"], VIO),
        ("Theo dõi (15)", dev, ORG),
        ("Đánh giá D4 (50)", gold, SEQ)]
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.5))
h = 0.2
for j, (name, rows, c) in enumerate(sets):
    ys = [i + (j - 1.5) * h for i in range(len(F))]
    mean = [st.mean(len(rec(r).get(f) or []) for r in rows) for f, _ in F]
    zero = [100 * sum(1 for r in rows if not (rec(r).get(f) or [])) / len(rows) for f, _ in F]
    a.barh(ys, mean, height=h * 0.9, color=c, label=name)
    b.barh(ys, zero, height=h * 0.9, color=c)
for ax_, t in ((a, "a) Số mục trung bình mỗi CV"), (b, "b) Tỉ lệ CV không có mục (%)")):
    ax_.set_yticks(range(len(F)), [n for _, n in F] if ax_ is a else [])
    ax_.invert_yaxis(); ax_.grid(axis="y", visible=False); ax_.set_title(t)
b.set_xlabel("Tỉ lệ (%)")
sk = [st.mean(len(rec(r).get("skills") or []) for r in rows) for _, rows, _ in sets]
a.set_xlabel("Số mục (kỹ năng, không vẽ: " + " / ".join(vn(x) for x in sk) + ")", fontsize=8.5)
a.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: vn(v)))
a.legend(loc="lower right", bbox_to_anchor=(1.0, 0.08), fontsize=8)
fig.savefig(OUT / "EX-10-v8.png", metadata={"Software": None}); plt.close(fig)

# ---------------------------------------------------------------- EX-11: so sánh mô hình nền
bc = json.loads((EV / "base_compare_human_labels.json").read_text())
names = {"qwen3-4b": "Qwen3-4B", "phi4-mini": "Phi-4-mini", "gemma3-4b": "Gemma3-4B", "qwen3-1.7b": "Qwen3-1.7B",
         "granite3.3-2b": "Granite3.3-2B", "smollm3-3b": "SmolLM3-3B", "qwen3-0.6b": "Qwen3-0.6B",
         "llama3.2-3b": "Llama3.2-3B", "gemma3-1b": "Gemma3-1B", "qwen2.5-1.5b": "Qwen2.5-1.5B",
         "lfm2-1.2b": "LFM2-1.2B", "llama3.2-1b": "Llama3.2-1B"}
off = {"qwen3-4b": (6, 4), "phi4-mini": (6, -9), "gemma3-4b": (6, 6), "qwen3-1.7b": (-8, 8),
       "granite3.3-2b": (-5, -11), "smollm3-3b": (-6, 5), "qwen3-0.6b": (6, 2), "llama3.2-3b": (6, -9),
       "gemma3-1b": (6, 3), "qwen2.5-1.5b": (6, 2), "lfm2-1.2b": (6, -2), "llama3.2-1b": (6, 3)}
fig, ax = plt.subplots(figsize=(W, 3.6))
ax.axvspan(4096, 4700, color="#f3dede", lw=0)
ax.axvline(4096, color="#b34444", lw=1, ls="--")
ax.text(4120, 0.02, "quá 4 GB", fontsize=8.5, color="#b34444", va="bottom")
for k, r in bc.items():
    x, y = r["vram_mib"], r["B"]["macro_f1"]
    chosen = k == "qwen3-1.7b"
    ax.scatter(x, y, s=70 if chosen else 28, color=TEAL if chosen else SEQ, zorder=3,
               edgecolor=INK if chosen else "none", linewidth=1.2)
    dx, dy = off[k]
    ax.annotate(names[k], (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=8.5,
                ha="left" if dx > 0 else "right", fontweight="bold" if chosen else "normal")
ax.set(xlabel="VRAM đỉnh khi suy luận (MiB)", ylabel="Macro-F1 sau hậu kiểm (50 CV)", xlim=(800, 4700), ylim=(0, 0.8))
ax.set_xticks([1000, 2000, 3000, 4000], ["1.000", "2.000", "3.000", "4.000"])
ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8], ["0", "0,2", "0,4", "0,6", "0,8"])
fig.savefig(OUT / "EX-11-v8.png", metadata={"Software": None}); plt.close(fig)

# ---------------------------------------------------------------- EX-12: quy trình xây dựng dữ liệu
steps = [("181 CV thật (PDF)", "đọc bằng bộ đọc\nPDF của hệ thống"),
         ("Loại trùng, chia theo người", "179 CV → 114 / 15 / 50"),
         ("Gán nhãn JSON", "LLM gán trước,\nngười đối chiếu"),
         ("Tăng cường", "114 mẫu: hoán đổi,\nđổi bố cục, lược mục"),
         ("CV tổng hợp", "97 mẫu: bố cục khó,\nđọc lại bằng bộ đọc"),
         ("Tập tinh chỉnh", "325 mẫu,\n≤ 6.144 token")]
fig, ax = plt.subplots(figsize=(W, 2.6))
ax.set_xlim(0, 6.0); ax.set_ylim(-0.05, 2.7); ax.axis("off"); ax.grid(False)
pos = [(0.05, 1.7), (2.05, 1.7), (4.05, 1.7), (0.05, 0.0), (2.05, 0.0), (4.05, 0.0)]
for (t, s_), (x, y) in zip(steps, pos):
    ax.add_patch(FancyBboxPatch((x, y), 1.75, 0.95, boxstyle="round,pad=0.02,rounding_size=0.06",
                                fc="#dff0ec" if t == "Tập tinh chỉnh" else "#eef5f3", ec=TEAL, lw=1.1))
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
fig.savefig(OUT / "EX-12-v8.png", metadata={"Software": None}); plt.close(fig)
print("ok")
