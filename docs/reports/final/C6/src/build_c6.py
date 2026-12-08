"""Build Chương 6 (Kết quả và giao diện hệ thống) from Chapter 4 docx.

Usage:
    /tmp/opencode/dv/bin/python docs/reports/final/C6/src/build_c6.py
"""
from __future__ import annotations

import copy
import re
from pathlib import Path

import docx
from docx.oxml.ns import qn
from lxml import etree

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

ROOT = Path(__file__).resolve().parents[5]  # repo root
SRC = ROOT / "docs/reports/final/ch4/Chuong4_CaiDat_TrienKhai_KiemThu.docx"
OUT_C6 = ROOT / "docs/reports/final/C6/Chuong6_KetQua_GiaoDien.docx"


def text(e) -> str:
    return "".join(t.text or "" for t in e.iter(qn("w:t")))


def find_one(pars, prefix: str):
    hits = [p for p in pars if text(p).startswith(prefix)]
    assert len(hits) == 1, f"Expected 1 paragraph starting with {prefix!r}, got {len(hits)}"
    return hits[0]


def set_text(p, s: str) -> None:
    runs = [r for r in p.findall(qn("w:r")) if r.find(qn("w:t")) is not None]
    assert len(runs) >= 1, f"Paragraph has no text run: {text(p)!r}"
    for r in runs[1:]:
        p.remove(r)
    t = runs[0].find(qn("w:t"))
    t.text = s
    t.set(XML_SPACE, "preserve")


def strip_bookmarks(p):
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for b in p.findall(qn(tag)):
            p.remove(b)
    return p


def clone(tpl, s: str):
    p = strip_bookmarks(copy.deepcopy(tpl))
    set_text(p, s)
    return p


def drop_unused_images(d: docx.Document) -> None:
    doc_xml = etree.tostring(d.element, encoding="unicode")
    for rid, rel in list(d.part.rels.items()):
        if rel.reltype.endswith("/image") and f'"{rid}"' not in doc_xml:
            d.part.drop_rel(rid)


