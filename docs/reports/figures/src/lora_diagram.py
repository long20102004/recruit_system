"""Vẽ Hình 3.3 (LoRA), chữ đúng cỡ khi in: bề rộng 6,1 inch.

    docs/_build/.plotenv/bin/python docs/reports/figures/src/lora_diagram.py
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
plt.style.use(HERE / "thesis.mplstyle")
plt.rcParams["mathtext.fontset"] = "stix"
fig, ax = plt.subplots(figsize=(6.1, 2.75), layout=None)
ax.set(xlim=(0, 100), ylim=(0, 45)); ax.axis("off")

def box(x, y, w, h, title, body, fc, ec):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fc, ec=ec, lw=1.2))
    n = body.count("\n") + 1 if body else 0
    ax.text(x + w / 2, y + h / 2 + 1.9 * n, title, ha="center", va="center", fontsize=12, fontweight="bold")
    if body: ax.text(x + w / 2, y + h / 2 - 2.1, body, ha="center", va="center", fontsize=10.5, linespacing=1.25)

def arrow(a, b):
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color="#444444", lw=1.2, shrinkA=0, shrinkB=0, mutation_scale=11))

box(1, 16, 15, 13, "x", "đầu vào", "#eeeeee", "#808080")
box(25, 27, 35, 16, "$\\mathbf{W_0}$ (d × k)", "trọng số gốc, giữ cố định\n(lượng tử hóa 4 bit)", "#deeaf6", "#2e75b6")
box(25, 3, 15, 15, "A (r × k)", "được học", "#fbe5d6", "#c55a11")
box(45, 3, 15, 15, "B (d × r)", "được học", "#fbe5d6", "#c55a11")
box(68, 17.5, 8, 10, "+", "", "white", "#808080")
box(83, 14.5, 16, 16, "h", "$W_0x+\\frac{\\alpha}{r}BAx$", "#e2efda", "#548235")
arrow((16, 24.5), (25, 35)); arrow((16, 20.5), (25, 10.5)); arrow((40, 10.5), (45, 10.5))
arrow((60, 35), (68, 25)); arrow((60, 10.5), (68, 20)); arrow((76, 22.5), (83, 22.5))
fig.savefig(HERE.parent / "lora.png", dpi=300, metadata={"Software": None})
