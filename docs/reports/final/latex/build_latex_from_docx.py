"""Build a LaTeX (XeLaTeX) version of the report from the final Word file.

    python build_latex_from_docx.py <report.docx> [--out out] [--font "Liberation Serif"]
    cd out && latexmk -xelatex main.tex

The Word file is the source of truth: text, tables, figures, captions and equations are read from it.
Figure/table/equation numbers are copied from the Word captions, so cross-references in the text stay valid.
Front matter: cover, thanks, two review pages, table of contents and lists, without page numbers;
page numbering starts at 1 on MỞ ĐẦU (same as the Word file).
Needs: lxml.
"""
from __future__ import annotations

import argparse
import re
import shutil
import zipfile
from pathlib import Path

from lxml import etree

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "v": "urn:schemas-microsoft-com:vml",
}
W = "{%s}" % NS["w"]
M = "{%s}" % NS["m"]

# ---------------------------------------------------------------- escaping
_SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
            "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
            "[": "{[}", "]": "{]}", " ": "~",
            "≤": r"$\le$", "≥": r"$\ge$", "×": r"$\times$", "→": r"$\rightarrow$", "←": r"$\leftarrow$",
            "≈": r"$\approx$", "∈": r"$\in$", "≪": r"$\ll$", "∥": r"$\parallel$", "⋅": r"$\cdot$",
            "α": r"$\alpha$", "β": r"$\beta$", "λ": r"$\lambda$", "σ": r"$\sigma$", "Δ": r"$\Delta$",
            "θ": r"$\theta$", "μ": r"$\mu$", "ε": r"$\varepsilon$", "√": r"$\surd$", "∞": r"$\infty$",
            "₀": r"$_0$", "₁": r"$_1$", "₂": r"$_2$", "ᵀ": r"$^{T}$", "⁻": r"$^{-}$", "¹": r"$^{1}$",
            "ℝ": r"$\mathbb{R}$", "∑": r"$\sum$", "≠": r"$\neq$", "±": r"$\pm$", "↔": r"$\leftrightarrow$",
            "⇒": r"$\Rightarrow$", "∣": r"$\mid$", "‖": r"$\Vert$"}
_URL = re.compile(r"(https?://[^\s,;)\]]+[^\s,;.)\]])")


def esc(s: str) -> str:
    out = []
    for part in _URL.split(s):
        if _URL.fullmatch(part):
            out.append(r"\url{" + part.replace("%", r"\%").replace("#", r"\#") + "}")
        else:
            out.append(_breakable("".join(_SPECIAL.get(c, c) for c in part)))
    return "".join(out)


_LONG = re.compile(r"[^\s]{10,}")


def _breakable(s: str) -> str:
    """Let long tokens (paths, identifiers) break after / _ : . and at camelCase boundaries."""
    def fix(m):
        t = m.group(0)
        if "$" in t or "\\url" in t:
            return t
        t = re.sub(r"(/|\\_|:|\.(?=[A-Za-z]))", r"\1\\allowbreak{}", t)
        return re.sub(r"(?<=[a-z])(?=[A-Z])", r"\\allowbreak{}", t)
    return _LONG.sub(fix, s)


# ---------------------------------------------------------------- OMML -> LaTeX
_MCHR = {"α": r"\alpha ", "β": r"\beta ", "λ": r"\lambda ", "σ": r"\sigma ", "Δ": r"\Delta ", "θ": r"\theta ",
         "μ": r"\mu ", "ε": r"\varepsilon ", "π": r"\pi ", "×": r"\times ", "⋅": r"\cdot ", "·": r"\cdot ",
         "∈": r"\in ", "≪": r"\ll ", "≤": r"\le ", "≥": r"\ge ", "∥": r"\Vert ", "∣": r"\mid ", "−": "-",
         "≈": r"\approx ", "→": r"\to ", "∞": r"\infty ", "…": r"\ldots ", " ": r"\quad ",
         " ": r"\,", "%": r"\%", "{": r"\{", "}": r"\}", "#": r"\#", "&": r"\&", "_": r"\_"}
_FUNCS = {"cos": r"\cos", "sin": r"\sin", "log": r"\log", "exp": r"\exp", "min": r"\min", "max": r"\max",
          "argmin": r"\operatorname*{arg\,min}", "argmax": r"\operatorname*{arg\,max}"}
