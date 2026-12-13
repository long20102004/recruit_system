"""Compare the two Module 3 versions on held-out paraphrase groups."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def run(folder: Path) -> None:
    results = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))["new_challenge"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.1), layout="constrained")
    positions = np.arange(2)
    panels = [
        ("mae", "Sai số chấm điểm (MAE)", "Điểm", 0.18),
        ("paraphrase_gap", "Chênh điểm giữa hai câu đủ ý", "Điểm", 0.18),
        ("ordered_groups", "Nhóm xếp đúng thứ tự", "Số nhóm trên 8", 0.8),
    ]
    for ax, (key, title, unit, margin) in zip(axes, panels, strict=True):
        maximum = 0
        for i, (name, color) in enumerate((("v1", "#8495aa"), ("v2", "#086a68"))):
            values = [results[language][name][key] for language in ("en", "vi")]
            maximum = max(maximum, *values)
            bars = ax.bar(positions + (.36 * i - .18), values, .36, label=name.upper(), color=color)
            labels = [f"{value:g}/8" if key == "ordered_groups" else f"{value:.2f}" for value in values]
            ax.bar_label(bars, labels, padding=3)
        ax.set_title(title, loc="left", fontsize=11)
        ax.set_xticks(positions, ["Tiếng Anh", "Tiếng Việt"])
        ax.set_ylabel(unit)
        ax.set_ylim(0, max(8 if key == "ordered_groups" else 1, maximum) + margin)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="y", color="#e0e7ed", linewidth=.7)
        ax.set_axisbelow(True)
    axes[0].legend(frameon=False)
    fig.suptitle("Module 3 trên 64 câu trả lời mới được giữ riêng", fontweight="bold")
    fig.savefig(folder / "so-sanh-do-on-dinh.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    run(parser.parse_args().results)
