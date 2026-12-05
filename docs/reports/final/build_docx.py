"""Build final.docx / final.pdf from the team's Word file plus the v7 sections.

    <venv with python-docx>/python docs/reports/final/build_docx.py

Input: source.docx (the team's Word file, i.e. base.pdf) and v7/*.tex (the v7-aug
text written for the LaTeX build). Steps:
  1. renumber chapter-3 figures/tables (Hình 3.3 and Bảng 3.11 are dropped);
  2. replace the extraction parts of 3.3.2, 3.6.1, 3.6.3 a), 3.7 and the
     conclusion with the v7 text, figures (../figures/EX-*.png) and tables;
  3. rebuild the list of figures/tables, convert to PDF with LibreOffice,
     then fill in the page numbers of the table of contents and lists and convert again.
The element positions below are those of source.docx; the script checks the
heading/caption text at each position and stops if the Word file has changed.
"""
from __future__ import annotations

import copy
import re
import subprocess
from pathlib import Path

import docx
from docx.oxml.ns import qn
from PIL import Image

ROOT = Path(__file__).resolve().parent
FIG = ROOT.parent / "figures"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"

FIG_MAP = {"3.5": "3.4", "3.6": "3.5", "3.7": "3.6", "3.8": "3.7", "3.9": "3.8",
           "3.10": "3.9", "3.16": "3.10", "3.17": "3.16", "3.18": "3.17"}
TAB_MAP = {"3.12": "3.11"}
LABELS = {"fig:v7-ex1": "3.2", "fig:v7-ex2": "3.3", "fig:v7-ex3": "3.9", "fig:v7-ex4": "3.11",
          "fig:v7-ex5": "3.12", "fig:v7-ex7": "3.13", "fig:v7-ex6": "3.14", "fig:v7-ex8": "3.15",
          "tab:v7-config": "3.1", "tab:v7-A": "3.9", "tab:v7-B": "3.10", "tab:v7-rt": "3.11",
          "tab:3.13": "3.13", "tab:v7-conv": "3.12"}


def text(el) -> str:
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