_NARY = {"∑": r"\sum", "∏": r"\prod", "∫": r"\int", "⋃": r"\bigcup", "⋂": r"\bigcap"}
_ACC = {"̂": r"\hat", "̃": r"\tilde", "̄": r"\bar", "̅": r"\overline", "⃗": r"\vec",
        "̇": r"\dot"}


def _mtext(t: str) -> str:
    out = []
    for tok in re.findall(r"[A-Za-z]{2,}|.", t, flags=re.S):
        if tok in _FUNCS:
            out.append(_FUNCS[tok] + " ")
        elif len(tok) > 1 and tok.islower():          # words such as score, confidence
            out.append(r"\mathrm{" + tok + "}")
        elif len(tok) > 1:                             # products of variables such as BA, Xw
            out.append(tok)
        elif tok.isalpha() and not tok.isascii() and tok not in _MCHR:
            out.append(r"\text{" + tok + "}")
        elif tok == " ":
            out.append(" ")
        else:
            out.append(_MCHR.get(tok, tok))
    return "".join(out)


def _arg(el, name):
    c = el.find(M + name)
    return omml(c) if c is not None else ""


def _prop(el, prop, name, default=None):
    p = el.find(M + prop)
    if p is None:
        return default
    c = p.find(M + name)
    return c.get(M + "val", default) if c is not None else default


def omml(el) -> str:
    out = []
    for c in el:
        tag = etree.QName(c).localname
        if tag == "r":
            txt = "".join(t.text or "" for t in c.iter(M + "t"))
            out.append(r"\ " if txt and not txt.strip() else _mtext(txt))   # Word spacer run
        elif tag == "f":
            out.append(r"\frac{" + _arg(c, "num") + "}{" + _arg(c, "den") + "}")
        elif tag == "sSub":
            out.append("{" + _arg(c, "e") + "}_{" + _arg(c, "sub") + "}")
        elif tag == "sSup":
            out.append("{" + _arg(c, "e") + "}^{" + _arg(c, "sup") + "}")
        elif tag == "sSubSup":
            out.append("{" + _arg(c, "e") + "}_{" + _arg(c, "sub") + "}^{" + _arg(c, "sup") + "}")
        elif tag == "nary":
            op = _NARY.get(_prop(c, "naryPr", "chr", "∫"), r"\sum")
            sub, sup = _arg(c, "sub"), _arg(c, "sup")
            hide = _prop(c, "naryPr", "supHide") in ("1", "on", "true")
            out.append(op + (("_{" + sub + "}") if sub else "") + (("^{" + sup + "}") if sup and not hide else "")
                       + " " + _arg(c, "e"))
        elif tag == "d":
            beg = _prop(c, "dPr", "begChr", "(")
            end = _prop(c, "dPr", "endChr", ")")
            sep = _prop(c, "dPr", "sepChr", ",")
            inner = sep.join(omml(e) for e in c.findall(M + "e"))
            fix = lambda ch: {"{": r"\{", "}": r"\}", "‖": r"\Vert", "∥": r"\Vert", "|": "|", "": "."}.get(ch, ch)
            out.append(r"\left" + fix(beg) + " " + inner + r" \right" + fix(end))
        elif tag == "func":
            out.append(_arg(c, "fName") + "{" + _arg(c, "e") + "}")
        elif tag == "limLow":
            out.append("{" + _arg(c, "e") + "}_{" + _arg(c, "lim") + "}")
        elif tag == "limUpp":
            out.append("{" + _arg(c, "e") + "}^{" + _arg(c, "lim") + "}")
        elif tag == "acc":
            chr_ = _prop(c, "accPr", "chr", "̂")
            out.append(_ACC.get(chr_, r"\hat") + "{" + _arg(c, "e") + "}")
        elif tag == "bar":
            out.append(r"\overline{" + _arg(c, "e") + "}")
        elif tag == "rad":
            deg = _arg(c, "deg")
            out.append(r"\sqrt" + (("[" + deg + "]") if deg else "") + "{" + _arg(c, "e") + "}")
        elif tag in ("e", "num", "den", "sub", "sup", "lim", "fName", "box", "oMath"):
            out.append(omml(c))
        elif tag == "eqArr":
            out.append(r"\begin{aligned}" + r"\\ ".join(omml(e) for e in c.findall(M + "e")) + r"\end{aligned}")
        elif tag.endswith("Pr"):
            continue
        else:
            out.append(omml(c))
    return re.sub(r"[ ]{2,}", " ", "".join(out)).strip()


