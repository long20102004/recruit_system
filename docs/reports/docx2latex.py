"""Chuyển quyển Word đầy đủ (HireLens_BaoCao_Full_*.docx) sang LaTeX rồi biên dịch bằng XeLaTeX.

    /tmp/opencode/dv/bin/python docs/reports/docx2latex.py <file.docx> [--out docs/reports/latex_full] [--no-build]

- Phần đầu (bìa, lời cảm ơn, trang nhận xét) lấy từ docs/reports/latex/main.tex, phần thân
  (từ "MỞ ĐẦU" tới hết Tài liệu tham khảo) lấy nguyên từ docx.
- Số chương, mục, hình, bảng giữ đúng như trong Word (đề mục và chú thích chép nguyên văn),
  nên quyển LaTeX đối chiếu được từng dòng với quyển Word.
- Các section ngang (landscape) trong Word được đặt trong môi trường landscape.
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

HERE = Path(__file__).resolve().parent
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
A_BLIP = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
WP_EXTENT = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent"
R_EMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
FIG_CAPTION = "HireLens Figure Caption"
TAB_CAPTION = "HireLens Table Caption"
URL_RE = re.compile(r"https?://[^\s,;)\]]+[^\s,;.)\]]")

ESC = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
       "^": r"\textasciicircum{}", "_": r"\_", "%": r"\%", "~": r"\textasciitilde{}",
       "\u00a0": "~", "\t": " ", "\u207b": r"\textsuperscript{-}"}


def esc(text: str) -> str:
    out = []
    for part in re.split(f"({URL_RE.pattern})", text):
        if not part:
            continue
        if URL_RE.fullmatch(part):
            out.append(r"\url{" + part.replace("%", r"\%").replace("#", r"\#") + "}")
        else:
            out.append("".join(ESC.get(ch, ch) for ch in part))
    return "".join(out)


# ---------------------------------------------------------------- runs / inline

def run_fmt(r) -> tuple:
    rpr = r.find(qn("w:rPr"))
    if rpr is None:
        return (False, False, False, None)

    def on(tag):
        el = rpr.find(qn(tag))
        return el is not None and el.get(qn("w:val")) not in ("0", "false", "none")

    va = rpr.find(qn("w:vertAlign"))
    return (on("w:b"), on("w:i"), on("w:u"), va.get(qn("w:val")) if va is not None else None)


def wrap(text: str, fmt: tuple) -> str:
    if not text.strip():
        return text
    b, i, u, va = fmt
    if va == "superscript":
        text = r"\textsuperscript{" + text + "}"
    elif va == "subscript":
        text = r"\textsubscript{" + text + "}"
    if u:
        text = r"\underline{" + text + "}"
    if i:
        text = r"\textit{" + text + "}"
    if b:
        text = r"\textbf{" + text + "}"
    return text


class Inline:
    """Gom chữ của một đoạn, bỏ mã trường (instrText), giữ kết quả trường."""

    def __init__(self, conv):
        self.conv, self.pieces, self.in_instr = conv, [], False

    def add(self, text, fmt):
        if self.pieces and self.pieces[-1][1] == fmt:
            self.pieces[-1] = (self.pieces[-1][0] + text, fmt)
        else:
            self.pieces.append((text, fmt))

    def walk(self, el):
        for ch in el:
            tag = ch.tag
            if tag == qn("w:r"):
                self.run(ch)
            elif tag in (qn("w:hyperlink"), qn("w:ins"), qn("w:smartTag"), qn("w:fldSimple"),
                         qn("w:customXml")):
                self.walk(ch)
            elif tag == qn("w:sdt"):
                c = ch.find(qn("w:sdtContent"))
                if c is not None:
                    self.walk(c)
            elif tag == M + "oMath":
                self.pieces.append(("$" + omml(ch) + "$", "RAW"))

    def run(self, r):
        fmt = run_fmt(r)
        for ch in r:
            tag = ch.tag
            if tag == qn("w:fldChar"):
                t = ch.get(qn("w:fldCharType"))
                self.in_instr = t == "begin"
                if t == "separate":
                    self.in_instr = False
            elif tag == qn("w:instrText"):
                continue
            elif self.in_instr:
                continue
            elif tag == qn("w:t"):
                self.add(ch.text or "", fmt)
            elif tag == qn("w:tab"):
                self.add(" ", fmt)
            elif tag in (qn("w:br"), qn("w:cr")):
                if ch.get(qn("w:type")) == "page":
                    continue
                self.pieces.append(("\\newline ", "RAW"))
            elif tag == qn("w:noBreakHyphen"):
                self.add("-", fmt)
            elif tag == qn("w:drawing"):
                self.conv.pending_images.append(ch)
            elif tag.endswith("}AlternateContent"):
                d = ch.find(".//" + qn("w:drawing"))
                if d is not None:
                    self.conv.pending_images.append(d)

    def latex(self) -> str:
        out = []
        for text, fmt in self.pieces:
            if fmt == "RAW":
                out.append(text)
            else:
                lead = text[: len(text) - len(text.lstrip())]
                trail = text[len(text.rstrip()):]
                out.append(esc(lead) + wrap(esc(text.strip()), fmt) + esc(trail))
        s = "".join(out)
        s = re.sub(r"(\\newline\s*)+$", "", s.strip())
        return s


# ---------------------------------------------------------------- math (OMML)

def omml(el) -> str:
    def kids(e):
        return "".join(conv(c) for c in e)

    def part(e, name):
        c = e.find(M + name)
        return kids(c) if c is not None else ""

    def conv(e):
        t = e.tag
        if t == M + "r":
            return "".join((x.text or "") for x in e.iter(M + "t")).replace(" ", r"\ ")
        if t == M + "f":
            return r"\frac{" + part(e, "num") + "}{" + part(e, "den") + "}"
        if t == M + "sSub":
            return "{" + part(e, "e") + "}_{" + part(e, "sub") + "}"
        if t == M + "sSup":
            return "{" + part(e, "e") + "}^{" + part(e, "sup") + "}"
        if t == M + "sSubSup":
            return "{" + part(e, "e") + "}_{" + part(e, "sub") + "}^{" + part(e, "sup") + "}"
        if t == M + "nary":
            pr = e.find(M + "naryPr")
            chr_el = pr.find(M + "chr") if pr is not None else None
            op = {"∑": r"\sum", "∏": r"\prod", "∫": r"\int"}.get(
                chr_el.get(M + "val") if chr_el is not None else "∫", r"\sum")
            sub, sup = part(e, "sub"), part(e, "sup")
            return op + (f"_{{{sub}}}" if sub else "") + (f"^{{{sup}}}" if sup else "") + " " + part(e, "e")
        if t == M + "d":
            return r"\left(" + ",".join(kids(x) for x in e.findall(M + "e")) + r"\right)"
        if t == M + "rad":
            return r"\sqrt{" + part(e, "e") + "}"
        if t.endswith("Pr"):
            return ""
        return kids(e)

    return re.sub(r"\b(ev|w)_", r"\\mathit{\1}_", kids(el))


# ---------------------------------------------------------------- converter

class Converter:
    def __init__(self, path: Path, out: Path):
        self.doc = docx.Document(str(path))
        self.out = out
        self.media = out / "media"
        self.media.mkdir(parents=True, exist_ok=True)
        self.pending_images = []
        self.img_count = 0
        self.numfmt = self._numbering()

    def _numbering(self):
        fmts = {}
        try:
            numbering = self.doc.part.numbering_part.element
        except Exception:
            return fmts
        abstract = {}
        for an in numbering.findall(qn("w:abstractNum")):
            lv = {}
            for l in an.findall(qn("w:lvl")):
                f = l.find(qn("w:numFmt"))
                lv[l.get(qn("w:ilvl"))] = f.get(qn("w:val")) if f is not None else "bullet"
            abstract[an.get(qn("w:abstractNumId"))] = lv
        for n in numbering.findall(qn("w:num")):
            a = n.find(qn("w:abstractNumId")).get(qn("w:val"))
            fmts[n.get(qn("w:numId"))] = abstract.get(a, {})
        return fmts

    # ---- images
    def image(self, drawing, max_width=r"\linewidth"):
        blip = drawing.find(".//" + A_BLIP)
        if blip is None:
            return ""
        part = self.doc.part.related_parts[blip.get(R_EMBED)]
        self.img_count += 1
        ext = Path(part.partname).suffix.lower() or ".png"
        if ext in (".jpeg",):
            ext = ".jpg"
        name = f"img{self.img_count:03d}{ext}"
        (self.media / name).write_bytes(part.blob)
        extent = drawing.find(".//" + WP_EXTENT)
        width_cm = int(extent.get("cx")) / 360000 if extent is not None else 15
        return (rf"\includegraphics[width=\dimexpr\ifdim{width_cm:.2f}cm<{max_width}"
                rf" {width_cm:.2f}cm\else{max_width}\fi\relax,height=0.78\textheight,keepaspectratio]{{media/{name}}}")

    # ---- paragraphs
    def para_text(self, p_el) -> str:
        inl = Inline(self)
        inl.walk(p_el)
        return inl.latex()

    def plain(self, p_el) -> str:
        return "".join(t.text or "" for t in p_el.iter(qn("w:t"))).strip()

    def list_kind(self, p_el):
        num = p_el.find(qn("w:pPr") + "/" + qn("w:numPr"))
        if num is None:
            return None
        nid = num.find(qn("w:numId"))
        ilvl = num.find(qn("w:ilvl"))
        if nid is None or nid.get(qn("w:val")) == "0":
            return None
        f = self.numfmt.get(nid.get(qn("w:val")), {}).get(ilvl.get(qn("w:val")) if ilvl is not None else "0", "bullet")
        return "itemize" if f in ("bullet", "none") else "enumerate"

    @staticmethod
    def align(p_el):
        jc = p_el.find(qn("w:pPr") + "/" + qn("w:jc"))
        return jc.get(qn("w:val")) if jc is not None else None

    # ---- tables
    def table(self, tbl_el, caption: str | None) -> str:
        t = Table(tbl_el, self.doc)
        grid = [int(g.get(qn("w:w")) or 0) for g in tbl_el.findall(qn("w:tblGrid") + "/" + qn("w:gridCol"))]
        n = len(grid) or max(len(r.cells) for r in t.rows)
        total = sum(grid) or n
        fr = [(g or total / n) / total for g in (grid or [1] * n)]
        cols = "|".join(
            rf">{{\raggedright\arraybackslash}}p{{\dimexpr{f:.4f}\linewidth-2\tabcolsep-{(n + 1) / n:.2f}\arrayrulewidth\relax}}"
            for f in fr)
        lines = [r"{\small\setstretch{1.1}", rf"\begin{{longtable}}{{|{cols}|}}"]
        if caption:
            lines.append(r"\caption*{" + caption + r"}\\")
        rows = tbl_el.findall(qn("w:tr"))
        rendered = []
        for tr in rows:
            cells = []
            for tc in tr.findall(qn("w:tc")):
                span_el = tc.find(qn("w:tcPr") + "/" + qn("w:gridSpan"))
                span = int(span_el.get(qn("w:val"))) if span_el is not None else 1
                paras = []
                for ch in tc:
                    if ch.tag == qn("w:p"):
                        self.pending_images = []
                        txt = self.para_text(ch)
                        if self.list_kind(ch):
                            txt = r"\textbullet~" + txt
                        imgs = [self.image(d, r"\linewidth") for d in self.pending_images]
                        self.pending_images = []
                        txt = " ".join(x for x in [txt, *imgs] if x)
                        if txt:
                            paras.append(txt)
                    elif ch.tag == qn("w:tbl"):
                        paras.append("[bảng lồng]")
                body = r"\par ".join(paras)
                if span > 1:
                    body = rf"\multicolumn{{{span}}}{{|p{{\dimexpr{sum(fr[len(cells):len(cells)+span]):.4f}\linewidth-2\tabcolsep\relax}}|}}{{{body}}}"
                    cells.append(body)
                    cells.extend([None] * (span - 1))
                else:
                    cells.append(body)
            rendered.append(" & ".join(c for c in cells if c is not None) + r" \\ \hline")
        if rendered:
            lines.append(r"\hline")
            lines.append(rendered[0])
            lines.append(r"\endhead")
            lines.extend(rendered[1:])
        lines.append(r"\end{longtable}}")
        return "\n".join(lines)

    # ---- body
    def convert(self) -> str:
        body = list(self.doc.element.body.iterchildren())
        start = next(i for i, el in enumerate(body)
                     if el.tag == qn("w:p") and Paragraph(el, self.doc).style.name == "Heading 1")
        sections, cur = [], []  # (landscape?, chunks)
        list_env, i = None, start
        pending_fig_img = None

        def close_list():
            nonlocal list_env
            if list_env:
                cur.append(rf"\end{{{list_env}}}")
                list_env = None

        def sect_landscape(sp):
            pg = sp.find(qn("w:pgSz"))
            return pg is not None and pg.get(qn("w:orient")) == "landscape"

        while i < len(body):
            el = body[i]
            if el.tag == qn("w:tbl"):
                close_list()
                cur.append(self.table(el, None))
                i += 1
                continue
            if el.tag == qn("w:sectPr"):
                close_list()
                sections.append((sect_landscape(el), cur))
                cur = []
                i += 1
                continue
            if el.tag != qn("w:p"):
                i += 1
                continue
            p = Paragraph(el, self.doc)
            style = p.style.name
            self.pending_images = []
            text = self.para_text(el)
            images = list(self.pending_images)
            plain = self.plain(el)
            kind = self.list_kind(el)

            if kind:
                if list_env != kind:
                    close_list()
                    cur.append(rf"\begin{{{kind}}}")
                    list_env = kind
                cur.append(r"\item " + text)
            else:
                close_list()
                if style == "Heading 1":
                    cur.append(r"\chapter*{" + text + "}" + r"\addcontentsline{toc}{chapter}{" + text + "}"
                               + r"\markboth{" + text + "}{}")
                elif style in ("Heading 2", "Heading 3"):
                    cmd = "section" if style == "Heading 2" else "subsection"
                    m = re.match(r"^\s*(\d+(?:\.\d+)*)\.?\s+(.*)$", plain)
                    title = esc(m.group(2)) if m else text
                    numtxt = m.group(1) if m else ""
                    shown = (numtxt + r"\quad " if numtxt else "") + title
                    toc = (r"\protect\numberline{" + numtxt + "}" if numtxt else "") + title
                    cur.append(rf"\{cmd}*{{{shown}}}\addcontentsline{{toc}}{{{cmd}}}{{{toc}}}")
                elif style == FIG_CAPTION:
                    img = pending_fig_img or ""
                    pending_fig_img = None
                    cur.append(r"\begin{figure}[H]\centering " + img + "\n"
                               + r"\caption*{" + text + "}" + r"\addcontentsline{lof}{figure}{" + esc(plain) + "}"
                               + r"\end{figure}")
                elif style == TAB_CAPTION:
                    j = i + 1
                    while j < len(body) and body[j].tag == qn("w:p") and not self.plain(body[j]) \
                            and not body[j].findall(".//" + qn("w:drawing")):
                        j += 1
                    if j < len(body) and body[j].tag == qn("w:tbl"):
                        cur.append(r"\addtocontents{lot}{}" + r"\addcontentsline{lot}{table}{" + esc(plain) + "}")
                        cur.append(self.table(body[j], text))
                        i = j + 1
                        continue
                    cur.append(r"\begin{center}\small\itshape " + text + r"\end{center}"
                               + r"\addcontentsline{lot}{table}{" + esc(plain) + "}")
                elif el.find(".//" + M + "oMathPara") is not None:
                    cur.append(r"\[" + omml(el.find(".//" + M + "oMath")) + r"\]")
                elif images and not plain:
                    nxt = i + 1
                    while nxt < len(body) and body[nxt].tag == qn("w:p") and not self.plain(body[nxt]) \
                            and not body[nxt].findall(".//" + qn("w:drawing")):
                        nxt += 1
                    imgs = r"\\[4pt]".join(self.image(d) for d in images)
                    if nxt < len(body) and body[nxt].tag == qn("w:p") \
                            and Paragraph(body[nxt], self.doc).style.name == FIG_CAPTION:
                        pending_fig_img = imgs
                    else:
                        cur.append(r"\begin{center}" + imgs + r"\end{center}")
                elif text:
                    a = self.align(el)
                    if a == "center":
                        cur.append(r"\begin{center}" + text + r"\end{center}")
                    elif a in ("right", "end"):
                        cur.append(r"\begin{flushright}" + text + r"\end{flushright}")
                    elif re.match(r"^\[\d+\]", plain):
                        cur.append(r"\noindent\hangindent=2em " + text)
                    else:
                        cur.append(text)
                    for d in images:
                        cur.append(r"\begin{center}" + self.image(d) + r"\end{center}")

            sp = el.find(qn("w:pPr") + "/" + qn("w:sectPr"))
            if sp is not None:
                close_list()
                sections.append((sect_landscape(sp), cur))
                cur = []
            i += 1
        close_list()
        if cur:
            sections.append((False, cur))
        parts = []
        for land, chunks in sections:
            if not chunks:
                continue
            s = "\n\n".join(chunks)
            parts.append(r"\begin{landscape}" + "\n" + s + "\n" + r"\end{landscape}" if land else s)
        return "\n\n".join(parts)


def front_matter() -> str:
    src = (HERE / "latex" / "main.tex").read_text(encoding="utf-8")
    head = src[: src.index(r"\clearpage\pagenumbering{arabic}")]
    head = head.replace(r"\begin{document}", r"""\titleformat{name=\chapter,numberless}[block]{\bfseries\centering\Large}{}{0pt}{}
