"""Render the interview evaluation and Mohler benchmark from a completed training run."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


MODEL_NAMES = {
    "original_runtime": "Luồng cũ",
    "original": "Ridge cũ + barem song ngữ",
    "interview_only": "Train dữ liệu phỏng vấn",
    "mohler_transfer": "Train Mohler + phỏng vấn",
}
MODEL_COLORS = ["#8093a8", "#b5c1ce", "#ca8046", "#126d70"]


def metrics_chart(metrics: dict, output: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14, 5.3), layout="constrained",
                             gridspec_kw={"width_ratios": [1.2, 1.2, 0.7]})
    width = 0.18
    fields = ["mae", "rmse"]
    for language, title, ax in zip(("vi", "en"), ("Phỏng vấn tiếng Việt", "Phỏng vấn tiếng Anh"),
                                   axes[:2], strict=True):
        group = metrics["interview_test"][language]
        for idx, (key, label) in enumerate(MODEL_NAMES.items()):
            bars = ax.bar(np.arange(2) + (idx - 1.5) * width, [group[key][field] for field in fields],
                          width, color=MODEL_COLORS[idx], label=label)
            ax.bar_label(bars, fmt="%.2f", fontsize=8, padding=3)
        ax.set_xticks([0, 1], ["MAE", "RMSE"])
        ax.set_title(title + f"  (n = {group['mohler_transfer']['n']})", loc="left", fontsize=11)
        ax.set_ylim(0, 5.5)
        ax.set_ylabel("Sai số điểm (thang 0–10)")
    ax = axes[2]
    group = metrics["mohler_test_shared_model"]
    ax.set_title(f"Mohler ASAG  (n = {group['mohler_model']['n']})", loc="left", fontsize=11)
    for idx, (name, label, color) in enumerate([
        ("mean_baseline", "Điểm trung bình train", "#8093a8"),
        ("mohler_model", "Ridge trên Mohler", "#126d70"),
    ]):
        bars = ax.bar(np.arange(2) + (idx - 0.5) * 0.28, [group[name][field] for field in fields],
                      0.28, color=color, label=label)
        ax.bar_label(bars, fmt="%.2f", fontsize=8, padding=3)
    ax.set_xticks([0, 1], ["MAE", "RMSE"])
    ax.set_ylim(0, 5.5)
    for ax in axes:
        ax.grid(axis="y", linewidth=0.7, color="#dde4ea")
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(loc="upper left", fontsize=8, frameon=False)
    axes[2].legend(loc="upper left", fontsize=8, frameon=False)
    fig.suptitle("Sai số trên câu hỏi được giữ riêng để kiểm thử", fontsize=15, fontweight="bold")
    fig.savefig(output / "so-sanh-sai-so.png", dpi=190)
    plt.close(fig)


def prediction_chart(interview: pd.DataFrame, mohler: pd.DataFrame, output: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(12.8, 4.8), layout="constrained")
    groups = [
        ("Tiếng Việt", interview.loc[interview["language"].eq("vi")], "mohler_transfer"),
        ("Tiếng Anh", interview.loc[interview["language"].eq("en")], "mohler_transfer"),
        ("Mohler ASAG", mohler, "mohler_model"),
    ]
    for (title, group, column), ax in zip(groups, axes, strict=True):
        ax.axline((0, 0), (10, 10), color="#7a8793", ls="--", linewidth=1)
        ax.scatter(group["target_score"], group[column], s=22, color="#126d70",
                   alpha=0.28 if title == "Mohler ASAG" else 0.55, linewidths=0)
        ax.set_title(f"{title}  (n = {len(group)})", loc="left", fontsize=11)
        ax.set(xlim=(-0.25, 10.25), ylim=(-0.25, 10.25), xlabel="Điểm nhãn", ylabel="Điểm dự đoán")
        ax.set_aspect("equal", adjustable="box")
        ax.grid(linewidth=0.55, color="#e0e6eb")
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle("Điểm dự đoán và điểm nhãn trên tập kiểm thử", fontsize=15, fontweight="bold")
    fig.savefig(output / "diem-du-doan-va-nhan.png", dpi=190)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    output = args.results
    metrics = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
    metrics_chart(metrics, output)
    prediction_chart(pd.read_csv(output / "interview_test_predictions.csv"),
                     pd.read_csv(output / "mohler_test_predictions.csv"), output)


if __name__ == "__main__":
    main()
