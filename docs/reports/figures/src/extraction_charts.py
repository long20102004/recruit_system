"""Vẽ các biểu đồ EX-*.png của mô-đun trích xuất CV từ evidence/ft-compare.

    docs/_build/.plotenv/bin/python docs/reports/figures/src/extraction_charts.py

Mọi số lấy từ results.json và chart_data.json (sinh bởi ai-service/extraction/eval/chart_data.py).
"""
from __future__ import annotations

import json
from pathlib import Path
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
EVID = HERE.parents[3] / "evidence" / "ft-compare"
R = json.loads((EVID / "results.json").read_text())
D = json.loads((EVID / "chart_data.json").read_text())
ALL = R["sets"]["all_unseen"]
W = 6.1                                    # inch, gần bằng bề rộng chữ 16 cm
BASE, TUNED = "#f47230", "#257de0"         # gốc / tinh chỉnh, giữ nguyên ở mọi hình
SEQ = "#55677d"                             # dữ liệu, không thuộc mô hình nào
TEAL = "#00806f"                            # mẫu lấy từ all_pdf
INK, MUTED = "#222222", "#666666"
NAMES = {"base": "Mô hình gốc", "v4": "Mô hình tinh chỉnh"}
STYLE = {"base": dict(color=BASE, hatch="////", edgecolor="white", linewidth=0),
         "v4": dict(color=TUNED, edgecolor="white", linewidth=0)}
FIELDS = [("experience.company F1", "Công ty"), ("experience.job_title F1", "Chức danh"),
          ("education.school F1", "Trường học"), ("personal_projects.name F1", "Dự án"),
          ("skills F1", "Kỹ năng"), ("certificates F1", "Chứng chỉ"),
          ("honours F1", "Giải thưởng"), ("languages F1", "Ngoại ngữ")]
MACRO = "F1 trung bình (macro)"
STAGE = {"A": "Trước hậu kiểm", "B": "Sau hậu kiểm"}
plt.style.use(HERE / "thesis.mplstyle")


def vn(x: float, d: int = 3) -> str:
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def thousands(x, _=None) -> str:
    return f"{int(round(x)):,}".replace(",", ".")


def comma(d: int):
    return FuncFormatter(lambda x, _: vn(x, d))


def save(fig, name: str) -> None:
    fig.savefig(OUT / f"{name}.png", metadata={"Software": None})
    plt.close(fig)


def vals(variant: str, model: str) -> dict:
    return ALL["variants"][variant]["values"][model]


# ---- EX-1: thành phần dữ liệu huấn luyện và độ dài mẫu
def training_data() -> None:
    t = D["training"]
    labels = [("generated", "CV sinh theo bố cục"), ("synthetic", "CV tổng hợp"),
              ("real_swap", "Bản hoán đổi từ\nCV thật"), ("real", "CV thật")]
    total = sum(t["by_source"].values())
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.85), width_ratios=[1, 1])
    ns = [t["by_source"][k] for k, _ in labels]
    from_pdf = {"real", "real_swap"}
    for flag, color, hatch, name in ((True, TEAL, "////", "Từ bộ 210 CV PDF (all_pdf)"), (False, "#a9b8ca", "", "Không từ all_pdf")):
        sel = [(x, n) for (k, x), n in zip(labels, ns) if (k in from_pdf) == flag]
        a.barh([labels.index(next(l for l in labels if l[1] == x)) for x, _ in sel], [n for _, n in sel], color=color, hatch=hatch,
               edgecolor="white", linewidth=0, height=0.6, label=name)
    a.set_yticks(range(len(labels)), [x for _, x in labels])
    fig.legend(*a.get_legend_handles_labels(), loc="outside lower center", ncols=2, handlelength=1.2)
    a.invert_yaxis()
    for i, n in enumerate(ns):
        a.text(n + 8, i, f"{n} ({vn(100 * n / total, 1)}%)", va="center", fontsize=9)
    a.set(xlim=(0, 860), xlabel="Số mẫu", title="a) Nguồn mẫu huấn luyện")
    a.grid(axis="y", visible=False)
    b.hist(t["token_lengths"], bins=range(500, 4097, 250), color=SEQ, edgecolor="white", linewidth=0.8)
    b.axvline(t["max_len"], color=INK, lw=1, ls="--")
    b.text(t["max_len"] - 50, b.get_ylim()[1] * 0.98, f"giới hạn {thousands(t['max_len'])}", ha="right", va="top", fontsize=9)
    b.set(xlabel="Số token của mẫu (lời nhắc + đầu ra)", ylabel="Số mẫu", title="b) Độ dài mẫu", xlim=(400, 4250))
    b.xaxis.set_major_formatter(FuncFormatter(thousands))
    b.set_xticks([1000, 2000, 3000, 4000])
    b.grid(axis="x", visible=False)
    save(fig, "EX-1")