\titleformat{name=\section,numberless}{\bfseries\large}{}{0pt}{}
\titleformat{name=\subsection,numberless}{\bfseries}{}{0pt}{}
\makeatletter\renewcommand*\l@section{\@dottedtocline{1}{1.5em}{2.6em}}\renewcommand*\l@subsection{\@dottedtocline{2}{4.1em}{3.4em}}\makeatother
\captionsetup{textfont=it,labelformat=empty}
\usepackage{xurl}
\begin{document}""")
    return head


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx", type=Path)
    ap.add_argument("--out", type=Path, default=HERE / "latex_full")
    ap.add_argument("--no-build", action="store_true")
    a = ap.parse_args()
    out = a.out.resolve()
    conv = Converter(a.docx.resolve(), out)
    body = conv.convert()
    tex = front_matter() + "\\clearpage\\pagenumbering{arabic}\\setcounter{page}{1}\n" + body + "\n\\end{document}\n"
    (out / "main.tex").write_text(tex, encoding="utf-8")
    print(f"wrote {out/'main.tex'} ({conv.img_count} images)")
    if not a.no_build:
        subprocess.run(["latexmk", "-xelatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
                       cwd=out, check=False, stdout=subprocess.DEVNULL)
        print("pdf:", (out / "main.pdf").exists())


if __name__ == "__main__":
    main()
