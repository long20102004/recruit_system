"""Sinh mã LaTeX (XeLaTeX) theo bố cục template.pdf."""
from __future__ import annotations

import os
import re
from pathlib import Path

from .model import Chapter, Section, P, UL, OL, Table, Figure, Code, Eq, PageBreak, Report, ASSETS, REPO, DIAG

FIG_DROP = REPO / "docs" / "reports" / "figures"
_SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
            "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
            "[": "{[}", "]": "{]}",   # tránh "\\ [..." bị hiểu là tham số khoảng cách của \\
            # ký tự toán học Unicode mà phông chữ thường không có glyph
            "ℝ": r"$\mathbb{R}$", "∈": r"$\in$", "⁺": r"$^{+}$", "⁻": r"$^{-}$", "ₖ": r"$_{k}$", "ₛ": r"$_{s}$",
            "ₜ": r"$_{t}$", "₌": r"$_{=}$"}
_CODE_BREAK = re.compile(r"(\\_|[./(,])")
_INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*)")


def esc(s: str) -> str:
    return "".join(_SPECIAL.get(c, c) for c in s)


def inline(s: str) -> str:
    out = []
    for part in _INLINE.split(s):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`"):
            out.append(r"\texttt{" + _CODE_BREAK.sub(r"\1\\allowbreak{}", esc(part[1:-1])) + "}")
        elif part.startswith("**") and part.endswith("**"):
            out.append(r"\textbf{" + esc(part[2:-2]) + "}")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(r"\textit{" + esc(part[1:-1]) + "}")
        else:
            out.append(esc(part))
    return "".join(out)


def figure_path(fig: Figure) -> Path | None:
    if fig.path is not None:
        return fig.path
    for ext in (".png", ".jpg", ".jpeg"):
        p = FIG_DROP / f"{fig.fid}{ext}"
        if p.exists():
            return p
    return None


def figure_layout(path: Path | None, override: str | None = None) -> str:
    """Cách đặt hình khi in A4.
    "landscape": sơ đồ rất ngang và dày (rộng ≥ 2500 px, tỉ lệ ≥ 2.4) — đặt trên trang ngang cho chữ đủ lớn;
    "diagram": sơ đồ UML/CSDL — dùng hết bề rộng dòng và cao tối đa gần cả trang;
    "normal": biểu đồ, ảnh chụp giao diện — giữ kích thước khai báo."""
    if path is None:
        return "normal"
    if override:
        return override
    if DIAG not in path.parents:
        return "normal"
    from PIL import Image
    w, h = Image.open(path).size
    return "landscape" if w >= 2500 and w / h >= 2.4 else "diagram"


def rel(p: Path, out_dir: Path) -> str:
    return Path(os.path.relpath(p, out_dir)).as_posix()


PREAMBLE = r"""\documentclass[a4paper,13pt]{extreport}
\usepackage{fontspec}
\usepackage{polyglossia}
\setdefaultlanguage{vietnamese}
\setmainfont{%(font)s}
\setmonofont{Liberation Mono}[Scale=0.85]
\usepackage[top=2.5cm,bottom=2.5cm,left=3cm,right=2cm,headheight=16pt]{geometry}
\usepackage{graphicx,float,longtable,booktabs,array,xcolor,tikz,setspace,enumitem}
\usepackage[labelsep=colon,font=small,labelfont=bf,textfont=it]{caption}
\usepackage{titlesec,fancyhdr,pdflscape}
\usepackage[hidelinks]{hyperref}
\setstretch{1.3}
\setlength{\parindent}{1cm}
\setlength{\parskip}{4pt}
\setlist{nosep,leftmargin=*,topsep=2pt}
\setlength{\emergencystretch}{3em}
\titleformat{\chapter}[display]{\bfseries\centering}{\large\MakeUppercase{\chaptername}\ \thechapter}{6pt}{\LARGE}
\titlespacing*{\chapter}{0pt}{-10pt}{18pt}
\titleformat{\section}{\bfseries\large}{\thesection}{0.6em}{}
\titleformat{\subsection}{\bfseries}{\thesubsection}{0.6em}{}
\titleformat{\subsubsection}{\bfseries\itshape}{}{0pt}{}
\titlespacing*{\subsubsection}{0pt}{8pt}{2pt}
\usepackage{amsmath,amssymb}
\renewcommand{\theequation}{\thechapter.\arabic{equation}}
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\fancyhead[L]{\small\nouppercase{\leftmark}}
\fancyhead[R]{\small\thepage}
\fancypagestyle{plain}{\fancyhf{}\renewcommand{\headrulewidth}{0pt}\fancyfoot[C]{\small\thepage}}
\renewcommand{\chaptermark}[1]{\markboth{\thechapter.\ #1}{}}
\newcommand{\missingfig}[1]{\fbox{\parbox[c][4.5cm][c]{0.86\linewidth}{\centering\itshape [Hình còn thiếu: #1]\\[4pt]\small Xem docs/reports/miss\_diagrams.md}}}
\newcommand{\dotlines}[1]{\foreach \i in {1,...,#1}{\noindent\makebox[\linewidth]{\dotfill}\\[6pt]}}
"""


def render(report: Report, out_dir: Path, font: str) -> str:
    m = report.meta
    L: list[str] = [PREAMBLE % {"font": font}, r"\begin{document}",
                    r"\renewcommand{\figurename}{Hình}\renewcommand{\tablename}{Bảng}",
                    r"\renewcommand{\listfigurename}{Danh sách hình vẽ}\renewcommand{\listtablename}{Danh sách bảng biểu}",
                    r"\renewcommand{\contentsname}{Mục lục}\renewcommand{\bibname}{Tài liệu tham khảo}"]

    # ---- Bìa
    frame = rel(ASSETS / "khung-bia.png", out_dir)
    logo = rel(ASSETS / "logo-ptit.png", out_dir)
    students = r" \\ & ".join(esc(s) for s in m["students"])
    L.append(rf"""\begin{{titlepage}}
\begin{{tikzpicture}}[remember picture,overlay]
\node at (current page.center) {{\includegraphics[width=0.92\paperwidth,height=0.95\paperheight]{{{frame}}}}};
\end{{tikzpicture}}
\centering\setstretch{{1.15}}
{{\bfseries {esc(m['school'])}\\ {esc(m['faculty'])}\\[-2pt]}}
\rule{{2cm}}{{0.4pt}}\ o0o\ \rule{{2cm}}{{0.4pt}}\\[1.2cm]
\includegraphics[width=3.6cm]{{{logo}}}\\[1.2cm]
{{\Huge\bfseries {esc(m['kind1'])}\\[6pt] {esc(m['kind2'])}}}\\[1cm]
\parbox{{0.86\linewidth}}{{\centering\large\bfseries {esc(m['title'])}}}\\[1.6cm]
\begin{{tabular}}{{@{{}}p{{5cm}}p{{8cm}}@{{}}}}
\bfseries Giảng viên hướng dẫn: & {esc(m['advisor'])} \\[6pt]
\bfseries Sinh viên thực hiện: & {students} \\[6pt]
\bfseries Niên khóa: & {esc(m['course'])} \\[6pt]
\bfseries Hệ đào tạo: & {esc(m['system'])}
\end{{tabular}}
\vfill
{esc(m['place_year'])}
\end{{titlepage}}""")

    # ---- Lời cảm ơn, nhận xét
    L.append(r"\pagenumbering{roman}\setcounter{page}{1}")
    L.append(r"\chapter*{Lời cảm ơn}\thispagestyle{plain}")
    L += [inline(p) + "\n" for p in report.front["thanks"]]
    signers = r"\\ ".join(esc(s) for s in m["signers"])
    L.append(rf"\vspace{{1em}}\begin{{flushright}}{esc(m['month_year'])}\\ \textbf{{Nhóm sinh viên thực hiện}}\\ {signers}\end{{flushright}}")
    for who in ("NHẬN XÉT CỦA GIẢNG VIÊN HƯỚNG DẪN", "NHẬN XÉT CỦA GIẢNG VIÊN PHẢN BIỆN"):
        L.append(rf"\chapter*{{{who}}}\thispagestyle{{plain}}\dotlines{{20}}")
        L.append(r"\noindent Điểm: \dotfill\ (bằng chữ: \dotfill)\\[1em]\begin{flushright}Hà Nội, ngày \dots\ tháng \dots\ năm \dots\\ \textbf{CÁN BỘ - GIẢNG VIÊN}\\ (ký, họ tên)\end{flushright}")
    L += [r"\tableofcontents", r"\listoffigures", r"\listoftables", r"\clearpage\pagenumbering{arabic}\setcounter{page}{1}"]

    # ---- Thân bài
    for b in report.body:
        if isinstance(b, Chapter):
            if b.numbered:
                L.append(rf"\chapter{{{inline(b.title)}}}")
            else:
                L.append(rf"\chapter*{{{inline(b.title)}}}\addcontentsline{{toc}}{{chapter}}{{{inline(b.title)}}}\markboth{{{inline(b.title)}}}{{}}")
        elif isinstance(b, Section):
            cmd = {1: "section", 2: "subsection", 3: "subsubsection"}[b.level]
            if b.numbered:
                L.append(rf"\{cmd}{{{inline(b.title)}}}")
            else:
                L.append(rf"\{cmd}*{{{inline(b.title)}}}\addcontentsline{{toc}}{{{cmd}}}{{{inline(b.title)}}}")
        elif isinstance(b, P):
            L.append(("" if b.indent else r"\noindent ") + inline(b.text) + "\n")
        elif isinstance(b, (UL, OL)):
            env = "itemize" if isinstance(b, UL) else "enumerate"
            L.append(rf"\begin{{{env}}}" + "".join(rf"\item {inline(i)}" + "\n" for i in b.items) + rf"\end{{{env}}}")
        elif isinstance(b, Table):
            spec = "".join(rf">{{\raggedright\arraybackslash}}p{{\dimexpr {w:.3f}\linewidth-2\tabcolsep\relax}}" for w in b.widths)
            kv = not b.header

            def cell(c: str, i: int) -> str:
                s = r"\newline ".join(inline(x) for x in c.split("\n"))
                return r"\textbf{" + s + "}" if kv and i == 0 else s
            rows = "\n".join(" & ".join(cell(c, i) for i, c in enumerate(r)) + r" \\ \midrule" for r in b.rows)
            rows = rows[: rows.rfind(r"\midrule")] + r"\bottomrule"
            if kv:
                heads = r"\toprule \endfirsthead \toprule \endhead"
            else:
                head = " & ".join(r"\textbf{" + inline(h) + "}" for h in b.header) + r" \\"
                heads = rf"\toprule {head} \midrule \endfirsthead" + "\n" + rf"\toprule {head} \midrule \endhead"
            L.append(rf"""{{\small\begin{{longtable}}{{@{{}}{spec}@{{}}}}
\caption{{{inline(b.caption)}}}\\
{heads}
{rows}
\end{{longtable}}}}""")
        elif isinstance(b, Eq):
            L.append(r"\begin{equation}" + b.latex + r"\end{equation}")
        elif isinstance(b, Figure):
            p = figure_path(b)
            mode = figure_layout(p, b.layout)
            width, height = (b.width, 0.72) if mode == "normal" else (1, 0.88 if mode == "diagram" else 0.8)
            body = (rf"\includegraphics[width={width}\linewidth,height={height}\textheight,keepaspectratio]{{{rel(p, out_dir)}}}"
                    if p else rf"\missingfig{{{esc(b.fid)}}}")
            fig = rf"\begin{{figure}}[H]\centering {body}\caption{{{inline(b.caption)}}}\end{{figure}}"
            if mode == "landscape":
                # hình ngang liền nhau dùng chung trang ngang
                if L and L[-1] == r"\end{landscape}":
                    L.pop()
                    L += [fig, r"\end{landscape}"]
                else:
                    L += [r"\begin{landscape}", fig, r"\end{landscape}"]
            else:
                L.append(fig)
        elif isinstance(b, Code):
            L.append(r"\begin{verbatim}" + "\n" + b.text + "\n" + r"\end{verbatim}")
        elif isinstance(b, PageBreak):
            L.append(r"\clearpage")

    # ---- Tài liệu tham khảo
    L.append(r"\begin{thebibliography}{99}\addcontentsline{toc}{chapter}{Tài liệu tham khảo}")
    L += [rf"\bibitem{{r{i}}} {esc(r)}" for i, r in enumerate(report.references, 1)]
    L.append(r"\end{thebibliography}")
    L.append(r"\end{document}")
    return "\n".join(L) + "\n"
