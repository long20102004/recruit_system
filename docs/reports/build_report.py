"""Sinh báo cáo đồ án HireLens theo docs/reports/template.pdf.

Đầu ra (trong docs/reports/):
  latex/main.tex          biên dịch: cd docs/reports/latex && xelatex main.tex (chạy 2 lần cho mục lục)
  HireLens_BaoCao.docx    mở bằng Word, chọn Yes khi được hỏi cập nhật field (mục lục, danh sách hình/bảng)
  miss_diagrams.md        hình còn thiếu, để vẽ bằng Visual Paradigm

Chạy:  python docs/reports/build_report.py [--font "P052"]
Cần:   python-docx, Pillow.  Hình bổ sung: lưu docs/reports/figures/<mã hình>.png rồi chạy lại.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from report_src.model import Chapter, Figure, P, Report  # noqa: E402
from report_src.content_intro import META, THANKS, INTRO, CH1  # noqa: E402
from report_src.content_ch2 import CH2  # noqa: E402
from report_src.content_ch3 import CH3  # noqa: E402
from report_src.content_ch4 import CH4, CONCLUSION, REFERENCES  # noqa: E402
from report_src.content_missing import MISSING, SCREENSHOTS  # noqa: E402
from report_src import render_latex, render_docx, render_missing  # noqa: E402


def resolve_figure_refs(body: list) -> list:
    """Thay {fig:<mã hình>} trong đoạn văn bằng "Hình n.k", đánh số như bộ sinh LaTeX và DOCX."""
    numbers, chapter, count = {}, 0, 0
    for b in body:
        if isinstance(b, Chapter) and b.numbered:
            chapter, count = chapter + 1, 0
        elif isinstance(b, Figure):
            count += 1
            numbers[b.fid] = f"Hình {chapter}.{count}"
    for b in body:
        if isinstance(b, P):
            b.text = re.sub(r"\{fig:([\w-]+)\}", lambda m: numbers[m[1]], b.text)
    return body


def build_report() -> Report:
    return Report(meta=META, front={"thanks": THANKS},
                  body=resolve_figure_refs([*INTRO, *CH1, *CH2, *CH3, *CH4, *CONCLUSION]),
                  references=REFERENCES, missing=MISSING)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", default="Liberation Serif", help="font chính cho LaTeX (cần đủ dấu tiếng Việt)")
    args = ap.parse_args()
    report = build_report()

    latex_dir = HERE / "latex"
    latex_dir.mkdir(exist_ok=True)
    (latex_dir / "main.tex").write_text(render_latex.render(report, latex_dir, args.font), encoding="utf-8")
    render_docx.render(report, HERE / "HireLens_BaoCao.docx")
    (HERE / "miss_diagrams.md").write_text(render_missing.render(report, SCREENSHOTS), encoding="utf-8")
    print("Đã sinh:", latex_dir / "main.tex", HERE / "HireLens_BaoCao.docx", HERE / "miss_diagrams.md", sep="\n  ")


if __name__ == "__main__":
    main()