# ---- EX-9: CV sinh theo bố cục và cấp bậc
def generated_grid() -> None:
    cells = {(lay, lev): n for lay, lev, n in D["training"]["generated_by_layout_level"]}
    layouts = sorted({k[0] for k in cells}, key=lambda x: int(x[1:]))
    levels = ["junior", "middle", "senior", "lead"]
    m = [[cells.get((lay, lev), 0) for lay in layouts] for lev in levels]
    fig, ax = plt.subplots(figsize=(W, 2.1))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("seq", ["#eef1f4", SEQ])
    ax.pcolormesh(m, cmap=cmap, vmin=0, vmax=15, edgecolors="white", linewidth=1.5)
    for i, row in enumerate(m):
        for j, n in enumerate(row):
            ax.text(j + 0.5, i + 0.5, n, ha="center", va="center", fontsize=9, color="white" if n >= 13 else INK)
        ax.text(len(layouts) + 0.15, i + 0.5, f"{sum(row)}", va="center", fontsize=9, fontweight="bold")
    for j in range(len(layouts)):
        ax.text(j + 0.5, -0.1, str(sum(r[j] for r in m)), ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax.text(len(layouts) + 0.15, -0.1, "Tổng", fontsize=9, va="bottom", fontweight="bold")
    ax.set_xticks([j + 0.5 for j in range(len(layouts))], layouts)
    ax.set_yticks([i + 0.5 for i in range(4)], levels)
    ax.tick_params(length=0)
    ax.invert_yaxis()
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set(xlabel="Bố cục", ylabel="Cấp bậc")
    ax.set_ylim(4, -0.45)
    save(fig, "EX-9")


# ---- EX-2: mất mát khi huấn luyện
def loss_curve() -> None:
    t = D["training"]
    fig, ax = plt.subplots(figsize=(W, 2.9))
    ax.plot(*zip(*t["train_loss"]), color="#9a9a9a", lw=1.3, label="Mất mát trên lô huấn luyện (mỗi 5 bước)")
    ax.plot(*zip(*t["dev_loss"]), color=TUNED, lw=2, marker="o", ms=5, label="Mất mát trên 60 mẫu theo dõi")
    ax.set_yscale("log")
    ax.set(xlabel="Bước huấn luyện", ylabel="Mất mát (thang log)", xlim=(0, 236), ylim=(0.003, 0.4))
    ax.set_yticks([0.005, 0.01, 0.02, 0.05, 0.1, 0.2])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}".replace(".", ",")))
    ax.yaxis.set_minor_formatter(FuncFormatter(lambda x, _: ""))
    ax.axvline(112, color=MUTED, lw=0.8, ls=":")
    ax.text(110, 0.0034, "hết epoch 1", fontsize=9, color=MUTED, ha="right")
    for (s, v), off in ((t["dev_loss"][0], (6, 4)), (t["dev_loss"][-1], (-2, -13))):
        ax.annotate(vn(v, 4), (s, v), xytext=off, textcoords="offset points", fontsize=9,
                    ha="left" if s < 100 else "center")
    ax.legend(loc="upper right")
    save(fig, "EX-2")


# ---- EX-3: phân nhóm 210 CV PDF
def test_split() -> None:
    c = D["test_counts"]
    parts = [("Đánh giá: nhãn do công cụ gán", c["bot_unseen"], SEQ, ""), ("Đánh giá: nhãn rà soát", c["reviewed_unseen"], "#a9b8ca", ""),
             ("Loại: đã dùng để huấn luyện", c["seen"], "#b4b4b4", ""), ("Loại: trùng người hoặc gần trùng văn bản", c["overlap"], "#c8c8c8", "...."),
             ("Loại: không có nhãn", c["no_label"], "#e6e6e6", "xxxx")]
    total, x = sum(p[1] for p in parts), 0
    fig, ax = plt.subplots(figsize=(W, 1.75))
    for name, n, color, hatch in parts:
        ax.barh(0, n, left=x, color=color, hatch=hatch, edgecolor="white", linewidth=1, height=0.5, label=f"{name} ({n})")
        if n > 10:
            ax.text(x + n / 2, 0, str(n), ha="center", va="center", fontsize=10, color="white" if color == SEQ else INK,
                    bbox=dict(fc=color, ec="none", pad=1.5) if hatch else None)
        x += n
    used = c["bot_unseen"] + c["reviewed_unseen"]
    ax.annotate("", (0, 0.36), (used, 0.36), arrowprops=dict(arrowstyle="|-|,widthA=0.25,widthB=0.25", color=INK, lw=0.8, shrinkA=0, shrinkB=0))
    ax.text(used / 2, 0.42, f"{used} CV dùng để đánh giá", ha="center", va="bottom", fontsize=9)
    ax.set(xlim=(0, total), ylim=(-0.3, 0.75), xlabel=f"Số CV (tổng {total})")
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(False)
    fig.legend(loc="outside lower center", ncols=2, handlelength=1.2, columnspacing=1.5)
    save(fig, "EX-3")