# ---------- LaTeX (v7/*.tex) -> blocks ----------
def clean(s: str) -> str:
    s = re.sub(r"\\ref\{([^}]*)\}", lambda m: LABELS[m.group(1)], s)
    s = re.sub(r"\\texttt\{([^}]*)\}", r"\1", s)
    for a, b in ((r"\_", "_"), (r"\%", "%"), ("``", "“"), ("''", "”"), ("{[}", "["), ("{]}", "]"),
                 (r"\alpha", "α"), (r"\times", "×"), ("10^{-4}", "10⁻⁴"), ("--", "–"), ("~", " "),
                 (r"\par", "")):
        s = s.replace(a, b)
    s = re.sub(r"\$([^$]*)\$", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def blocks(tex: str) -> list[tuple]:
    pat = re.compile(r"\\begin\{figure\}.*?\\end\{figure\}|\{\\small\\begin\{longtable\}.*?\\end\{longtable\}\}|\\\[.*?\\\]", re.S)
    out, pos = [], 0
    for m in pat.finditer(tex):
        out += [("p", clean(p)) for p in re.split(r"\n\s*\n", tex[pos:m.start()]) if clean(p)]
        b = m.group(0)
        if b.startswith(r"\begin{figure}"):
            png = re.search(r"figures/([^}]*)\}", b).group(1)
            cap = re.search(r"\\caption\{(.*)\}\\label\{([^}]*)\}", b)
            out.append(("img", FIG / png))
            out.append(("capf", f"Hình {LABELS[cap.group(2)]}: {clean(cap.group(1))}"))
        elif b.startswith(r"\["):
            out.append(("math",))
        else:
            cap = re.search(r"\\caption\{(.*?)\}\\label\{([^}]*)\}", b)
            head = re.search(r"\\toprule (.*?)\\\\ \\midrule", b).group(1)
            head = [clean(re.sub(r"\\textbf\{(.*)\}", r"\1", h)) for h in head.split(" & ")]
            body = b[b.index(r"\endlastfoot") + len(r"\endlastfoot"):b.index(r"\end{longtable}")]
            rows = [[clean(c) for c in line.rstrip("\\ ").split(" & ")] for line in body.strip().splitlines()]
            out.append(("capt", f"Bảng {LABELS[cap.group(2)]}: {clean(cap.group(1))}"))
            out.append(("tbl", head, rows))
        pos = m.end()
    out += [("p", clean(p)) for p in re.split(r"\n\s*\n", tex[pos:]) if clean(p)]
    return out


# ---------- Word helpers ----------
def set_par(p, s: str):
    """Keep paragraph and first-run formatting, replace the text."""
    runs = p.findall(".//" + qn("w:r"))
    run = copy.deepcopy(runs[0]) if runs else p.makeelement(qn("w:r"), {})
    for child in list(p):
        if child.tag != qn("w:pPr"):
            p.remove(child)
    for child in list(run):
        if child.tag != qn("w:rPr"):
            run.remove(child)
    t = run.makeelement(qn("w:t"), {"{http://www.w3.org/XML/1998/namespace}space": "preserve"})
    t.text = s
    run.append(t)
    p.append(run)
    return p


def new_par(tpl, s):
    return set_par(copy.deepcopy(tpl), s)


class Bookmarks:
    def __init__(self, body):
        self.next = max(int(b.get(qn("w:id"))) for b in body.iter(qn("w:bookmarkStart"))) + 1

    def add(self, p, name):
        s = p.makeelement(qn("w:bookmarkStart"), {qn("w:id"): str(self.next), qn("w:name"): name})
        e = p.makeelement(qn("w:bookmarkEnd"), {qn("w:id"): str(self.next)})
        ppr = p.find(qn("w:pPr"))
        p.insert(list(p).index(ppr) + 1 if ppr is not None else 0, s)
        p.append(e)
        self.next += 1


def build_table(tpl, head, rows):
    t = copy.deepcopy(tpl)
    trs = t.findall(qn("w:tr"))
    body_tpl = trs[1]
    for tr in trs[1:]:
        t.remove(tr)
    def fill(tr, cells):
        tcs = tr.findall(qn("w:tc"))
        assert len(tcs) == len(cells), (len(tcs), cells)
        for tc, val in zip(tcs, cells):
            ps = tc.findall(qn("w:p"))
            for extra in ps[1:]:
                tc.remove(extra)
            set_par(ps[0], val)
    fill(trs[0], head)
    for r in rows:
        tr = copy.deepcopy(body_tpl)
        fill(tr, r)
        t.append(tr)
    return t


class Images:
    def __init__(self, doc):
        self.doc, self.id = doc, 5000

    def par(self, tpl, path: Path):
        p = copy.deepcopy(tpl)
        rid, _ = self.doc.part.get_or_add_image(str(path))
        w, h = Image.open(path).size
        ext = p.find(".//{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}extent")
        cx = 5760000  # 16 cm, the text width
        cy = int(cx * h / w)
        if cy > 5400000:  # at most 15 cm high
            cy, cx = 5400000, int(5400000 * w / h)
        ext.set("cx", str(cx)); ext.set("cy", str(cy))
        for e in p.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}ext"):
            e.set("cx", str(cx)); e.set("cy", str(cy))
        p.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip").set(
            "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed", rid)
        self.id += 1
        for d in p.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr"):
            d.set("id", str(self.id)); d.set("name", path.name)
        for d in p.iter("{http://schemas.openxmlformats.org/drawingml/2006/picture}cNvPr"):
            d.set("id", str(self.id)); d.set("name", path.name)
        return p


def renumber(doc_body):
    """Hình/Bảng 3.x -> new numbers in every text node (single pass)."""
    rx = re.compile(r"(Hình|Bảng)(\s+)(3\.\d+)(?!\d)")
    for t in doc_body.iter(qn("w:t")):
        if t.text and ("Hình" in t.text or "Bảng" in t.text):
            new = re.sub(r"Hình 3\.16(–|--)3\.18", "\x00", t.text)
            new = rx.sub(lambda m: f"{m.group(1)}{m.group(2)}" + (FIG_MAP if m.group(1) == "Hình" else TAB_MAP).get(m.group(3), m.group(3)), new)
            new = new.replace("\x00", "Hình 3.10, 3.16 và 3.17")
            t.text = new


