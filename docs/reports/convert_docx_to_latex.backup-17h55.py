#!/usr/bin/env python3
"""Chuyển đổi docs/reports/report.docx sang dự án LaTeX (XeLaTeX) chỉ dùng thư viện chuẩn Python."""
from __future__ import annotations

import os
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

W = f"{{{W_NS}}}"
M = f"{{{M_NS}}}"
A_BLIP = f"{{{A_NS}}}blip"
WP_EXTENT = f"{{{WP_NS}}}extent"
R_EMBED = f"{{{R_NS}}}embed"

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DOCX = REPO_ROOT / "docs" / "reports" / "report.docx"
# Mọi trang của bản LaTeX để thẳng (portrait), kể cả nội dung nằm trong section ngang của Word.
FORCE_PORTRAIT = True
OUT_DIR = Path(__file__).resolve().parent
ASSETS_DIR = REPO_ROOT / "docs" / "reports" / "assets"

URL_RE = re.compile(r"https?://[^\s,;)\]\">]+[^\s,;.)\]\">]")
TREE_CHARS = set("├└│─")

ESC_MAP = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "#": r"\#",
    "^": r"\textasciicircum{}",
    "_": r"\_\allowbreak{}",
    "%": r"\%",
    "~": r"\textasciitilde{}",
    "\u00a0": "~",
    "\t": " ",
    "[": "{[}",
    "]": "{]}",
    "→": r"$\rightarrow$",
    "←": r"$\leftarrow$",
    "−": r"$-$",
    "α": r"$\alpha$",
    "λ": r"$\lambda$",
    "⁻": r"$^{-}$",
    "⁴": r"$^{4}$",
    "₁": r"$_{1}$",
    "•": r"\textbullet{}",
    "─": r"{\ttfamily ─}",
    "├": r"{\ttfamily ├}",
    "│": r"{\ttfamily │}",
    "└": r"{\ttfamily └}",
}


def esc(text: str, break_slashes: bool = True) -> str:
    """Escape văn bản thường sang LaTeX, giữ URL nguyên vẹn trong \\url{...}."""
    out: list[str] = []
    for part in re.split(f"({URL_RE.pattern})", text):
        if not part:
            continue
        if URL_RE.fullmatch(part):
            safe_url = part.replace("%", r"\%").replace("#", r"\#")
            out.append(r"\url{" + safe_url + "}")
        else:
            escaped = "".join(ESC_MAP.get(ch, ch) for ch in part)
            if break_slashes and "/" in escaped:
                escaped = re.sub(r"(?<=[a-zA-Z0-9_{}])/(?=[a-zA-Z0-9_{}])", r"/\\allowbreak{}", escaped)
                escaped = re.sub(r"^/(?=[a-zA-Z0-9_{}])", r"/\\allowbreak{}", escaped)
            out.append(escaped)
    return "".join(out)


def esc_toc(text: str) -> str:
    """Escape text dùng trong \\addcontentsline / \\markboth (tránh math/URL lồng gây lỗi)."""
    simple_map = dict(ESC_MAP)
    simple_map.update({
        "→": r"\textrightarrow{}",
        "←": r"\textleftarrow{}",
        "−": "-",
    })
    return "".join(simple_map.get(ch, ch) for ch in text)


def esc_mono_line(line: str) -> str:
    """Escape một dòng trong khối mã nguồn Courier New / Liberation Mono."""
    mono_map = {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "$": r"\$",
        "&": r"\&",
        "#": r"\#",
        "^": r"\textasciicircum{}",
        "_": r"\_",
        "%": r"\%",
        "~": r"\textasciitilde{}",
        "[": "{[}",
        "]": "{]}",
        "\u00a0": "~",
        "\t": "    ",
        " ": "~",
    }
    return "".join(mono_map.get(ch, ch) for ch in line)


def rel_path(p: Path, base: Path) -> str:
    return Path(os.path.relpath(p, base)).as_posix()