# ---------------------------------------------------------------- runs -> inline LaTeX
def _rpr_flags(r):
    rpr = r.find(W + "rPr")
    if rpr is None:
        return False, False, False

    def on(name):
        e = rpr.find(W + name)
        return e is not None and e.get(W + "val", "true") not in ("0", "false")
    fonts = rpr.find(W + "rFonts")
    mono = fonts is not None and any(k in (fonts.get(W + "ascii") or "") for k in ("Mono", "Courier", "Consolas"))
    return on("b"), on("i"), mono


def runs_latex(p) -> str:
    """Inline content of a paragraph: text with bold/italic/mono, inline math, line breaks."""
    pieces: list[tuple[str, tuple]] = []
    for node in p.iter(W + "r", M + "oMath"):
        if node.tag == M + "oMath":
            if node.getparent().tag != M + "oMathPara":
                pieces.append(("$" + omml(node) + "$", ("math",)))
            continue
        if any(a.tag == M + "oMath" for a in node.iterancestors()):
            continue
        fl = _rpr_flags(node)
        for c in node:
            if c.tag == W + "t":
                pieces.append((c.text or "", fl))
            elif c.tag == W + "tab":
                pieces.append((" ", fl))
            elif c.tag == W + "br" and c.get(W + "type") not in ("page", "column"):
                pieces.append(("\n", fl))
    out, buf, cur = [], [], None

    def flush():
        if not buf:
            return
        s = esc("".join(buf)).replace("\n", r"\newline ")
        if cur and cur != ("math",):
            b, i, mono = cur
            if mono:
                s = r"\texttt{" + s + "}"
            if i:
                s = r"\textit{" + s + "}"
            if b:
                s = r"\textbf{" + s + "}"
        out.append(s)
        buf.clear()
    for text, fl in pieces:
        if fl == ("math",):
            flush()
            cur = None
            out.append(text)
            continue
        if fl != cur:
            flush()
            cur = fl
        buf.append(text)
    flush()
    return "".join(out).strip()


def ptext(p) -> str:
    return "".join(t.text or "" for t in p.iter(W + "t"))


def pstyle(p) -> str:
    s = p.find(f"{W}pPr/{W}pStyle")
    return s.get(W + "val") if s is not None else ""


def all_bold(p) -> bool:
    rs = [r for r in p.iter(W + "r") if (r.findtext(W + "t") or "").strip()]
    return bool(rs) and all(_rpr_flags(r)[0] for r in rs)