def build_chapter_6(src_doc: docx.Document) -> docx.Document:
    d = copy.deepcopy(src_doc)
    body = d.element.body
    els = list(body)
    pars = [e for e in body if e.tag == qn("w:p")]

    # Clone templates before removing pre-4.3 elements
    T_TITLE = copy.deepcopy(find_one(pars, "CHƯƠNG 4."))
    T_BODY = copy.deepcopy(find_one(pars, "Giao diện ứng viên hỗ trợ"))
    T_H2 = copy.deepcopy(find_one(pars, "4.4 Kiểm thử hệ thống"))

    h_43 = find_one(pars, "4.3 Giao diện hệ thống")
    final_sect = els[-1]
    assert final_sect.tag == qn("w:sectPr")

    idx_43 = els.index(h_43)
    for i, e in enumerate(els):
        if i < idx_43 and e is not final_sect:
            body.remove(e)

    pars = [e for e in body if e.tag == qn("w:p")]

    # 1. Chapter title & mandatory 4-5 sentence intro before 6.1
    h_43_now = find_one(pars, "4.3 Giao diện hệ thống")
    ch6_title = clone(T_TITLE, "CHƯƠNG 6. KẾT QUẢ VÀ GIAO DIỆN HỆ THỐNG")
    ch6_intro = clone(
        T_BODY,
        "Chương 5 đã trình bày cấu hình triển khai, tổ chức thành phần và cơ chế tích hợp của hệ thống HireLens. "
        "Chương này trình bày kết quả hiện thực hóa hệ thống thông qua giao diện của ba nhóm người dùng và kết quả "
        "kiểm thử tự động các thành phần. Các mục 6.1, 6.2 và 6.3 lần lượt minh họa các màn hình chức năng của ứng "
        "viên, nhà tuyển dụng và quản trị viên; mục 6.4 trình bày khả năng hiển thị của giao diện trên thiết bị di động. "
        "Tiếp theo, mục 6.5 tổng hợp các mức kiểm thử và số lượng ca kiểm thử tự động đã thực thi trên máy chủ, mô-đun "
        "AI và giao diện web. Cuối cùng, mục 6.6 tóm tắt kết quả đạt được của chương trong mối liên hệ với thiết kế ở "
        "Chương 2 và đánh giá AI ở Chương 3.",
    )
    h_43_now.addprevious(ch6_title)
    h_43_now.addprevious(ch6_intro)
    body.remove(h_43_now)

    # 2. Promote 4.3.1..4.3.4 from Heading 3 to Heading 2 (6.1..6.4)
    promotions = [
        ("4.3.1 Giao diện ứng viên", "6.1 Giao diện ứng viên"),
        ("4.3.2 Giao diện nhà tuyển dụng", "6.2 Giao diện nhà tuyển dụng"),
        ("4.3.3 Giao diện quản trị viên", "6.3 Giao diện quản trị viên"),
        ("4.3.4 Giao diện trên thiết bị di động", "6.4 Giao diện trên thiết bị di động"),
    ]
    for old_h, new_h in promotions:
        node = find_one(pars, old_h)
        node.addprevious(clone(T_H2, new_h))
        body.remove(node)

    pars = [e for e in body if e.tag == qn("w:p")]

    # 3. Hình 4.9 -> 6.5: keep the disclosure of unfinished items shown in the screenshot
    p_cv_editor = find_one(pars, "Màn hình ở Hình 4.9 hỗ trợ nhập và chỉnh sửa")
    set_text(
        p_cv_editor,
        "Màn hình ở Hình 6.5 hỗ trợ nhập và chỉnh sửa nội dung theo các mục của mẫu CV đã chọn. Nội dung đã lưu được "
        "dùng để tạo tệp CV. Các mục mang nhãn “Sắp có” (tự lưu nháp và trạng thái đang tìm việc) là chức năng dự "
        "kiến, chưa được cài đặt trong phiên bản này.",
    )

    # 4. Add lead-in sentence to 6.4 (mobile UI)
    p_mobile = find_one(pars, "Hình 4.19 minh họa trang tổng quan ứng viên")
    set_text(
        p_mobile,
        "Giao diện web được thiết kế đáp ứng để hiển thị phù hợp trên màn hình kích thước nhỏ của thiết bị di động. "
        "Hình 6.15 minh họa trang tổng quan ứng viên trên khung nhìn điện thoại. Các nhóm thông tin hồ sơ và việc làm "
        "được sắp theo chiều dọc để người dùng theo dõi bằng thao tác cuộn trang.",
    )

    # 5. Section 6.5 (old 4.4)
    set_text(find_one(pars, "4.4 Kiểm thử hệ thống"), "6.5 Kiểm thử hệ thống")

    # 6. Section 6.6 (old 4.5)
    set_text(find_one(pars, "4.5 Kết luận chương"), "6.6 Kết luận chương")
    p_conc = find_one(pars, "Chương này trình bày cách HireLens được cài đặt")
    set_text(
        p_conc,
        "Chương này đã trình bày kết quả cài đặt giao diện và kiểm thử của hệ thống HireLens. Các màn hình được xây "
        "dựng cho ứng viên, nhà tuyển dụng và quản trị viên, minh họa quy trình chuẩn bị hồ sơ, ứng tuyển, xem xét "
        "đơn, xếp hạng hồ sơ và quản trị dữ liệu theo thiết kế nghiệp vụ ở Chương 2. Kiểm thử tự động ở mức đơn vị, "
        "tích hợp và kiểm tra đóng gói giao diện được dùng để kiểm tra các quy tắc xử lý và ranh giới giao tiếp giữa "
        "các thành phần; các đánh giá định lượng về mô-đun AI được trình bày theo bộ dữ liệu và điều kiện thực nghiệm "
        "ở Chương 3.",
    )

    # 7. Renumber Hình 4.5..4.19 -> Hình 6.1..6.15 and Bảng 4.4 -> Bảng 6.1
    def renum_fig(m: re.Match[str]) -> str:
        n = int(m.group(1))
        assert 5 <= n <= 19, f"Unexpected figure number in Chapter 6: Hình 4.{n}"
        return f"Hình 6.{n - 4}"

    for t in body.iter(qn("w:t")):
        if t.text:
            t.text = re.sub(r"Hình 4\.(\d+)\b", renum_fig, t.text)
            t.text = re.sub(r"Bảng 4\.4\b", "Bảng 6.1", t.text)

    # Assert no stray '4.' caption/cross-reference remains in Chapter 6
    full_txt = "\n".join(text(e) for e in body)
    stray = re.findall(r"(?:Hình|Bảng|Đoạn mã|mục|Mục)\s+4\.\d+|4\.\d+\.\d+", full_txt)
    assert not stray, f"Unexpected 4.x references left in Chapter 6: {stray}"

    # Verify required preserved text
    assert "ngày 04/12/2026, 267 ca đạt" in full_txt, "Missing required test sentence!"
    # Re-run on 05/12/2026: 269 tests, 267 passed, 2 skipped, 0 failures (same counts)
    hits = [t for t in body.iter(qn("w:t")) if t.text and "04/12/2026" in t.text]
    assert len(hits) == 1, len(hits)
    hits[0].text = hits[0].text.replace("04/12/2026", "05/12/2026")
    assert "mục 2.5.4" in full_txt, "Missing required reference mục 2.5.4!"
    assert full_txt.count("Sắp có") == 1, "Expected exactly one 'Sắp có' disclosure in Chapter 6"

    # 8. Replace screenshots with captures from the author's real account and CV (local run 05/12/2026,
    #    see capture_c6.py, capture_c6_more.py, capture_c6_apply.py)
    fig_dir = Path(__file__).resolve().parents[1] / "figures"
    new_imgs = {
        "Hình 6.1:": "H6-1_dashboard.png",
        "Hình 6.2:": "H6-2_apply_dialog.png",
        "Hình 6.3:": "H6-3_cv_list.png",
        "Hình 6.4:": "H6-4_upload_extract.png",
        "Hình 6.5:": "H6-5_cv_editor.png",
        "Hình 6.6:": "H6-6_matching.png",
        "Hình 6.10:": "H6-10_ranking_explain.png",
    }
    pars = [e for e in body if e.tag == qn("w:p")]
    for cap_prefix, fname in new_imgs.items():
        cap = find_one(pars, cap_prefix)
        img_p = cap.getprevious()
        while img_p is not None and img_p.find(".//" + qn("a:blip")) is None:
            img_p = img_p.getprevious()
        assert img_p is not None, cap_prefix
        rid = img_p.find(".//" + qn("a:blip")).get(qn("r:embed"))
        d.part.related_parts[rid]._blob = (fig_dir / fname).read_bytes()

    new_text = {
        "Giao diện ứng viên hỗ trợ chuẩn bị hồ sơ":
            "Giao diện ứng viên hỗ trợ chuẩn bị hồ sơ, tìm việc, ứng tuyển và luyện phỏng vấn. Các Hình 6.1 đến 6.6 "
            "và Hình 6.10 được chụp ngày 05/12/2026 trên hệ thống chạy cục bộ, với tài khoản và CV thật của tác giả: "
            "CV được tải lên, trích xuất bằng mô-đun AI, lưu lại, rồi dùng để đối sánh và nộp đơn.",
        "Hình 6.6 trình bày danh sách việc làm":
            "Hình 6.6 trình bày danh sách việc làm được sắp theo thứ hạng phù hợp với CV chính. Mỗi tin hiển thị nhãn "
            "mức phù hợp, các kỹ năng yêu cầu mà CV đã có, kỹ năng còn thiếu nếu có, và nút “Vì sao?” để xem giải "
            "thích. Thứ hạng là kết quả của công thức đối sánh, hỗ trợ so sánh trong danh sách và không biểu thị xác "
            "suất được tuyển.",
        "Kết quả ở Hình 6.10 sắp xếp hồ sơ":
            "Hình 6.10 trình bày kết quả xếp hạng hồ sơ cho tin “Junior Backend Developer (Java)” sau khi CV của tác "
            "giả được nộp vào tin này, với phần giải thích đã mở. Giải thích gồm điểm phù hợp, các kỹ năng bắt buộc đã "
            "có, những trách nhiệm trong tin mới có bằng chứng một phần trong CV và gợi ý câu hỏi phỏng vấn để làm rõ. "
            "Thứ tự do AI tạo ra là thông tin hỗ trợ; việc chấp nhận hoặc từ chối đơn được thực hiện bằng thao tác xử "
            "lý riêng.",
    }
    for prefix, value in new_text.items():
        set_text(find_one(pars, prefix), value)

    drop_unused_images(d)
    d.core_properties.title = "Chương 6. Kết quả và giao diện hệ thống"
    return d


def main() -> None:
    assert SRC.exists(), f"Missing source docx: {SRC}"
    OUT_C6.parent.mkdir(parents=True, exist_ok=True)

    src_doc = docx.Document(str(SRC))
    c6_doc = build_chapter_6(src_doc)
    c6_doc.save(str(OUT_C6))
    print("Saved", OUT_C6)


if __name__ == "__main__":
    main()