def omml_to_latex(el: ET.Element) -> str:
    """Chuyển đổi OMML sang toán LaTeX."""
    def kids(e: ET.Element) -> str:
        return "".join(conv(c) for c in e)

    def part(e: ET.Element, name: str) -> str:
        c = e.find(M + name)
        return kids(c) if c is not None else ""

    def conv(e: ET.Element) -> str:
        t = e.tag
        if t == M + "r":
            s = "".join((x.text or "") for x in e.iter(M + "t"))
            s = (
                s.replace("⋅", r"\cdot ")
                .replace("∥", r"\|")
                .replace("λ", r"\lambda ")
                .replace("−", "-")
                .replace("∑", r"\sum ")
                .replace("∏", r"\prod ")
                .replace("∈", r"\in ")
            )
            return s.replace(" ", r"\ ")
        if t == M + "f":
            return r"\frac{" + part(e, "num") + "}{" + part(e, "den") + "}"
        if t == M + "sSub":
            return "{" + part(e, "e") + "}_{" + part(e, "sub") + "}"
        if t == M + "sSup":
            return "{" + part(e, "e") + "}^{" + part(e, "sup") + "}"
        if t == M + "sSubSup":
            return "{" + part(e, "e") + "}_{" + part(e, "sub") + "}^{" + part(e, "sup") + "}"
        if t == M + "limLow":
            return r"\underset{" + part(e, "lim") + "}{" + part(e, "e") + "}"
        if t == M + "nary":
            pr = e.find(M + "naryPr")
            chr_el = pr.find(M + "chr") if pr is not None else None
            op = {"∑": r"\sum", "∏": r"\prod", "∫": r"\int"}.get(
                chr_el.get(M + "val") if chr_el is not None else "∫", r"\sum"
            )
            sub, sup = part(e, "sub"), part(e, "sup")
            return op + (f"_{{{sub}}}" if sub else "") + (f"^{{{sup}}}" if sup else "") + " " + part(e, "e")
        if t == M + "d":
            pr = e.find(M + "dPr")
            beg_el = pr.find(M + "begChr") if pr is not None else None
            end_el = pr.find(M + "endChr") if pr is not None else None
            beg = beg_el.get(M + "val") if beg_el is not None else "("
            end = end_el.get(M + "val") if end_el is not None else ")"
            bmap = {"(": r"\left(", "[": r"\left[", "{": r"\left\{", "|": r"\left|", "∥": r"\left\|"}
            emap = {")": r"\right)", "]": r"\right]", "}": r"\right\}", "|": r"\right|", "∥": r"\right\|"}
            return bmap.get(beg, r"\left(") + ",".join(kids(x) for x in e.findall(M + "e")) + emap.get(end, r"\right)")
        if t == M + "rad":
            return r"\sqrt{" + part(e, "e") + "}"
        if t == M + "func":
            fname_el = e.find(M + "fName")
            if fname_el is not None and fname_el.find(M + "limLow") is not None:
                return part(e, "fName") + r"\ " + part(e, "e")
            fname = part(e, "fName").replace(r"\ ", " ").strip()
            return r"\operatorname{" + fname + "}" + part(e, "e")
        if t.endswith("Pr"):
            return ""
        return kids(e)

    s = kids(el).strip()
    s = s.replace(r"cos\left(", r"\cos\left(")
    s = re.sub(r"\\underset\{([^}]+)\}\{max\}", r"\\max_{\1}", s)
    s = s.replace("{argmin}_{w}", r"\arg\min_{w}")
    s = s.replace("clip(min(", r"\operatorname{clip}(\min(")
    s = s.replace(r"confidence\ =", r"\mathrm{confidence}\ =")
    s = re.sub(r"\{?(ev|w)\}(?=[_(])", r"\\mathrm{\1}", s)
    s = re.sub(r"\b(ev|w)(?=[_(])", r"\\mathrm{\1}", s)
    s = re.sub(r"(?<=\d),(?=\d)", "{,}", s)
    s = re.sub(r"\s*\\?\s*w\\\ =\{\\left\(", r" \\\\\nw\\ &= {\\left(", s)
    if r"\\" in s:
        s = s.replace(r"w\ =\arg\min", r"w\ &=\arg\min")
        s = r"\begin{aligned} " + s + r" \end{aligned}"
    return s


def run_fmt(r: ET.Element) -> tuple[bool, bool, bool, str | None, bool]:
    """Trả về (bold, italic, underline, vertAlign, is_mono)."""
    rpr = r.find(W + "rPr")
    if rpr is None:
        return (False, False, False, None, False)

    def on(tag: str) -> bool:
        el = rpr.find(W + tag)
        return el is not None and el.get(W + "val") not in ("0", "false", "none")

    va = rpr.find(W + "vertAlign")
    va_val = va.get(W + "val") if va is not None else None
    rf = rpr.find(W + "rFonts")
    font_name = ""
    if rf is not None:
        font_name = rf.get(W + "ascii") or rf.get(W + "hAnsi") or ""
    is_mono = font_name in ("Courier New", "Consolas", "Liberation Mono")
    return (on("b"), on("i"), on("u"), va_val, is_mono)


def wrap_fmt(text: str, fmt: tuple[bool, bool, bool, str | None, bool]) -> str:
    if not text.strip():
        return text
    b, i, u, va, is_mono = fmt
    if is_mono and not any(ch in text for ch in ("http://", "https://")):
        # Giữ định dạng monospace nội dòng cho tên mã/trường kỹ thuật nếu là run mono nhỏ
        pass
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


