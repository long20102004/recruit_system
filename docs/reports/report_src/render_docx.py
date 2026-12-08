"""Sinh báo cáo .docx (python-docx). Mục lục, danh sách hình/bảng là field: Word hỏi cập nhật khi mở."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

from .model import Chapter, Section, P, UL, OL, Table, Figure, Code, Eq, PageBreak, Report, ASSETS
from .render_latex import figure_layout, figure_path

FONT = "Times New Roman"
TEXT_W = 16.0   # cm, A4 21cm - lề trái 3 - lề phải 2
LAND_W = 25.7   # cm, A4 ngang 29.7cm - lề trái 2 - lề phải 2
_INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*)")
FIG_STYLE, TAB_STYLE = "Chú thích hình", "Chú thích bảng"


def set_font(run, size=None, bold=None, italic=None, mono=False):
    name = "Courier New" if mono else FONT
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(a), name)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic


def add_inline(par, text, size=None, bold=False, italic=False):
    for part in _INLINE.split(text):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`"):
            set_font(par.add_run(part[1:-1]), size=(size or 13) - 1, mono=True, bold=bold)
        elif part.startswith("**") and part.endswith("**"):
            set_font(par.add_run(part[2:-2]), size=size, bold=True, italic=italic)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            set_font(par.add_run(part[1:-1]), size=size, bold=bold, italic=True)
        else:
            set_font(par.add_run(part), size=size, bold=bold, italic=italic)


def add_field(par, instr, placeholder):
    def el(tag, **attrs):
        e = OxmlElement(tag)
        for k, v in attrs.items():
            e.set(qn(k), v)
        return e
    r = par.add_run()
    r._r.append(el("w:fldChar", **{"w:fldCharType": "begin", "w:dirty": "true"}))
    r2 = par.add_run()
    t = el("w:instrText", **{"xml:space": "preserve"})
    t.text = instr
    r2._r.append(t)
    r3 = par.add_run()
    r3._r.append(el("w:fldChar", **{"w:fldCharType": "separate"}))
    set_font(par.add_run(placeholder), italic=True)
    r4 = par.add_run()
    r4._r.append(el("w:fldChar", **{"w:fldCharType": "end"}))


def fill_field_list(anchor, entries):
    """Điền sẵn kết quả của field TOC (mục lục, danh sách hình) để tệp hiển thị ngay cả khi chưa cập nhật field.
    anchor là đoạn chứa field do add_field tạo; entries là [(nhãn, số trang, thụt lề cm, in đậm)].
    Word vẫn cập nhật lại khi mở."""
    runs = anchor._p.findall(qn("w:r"))
    placeholder, end = runs[3], runs[4]
    anchor._p.remove(placeholder)
    anchor._p.remove(end)
    prev = anchor
    for i, (label, page, indent, bold) in enumerate(entries):
        par = anchor if i == 0 else prev.insert_paragraph_before()
        if i:
            prev._p.addnext(par._p)
        pf = par.paragraph_format
        pf.space_after, pf.first_line_indent, pf.left_indent = Pt(2), Cm(0), Cm(indent)
        pf.tab_stops.add_tab_stop(Cm(TEXT_W), alignment=WD_TAB_ALIGNMENT.RIGHT, leader=WD_TAB_LEADER.DOTS)
        add_inline(par, f"{label}\t{page}", size=13, bold=bold)
        prev = par
    prev._p.append(end)


def layout_pages(docx: Path) -> list[tuple[str, str]]:
    """Dàn trang bằng LibreOffice, trả về [(số trang in ở chân trang, chữ của trang)] cho các trang thân bài.
    Rỗng nếu thiếu soffice/pdftotext."""
    if not (shutil.which("soffice") and shutil.which("pdftotext")):
        return []
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", tmp, str(docx)],
                       check=True, capture_output=True)
        text = subprocess.run(["pdftotext", "-layout", str(Path(tmp) / f"{docx.stem}.pdf"), "-"],
                              check=True, capture_output=True, text=True).stdout
    out = []
    for page in text.split("\f"):
        lines = [ln.strip() for ln in page.splitlines() if ln.strip()]
        if lines and lines[-1].isdigit():   # phần đầu đánh số La Mã nên bị bỏ qua
            out.append((lines[-1], "\n".join(lines[:-1])))
    return out


def _plain(s: str) -> str:
    return " ".join(re.sub(r"[`*]", "", s).split())


def find_pages(pages: list[tuple[str, str]], headings: list[str], fig_keys: list[str]):
    """Số trang của từng đề mục (tìm tuần tự theo thứ tự xuất hiện) và của từng hình ("Hình n.k:" đầu dòng)."""
    flat = [_plain(t) for _, t in pages]
    head_pages, i = [], 0
    for h in headings:
        key = _plain(h)[:40]
        j = next((k for k in range(i, len(flat)) if key in flat[k]), None)
        head_pages.append(pages[j][0] if j is not None else "")
        i = j if j is not None else i
    fig_pages = {}
    for num, t in pages:
        for m in re.finditer(r"^(Hình \d+\.\d+):", t, re.M):
            fig_pages.setdefault(m.group(1), num)
    return head_pages, [fig_pages.get(k, "") for k in fig_keys]


def style_setup(doc):
    st = doc.styles
    normal = st["Normal"]
    normal.font.name, normal.font.size = FONT, Pt(13)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    pf = normal.paragraph_format
    pf.line_spacing, pf.space_after, pf.space_before = 1.5, Pt(4), Pt(0)
    for name, size, align in (("Heading 1", 16, WD_ALIGN_PARAGRAPH.CENTER), ("Heading 2", 14, None), ("Heading 3", 13, None)):
        s = st[name]
        s.font.name, s.font.size, s.font.bold = FONT, Pt(size), True
        s.font.color.rgb = RGBColor(0, 0, 0)
        s.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        s.element.rPr.rFonts.set(qn("w:ascii"), FONT)
        s.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
        s.paragraph_format.space_before, s.paragraph_format.space_after = Pt(12), Pt(6)
        s.paragraph_format.keep_with_next = True
        if align is not None:
            s.paragraph_format.alignment = align
    from docx.enum.style import WD_STYLE_TYPE
    for name in (FIG_STYLE, TAB_STYLE):
        s = st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s.base_style = normal
        s.font.size, s.font.italic = Pt(12), True
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        s.paragraph_format.space_after = Pt(8)
    # Word hỏi cập nhật field (mục lục, danh sách hình/bảng) khi mở tệp
    upd = OxmlElement("w:updateFields")
    upd.set(qn("w:val"), "true")
    doc.settings.element.append(upd)


def page_border(section):
    pg = OxmlElement("w:pgBorders")
    pg.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        b = OxmlElement(f"w:{side}")
        for k, v in (("w:val", "thinThickSmallGap"), ("w:sz", "24"), ("w:space", "24"), ("w:color", "auto")):
            b.set(qn(k), v)
        pg.append(b)
    section._sectPr.append(pg)


def drop_page_border(section):
    for el in section._sectPr.findall(qn("w:pgBorders")):
        section._sectPr.remove(el)


def fix_table_widths(table, widths_cm):
    """LibreOffice/Word chỉ tôn trọng độ rộng khi tắt autofit và khai báo tblGrid."""
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)
    grid = table._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths_cm):
        gc.set(qn("w:w"), str(int(w * 567)))
    for row in table.rows:
        for cell, w in zip(row.cells, widths_cm):
            cell.width = Cm(w)


def footer_page_number(section):
    section.footer.is_linked_to_previous = False
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(p, "PAGE", "1")


def switch_orientation(doc, landscape: bool):
    """Mở section mới (trang mới) theo hướng ngang/dọc; footer và số trang nối tiếp section trước."""
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    for el in sec._sectPr.findall(qn("w:pgNumType")):
        if el.get(qn("w:start")) is not None:
            del el.attrib[qn("w:start")]
    if landscape:
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = Cm(29.7), Cm(21)
        sec.top_margin, sec.bottom_margin, sec.left_margin, sec.right_margin = Cm(3), Cm(2), Cm(2), Cm(2)
    else:
        sec.orientation = WD_ORIENT.PORTRAIT
        sec.page_width, sec.page_height = Cm(21), Cm(29.7)
        sec.top_margin, sec.bottom_margin, sec.left_margin, sec.right_margin = Cm(2), Cm(2), Cm(3), Cm(2)


def para(doc, text="", align=None, size=None, bold=False, italic=False, indent=False, after=None):
    p = doc.add_paragraph()
    if text:
        add_inline(p, text, size=size, bold=bold, italic=italic)
    if align is not None:
        p.alignment = align
    if indent:
        p.paragraph_format.first_line_indent = Cm(1)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def fit_picture(path: Path, width_ratio: float, mode: str = "normal"):
    w, h = Image.open(path).size
    max_w, max_h = {"normal": (TEXT_W * width_ratio, 20.0),
                    "diagram": (TEXT_W, 22.5),
                    "landscape": (LAND_W, 14.0)}[mode]
    scale = min(max_w / w, max_h / h)
    return Cm(w * scale), Cm(h * scale)


def missing_box(doc, fid):
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    fix_table_widths(t, [14.0])
    c = t.rows[0].cells[0]
    c.vertical_alignment = 1  # center
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    h = OxmlElement("w:trHeight")
    h.set(qn("w:val"), str(int(4.5 * 567)))
    h.set(qn("w:hRule"), "atLeast")
    tr_pr.append(h)
    p = c.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_inline(p, f"[Hình còn thiếu: {fid}]", italic=True)
    p2 = c.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_inline(p2, "Xem docs/reports/miss_diagrams.md", size=11, italic=True)


def render(report: Report, out: Path):
    """Sinh .docx hai lượt: lượt 1 để LibreOffice dàn trang lấy số trang của từng hình,
    lượt 2 điền sẵn mục lục và danh sách hình vẽ với số trang đó."""
    heads, figs = _render(report, out, None)
    pages = layout_pages(out)
    if pages:
        _render(report, out, find_pages(pages, [h for _, h in heads], [k for _, k in figs]))


def _render(report: Report, out: Path, page_nums):
    doc = Document()
    style_setup(doc)
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21)
    sec.top_margin, sec.bottom_margin, sec.left_margin, sec.right_margin = Cm(2), Cm(2), Cm(3), Cm(2)
    m = report.meta

    # ---- Bìa (section riêng có viền trang)
    page_border(sec)
    C = WD_ALIGN_PARAGRAPH.CENTER
    para(doc, m["school"], C, 13, bold=True, after=0)
    para(doc, m["faculty"], C, 13, bold=True, after=0)
    para(doc, "───── o0o ─────", C, 12, after=24)
    lp = doc.add_paragraph()
    lp.alignment = C
    lp.add_run().add_picture(str(ASSETS / "logo-ptit.png"), width=Cm(3.6))
    para(doc, m["kind1"], C, 26, bold=True, after=0)
    para(doc, m["kind2"], C, 26, bold=True, after=24)
    para(doc, m["title"], C, 15, bold=True, after=36)
    info = doc.add_table(rows=0, cols=2)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    for label, value in (("Giảng viên hướng dẫn:", m["advisor"]),
                         ("Sinh viên thực hiện:", "\n".join(m["students"])),
                         ("Niên khóa:", m["course"]), ("Hệ đào tạo:", m["system"])):
        r = info.add_row().cells
        add_inline(r[0].paragraphs[0], label, size=13, bold=True)
        add_inline(r[1].paragraphs[0], value, size=13)
    fix_table_widths(info, [5.0, 9.0])
    for _ in range(4):
        doc.add_paragraph()
    para(doc, m["place_year"], C, 13)

    # ---- Phần đầu (số trang La Mã)
    front = doc.add_section(WD_SECTION.NEW_PAGE)
    drop_page_border(front)
    front.footer.is_linked_to_previous = False
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), "lowerRoman")
    pg.set(qn("w:start"), "1")
    front._sectPr.append(pg)
    footer_page_number(front)
    para(doc, "LỜI CẢM ƠN", C, 16, bold=True, after=12)
    for t in report.front["thanks"]:
        para(doc, t, indent=True)
    r = para(doc, m["month_year"], WD_ALIGN_PARAGRAPH.RIGHT, italic=True, after=0)
    para(doc, "Nhóm sinh viên thực hiện", WD_ALIGN_PARAGRAPH.RIGHT, bold=True, after=0)
    for s in m["signers"]:
        para(doc, s, WD_ALIGN_PARAGRAPH.RIGHT, after=0)
    for who in ("NHẬN XÉT CỦA GIẢNG VIÊN HƯỚNG DẪN", "NHẬN XÉT CỦA GIẢNG VIÊN PHẢN BIỆN"):
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        para(doc, who, C, 15, bold=True, after=12)
        for _ in range(18):
            para(doc, "." * 120, size=10, after=2)
        para(doc, "Điểm: ………………… (bằng chữ: ……………………………………………)")
        para(doc, "Hà Nội, ngày …… tháng …… năm ……", WD_ALIGN_PARAGRAPH.RIGHT, italic=True, after=0)
        para(doc, "CÁN BỘ - GIẢNG VIÊN", WD_ALIGN_PARAGRAPH.RIGHT, bold=True, after=0)
        para(doc, "(ký, họ tên)", WD_ALIGN_PARAGRAPH.RIGHT, italic=True)
    anchors = {}
    for title, instr in (("MỤC LỤC", r'TOC \o "1-3" \h \z \u'),
                         ("DANH SÁCH HÌNH VẼ", rf'TOC \h \z \t "{FIG_STYLE},1"'),
                         ("DANH SÁCH BẢNG BIỂU", rf'TOC \h \z \t "{TAB_STYLE},1"')):
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        para(doc, title, C, 16, bold=True, after=12)
        fp = doc.add_paragraph()
        add_field(fp, instr, "Mở tệp bằng Word và chọn Yes khi được hỏi cập nhật field (hoặc chuột phải → Update Field).")
        anchors[title] = fp

    # ---- Thân bài (số trang Ả Rập)
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    drop_page_border(body)
    for el in body._sectPr.findall(qn("w:pgNumType")):
        body._sectPr.remove(el)
    pg2 = OxmlElement("w:pgNumType")
    pg2.set(qn("w:fmt"), "decimal")
    pg2.set(qn("w:start"), "1")
    body._sectPr.append(pg2)
    footer_page_number(body)

    ch = s1 = s2 = fig_n = tab_n = eq_n = 0
    first_chapter = True
    in_land = False
    fig_entries, head_entries = [], []   # [(nhãn, khóa tra trang)], [(cấp, nhãn)]
    for b in report.body:
        mode = figure_layout(figure_path(b), b.layout) if isinstance(b, Figure) else "normal"
        if in_land != (mode == "landscape"):
            in_land = not in_land
            switch_orientation(doc, in_land)
        if isinstance(b, Chapter):
            if not first_chapter:
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
            first_chapter = False
            if b.numbered:
                ch += 1
                s1 = s2 = fig_n = tab_n = eq_n = 0
                h = doc.add_heading(level=1)
                add_inline(h, f"CHƯƠNG {ch}. {b.title.upper()}", size=16, bold=True)
                head_entries.append((1, f"CHƯƠNG {ch}. {b.title.upper()}"))
            else:
                h = doc.add_heading(level=1)
                add_inline(h, b.title.upper(), size=16, bold=True)
                head_entries.append((1, b.title.upper()))
        elif isinstance(b, Section):
            if b.level == 1:
                s1 += 1
                s2 = 0
                num = f"{ch}.{s1} " if (b.numbered and ch) else ""
                add_inline(doc.add_heading(level=2), num + b.title, size=14, bold=True)
                head_entries.append((2, num + b.title))
            elif b.level == 3:
                p = doc.add_paragraph()
                p.paragraph_format.keep_with_next = True
                p.paragraph_format.space_before = Pt(6)
                add_inline(p, b.title, bold=True, italic=True)
            else:
                s2 += 1
                num = f"{ch}.{s1}.{s2} " if (b.numbered and ch) else ""
                add_inline(doc.add_heading(level=3), num + b.title, size=13, bold=True)
                head_entries.append((3, num + b.title))
        elif isinstance(b, P):
            p = para(doc, b.text, indent=b.indent)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif isinstance(b, UL):
            for it in b.items:
                add_inline(doc.add_paragraph(style="List Bullet"), it)
        elif isinstance(b, OL):
            for i, it in enumerate(b.items, 1):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(1)
                p.paragraph_format.first_line_indent = Cm(-0.6)
                add_inline(p, f"{i}. {it}")
        elif isinstance(b, Table):
            tab_n += 1
            cap = doc.add_paragraph(style=TAB_STYLE)
            add_inline(cap, f"Bảng {ch}.{tab_n}: {b.caption}", size=12, italic=True)
            cap.paragraph_format.keep_with_next = True
            kv = not b.header
            t = doc.add_table(rows=0 if kv else 1, cols=len(b.widths))
            t.style = "Table Grid"
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            for i, h in enumerate(b.header):
                c = t.rows[0].cells[i]
                add_inline(c.paragraphs[0], h, size=12, bold=True)
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:fill"), "E7E6E6")
                c._tc.get_or_add_tcPr().append(shd)
            for row in b.rows:
                cells = t.add_row().cells
                for i, v in enumerate(row):
                    for j, line in enumerate(v.split("\n")):
                        cp = cells[i].paragraphs[0] if j == 0 else cells[i].add_paragraph()
                        cp.paragraph_format.line_spacing = 1.15
                        cp.paragraph_format.space_after = Pt(1)
                        add_inline(cp, line, size=12, bold=kv and i == 0)
            fix_table_widths(t, [TEXT_W * w for w in b.widths])
            doc.add_paragraph().paragraph_format.space_after = Pt(2)
        elif isinstance(b, Figure):
            fig_n += 1
            path = figure_path(b)
            if path:
                fp = doc.add_paragraph()
                fp.alignment = C
                fp.paragraph_format.keep_with_next = True
                w, h = fit_picture(path, b.width, mode)
                fp.add_run().add_picture(str(path), width=w, height=h)
            else:
                missing_box(doc, b.fid)
            cap = doc.add_paragraph(style=FIG_STYLE)
            add_inline(cap, f"Hình {ch}.{fig_n}: {b.caption}", size=12, italic=True)
            fig_entries.append((f"Hình {ch}.{fig_n}: {b.caption}", f"Hình {ch}.{fig_n}"))
        elif isinstance(b, Eq):
            eq_n += 1
            p = doc.add_paragraph()
            p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W / 2), alignment=WD_TAB_ALIGNMENT.CENTER)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(TEXT_W), alignment=WD_TAB_ALIGNMENT.RIGHT)
            set_font(p.add_run("\t" + b.text), italic=True)
            set_font(p.add_run(f"\t({ch}.{eq_n})"))
        elif isinstance(b, Code):
            for line in b.text.splitlines():
                set_font(doc.add_paragraph().add_run(line), size=10, mono=True)
        elif isinstance(b, PageBreak):
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    if in_land:
        switch_orientation(doc, False)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    add_inline(doc.add_heading(level=1), "TÀI LIỆU THAM KHẢO", size=16, bold=True)
    head_entries.append((1, "TÀI LIỆU THAM KHẢO"))
    for i, ref in enumerate(report.references, 1):
        p = para(doc, f"[{i}] {ref}")
        p.paragraph_format.left_indent = Cm(1)
        p.paragraph_format.first_line_indent = Cm(-1)
    if page_nums:
        head_pages, fig_pages = page_nums
        fill_field_list(anchors["MỤC LỤC"], [(label, pg, (lvl - 1) * 0.75, lvl == 1)
                                            for (lvl, label), pg in zip(head_entries, head_pages)])
        fill_field_list(anchors["DANH SÁCH HÌNH VẼ"], [(label, pg, 0, False)
                                                      for (label, _), pg in zip(fig_entries, fig_pages)])
    doc.save(out)
    return head_entries, fig_entries