# ---- EX-4: F1 theo trường
def f1_fields() -> None:
    rows = FIELDS + [(MACRO, "F1 trung bình")]
    fig, axes = plt.subplots(1, 2, figsize=(W, 3.95), sharey=True)
    for ax, v in zip(axes, "AB"):
        for m, dy in (("base", -0.2), ("v4", 0.2)):
            xs = [vals(v, m)[k] for k, _ in rows]
            ys = [i + dy + (0.4 if i == len(FIELDS) else 0) for i in range(len(rows))]
            ax.barh(ys, xs, height=0.37, label=NAMES[m], **STYLE[m])
            for y, x in zip(ys, xs):
                ax.text(x + 0.015, y, vn(x), va="center", fontsize=8.5)
        ax.axhline(len(FIELDS) - 0.3, color="#b0b0b0", lw=0.8)
        ax.set(xlim=(0, 1.17), xlabel="F1", title=f"{'a' if v == 'A' else 'b'}) {STAGE[v]}")
        ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1])
        ax.xaxis.set_major_formatter(comma(1))
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks([i + (0.4 if i == len(FIELDS) else 0) for i in range(len(rows))], [n for _, n in rows])
    axes[0].invert_yaxis()
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncols=2)
    save(fig, "EX-4")


# ---- EX-5: chênh lệch và khoảng tin cậy
def forest() -> None:
    rows = FIELDS + [("full_name Acc", "Họ tên*"), ("email Acc", "Email*"), ("phone Acc", "Điện thoại*"), (MACRO, "F1 trung bình")]
    fig, axes = plt.subplots(1, 2, figsize=(W, 3.5), sharey=True, sharex=True)
    for ax, v in zip(axes, "AB"):
        ci = ALL["variants"][v]["diff_ci95"]
        for i, (k, _) in enumerate(rows):
            d, (lo, hi) = vals(v, "v4")[k] - vals(v, "base")[k], ci[k]
            sig = lo > 0 or hi < 0
            y = i + (0.4 if k == MACRO else 0)
            ax.plot([lo, hi], [y, y], color=TUNED if sig else "#8a8a8a", lw=1.8, solid_capstyle="butt")
            ax.plot(d, y, "o", ms=6, color=TUNED if sig else "white", mec=TUNED if sig else "#6a6a6a", mew=1.3)
        ax.axvline(0, color=INK, lw=0.9)
        ax.axhline(len(rows) - 1.3, color="#b0b0b0", lw=0.8)
        ax.set(title=f"{'a' if v == 'A' else 'b'}) {STAGE[v]}", xlabel="Chênh lệch (tinh chỉnh − gốc)")
        ax.xaxis.set_major_formatter(comma(1))
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks([i + (0.4 if k == MACRO else 0) for i, (k, _) in enumerate(rows)], [n for _, n in rows])
    axes[0].invert_yaxis()
    fig.legend([Line2D([], [], color=TUNED, lw=1.8, marker="o", ms=6), Line2D([], [], color="#8a8a8a", lw=1.8, marker="o", ms=6, mfc="white", mec="#6a6a6a")],
               ["KTC 95% không chứa 0", "KTC 95% chứa 0"], loc="outside upper center", ncols=2)
    save(fig, "EX-5")


# ---- EX-6: tỉ lệ bịa thông tin
def hallucination() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(W, 2.7), sharey=True)
    for ax, (key, title) in zip(axes, (("all_unseen", "a) 174 CV đánh giá"), ("reviewed_unseen", "b) 34 CV có nhãn rà soát"))):
        for m, dx in (("base", -0.18), ("v4", 0.18)):
            ys = [100 * R["sets"][key]["variants"][v]["values"][m]["hallucination_rate"] for v in "AB"]
            ax.bar([i + dx for i in range(2)], ys, width=0.33, label=NAMES[m], **STYLE[m])
            for i, y in enumerate(ys):
                ax.text(i + dx, y + 0.3, vn(y, 1) + "%", ha="center", fontsize=9)
        ax.set_xticks([0, 1], [STAGE["A"], STAGE["B"]])
        ax.set(title=title, ylim=(0, 18))
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Tỉ lệ bịa thông tin (%)")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncols=2)
    save(fig, "EX-6")