# ---------------------------------------------------------------- builder
class Builder:
    def __init__(self, docx: Path, out: Path):
        self.z = zipfile.ZipFile(docx)
        self.out = out
        (out / "media").mkdir(parents=True, exist_ok=True)
        rels = etree.fromstring(self.z.read("word/_rels/document.xml.rels"))
        self.rels = {r.get("Id"): r.get("Target") for r in rels}
        self.body = etree.fromstring(self.z.read("word/document.xml")).find(W + "body")
        self.L: list[str] = []
        self.chapter = 0

    def image(self, rid: str) -> str:
        target = "word/" + self.rels[rid]
        name = Path(target).name
        dst = self.out / "media" / name
        if not dst.exists():
            dst.write_bytes(self.z.read(target))
        return "media/" + name

    def figure(self, rids: list[str], caption: str | None):
        imgs = " ".join(r"\includegraphics[width=\linewidth,height=0.72\textheight,keepaspectratio]{" + self.image(r) + "}"
                        for r in rids)
        cap = ""
        if caption:
            m = re.match(r"Hình\s+(\d+)\.(\d+)\s*:\s*(.*)", caption)
            if m:
                cap = (rf"\setcounter{{figure}}{{{int(m.group(2)) - 1}}}\renewcommand{{\thefigure}}{{{m.group(1)}.\arabic{{figure}}}}"
                       rf"\caption{{{esc(m.group(3))}}}")
            else:
                cap = r"\caption*{" + esc(caption) + "}"
        self.L.append(rf"\begin{{figure}}[H]\centering {imgs}{cap}\end{{figure}}")

    def table(self, tbl, caption: str | None):
        grid = [int(g.get(W + "w")) for g in tbl.iter(W + "gridCol")]
        total = sum(grid) or 1
        widths = [g / total for g in grid]
        spec = "".join(rf">{{\raggedright\arraybackslash}}p{{\dimexpr {w:.3f}\linewidth-2\tabcolsep\relax}}" for w in widths)
        head, body = [], []
        for tr in tbl.findall(W + "tr"):
            cells, col = [], 0
            for tc in tr.findall(W + "tc"):
                span_el = tc.find(f"{W}tcPr/{W}gridSpan")
                span = int(span_el.get(W + "val")) if span_el is not None else 1
                vm = tc.find(f"{W}tcPr/{W}vMerge")
                txt = "" if (vm is not None and vm.get(W + "val") in (None, "continue")) else \
                    r"\newline ".join(s for s in (runs_latex(p) for p in tc.findall(W + "p")) if s)
                if span > 1:
                    w = sum(widths[col:col + span])
                    txt = rf"\multicolumn{{{span}}}{{>{{\raggedright\arraybackslash}}p{{\dimexpr {w:.3f}\linewidth-2\tabcolsep\relax}}}}{{{txt}}}"
                cells.append(txt)
                col += span
            row = " & ".join(cells) + r" \\"
            is_head = tr.find(f"{W}trPr/{W}tblHeader") is not None and not body
            (head if is_head else body).append(row)
        cap, setup = "", ""
        if caption:
            m = re.match(r"Bảng\s+(\d+)\.(\d+)\s*:\s*(.*)", caption)
            if m:
                setup = (rf"\setcounter{{table}}{{{int(m.group(2)) - 1}}}"
                         rf"\renewcommand{{\thetable}}{{{m.group(1)}.\arabic{{table}}}}")
                cap = rf"\caption{{{esc(m.group(3))}}}\\"
            else:
                cap = r"\caption*{" + esc(caption) + r"}\\"
        hb = "\n".join(r"\rowcolor{black!8}" + h for h in head)
        first = rf"\toprule {hb} \midrule \endfirsthead" + "\n" + rf"\toprule {hb} \midrule \endhead" if head \
            else r"\toprule \endfirsthead \toprule \endhead"
        rows = "\n\\midrule\n".join(body) + "\n" + r"\bottomrule"
        self.L.append(rf"""{{\small{setup}\begin{{longtable}}{{@{{}}{spec}@{{}}}}
{cap}
{first}
{rows}
\end{{longtable}}}}""")

    def heading(self, p, style: str):
        t = ptext(p).strip()
        if style == "Heading1":
            m = re.match(r"CHƯƠNG\s+(\d+)\.?\s*(.*)", t)
            if m:
                self.chapter = int(m.group(1))
                self.L.append(r"\chapter{" + esc(m.group(2)) + "}")
            else:
                self.L.append(rf"\chapter*{{{esc(t)}}}\addcontentsline{{toc}}{{chapter}}{{{esc(t)}}}\markboth{{{esc(t)}}}{{}}")
            return
        cmd = "section" if style == "Heading2" else "subsection"
        m = re.match(r"(\d+(?:\.\d+)+)\s+(.*)", t)
        if m:
            self.L.append(rf"\{cmd}{{{esc(m.group(2))}}}")
        else:
            self.L.append(rf"\{cmd}*{{{esc(t)}}}\addcontentsline{{toc}}{{{cmd}}}{{{esc(t)}}}")

    def run(self, start_text: str = "MỞ ĐẦU", refs_text: str = "TÀI LIỆU THAM KHẢO"):
        kids = list(self.body)
        i0 = next(i for i, k in enumerate(kids) if k.tag == W + "p" and ptext(k).strip() == start_text)
        i = i0
        refs: list[str] = []
        in_refs = False
        pending_caption_tbl = None
        bullets: list[str] = []

        def flush_list():
            if bullets:
                self.L.append(r"\begin{itemize}" + "".join(r"\item " + b + "\n" for b in bullets) + r"\end{itemize}")
                bullets.clear()
        while i < len(kids):
            k = kids[i]
            i += 1
            if k.tag == W + "tbl":
                flush_list()
                omp = k.find(f".//{M}oMathPara")
                if omp is not None and pending_caption_tbl is None:
                    # layout table: equation in one cell, its number "(n.k)" in another
                    m = re.search(r"\((\d+\.\d+)\)", ptext(k))
                    body = omml(omp.find(M + "oMath"))
                    self.L.append(r"\begin{equation}" + body + (rf"\tag{{{m.group(1)}}}" if m else r"\notag")
                                  + r"\end{equation}")
                    continue
                self.table(k, pending_caption_tbl)
                pending_caption_tbl = None
                continue
            if k.tag != W + "p":
                continue
            st, t = pstyle(k), ptext(k).strip()
            if in_refs:
                if t:
                    refs.append(re.sub(r"^\[\d+\]\s*", "", t))
                continue
            if st == "Heading1" and t == refs_text:
                flush_list()
                in_refs = True
                continue
            rids = [b.get("{%s}embed" % NS["r"]) for b in k.iter("{%s}blip" % NS["a"])]
            rids += [b.get("{%s}id" % NS["r"]) for b in k.iter("{%s}imagedata" % NS["v"])]
            if rids:
                flush_list()
                cap = None
                if i < len(kids) and kids[i].tag == W + "p" and pstyle(kids[i]) == "HLFigureCaption":
                    cap = ptext(kids[i]).strip()
                    i += 1
                self.figure([r for r in rids if r], cap)
                continue
            if st == "HLTableCaption":
                pending_caption_tbl = t
                continue
            if st == "HLFigureCaption":      # caption without picture above it
                self.L.append(r"\begin{center}\small\textit{" + esc(t) + r"}\end{center}")
                continue
            omp = k.find(f".//{M}oMathPara")
            if omp is not None:
                flush_list()
                tag = None
                if i < len(kids) and kids[i].tag == W + "p" and re.fullmatch(r"\(\d+\.\d+\)", ptext(kids[i]).strip()):
                    tag = ptext(kids[i]).strip()[1:-1]
                    i += 1
                m = re.search(r"\((\d+\.\d+)\)\s*$", t)
                tag = tag or (m.group(1) if m else None)
                body = omml(omp.find(M + "oMath"))
                self.L.append(r"\begin{equation}" + body + (rf"\tag{{{tag}}}" if tag else r"\notag") + r"\end{equation}")
                continue
            if st in ("Heading1", "Heading2", "Heading3"):
                flush_list()
                self.heading(k, st)
                continue
            if not t:
                continue
            if k.find(f"{W}pPr/{W}numPr") is not None:
                bullets.append(runs_latex(k))
                continue
            flush_list()
            if all_bold(k) and len(t) < 120 and not t.endswith((".", ":")):
                self.L.append(rf"\subsubsection*{{{esc(t)}}}")
                continue
            self.L.append(runs_latex(k) + "\n")
        flush_list()
        return refs

    def front(self):
        kids = list(self.body.iter(W + "p"))      # cover labels/values sit inside a layout table
        txt = [ptext(k).strip() for k in kids]
        cover = txt[:txt.index("LỜI CẢM ƠN")]
        ti = txt.index("LỜI CẢM ƠN")
        thanks, j = [], ti + 1
        while txt[j] and not txt[j].startswith("Hà Nội"):
            thanks.append(txt[j]); j += 1
        tail = []
        while txt[j]:
            tail.append(txt[j]); j += 1
        return cover, thanks, tail