def main():
    doc = docx.Document(ROOT / "source.docx")
    body = doc.element.body
    els = list(body.iterchildren())
    expect = {751: "3.3.2 Dữ liệu và huấn luyện", 774: "3.3.3 Quy trình xử lý", 885: "3.6.1 Bộ dữ liệu",
              906: "a) Trích xuất CV", 950: "b) Đối sánh CV", 974: "3.7 Kết luận",
              1099: "Kết quả đạt được", 1105: "Hạn chế", 927: ""}
    for i, s in expect.items():
        if not text(els[i]).strip().startswith(s):
            raise SystemExit(f"source.docx đã thay đổi: phần tử {i} không phải '{s}'")
    T = {"p": els[753], "capt": els[755], "capf": els[762], "img": els[760], "math": els[927],
         "tbl2": els[756], "tbl5": els[911], "tbl3": els[943]}
    T = {k: copy.deepcopy(v) for k, v in T.items()}
    assert T["math"].find(".//" + MATH) is not None

    renumber(body)
    bm, imgs = Bookmarks(body), Images(doc)
    caps = 0

    def make(bl):
        nonlocal caps
        out = []
        for b in bl:
            if b[0] == "p":
                out.append(new_par(T["p"], b[1]))
            elif b[0] == "img":
                out.append(imgs.par(T["img"], b[1]))
            elif b[0] == "math":
                out.append(copy.deepcopy(T["math"]))
            elif b[0] in ("capf", "capt"):
                p = new_par(T[b[0]], b[1]); caps += 1
                bm.add(p, f"HL_v7_{caps}")
                out.append(p)
            elif b[0] == "tbl":
                tpl = {2: T["tbl2"], 3: T["tbl3"], 5: T["tbl5"]}[len(b[1])]
                out.append(build_table(tpl, b[1], b[2]))
        return out

    def replace(first, last, new):
        anchor = els[first]
        for e in new:
            anchor.addprevious(e)
        removed = els[first:last + 1]
        ids = {b.get(qn("w:id")) for e in removed for b in ([e] if e.tag == qn("w:bookmarkStart") else e.iter(qn("w:bookmarkStart")))}
        for e in removed:
            body.remove(e)
        for e in list(body.iter(qn("w:bookmarkEnd"))):
            if e.get(qn("w:id")) in ids:
                e.getparent().remove(e)

    v7 = {k: (ROOT / "v7" / f"{k}.tex").read_text() for k in ("3.3.2", "3.6.1", "3.6.3a", "3.7", "ketqua", "hanche")}
    first_par = lambda s, start: clean(s[s.index(start):].split("\n\n")[0])

    # Order: from the end, so earlier indices stay valid.
    set_par(els[1107], first_par(v7["hanche"], "Đánh giá trích xuất chỉ dùng"))
    set_par(els[1101], first_par(v7["ketqua"], "Đối với trích xuất CV"))
    set_par(els[975], first_par(v7["3.7"], "Mô-đun trích xuất"))
    replace(907, 949, make(blocks(v7["3.6.3a"])))
    t361 = v7["3.6.1"]
    replace(889, 894, make(blocks(t361[t361.index("Bộ dữ liệu trích xuất gồm 210"):t361.index("Bộ dữ liệu phỏng vấn")])))
    row = docx.table.Table(els[888], doc).rows[1]
    set_par(row.cells[1]._tc.find(qn("w:p")), "34 CV có nhãn đã rà soát, tách khỏi bộ 210 tệp PDF trước khi chọn dữ liệu huấn luyện.")
    set_par(row.cells[2]._tc.find(qn("w:p")), "Dữ liệu trích xuất từ văn bản đã đọc; đối chứng mô hình nền và mô hình tinh chỉnh v7, trước và sau hậu kiểm nội dung.")
    replace(752, 772, make(blocks(v7["3.3.2"])))

    add_cover_frame(doc, els[0])
    ind = els[6].find(qn("w:pPr")).find(qn("w:ind"))  # cover title: keep it clear of the frame
    if ind is None:
        ind = els[6].find(qn("w:pPr")).makeelement(qn("w:ind"), {})
        els[6].find(qn("w:pPr")).append(ind)
    ind.set(qn("w:left"), "567"); ind.set(qn("w:right"), "567")
    rebuild_lists(doc, body, bm)
    out = ROOT / "final.docx"
    doc.save(out)
    pdf = to_pdf(out)
    if fill_pages(out, pdf):
        to_pdf(out)
    print("OK", out, pdf)


