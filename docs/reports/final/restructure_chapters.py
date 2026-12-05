"""Split the report into five chapters, then rebuild final.pdf.

    <venv with python-docx>/python docs/reports/final/restructure_chapters.py

Runs on final.docx as written by build_docx.py (four chapters) and rewrites it:
  Ch1 Tổng quan và bài toán            <- old Ch1
  Ch2 Phân tích và thiết kế hệ thống    <- old Ch2 without 2.9 (kiến trúc vật lý)
  Ch3 AI: cơ sở, mô-đun, đồ thị tri thức <- old Ch3; 3.4.2 (đồ thị tri thức) becomes section 3.4
  Ch4 Triển khai và vận hành            <- old 2.9 + old 4.1
  Ch5 Cài đặt, giao diện và kiểm thử     <- old 4.2-4.5
Headings, figure/table numbers, cross references, the table of contents and
the lists of figures/tables are renumbered; page numbers are filled from the PDF.
The script checks the text at each position and stops if final.docx has changed.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

import docx
from docx.oxml.ns import qn

from build_docx import Bookmarks, fill_pages, rebuild_lists, set_par, text, to_pdf

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "final.docx"

CHAPTERS = {
    1: "CHƯƠNG 1. TỔNG QUAN VỀ TUYỂN DỤNG TRỰC TUYẾN VÀ BÀI TOÁN CỦA HỆ THỐNG HIRELENS",
    2: "CHƯƠNG 2. PHÂN TÍCH YÊU CẦU VÀ THIẾT KẾ HỆ THỐNG HIRELENS",
    3: "CHƯƠNG 3. CƠ SỞ LÝ THUYẾT, THIẾT KẾ VÀ ĐÁNH GIÁ CÁC MÔ-ĐUN AI",
    4: "CHƯƠNG 4. TRIỂN KHAI VÀ VẬN HÀNH HỆ THỐNG TRÊN MÁY CHỦ ỨNG DỤNG VÀ MÁY GPU",
    5: "CHƯƠNG 5. CÀI ĐẶT, GIAO DIỆN VÀ KIỂM THỬ HỆ THỐNG",
}

# index in final.docx -> (expected start, new heading text or None to keep)
HEADINGS = {
    105: ("CHƯƠNG 1.", CHAPTERS[1]),
    144: ("CHƯƠNG 2.", CHAPTERS[2]),
    507: ("2.9 Kiến trúc vật lý", "4.1 Kiến trúc vật lý và sơ đồ triển khai"),
    512: ("2.9.2 Luồng giao tiếp", "4.3 Luồng giao tiếp giữa các thành phần khi vận hành"),
    518: ("2.10 Kết luận chương", "2.9 Kết luận chương"),
    520: ("CHƯƠNG 3.", CHAPTERS[3]),
    626: ("3.4 Thiết kế và cài đặt mô-đun đối sánh", "3.5 Thiết kế và cài đặt mô-đun đối sánh CV – việc làm"),
    627: ("3.4.1 Kiến trúc tổng thể", "3.5.1 Kiến trúc tổng thể"),
    631: ("3.4.2 Đồ thị tri thức kỹ năng", "3.4 Đồ thị tri thức kỹ năng"),
    648: ("3.4.3 Tiền xử lý", "3.5.2 Tiền xử lý"),
    654: ("3.4.4 Tầng 1", "3.5.3 Tầng 1: truy hồi bốn góc nhìn"),
    665: ("3.4.5 Tầng 2", "3.5.4 Tầng 2: xếp hạng lại và giải thích"),
    684: ("3.5 Thiết kế và cài đặt mô-đun chấm", "3.6 Thiết kế và cài đặt mô-đun chấm phỏng vấn"),
    685: ("3.5.1 Tiêu chí chấm", "3.6.1 Tiêu chí chấm và đặc trưng"),
    694: ("3.5.2 Hiệu chỉnh điểm", "3.6.2 Hiệu chỉnh điểm và phản hồi"),
    702: ("3.6 Đánh giá", "3.7 Đánh giá"),
    703: ("3.6.1 Bộ dữ liệu", "3.7.1 Bộ dữ liệu đánh giá"),
    715: ("3.6.2 Độ đo", "3.7.2 Độ đo đánh giá"),
    718: ("3.6.3 Kết quả", "3.7.3 Kết quả đánh giá"),
    775: ("3.7 Kết luận", "3.8 Kết luận chương"),
    778: ("CHƯƠNG 4.", CHAPTERS[4]),
    779: ("4.1 Môi trường triển khai", "4.2 Môi trường và cấu hình triển khai"),
    788: ("4.2 Tổ chức cài đặt", "5.1 Tổ chức mã nguồn và tích hợp các thành phần"),
    797: ("4.3 Giao diện hệ thống", "5.2 Giao diện hệ thống"),
    798: ("4.3.1 Giao diện ứng viên", "5.2.1 Giao diện ứng viên"),
    824: ("4.3.2 Giao diện nhà tuyển dụng", "5.2.2 Giao diện nhà tuyển dụng"),
    835: ("4.3.3 Giao diện quản trị viên", "5.2.3 Giao diện quản trị viên"),
    846: ("4.3.4 Giao diện trên thiết bị", "5.2.4 Giao diện trên thiết bị di động"),
    850: ("4.4 Kiểm thử", "5.3 Kiểm thử và kịch bản sử dụng"),
    851: ("4.4.1 Các mức kiểm thử", "5.3.1 Các mức kiểm thử"),
    856: ("4.4.2 Kịch bản", "5.3.2 Kịch bản kiểm tra xuyên suốt"),
    865: ("4.5 Kết luận chương", "5.4 Kết luận chương"),
}

# index -> [(old, new)]: cross references and captions; each `old` must sit in one w:t
REFS = {
    140: [("cài đặt và triển khai được trình bày ở Chương\xa04.",
           "triển khai được trình bày ở Chương\xa04; phần cài đặt được trình bày ở Chương\xa05.")],
    159: [("mục 3.6.", "mục 3.7.")],
    314: [("mục 3.4.", "mục 3.5.")],
    393: [("mục 3.4.", "mục 3.5.")],
    485: [("Mục 3.6", "Mục 3.7")],
    500: [("Chương 4", "Chương 5")],
    509: [("Chương 4 trình bày", "Mục 4.2 trình bày")],
    511: [("Hình 2.48", "Hình 4.1")],
    519: [("được trình bày ở Chương 3.", "được trình bày ở Chương 3; cách bố trí các thành phần khi vận hành được trình bày ở Chương 4.")],
    523: [("thiết kế từng mô-đun và kết quả", "thiết kế từng mô-đun, đồ thị tri thức kỹ năng dùng chung và kết quả")],
    524: [("các mục 3.3–3.5", "các mục 3.3–3.6")],
    601: [("mục 3.6", "mục 3.7")],
    611: [("mục 3.6.", "mục 3.7.")],
    614: [("mục 3.6", "mục 3.7")],
    621: [("mục 3.4.2", "mục 3.4")],
    625: [("mục 3.6.3", "mục 3.7.3")],
    675: [("mục 3.4.4", "mục 3.5.3")],
    687: [("mục 3.6", "mục 3.7")],
    699: [("mục 3.6", "mục 3.7")],
    799: [("mục 4.4.2", "mục 5.3.2")],
    866: [("cách bố trí môi trường, phân chia", "cách phân chia")],
}

STRUCTURE = [
    "Ngoài phần Mở đầu và Kết luận, báo cáo gồm năm chương:",
    "Chương 1: Tổng quan về tuyển dụng trực tuyến và bài toán của hệ thống HireLens. Trình bày bài toán tuyển dụng, khảo sát các nền tảng tham khảo và cơ sở lựa chọn phương pháp, công nghệ.",
    "Chương 2: Phân tích yêu cầu và thiết kế hệ thống HireLens. Trình bày yêu cầu nghiệp vụ, các luồng sử dụng và thiết kế chức năng, dữ liệu, kiến trúc, giao diện của HireLens.",
    "Chương 3: Cơ sở lý thuyết, thiết kế và đánh giá các mô-đun AI. Trình bày cơ sở phương pháp, thiết kế ba mô-đun trích xuất CV, đối sánh CV – việc làm, chấm phỏng vấn, đồ thị tri thức kỹ năng dùng chung cùng dữ liệu và kết quả thực nghiệm.",
    "Chương 4: Triển khai và vận hành hệ thống trên máy chủ ứng dụng và máy GPU. Trình bày kiến trúc vật lý, môi trường, cấu hình triển khai và luồng giao tiếp giữa các thành phần khi vận hành.",
    "Chương 5: Cài đặt, giao diện và kiểm thử hệ thống. Trình bày tổ chức mã nguồn, giao diện đã cài đặt và kiểm thử hệ thống.",
]
CH4_CONCLUSION = ("Chương này trình bày cách bố trí các thành phần của HireLens trên máy chủ ứng dụng và máy GPU, "
                  "cấu hình triển khai được sử dụng và luồng giao tiếp giữa các thành phần khi hệ thống vận hành. "
                  "Chương 5 trình bày việc cài đặt mã nguồn, giao diện và kiểm thử của hệ thống trên cấu hình này.")
KG_SUBSECTIONS = {635: "3.4.1 Quy trình hợp nhất tri thức",
                  642: "3.4.2 Điểm tin cậy và căn cứ chấp nhận",
                  644: "3.4.3 Bản chụp đồ thị phục vụ đối sánh"}


def heading_level(p):
    st = p.find(qn("w:pPr")).find(qn("w:pStyle"))
    return {"706": 1, "707": 2, "708": 3}.get(st.get(qn("w:val")) if st is not None else None)


def set_heading(p, new):
    """Replace the heading text; keep the run format and the "1.1<tab>title" layout of chapter 1."""
    ts = [t for t in p.iter(qn("w:t"))]
    tab = p.find(".//" + qn("w:r") + "/" + qn("w:tab"))
    if tab is not None and len(ts) == 2:
        num, title = new.split(" ", 1)
        ts[0].text, ts[1].text = num, title
    else:
        ts[0].text = new
        for t in ts[1:]:
            t.text = ""


def to_level2(p):
    """Turn a level-3 heading into a level-2 one (style 707, 14 pt)."""
    p.find(qn("w:pPr")).find(qn("w:pStyle")).set(qn("w:val"), "707")
    for tag in ("w:sz", "w:szCs"):
        for e in p.iter(qn(tag)):
            if e.get(qn("w:val")) == "26":
                e.set(qn("w:val"), "28")


def clone_heading(tpl, new, bm, name):
    p = copy.deepcopy(tpl)
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for e in list(p.iter(qn(tag))):
            e.getparent().remove(e)
    set_heading(p, new)
    bm.add(p, name)
    return p


def replace_in(p, old, new):
    for t in p.iter(qn("w:t")):
        if t.text and old in t.text:
            t.text = t.text.replace(old, new, 1)
            return
    raise SystemExit(f"Không tìm thấy '{old}' trong: {text(p)[:80]}")


def renumber_ch4_ch5(els, first, last):
    """Old chapter 4: Hình 4.1 -> 4.2 (stays in Ch4), Hình 4.n -> 5.(n-1); Bảng 4.1 stays, Bảng 4.n -> 5.(n-1)."""
    rx = re.compile(r"(Hình|Bảng)(\s+)4\.(\d+)(?!\d)")
    def sub(m):
        n = int(m.group(3))
        if n == 1:
            return f"{m.group(1)}{m.group(2)}4.{2 if m.group(1) == 'Hình' else 1}"
        return f"{m.group(1)}{m.group(2)}5.{n - 1}"
    for e in els[first:last + 1]:
        for t in e.iter(qn("w:t")):
            if t.text and "4." in t.text:
                t.text = rx.sub(sub, t.text)


def rebuild_toc(body, sdt):
    """One TOC entry per heading, in body order; reuse entries by bookmark, clone the rest."""
    entries = [p for p in sdt.iter(qn("w:p")) if p.find(".//" + qn("w:hyperlink")) is not None]
    by_anchor = {p.find(".//" + qn("w:hyperlink")).get(qn("w:anchor")): p for p in entries}
    indent = {1: "0", 2: "283", 3: "567"}
    tpl = {}
    for p in entries:
        lvl = {v: k for k, v in indent.items()}[p.find(".//" + qn("w:ind")).get(qn("w:left"))]
        if len(list(p.iter(qn("w:t")))) == 2:
            tpl.setdefault(lvl, p)
    tpl = {k: copy.deepcopy(v) for k, v in tpl.items()}
    for p in tpl.values():
        for r in list(p):
            if r.find(qn("w:fldChar")) is not None:
                p.remove(r)
    started, new = False, []
    for e in body.iterchildren():
        if e.tag != qn("w:p"):
            continue
        if text(e).strip() == "MỞ ĐẦU":
            started = True
        lvl = heading_level(e) if started and e.find(qn("w:pPr")) is not None else None
        if not lvl or not text(e).strip():
            continue
        name = next(b.get(qn("w:name")) for b in e.iter(qn("w:bookmarkStart")) if b.get(qn("w:name")).startswith("HL_toc"))
        title = re.sub(r"\s+", " ", "".join((t.text or "") if t.tag == qn("w:t") else " "
                                           for t in e.iter(qn("w:t"), qn("w:tab")))).strip()
        p = by_anchor.get(name)
        if p is None:
            p = copy.deepcopy(tpl[lvl])
            for h in p.iter(qn("w:hyperlink")):
                h.set(qn("w:anchor"), name); h.set(qn("w:tooltip"), "#" + name)
        p.find(".//" + qn("w:ind")).set(qn("w:left"), indent[lvl])
        ts = list(p.iter(qn("w:t")))
        ts[0].text = title
        new.append(p)
    parent = entries[0].getparent()
    at = list(parent).index(entries[0])
    for p in entries:
        parent.remove(p)
    for k, p in enumerate(new):
        parent.insert(at + k, p)
    print("TOC entries:", len(entries), "->", len(new))


def main():
    doc = docx.Document(OUT)
    body = doc.element.body
    if "CHƯƠNG 5." in "".join(text(e) for e in body.iterchildren() if e.tag == qn("w:p")):
        raise SystemExit("final.docx đã được chia 5 chương; chạy lại build_docx.py trước.")
    els = list(body.iterchildren())
    checks = {**{i: s for i, (s, _) in HEADINGS.items()}, 508: "2.9.1 Sơ đồ triển khai", 99: "Cấu trúc báo cáo",
              100: "Ngoài phần Mở đầu", 104: "Chương 4: Cài đặt", 866: "Chương này trình bày cách bố trí",
              635: "Các đóng góp được xử lý", 642: "(3.13)", 644: "Bộ dữ liệu dùng cho đối sánh", 867: "KẾT LUẬN VÀ"}
    for i, s in checks.items():
        if not re.sub(r"\s+", " ", text(els[i])).strip().startswith(s):
            raise SystemExit(f"final.docx đã thay đổi: phần tử {i} là '{text(els[i])[:60]}', cần '{s}'")
    bm = Bookmarks(body)

    # Text edits first, while the indices still match.
    for i, pairs in REFS.items():
        for old, new in pairs:
            replace_in(els[i], old, new)
    renumber_ch4_ch5(els, 778, 866)
    for i, (_, new) in HEADINGS.items():
        set_heading(els[i], new)
    to_level2(els[631]); to_level2(els[512])
    for k, s in enumerate(STRUCTURE[:5]):
        set_par(els[100 + k], s)
    els[104].addnext(set_par(copy.deepcopy(els[104]), STRUCTURE[5]))

    # Chapter 3: the knowledge graph becomes section 3.4, before the matching module.
    for e in els[631:648]:
        els[626].addprevious(e)
    for i, title in KG_SUBSECTIONS.items():
        els[i].addprevious(clone_heading(els[627], title, bm, f"HL_toc_kg_{i}"))

    # Chapter 4: old 2.9 (without the 2.9.1 heading) + old 4.1 + conclusion; then chapter 5.
    body.remove(els[508])
    anchor = els[778]
    for e in els[507:512]:
        if e is not els[508]:
            anchor.addnext(e); anchor = e
    anchor = els[787]  # last element of old 4.1
    for e in els[512:518]:
        anchor.addnext(e); anchor = e
    concl = clone_heading(els[865], "4.4 Kết luận chương", bm, "HL_toc_ch4_end")
    anchor.addnext(concl)
    para = set_par(copy.deepcopy(els[866]), CH4_CONCLUSION)
    concl.addnext(para)
    para.addnext(clone_heading(els[778], CHAPTERS[5], bm, "HL_toc_ch5"))

    sdts = [e for e in body.iterchildren() if e.tag == qn("w:sdt")]
    rebuild_toc(body, sdts[0])
    rebuild_lists(doc, body, bm)
    doc.save(OUT)
    pdf = to_pdf(OUT)
    if fill_pages(OUT, pdf):
        to_pdf(OUT)
    print("OK", OUT, pdf)


if __name__ == "__main__":
    main()
