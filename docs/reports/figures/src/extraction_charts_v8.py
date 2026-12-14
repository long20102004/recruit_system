"""Vẽ Hình 3.2 và Hình 3.4 theo mô hình v8 (evidence/ft-compare-v8).

    docs/_build/.plotenv/bin/python docs/reports/figures/src/extraction_charts_v8.py
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
EV = HERE.parents[3] / "evidence/ft-compare-v8"
R = json.loads((EV.parent / "rtx3090/extraction/results.json").read_text())["variants"]  # đo trên RTX 3090, nhãn tác giả đã đối chiếu
T = json.loads((EV / "chart_data.json").read_text())["training"]
W, TEAL, SEQ, VIO, INK = 6.1, "#00806f", "#55677d", "#8a5a9e", "#222222"
plt.style.use(HERE / "thesis.mplstyle")
vn = lambda x, d=3: f"{x:.{d}f}".replace(".", ",")
th = lambda x, _=None: f"{int(round(x)):,}".replace(",", ".")

labels = [("real", "CV thật"), ("real_aug:swap", "Tăng cường: hoán đổi"), ("real_aug:drop", "Tăng cường: lược bỏ"),
          ("real_aug:layout", "Tăng cường: bố cục"), ("synth", "CV tổng hợp")]
assert {k for k, _ in labels} == set(T["by_source"])
total = sum(T["by_source"].values())
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.3))
ns = [T["by_source"][k] for k, _ in labels]
a.barh(range(len(labels)), ns, color=[TEAL, SEQ, SEQ, SEQ, VIO], height=0.6)
a.set_yticks(range(len(labels)), [n for _, n in labels]); a.invert_yaxis()
for i, n in enumerate(ns):
    a.text(n + 2, i, f"{n} ({vn(100 * n / total, 1)}%)", va="center", fontsize=9)
a.set(xlim=(0, max(ns) * 1.5), xlabel="Số mẫu", title="a) Nguồn mẫu huấn luyện"); a.grid(axis="y", visible=False)
for k, name, c, ls in (("real", "CV thật", TEAL, "-"), ("aug", "Tăng cường", SEQ, "--"), ("synth", "CV tổng hợp", VIO, "-."), ("dev", "CV theo dõi", "#8fa3b8", ":")):
    b.hist(T["token_lengths"][k], bins=range(0, 6501, 500), histtype="step", linewidth=1.5, color=c, linestyle=ls, label=name)
b.axvline(T["max_len"], color=INK, lw=1, ls="--")
b.set_ylim(0, b.get_ylim()[1] * 1.08)
b.text(T["max_len"] - 60, b.get_ylim()[1] * 0.985, f"giới hạn {th(T['max_len'])}", ha="right", va="top", fontsize=9)
b.set(xlabel="Số token (lời nhắc + đầu ra)", ylabel="Số mẫu", title="b) Độ dài mẫu", xlim=(0, 6500))
b.xaxis.set_major_formatter(FuncFormatter(th)); b.set_xticks([0, 2000, 4000, 6000]); b.grid(axis="x", visible=False)
h, l = b.get_legend_handles_labels(); b.legend(h, l, loc="center right", bbox_to_anchor=(0.93, 0.55), fontsize=8.5)
fig.savefig(OUT / "EX-1-v8.png", metadata={"Software": None}); plt.close(fig)

rows = [("experience.company F1", "Công ty"), ("experience.job_title F1", "Chức danh"), ("education.school F1", "Trường học"),
        ("personal_projects.name F1", "Dự án"), ("skills F1", "Kỹ năng"), ("certificates F1", "Chứng chỉ"),
        ("honours F1", "Giải thưởng"), ("languages F1", "Ngoại ngữ"), ("F1 trung bình (macro)", "F1 trung bình")]
fig, axes = plt.subplots(1, 2, figsize=(W, 3.95), sharey=True)
ypos = [i + (0.4 if i == 8 else 0) for i in range(9)]
for ax, v, t in zip(axes, "AB", ("a) Trước hậu kiểm", "b) Sau hậu kiểm")):
    for m, dy, name, st in (("base", -0.2, "Mô hình nền", dict(color="#f47230", hatch="////", edgecolor="white", linewidth=0)),
                            ("v8", 0.2, "Mô hình sau tinh chỉnh", dict(color="#257de0", edgecolor="white", linewidth=0))):
        xs = [R[v]["values"][m][k] for k, _ in rows]
        ax.barh([y + dy for y in ypos], xs, height=0.37, label=name, **st)
        for y, x in zip(ypos, xs): ax.text(x + 0.015, y + dy, vn(x), va="center", fontsize=8.5)
    ax.axhline(7.7, color="#b0b0b0", lw=0.8)
    ax.set(xlim=(0, 1.17), xlabel="F1", title=t); ax.set_xticks([0, .2, .4, .6, .8, 1])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: vn(x, 1))); ax.grid(axis="y", visible=False)
axes[0].set_yticks(ypos, [n for _, n in rows]); axes[0].invert_yaxis()
h, l = axes[0].get_legend_handles_labels(); fig.legend(h, l, loc="outside upper center", ncols=2)
fig.savefig(OUT / "EX-4-v8.png", metadata={"Software": None})