def add_cover_frame(doc, first_par):
    """Frame of the cover page, as in latex/main.tex: 92% x 95% of the page, centred, behind text."""
    from docx.oxml import parse_xml
    rid, _ = doc.part.get_or_add_image(str(ROOT.parent / "assets/khung-bia.png"))
    cx, cy = int(21.0 * 0.92 * 360000), int(29.7 * 0.95 * 360000)
    ns = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
          'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
          'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')
    run = parse_xml(f"""<w:r {ns}><w:drawing>
<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0" behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1">
<wp:simplePos x="0" y="0"/>
<wp:positionH relativeFrom="page"><wp:align>center</wp:align></wp:positionH>
<wp:positionV relativeFrom="page"><wp:align>center</wp:align></wp:positionV>
<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>
<wp:docPr id="4999" name="khung-bia"/><wp:cNvGraphicFramePr/>
<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
<pic:pic><pic:nvPicPr><pic:cNvPr id="4999" name="khung-bia.png"/><pic:cNvPicPr/></pic:nvPicPr>
<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
</pic:pic></a:graphicData></a:graphic></wp:anchor></w:drawing></w:r>""")
    ppr = first_par.find(qn("w:pPr"))
    first_par.insert(list(first_par).index(ppr) + 1 if ppr is not None else 0, run)


def entries(sdt):
    return [p for p in sdt.iter(qn("w:p")) if p.find(".//" + qn("w:hyperlink")) is not None]


def rebuild_lists(doc, body, bm):
    """Regenerate the figure and table lists from the captions in the body."""
    sdts = [e for e in body.iterchildren() if e.tag == qn("w:sdt")]
    lists = {"Hình": sdts[1], "Bảng": sdts[2]}
    caps = {"Hình": [], "Bảng": []}
    started = False
    for e in body.iterchildren():
        if e.tag == qn("w:p") and text(e).strip() == "MỞ ĐẦU":
            started = True
        if not started or e.tag != qn("w:p"):
            continue
        m = re.match(r"(Hình|Bảng) \d+\.\d+: ", text(e))
        if m:
            prev = e.getprevious()
            name = None
            if prev is not None and prev.tag == qn("w:bookmarkStart"):
                name = prev.get(qn("w:name"))
            inner = e.find(qn("w:bookmarkStart"))
            if inner is not None:
                name = inner.get(qn("w:name"))
            if name is None:
                name = f"HL_cap_{bm.next}"
                bm.add(e, name)
            caps[m.group(1)].append((text(e).strip(), name))
    for kind, sdt in lists.items():
        old = entries(sdt)
        tpl = copy.deepcopy(old[0])
        parent = old[0].getparent()
        at = list(parent).index(old[0])
        for p in old:
            parent.remove(p)
        for k, (cap, name) in enumerate(caps[kind]):
            p = copy.deepcopy(tpl)
            h = p.find(".//" + qn("w:hyperlink"))
            h.set(qn("w:anchor"), name)
            ts = h.findall(".//" + qn("w:t"))
            ts[0].text = cap
            for t in ts[1:-1]:
                t.text = ""
            ts[-1].text = "0"
            parent.insert(at + k, p)
    print("captions:", {k: len(v) for k, v in caps.items()})


def to_pdf(path: Path) -> Path:
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(path.parent), str(path)],
                   check=True, capture_output=True, timeout=600)
    return path.with_suffix(".pdf")


def fill_pages(docx_path: Path, pdf: Path) -> bool:
    """Write the page number of each heading/caption into the TOC and lists."""
    raw = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    pages = raw.split("\f")
    norm = lambda s: re.sub(r"\s+", " ", s).strip()
    shown = []
    for p in pages:
        lines = [l.strip() for l in p.splitlines() if l.strip()]
        shown.append(lines[-1] if lines and re.fullmatch(r"\d+", lines[-1]) else None)
    start = next(i for i, p in enumerate(pages) if re.search(r"^\s*MỞ ĐẦU\s*$", p, re.M) and i > 8)
    flat = [norm(p) for p in pages]
    doc = docx.Document(docx_path)
    sdts = [e for e in doc.element.body.iterchildren() if e.tag == qn("w:sdt")]
    changed, missing = False, []
    for sdt in sdts:
        cursor = start
        for p in entries(sdt):
            ts = p.findall(".//" + qn("w:t"))
            if not ts or not re.fullmatch(r"\d+", ts[-1].text or ""):
                continue
            title = norm("".join(t.text or "" for t in ts[:-1]))
            key = title[:45]
            hit = next((i for i in range(cursor, len(pages)) if key in flat[i]), None)
            if hit is None:
                missing.append(title)
                continue
            cursor = hit
            num = shown[hit] or str(hit + 1)
            if ts[-1].text != num:
                ts[-1].text, changed = num, True
    if missing:
        print("Không tìm thấy trang cho:", missing[:10])
    doc.save(docx_path)
    return changed


if __name__ == "__main__":
    main()