class InlineWalker:
    """Thu thập nội dung inline của một đoạn w:p, bỏ qua instrText."""

    def __init__(self, conv: "DocxToLatex"):
        self.conv = conv
        self.pieces: list[tuple[str, object]] = []
        self.in_instr = False

    def add(self, text: str, fmt: tuple) -> None:
        if self.pieces and self.pieces[-1][1] == fmt:
            self.pieces[-1] = (self.pieces[-1][0] + text, fmt)
        else:
            self.pieces.append((text, fmt))

    def walk(self, el: ET.Element) -> None:
        for ch in el:
            tag = ch.tag
            if tag == W + "r":
                self.walk_run(ch)
            elif tag in (
                W + "hyperlink",
                W + "ins",
                W + "smartTag",
                W + "fldSimple",
                W + "customXml",
            ):
                self.walk(ch)
            elif tag == W + "sdt":
                c = ch.find(W + "sdtContent")
                if c is not None:
                    self.walk(c)
            elif tag == M + "oMathPara":
                self.walk(ch)
            elif tag == M + "oMath":
                self.pieces.append(("$" + omml_to_latex(ch) + "$", "RAW"))

    def walk_run(self, r: ET.Element) -> None:
        fmt = run_fmt(r)
        for ch in r:
            tag = ch.tag
            if tag == W + "fldChar":
                ftype = ch.get(W + "fldCharType")
                if ftype == "begin":
                    self.in_instr = True
                elif ftype in ("separate", "end"):
                    self.in_instr = False
            elif tag == W + "instrText" or self.in_instr:
                continue
            elif tag == W + "t":
                self.add(ch.text or "", fmt)
            elif tag == W + "tab":
                self.add(" ", fmt)
            elif tag in (W + "br", W + "cr"):
                if ch.get(W + "type") == "page":
                    continue
                self.pieces.append((r"\newline ", "RAW"))
            elif tag == W + "noBreakHyphen":
                self.add("-", fmt)
            elif tag == W + "drawing":
                self.conv.pending_images.append(ch)
            elif tag.endswith("}AlternateContent"):
                d = ch.find(".//" + W + "drawing")
                if d is not None:
                    self.conv.pending_images.append(d)

    def to_latex(self) -> str:
        out: list[str] = []
        for text, fmt in self.pieces:
            if fmt == "RAW":
                out.append(text)
            else:
                lead = text[: len(text) - len(text.lstrip())]
                trail = text[len(text.rstrip()):]
                core = text.strip()
                out.append(esc(lead) + wrap_fmt(esc(core), fmt) + esc(trail))
        s = "".join(out)
        s = re.sub(r"(\\newline\s*)+$", "", s.strip())
        return s


PREAMBLE = r"""\documentclass[a4paper]{report}
% extreport không có cỡ 13pt; scrextend đặt cỡ chữ chuẩn 13pt cho lớp report.
\usepackage[fontsize=13pt]{scrextend}
\usepackage{fontspec}
\usepackage{polyglossia}
\setdefaultlanguage{vietnamese}
\setmainfont{Liberation Serif}
\setmonofont{Liberation Mono}[Scale=0.82]
\usepackage[top=2.5cm,bottom=2.5cm,left=3cm,right=2cm,headheight=16pt]{geometry}
\usepackage{graphicx,float,longtable,booktabs,array,xcolor,tikz,setspace,enumitem,xurl}
\usepackage[labelsep=colon,font=small,labelfont=bf,textfont=it,labelformat=empty,list=no]{caption}
\usepackage{titlesec,fancyhdr,pdflscape,amsmath,amssymb}
\usepackage[hidelinks]{hyperref}
\setstretch{1.3}
\setlength{\parindent}{1cm}
\setlength{\parskip}{6pt}
\setlist{nosep,leftmargin=*,topsep=2pt}
\setlength{\emergencystretch}{3em}
\titleformat{\chapter}[block]{\normalfont\Large\bfseries\filcenter}{}{0pt}{}
\titlespacing*{\chapter}{0pt}{-10pt}{14pt}
\titleformat{\section}{\normalfont\large\bfseries}{}{0pt}{}
\titleformat{\subsection}{\normalfont\bfseries}{}{0pt}{}
\makeatletter
\def\@makeschapterhead#1{%
  {\parindent \z@ \centering
    \normalfont
    \interlinepenalty\@M
    \Large\bfseries #1\par\nobreak
    \vskip 14\p@
  }}
\renewcommand*\l@section{\@dottedtocline{1}{1.5em}{2.6em}}
\renewcommand*\l@subsection{\@dottedtocline{2}{4.1em}{3.4em}}
\makeatother
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\fancyhead[L]{\footnotesize\nouppercase{\leftmark}}
\fancyfoot[C]{\small\thepage}
\fancypagestyle{plain}{\fancyhf{}\renewcommand{\headrulewidth}{0pt}\fancyfoot[C]{\small\thepage}}
\newcommand{\dotlines}[1]{\foreach \i in {1,...,#1}{\noindent\makebox[\linewidth]{\dotfill}\\[6pt]}}
\newenvironment{codeblock}{%
  \par\medskip\noindent\begin{minipage}{\linewidth}%
  \begingroup\setstretch{1.15}\fontsize{8.5}{10.5}\selectfont\ttfamily\raggedright%
}{%
  \endgroup\end{minipage}\par\medskip%
}
"""