PREAMBLE = r"""\documentclass[a4paper,13pt]{extreport}
\usepackage{fontspec}
\usepackage{polyglossia}
\setdefaultlanguage{vietnamese}
\setmainfont{%(font)s}
\setmonofont{Liberation Mono}[Scale=0.85]
\usepackage[top=2.5cm,bottom=2.5cm,left=3cm,right=2cm,headheight=16pt]{geometry}
\usepackage{graphicx,float,longtable,booktabs,array,setspace,enumitem,tikz}
\usepackage[table]{xcolor}
\usepackage[labelsep=colon,font=small,labelfont=bf,textfont=it]{caption}
\usepackage{titlesec,fancyhdr,amsmath,amssymb}
\usepackage[hidelinks]{hyperref}
\usepackage{xurl}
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
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\fancyhead[L]{\small\nouppercase{\leftmark}}
\fancyhead[R]{\small\thepage}
\fancypagestyle{plain}{\fancyhf{}\renewcommand{\headrulewidth}{0pt}\fancyfoot[C]{\small\thepage}}
\renewcommand{\chaptermark}[1]{\markboth{\thechapter.\ #1}{}}
\newcommand{\dotlines}[1]{\foreach \i in {1,...,#1}{\noindent\makebox[\linewidth]{\dotfill}\\[6pt]}}
"""