# ---- EX-7: phân bố F1 theo từng CV
def f1_hist() -> None:
    fig, axes = plt.subplots(2, 2, figsize=(W, 3.7), sharex=True, sharey=True)
    bins = [i / 10 for i in range(11)]
    for col, v in enumerate("AB"):
        for row, m in enumerate(("base", "v4")):
            ax, xs = axes[row][col], [x for x in D["per_cv"]["f1"][v][m] if x is not None]
            ax.hist(xs, bins=bins, color=STYLE[m]["color"], hatch=STYLE[m].get("hatch"), edgecolor="white", linewidth=0.8)
            med = statistics.median(xs)
            ax.axvline(med, color=INK, lw=1.2, ls="--")
            ax.text(med - 0.02, 0.97, f"trung vị {vn(med, 2)}", transform=ax.get_xaxis_transform(), ha="right", va="top", fontsize=9)
            ax.grid(axis="x", visible=False)
            if row == 0:
                ax.set_title(f"{'a' if v == 'A' else 'b'}) {STAGE[v]}")
            else:
                ax.set_xlabel("F1 của một CV")
            if col == 0:
                ax.set_ylabel(f"{NAMES[m]}\nSố CV")
    axes[0][0].set_ylim(0, axes[0][0].get_ylim()[1] * 1.15)
    axes[0][0].xaxis.set_major_formatter(comma(1))
    axes[0][0].set_xlim(0, 1)
    save(fig, "EX-7")


# ---- EX-8: thời gian theo số token đầu ra
def runtime() -> None:
    stops = [("max_tokens", "chạm giới hạn token"), ("long_string", "chuỗi quá dài"), ("repeated_value", "giá trị lặp lại")]
    fig, (a, b) = plt.subplots(1, 2, figsize=(W, 3.1), width_ratios=[1.5, 1])
    for m, c, mk in (("base", BASE, "^"), ("v4", TUNED, "o")):
        rs = D["per_cv"]["runtime"][m]
        ok, bad = [r for r in rs if not r["stop"]], [r for r in rs if r["stop"]]
        a.scatter([r["tokens"] for r in ok], [r["latency_s"] for r in ok], s=16, marker=mk, color=c, alpha=0.55, linewidths=0, label=NAMES[m])
        a.scatter([r["tokens"] for r in bad], [r["latency_s"] for r in bad], s=34, marker=mk, facecolor=c, edgecolor=INK, linewidths=1.1, zorder=3)
    h, l = a.get_legend_handles_labels()
    h.append(Line2D([], [], marker="o", ls="", mfc="white", mec=INK, mew=1.1, ms=6)); l.append("Viền đen: bị cắt hoặc lặp")
    a.legend(h, l, loc="upper left", handletextpad=0.3)
    a.set(xlabel="Số token đầu ra", ylabel="Thời gian (s/CV)", title="a) Thời gian theo độ dài đầu ra", xlim=(0, None), ylim=(0, 24))
    a.xaxis.set_major_formatter(FuncFormatter(thousands))
    shades, hatches = ["#333333", "#8a8a8a", "#cfcfcf"], ["", "////", ""]
    for x, m in enumerate(("base", "v4")):
        bottom = 0
        for (k, name), sh, ha in zip(stops, shades, hatches):
            n = sum(r["stop"] == k for r in D["per_cv"]["runtime"][m])
            b.bar(x, n, bottom=bottom, color=sh, hatch=ha, edgecolor="white", linewidth=1, width=0.5, label=name.capitalize() if x == 0 else None)
            if n:
                b.text(x + 0.3, bottom + n / 2, str(n), va="center", ha="left", fontsize=9)
            bottom += n
        b.text(x, bottom + 0.3, f"{bottom}", ha="center", fontsize=10, fontweight="bold")
    b.set_xticks([0, 1], ["Gốc", "Tinh chỉnh"])
    b.set(xlim=(-0.5, 1.6), ylim=(0, 26), ylabel="Số CV", title="b) Lý do bị cắt hoặc lặp")
    b.set_yticks([0, 5, 10, 15])
    h, l = b.get_legend_handles_labels()
    b.legend(h[::-1], l[::-1], loc="upper left")
    b.grid(axis="x", visible=False)
    save(fig, "EX-8")


if __name__ == "__main__":
    for f in (training_data, generated_grid, loss_curve, test_split, f1_fields, forest, hallucination, f1_hist, runtime):
        f()