class DocxToLatex:
    def __init__(self, docx_path: Path, out_dir: Path):
        self.docx_path = docx_path
        self.out_dir = out_dir
        self.media_dir = out_dir / "media"
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.zip = zipfile.ZipFile(docx_path, "r")
        self.doc_root = ET.fromstring(self.zip.read("word/document.xml"))
        self.styles_root = ET.fromstring(self.zip.read("word/styles.xml"))
        self.rels_root = ET.fromstring(self.zip.read("word/_rels/document.xml.rels"))
        self.num_root = (
            ET.fromstring(self.zip.read("word/numbering.xml"))
            if "word/numbering.xml" in self.zip.namelist()
            else None
        )

        self.style_map = self._parse_styles()
        self.rel_map = {
            r.get("Id"): r.get("Target")
            for r in self.rels_root
            if r.get("Id") and r.get("Target")
        }
        self.num_fmt = self._parse_numbering()
        self.pending_images: list[ET.Element] = []
        self.img_count = 0
        self.extracted_by_rid: dict[str, tuple[str, float]] = {}

    def _parse_styles(self) -> dict[str, str]:
        m: dict[str, str] = {}
        for s in self.styles_root.findall(W + "style"):
            sid = s.get(W + "styleId")
            nm = s.find(W + "name")
            if sid:
                m[sid] = nm.get(W + "val") if nm is not None else sid
        return m

    def _parse_numbering(self) -> dict[str, dict[str, str]]:
        fmts: dict[str, dict[str, str]] = {}
        if self.num_root is None:
            return fmts
        abstract: dict[str, dict[str, str]] = {}
        for an in self.num_root.findall(W + "abstractNum"):
            lv: dict[str, str] = {}
            for l in an.findall(W + "lvl"):
                f = l.find(W + "numFmt")
                ilvl = l.get(W + "ilvl")
                if ilvl is not None:
                    lv[ilvl] = f.get(W + "val") if f is not None else "bullet"
            aid = an.get(W + "abstractNumId")
            if aid is not None:
                abstract[aid] = lv
        for n in self.num_root.findall(W + "num"):
            nid = n.get(W + "numId")
            ab = n.find(W + "abstractNumId")
            if nid is not None and ab is not None:
                fmts[nid] = abstract.get(ab.get(W + "val") or "", {})
        return fmts

    def para_style(self, p_el: ET.Element) -> str:
        ppr = p_el.find(W + "pPr")
        if ppr is None:
            return "Normal"
        ps = ppr.find(W + "pStyle")
        if ps is None:
            return "Normal"
        sid = ps.get(W + "val") or "Normal"
        return self.style_map.get(sid, sid)

    def plain_text(self, el: ET.Element) -> str:
        return "".join(t.text or "" for t in el.iter(W + "t")).strip()

    def para_text(self, p_el: ET.Element) -> str:
        w = InlineWalker(self)
        w.walk(p_el)
        return w.to_latex()

    def list_kind(self, p_el: ET.Element) -> str | None:
        ppr = p_el.find(W + "pPr")
        if ppr is None:
            return None
        num = ppr.find(W + "numPr")
        if num is None:
            return None
        nid_el = num.find(W + "numId")
        ilvl_el = num.find(W + "ilvl")
        if nid_el is None or nid_el.get(W + "val") in (None, "0"):
            return None
        nid = nid_el.get(W + "val") or "0"
        ilvl = ilvl_el.get(W + "val") if ilvl_el is not None else "0"
        f = self.num_fmt.get(nid, {}).get(ilvl or "0", "bullet")
        return "itemize" if f in ("bullet", "none") else "enumerate"

    @staticmethod
    def align(p_el: ET.Element) -> str | None:
        ppr = p_el.find(W + "pPr")
        if ppr is None:
            return None
        jc = ppr.find(W + "jc")
        return jc.get(W + "val") if jc is not None else None

    @staticmethod
    def is_mono_para(p_el: ET.Element, plain: str) -> bool:
        if any(ch in plain for ch in ("├", "└", "│")):
            return True
        fonts = {
            rf.get(W + "ascii") or rf.get(W + "hAnsi")
            for rf in p_el.iter(W + "rFonts")
        }
        fonts.discard(None)
        return bool(fonts) and fonts.issubset({"Courier New", "Consolas", "Liberation Mono"})

    def extract_mono_lines(self, p_el: ET.Element) -> list[str]:
        """Lấy từng dòng nguyên bản (giữ khoảng trắng đầu dòng và w:br)."""
        chunks: list[str] = []
        in_instr = False
        for r in p_el.iter(W + "r"):
            for ch in r:
                tag = ch.tag
                if tag == W + "fldChar":
                    ftype = ch.get(W + "fldCharType")
                    if ftype == "begin":
                        in_instr = True
                    elif ftype in ("separate", "end"):
                        in_instr = False
                elif tag == W + "instrText" or in_instr:
                    continue
                elif tag == W + "t":
                    chunks.append(ch.text or "")
                elif tag == W + "tab":
                    chunks.append("    ")
                elif tag in (W + "br", W + "cr"):
                    if ch.get(W + "type") != "page":
                        chunks.append("\n")
        return "".join(chunks).splitlines()

    def render_mono_block(self, p_el: ET.Element) -> str:
        lines = self.extract_mono_lines(p_el)
        if not lines:
            return ""
        body = r"\\".join(esc_mono_line(ln) if ln else r"\strut" for ln in lines)
        return "\\begin{codeblock}\n" + body + "\n\\end{codeblock}"

    def extract_image(self, drawing: ET.Element, max_width: str = r"\linewidth", in_landscape: bool = False) -> str:
        blip = drawing.find(".//" + A_BLIP)
        if blip is None:
            return ""
        rid = blip.get(R_EMBED)
        if not rid or rid not in self.rel_map:
            return ""
        target = self.rel_map[rid]
        zip_member = posixpath.normpath(posixpath.join("word", target))
        if rid not in self.extracted_by_rid:
            self.img_count += 1
            ext = Path(zip_member).suffix.lower() or ".png"
            if ext == ".jpeg":
                ext = ".jpg"
            fname = f"img{self.img_count:03d}{ext}"
            (self.media_dir / fname).write_bytes(self.zip.read(zip_member))
            self.extracted_by_rid[rid] = (fname, 15.0)
        fname, _ = self.extracted_by_rid[rid]
        extent = drawing.find(".//" + WP_EXTENT)
        width_cm = int(extent.get("cx")) / 360000.0 if (extent is not None and extent.get("cx")) else 15.0
        max_h = r"0.72\textheight" if in_landscape else r"0.88\textheight"
        return (
            rf"\includegraphics[width=\dimexpr\ifdim{width_cm:.2f}cm<{max_width}"
            rf" {width_cm:.2f}cm\else{max_width}\fi\relax,height={max_h},keepaspectratio]{{media/{fname}}}"
        )

    @staticmethod
    def short_header(plain: str) -> str:
        """Rút gọn tiêu đề đầu trang để header luôn nằm trên 1 dòng."""
        mapping = {
            "CHƯƠNG 1.": "CHƯƠNG 1. BÀI TOÁN TRÍCH XUẤT, ĐỐI SÁNH HỒ SƠ ỨNG VIÊN NGÀNH CNTT",
            "CHƯƠNG 2.": "CHƯƠNG 2. PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG TUYỂN DỤNG HIRELENS",
            "CHƯƠNG 3.": "CHƯƠNG 3. THIẾT KẾ VÀ LỰA CHỌN MÔ HÌNH AI CHO HIRELENS",
            "CHƯƠNG 4.": "CHƯƠNG 4. CƠ SỞ TRI THỨC KỸ NĂNG CNTT VÀ TRUY HỒI ỨNG VIÊN",
        }
        for k, v in mapping.items():
            if plain.startswith(k):
                return v
        return plain

    def try_render_equation_table(self, tbl_el: ET.Element) -> str | None:
        """Nhận diện bảng công thức 2 cột (công thức + số (X.Y)) và chuyển sang equation."""
        trs = tbl_el.findall(W + "tr")
        if len(trs) != 1:
            return None
        tcs = trs[0].findall(W + "tc")
        if len(tcs) != 2:
            return None
        om = tcs[0].find(".//" + M + "oMath")
        if om is None:
            return None
        num_txt = self.plain_text(tcs[1])
        m = re.fullmatch(r"\((\d+\.\d+)\)", num_txt)
        if not m:
            return None
        latex_math = omml_to_latex(om)
        return rf"\begin{{equation}}\tag{{{m.group(1)}}} {latex_math} \end{{equation}}"

    def render_table(self, tbl_el: ET.Element, caption_latex: str | None, lot_entry: str | None = None) -> str:
        tbl_grid = tbl_el.find(W + "tblGrid")
        grid_cols = tbl_grid.findall(W + "gridCol") if tbl_grid is not None else []
        grid = [int(g.get(W + "w") or 0) for g in grid_cols]
        rows_el = tbl_el.findall(W + "tr")
        n = len(grid) or max((len(tr.findall(W + "tc")) for tr in rows_el), default=1)
        total = sum(grid) or n
        fr = [(g or total / n) / total for g in (grid or [1] * n)]
        col_spec = "|".join(
            rf">{{\raggedright\arraybackslash}}p{{\dimexpr{f:.4f}\linewidth-2\tabcolsep-{(n + 1) / n:.2f}\arrayrulewidth\relax}}"
            for f in fr
        )
        lines = [r"{\setstretch{1.1}\fontsize{11.5}{13.8}\selectfont", rf"\begin{{longtable}}{{|{col_spec}|}}"]
        lot = (r"\addcontentsline{lot}{table}{" + lot_entry + "}") if lot_entry else ""
        rendered_rows: list[str] = []
        for tr in rows_el:
            cells: list[str | None] = []
            for tc in tr.findall(W + "tc"):
                tc_pr = tc.find(W + "tcPr")
                span_el = tc_pr.find(W + "gridSpan") if tc_pr is not None else None
                span = int(span_el.get(W + "val") or "1") if span_el is not None else 1
                paras: list[str] = []
                for ch in tc:
                    if ch.tag == W + "p":
                        self.pending_images = []
                        txt = self.para_text(ch)
                        if self.list_kind(ch) and txt:
                            txt = r"\textbullet~" + txt
                        imgs = [self.extract_image(d, r"\linewidth") for d in self.pending_images]
                        self.pending_images = []
                        joined = " ".join(x for x in [txt, *imgs] if x)
                        if joined:
                            paras.append(joined)
                    elif ch.tag == W + "tbl":
                        paras.append("[bảng lồng]")
                cell_body = r"\par ".join(paras)
                if span > 1:
                    span_w = sum(fr[len(cells) : len(cells) + span])
                    cell_body = (
                        rf"\multicolumn{{{span}}}{{|p{{\dimexpr{span_w:.4f}\linewidth-2\tabcolsep\relax}}|}}{{{cell_body}}}"
                    )
                    cells.append(cell_body)
                    cells.extend([None] * (span - 1))
                else:
                    cells.append(cell_body)
            rendered_rows.append(" & ".join(c for c in cells if c is not None) + r" \\ \hline")
        if rendered_rows:
            # Trang đầu: chú thích + mục danh mục bảng (ghi đúng trang bảng bắt đầu).
            if caption_latex:
                lines.append(r"\caption*{" + caption_latex + lot + r"}\\")
            lines.append(r"\hline")
            lines.append(rendered_rows[0])
            lines.append(r"\endfirsthead")
            # Các trang tiếp: lặp chú thích kèm "(tiếp)" và hàng tiêu đề.
            if caption_latex:
                lines.append(r"\caption*{" + caption_latex + r" \textit{(tiếp)}}\\")
            lines.append(r"\hline")
            lines.append(rendered_rows[0])
            lines.append(r"\endhead")
            lines.extend(rendered_rows[1:])
        elif caption_latex:
            lines.append(r"\caption*{" + caption_latex + lot + r"}\\")
        lines.append(r"\end{longtable}}")
        return "\n".join(lines)

    def plain_lines(self, el: ET.Element) -> list[str]:
        """Lấy các dòng text phân tách bởi p/br/cr (dùng cho ô bảng bìa có <w:br/>)."""
        lines: list[str] = []
        for p in (el.findall(W + "p") or [el]):
            buf: list[str] = []
            for ch in p.iter():
                if ch.tag == W + "t":
                    buf.append(ch.text or "")
                elif ch.tag in (W + "br", W + "cr"):
                    s = "".join(buf).strip()
                    if s:
                        lines.append(s)
                    buf = []
            s = "".join(buf).strip()
            if s:
                lines.append(s)
        return lines

    @staticmethod
    def is_all_bold_short(p_el: ET.Element, plain: str) -> bool:
        if not plain or len(plain) > 120:
            return False
        runs = [r for r in p_el.findall(W + "r") if "".join(t.text or "" for t in r.iter(W + "t")).strip()]
        if not runs:
            return False
        for r in runs:
            rpr = r.find(W + "rPr")
            b = rpr.find(W + "b") if rpr is not None else None
            if b is None or b.get(W + "val") in ("0", "false", "none"):
                return False
        return True

    def build_front_matter(self, body: list[ET.Element]) -> str:
        """Tạo bìa chính, bìa phụ, lời cảm ơn, trang nhận xét, mục lục, danh sách hình/bảng, từ viết tắt."""
        school = self.plain_text(body[0])
        faculty = self.plain_text(body[1])
        kind1 = self.plain_text(body[4])
        kind2 = self.plain_text(body[5])
        topic = self.plain_text(body[6])
        year_line = self.plain_text(body[10])

        meta_rows: list[tuple[str, list[str]]] = []
        for tr in body[7].findall(W + "tr"):
            tcs = tr.findall(W + "tc")
            if len(tcs) >= 2:
                k = self.plain_text(tcs[0])
                vals = self.plain_lines(tcs[1])
                meta_rows.append((k, vals))

        frame = rel_path(ASSETS_DIR / "khung-bia.png", self.out_dir)
        logo = rel_path(ASSETS_DIR / "logo-ptit.png", self.out_dir)

        table_lines = []
        for idx, (k, vals) in enumerate(meta_rows):
            joined_v = r" \\ & ".join(esc(v) for v in vals)
            sep = r" \\[6pt]" if idx < len(meta_rows) - 1 else ""
            table_lines.append(rf"\bfseries {esc(k)} & {joined_v}{sep}")
        meta_table = "\n".join(table_lines)

        def cover_block(with_frame: bool) -> str:
            tikz_frame = (
                rf"""\begin{{tikzpicture}}[remember picture,overlay]
\node at (current page.center) {{\includegraphics[width=0.92\paperwidth,height=0.95\paperheight]{{{frame}}}}};
\end{{tikzpicture}}"""
                if with_frame
                else ""
            )
            return rf"""\begin{{titlepage}}
{tikz_frame}
\centering\setstretch{{1.15}}
{{\bfseries {esc(school)}\\ {esc(faculty)}\\[-2pt]}}
\rule{{2cm}}{{0.4pt}}\ o0o\ \rule{{2cm}}{{0.4pt}}\\[1.1cm]
\includegraphics[width=3.6cm]{{{logo}}}\\[1.1cm]
{{\Huge\bfseries {esc(kind1)}\\[6pt] {esc(kind2)}}}\\[0.9cm]
\parbox{{0.88\linewidth}}{{\centering\large\bfseries {esc(topic)}}}\\[1.4cm]
\begin{{tabular}}{{@{{}}p{{5.2cm}}p{{8.2cm}}@{{}}}}
{meta_table}
\end{{tabular}}
\vfill
{esc(year_line)}
\end{{titlepage}}"""

        thanks_paras = [self.para_text(body[i]) for i in range(23, 27) if self.para_text(body[i])]
        date_place = self.plain_text(body[27])
        group_label = self.plain_text(body[28])
        signers = [self.plain_text(body[i]) for i in range(29, 32) if self.plain_text(body[i])]
        signers_tex = r"\\ ".join(esc(s) for s in signers)

        parts = [
            cover_block(with_frame=True),
            cover_block(with_frame=False),
            r"\pagenumbering{roman}\setcounter{page}{1}",
            r"\chapter*{LỜI CẢM ƠN}\thispagestyle{plain}",
            "\n\n".join(thanks_paras),
            rf"""\vspace{{1em}}\begin{{flushright}}
{esc(date_place)}\\
\textbf{{{esc(group_label)}}}\\
{signers_tex}
\end{{flushright}}""",
        ]

        for who in ("NHẬN XÉT CỦA GIẢNG VIÊN HƯỚNG DẪN", "NHẬN XÉT CỦA GIẢNG VIÊN PHẢN BIỆN"):
            parts.append(
                rf"""\chapter*{{{who}}}\thispagestyle{{plain}}
\dotlines{{18}}
\noindent Điểm: \dotfill\ (bằng chữ: \dotfill)\\[1em]
\begin{{flushright}}
Hà Nội, ngày \dots\ tháng \dots\ năm \dots\\
\textbf{{CÁN BỘ - GIẢNG VIÊN}}\\
(ký, họ tên)
\end{{flushright}}"""
            )

        parts += [
            r"\tableofcontents",
            r"\clearpage\phantomsection\addcontentsline{toc}{chapter}{DANH SÁCH HÌNH VẼ}\begingroup\let\clearpage\relax\listoffigures\endgroup",
            r"\clearpage\phantomsection\addcontentsline{toc}{chapter}{DANH SÁCH BẢNG BIỂU}\begingroup\let\clearpage\relax\listoftables\endgroup",
            r"\chapter*{DANH MỤC TỪ VIẾT TẮT}\phantomsection\addcontentsline{toc}{chapter}{DANH MỤC TỪ VIẾT TẮT}\markboth{DANH MỤC TỪ VIẾT TẮT}{}",
            self.render_table(body[90], None),
            r"\clearpage\pagenumbering{arabic}\setcounter{page}{1}",
        ]
        return "\n\n".join(parts)

    def build_body(self, body: list[ET.Element]) -> str:
        start = next(
            i for i, el in enumerate(body)
            if el.tag == W + "p" and self.para_style(el) == "Heading 1"
        )
        # Xác định ranh giới landscape theo sectPr để tính max_height chính xác ngay khi trích xuất ảnh
        sect_orients: list[tuple[int, bool]] = []
        for idx in range(start, len(body)):
            el = body[idx]
            sp = el if el.tag == W + "sectPr" else (el.find(W + "pPr/" + W + "sectPr") if el.tag == W + "p" else None)
            if sp is not None:
                pg = sp.find(W + "pgSz")
                is_land = pg is not None and pg.get(W + "orient") == "landscape"
                sect_orients.append((idx, is_land))

        def is_idx_landscape(pos: int) -> bool:
            if FORCE_PORTRAIT:
                return False
            for end_idx, is_land in sect_orients:
                if pos <= end_idx:
                    return is_land
            return False

        chunks: list[tuple[bool, str]] = []
        list_env: str | None = None
        pending_fig_img: str | None = None
        enum_count: dict[str | None, int] = {}

        def close_list() -> None:
            nonlocal list_env
            if list_env:
                chunks.append((False, rf"\end{{{list_env}}}"))
                list_env = None

        i = start
        while i < len(body):
            el = body[i]
            if el.tag == W + "tbl":
                close_list()
                eq_tex = self.try_render_equation_table(el)
                chunks.append((False, eq_tex if eq_tex is not None else self.render_table(el, None)))
                i += 1
                continue
            if el.tag == W + "sectPr":
                close_list()
                i += 1
                continue
            if el.tag != W + "p":
                i += 1
                continue

            style = self.para_style(el)
            self.pending_images = []
            text = self.para_text(el)
            images = list(self.pending_images)
            plain = self.plain_text(el)
            kind = self.list_kind(el)
            in_land = is_idx_landscape(i)

            if kind:
                if list_env != kind:
                    close_list()
                    # Word đánh số liên tục cho cùng một danh sách (numId), kể cả khi xen khối lệnh.
                    nid_el = el.find(W + "pPr/" + W + "numPr/" + W + "numId")
                    nid = nid_el.get(W + "val") if nid_el is not None else None
                    done = enum_count.get(nid, 0) if kind == "enumerate" else 0
                    opt = f"[start={done + 1}]" if done else ""
                    chunks.append((False, rf"\begin{{{kind}}}{opt}"))
                    list_env = kind
                if kind == "enumerate":
                    nid_el = el.find(W + "pPr/" + W + "numPr/" + W + "numId")
                    nid = nid_el.get(W + "val") if nid_el is not None else None
                    enum_count[nid] = enum_count.get(nid, 0) + 1
                chunks.append((False, r"\item " + text))
            else:
                close_list()
                if style == "Heading 1":
                    toc_txt = esc_toc(plain)
                    hdr_txt = esc_toc(self.short_header(plain))
                    chunks.append((
                        False,
                        r"\chapter*{" + text + "}"
                        + r"\addcontentsline{toc}{chapter}{" + toc_txt + "}"
                        + r"\markboth{" + hdr_txt + "}{}",
                    ))
                elif style in ("Heading 2", "Heading 3"):
                    cmd = "section" if style == "Heading 2" else "subsection"
                    ol = el.find(W + "pPr/" + W + "outlineLvl")
                    in_toc = not (ol is not None and ol.get(W + "val") == "9")
                    m = re.match(r"^\s*([A-F]\.\d+|\d+(?:\.\d+)*)\.?\s+(.*)$", plain)
                    if m:
                        numtxt = m.group(1)
                        title_plain = m.group(2)
                        shown = esc(numtxt) + r"\quad " + esc(title_plain)
                        toc = r"\protect\numberline{" + esc_toc(numtxt) + "}" + esc_toc(title_plain)
                    else:
                        shown = text
                        toc = esc_toc(plain)
                    toc_cmd = rf"\addcontentsline{{toc}}{{{cmd}}}{{{toc}}}" if in_toc else ""
                    chunks.append((False, rf"\{cmd}*{{{shown}}}{toc_cmd}"))
                elif style == "HireLens Figure Caption":
                    img = pending_fig_img or ""
                    pending_fig_img = None
                    if not img and plain.startswith("Đoạn mã "):
                        chunks.append((False, r"\begin{center}\small\itshape " + text + r"\end{center}"))
                    else:
                        chunks.append((
                            in_land,
                            r"\begin{figure}[H]\centering " + img + "\n"
                            + r"\caption*{" + text + "}"
                            + r"\addcontentsline{lof}{figure}{" + esc_toc(plain) + "}"
                            + r"\end{figure}",
                        ))
                elif style == "HireLens Table Caption":
                    j = i + 1
                    while (
                        j < len(body)
                        and body[j].tag == W + "p"
                        and not self.plain_text(body[j])
                        and body[j].find(".//" + W + "drawing") is None
                    ):
                        j += 1
                    if j < len(body) and body[j].tag == W + "tbl":
                        chunks.append((False, self.render_table(body[j], text, esc_toc(plain))))
                        i = j + 1
                        continue
                    chunks.append((
                        False,
                        r"\begin{center}\small\itshape " + text + r"\end{center}"
                        + r"\addcontentsline{lot}{table}{" + esc_toc(plain) + "}",
                    ))
                elif el.find(".//" + M + "oMathPara") is not None:
                    om = el.find(".//" + M + "oMath")
                    if om is not None:
                        chunks.append((False, r"\[" + omml_to_latex(om) + r"\]"))
                elif images and not plain:
                    nxt = i + 1
                    while (
                        nxt < len(body)
                        and body[nxt].tag == W + "p"
                        and not self.plain_text(body[nxt])
                        and body[nxt].find(".//" + W + "drawing") is None
                    ):
                        nxt += 1
                    imgs = r"\\[4pt]".join(self.extract_image(d, in_landscape=in_land) for d in images)
                    if (
                        nxt < len(body)
                        and body[nxt].tag == W + "p"
                        and self.para_style(body[nxt]) == "HireLens Figure Caption"
                    ):
                        pending_fig_img = imgs
                    else:
                        chunks.append((in_land, r"\begin{center}" + imgs + r"\end{center}"))
                elif plain and self.is_mono_para(el, plain):
                    blk = self.render_mono_block(el)
                    if blk:
                        chunks.append((False, blk))
                elif text:
                    a = self.align(el)
                    if a == "center":
                        chunks.append((False, r"\begin{center}" + text + r"\end{center}"))
                    elif a in ("right", "end"):
                        chunks.append((False, r"\begin{flushright}" + text + r"\end{flushright}"))
                    elif re.match(r"^\[\d+\]", plain):
                        chunks.append((False, r"\noindent\hangindent=2em " + text))
                    elif self.is_all_bold_short(el, plain):
                        chunks.append((False, r"\noindent " + text))
                    else:
                        chunks.append((False, text))
                    for d in images:
                        chunks.append((in_land, r"\begin{center}" + self.extract_image(d, in_landscape=in_land) + r"\end{center}"))
            i += 1

        close_list()

        # Gộp các phần tử cùng chế độ (portrait/landscape) kề nhau
        merged: list[tuple[bool, list[str]]] = []
        for land, chunk in chunks:
            if not chunk:
                continue
            if merged and merged[-1][0] == land:
                merged[-1][1].append(chunk)
            else:
                merged.append((land, [chunk]))

        parts: list[str] = []
        for land, grp in merged:
            s = "\n\n".join(grp)
            if land:
                parts.append(r"\begin{landscape}" + "\n" + s + "\n" + r"\end{landscape}")
            else:
                parts.append(s)
        return "\n\n".join(parts)

    def convert(self) -> str:
        body_el = self.doc_root.find(W + "body")
        assert body_el is not None
        body = list(body_el)

        doc_head = "\n".join([
            PREAMBLE,
            r"\begin{document}",
            r"\renewcommand{\figurename}{Hình}",
            r"\renewcommand{\tablename}{Bảng}",
            r"\renewcommand{\listfigurename}{DANH SÁCH HÌNH VẼ}",
            r"\renewcommand{\listtablename}{DANH SÁCH BẢNG BIỂU}",
            r"\renewcommand{\contentsname}{MỤC LỤC}",
            r"\renewcommand{\bibname}{TÀI LIỆU THAM KHẢO}",
        ])
        front = self.build_front_matter(body)
        main_body = self.build_body(body)
        return "\n\n".join([doc_head, front, main_body, r"\end{document}"]) + "\n"


def main() -> None:
    conv = DocxToLatex(DEFAULT_DOCX, OUT_DIR)
    tex = conv.convert()
    out_tex = OUT_DIR / "main.tex"
    out_tex.write_text(tex, encoding="utf-8")
    print(f"Wrote {out_tex} ({conv.img_count} images extracted to {conv.media_dir})")


if __name__ == "__main__":
    main()