def build(docx: Path, out: Path, font: str):
    out.mkdir(parents=True, exist_ok=True)
    b = Builder(docx, out)
    cover, thanks, tail = b.front()
    refs = b.run()
    body = b.L
    c = [esc(x) for x in cover if x and not set(x) <= set("─ o0")]
    # cover lines: school, faculty, kind1, kind2, title, labels/values..., place-year
    lab = {cover[k].rstrip(":"): cover[k + 1] for k in range(len(cover) - 1) if cover[k].endswith(":")}
    students = re.split(r"(?<=\d)(?=[A-ZÀ-Ỹ][a-zà-ỹ])", lab.get("Sinh viên thực hiện", ""))
    L = [PREAMBLE % {"font": font}, r"\begin{document}",
         r"\renewcommand{\figurename}{Hình}\renewcommand{\tablename}{Bảng}",
         r"\renewcommand{\listfigurename}{Danh sách hình vẽ}\renewcommand{\listtablename}{Danh sách bảng biểu}",
         r"\renewcommand{\contentsname}{Mục lục}",
         r"\pagenumbering{gobble}",
         rf"""\begin{{titlepage}}\centering\setstretch{{1.15}}
{{\bfseries {c[0]}\\ {c[1]}}}\\[4pt] \rule{{2cm}}{{0.4pt}}\ o0o\ \rule{{2cm}}{{0.4pt}}\\[2cm]
{{\Huge\bfseries {esc(cover[4])}\\[6pt] {esc(cover[5])}}}\\[1.5cm]
\parbox{{0.9\linewidth}}{{\centering\large\bfseries {esc(cover[6])}}}\\[2cm]
\begin{{tabular}}{{@{{}}p{{5cm}}p{{8.5cm}}@{{}}}}
\bfseries Giảng viên hướng dẫn: & {esc(lab.get('Giảng viên hướng dẫn', ''))} \\[6pt]
\bfseries Sinh viên thực hiện: & {r' \\ & '.join(esc(s) for s in students)} \\[6pt]
\bfseries Niên khóa: & {esc(lab.get('Niên khóa', ''))} \\[6pt]
\bfseries Hệ đào tạo: & {esc(lab.get('Hệ đào tạo', ''))}
\end{{tabular}}
\vfill {esc(cover[-1] if cover[-1] else 'Hà Nội, 2026')}
\end{{titlepage}}""",
         r"\chapter*{LỜI CẢM ƠN}\thispagestyle{empty}"]
    L += [esc(p) + "\n" for p in thanks]
    L.append(r"\vspace{1em}\begin{flushright}" + r"\\ ".join(
        (r"\textbf{" + esc(x) + "}") if x.startswith("Nhóm") else esc(x) for x in tail) + r"\end{flushright}")
    for who in ("NHẬN XÉT CỦA GIẢNG VIÊN HƯỚNG DẪN", "NHẬN XÉT CỦA GIẢNG VIÊN PHẢN BIỆN"):
        L.append(rf"\chapter*{{{who}}}\thispagestyle{{empty}}\dotlines{{18}}")
        L.append(r"\noindent Điểm: \dotfill\ (bằng chữ: \dotfill)\\[1em]\begin{flushright}Hà Nội, ngày \dots\ tháng \dots\ năm \dots\\ \textbf{CÁN BỘ - GIẢNG VIÊN}\\ (ký, họ tên)\end{flushright}")
    L += [r"\tableofcontents\thispagestyle{empty}", r"\listoffigures\thispagestyle{empty}",
          r"\listoftables\thispagestyle{empty}",
          r"\clearpage\pagenumbering{arabic}\setcounter{page}{1}"]
    L += body
    L.append(r"\renewcommand{\bibname}{TÀI LIỆU THAM KHẢO}")
    L.append(r"\begin{thebibliography}{99}\addcontentsline{toc}{chapter}{TÀI LIỆU THAM KHẢO}")
    L += [rf"\bibitem{{r{i}}} {esc(r)}" for i, r in enumerate(refs, 1)]
    L += [r"\end{thebibliography}", r"\end{document}"]
    (out / "main.tex").write_text("\n".join(L) + "\n", encoding="utf-8")
    return len(refs)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("docx", type=Path)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "out")
    ap.add_argument("--font", default="Liberation Serif")
    a = ap.parse_args()
    if a.out.exists():
        shutil.rmtree(a.out)
    n = build(a.docx, a.out, a.font)
    print(f"wrote {a.out / 'main.tex'} ({n} references)")
