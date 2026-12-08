"""Build Chương 5 (Cài đặt và triển khai hệ thống) and Phụ lục đoạn mã from Chapter 4 docx.

Usage:
    /tmp/opencode/dv/bin/python docs/reports/final/C5/src/build_c5.py
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm
from lxml import etree
from PIL import Image

XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

ROOT = Path(__file__).resolve().parents[5]  # repo root
SRC = ROOT / "docs/reports/final/ch4/Chuong4_CaiDat_TrienKhai_KiemThu.docx"
OUT_C5 = ROOT / "docs/reports/final/C5/Chuong5_CaiDat_TrienKhai.docx"
OUT_APP = ROOT / "docs/reports/final/C5/Phu_luc_doan_ma.docx"
FIG = ROOT / "docs/reports/final/C5/figures"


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


def insert_after(anchor, *elements):
    for e in elements:
        anchor.addnext(e)
        anchor = e
    return anchor


def make_placeholder_box(tpl_cap, prompt_text: str):
    """Create a centered italic placeholder frame paragraph for real screenshots."""
    p = strip_bookmarks(copy.deepcopy(tpl_cap))
    set_text(p, f"[CẦN CHÈN ẢNH CHỤP THẬT: {prompt_text}]")
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        ppr = p.makeelement(qn("w:pPr"), {})
        p.insert(0, ppr)
    for tag in ("w:keepNext", "w:pBdr", "w:shd", "w:spacing", "w:ind"):
        old = ppr.find(qn(tag))
        if old is not None:
            ppr.remove(old)
    ppr.append(ppr.makeelement(qn("w:keepNext"), {qn("w:val"): "true"}))
    bdr = ppr.makeelement(qn("w:pBdr"), {})
    for side in ("top", "left", "bottom", "right"):
        bdr.append(
            bdr.makeelement(
                qn(f"w:{side}"),
                {
                    qn("w:val"): "dashed",
                    qn("w:sz"): "6",
                    qn("w:space"): "12",
                    qn("w:color"): "808080",
                },
            )
        )
    ppr.append(bdr)
    ppr.append(
        ppr.makeelement(
            qn("w:shd"),
            {qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): "FAFAFA"},
        )
    )
    ppr.append(
        ppr.makeelement(
            qn("w:spacing"),
            {qn("w:before"): "160", qn("w:after"): "80", qn("w:line"): "276", qn("w:lineRule"): "auto"},
        )
    )
    ppr.append(
        ppr.makeelement(
            qn("w:ind"),
            {qn("w:left"): "283", qn("w:right"): "283", qn("w:firstLine"): "0"},
        )
    )
    return p


def drop_unused_images(d: docx.Document) -> None:
    doc_xml = etree.tostring(d.element, encoding="unicode")
    for rid, rel in list(d.part.rels.items()):
        if rel.reltype.endswith("/image") and f'"{rid}"' not in doc_xml:
            d.part.drop_rel(rid)


def build_chapter_5(src_doc: docx.Document) -> tuple[docx.Document, list[tuple[str, object, str]]]:
    d = copy.deepcopy(src_doc)
    body = d.element.body
    els = list(body)

    # Locate boundary: keep CHƯƠNG 4 .. before 4.3 Giao diện hệ thống
    pars = [e for e in body if e.tag == qn("w:p")]
    h_ch4 = find_one(pars, "CHƯƠNG 4.")
    h_43 = find_one(pars, "4.3 Giao diện hệ thống")
    final_sect = els[-1]
    assert final_sect.tag == qn("w:sectPr")

    idx_start = els.index(h_ch4)
    idx_43 = els.index(h_43)
    for i, e in enumerate(els):
        if not (idx_start <= i < idx_43) and e is not final_sect:
            body.remove(e)

    # Refresh paragraph list after truncation
    pars = [e for e in body if e.tag == qn("w:p")]

    # Templates from original Ch4
    T_BODY = copy.deepcopy(find_one(pars, "HireLens được triển khai theo hai nhóm"))
    T_H2 = copy.deepcopy(find_one(pars, "4.1 Môi trường cài đặt và triển khai"))
    T_H3 = copy.deepcopy(find_one(pars, "4.1.1 Công nghệ và cấu hình triển khai"))
    T_CAP_F = copy.deepcopy(find_one(pars, "Hình 4.1:"))

    def h2(s: str):
        return clone(T_H2, s)

    def h3(s: str):
        return clone(T_H3, s)

    def body_p(s: str):
        return clone(T_BODY, s)

    def cap_fig(s: str):
        return clone(T_CAP_F, s)

    # Extract code listings to move to Appendix before removing them
    code_specs = [
        (
            "Đoạn mã 4.1:",
            "Đoạn mã PL.1: Cây thư mục chính của kho mã nguồn (rút gọn)",
            "Cây thư mục chính của kho mã nguồn HireLens (rút gọn tới các tệp liên quan đến dựng và triển khai):",
        ),
        (
            "Đoạn mã 4.2:",
            "Đoạn mã PL.2: Dockerfile dùng chung của các dịch vụ Java (backend/Dockerfile, rút gọn)",
            "Dockerfile dùng chung nhiều giai đoạn cho cổng API và bốn dịch vụ nghiệp vụ Java:",
        ),
        (
            "Đoạn mã 4.3:",
            "Đoạn mã PL.3: Khai báo dịch vụ tuyển dụng trong docker-compose.yml (rút gọn)",
            "Khai báo dịch vụ recruitment-service trong docker-compose.yml với biến môi trường, depends_on và healthcheck:",
        ),
        (
            "Đoạn mã 4.4:",
            "Đoạn mã PL.4: Cấp GPU cho dịch vụ AI (docker-compose.gpu.yml, rút gọn)",
            "Cấu hình cấp tài nguyên GPU NVIDIA cho cv-extraction-ai và cvmatch-ai trong docker-compose.gpu.yml:",
        ),
        (
            "Đoạn mã 4.5:",
            "Đoạn mã PL.5: Kết nối dịch vụ đối sánh với cơ sở dữ liệu qua đường hầm SSH ngược (rút gọn)",
            "Cấu hình dịch vụ đối sánh trên máy GPU kết nối tới cơ sở dữ liệu tại máy chủ ứng dụng qua đường hầm SSH ngược:",
        ),
    ]
    extracted_codes: list[tuple[str, object, str]] = []
    for cap_prefix, new_cap, lead in code_specs:
        cap_p = find_one(pars, cap_prefix)
        code_p = cap_p.getprevious()
        assert code_p is not None and code_p.tag == qn("w:p"), cap_prefix
        code_copy = copy.deepcopy(code_p)
        if cap_prefix == "Đoạn mã 4.5:":
            replaced_pl5 = False
            for t in code_copy.iter(qn("w:t")):
                if t.text and "# không chạy cvmatch-db trên máy GPU" in t.text:
                    t.text = t.text.replace(
                        "# không chạy cvmatch-db trên máy GPU",
                        "# bỏ phụ thuộc Compose vào cvmatch-db",
                    )
                    replaced_pl5 = True
            assert replaced_pl5, "Expected PL.5 comment not found"
        extracted_codes.append((lead, code_copy, new_cap))
        body.remove(code_p)
        body.remove(cap_p)

    pars = [e for e in body if e.tag == qn("w:p")]

    def replace_picture(p, img_path: Path) -> None:
        rid, _ = d.part.get_or_add_image(str(img_path))
        w, hh = Image.open(img_path).size
        blip = p.find(".//" + qn("a:blip"))
        ext = p.find(".//" + qn("wp:extent"))
        a_ext = p.find(".//" + qn("a:xfrm")).find(qn("a:ext"))
        assert blip is not None and ext is not None and a_ext is not None
        cx = int(ext.get("cx"))
        cy = int(cx * hh / w)
        blip.set(qn("r:embed"), rid)
        ext.set("cx", str(cx))
        ext.set("cy", str(cy))
        a_ext.set("cx", str(cx))
        a_ext.set("cy", str(cy))

    # 1. Chapter title & intro
    set_text(find_one(pars, "CHƯƠNG 4."), "CHƯƠNG 5. CÀI ĐẶT VÀ TRIỂN KHAI HỆ THỐNG")
    p_intro = find_one(pars, "Chương 3 đã trình bày thiết kế và kết quả đánh giá các mô-đun AI.")
    set_text(
        p_intro,
        "Chương này trình bày phần cài đặt và triển khai hệ thống HireLens theo trình tự: môi trường và công nghệ "
        "(mục 5.1), mô hình triển khai theo container và trên máy GPU (mục 5.2), tổ chức thành phần (mục 5.3), "
        "cài đặt dịch vụ (mục 5.4), tích hợp thành phần (mục 5.5) và bảo mật, quản lý cấu hình (mục 5.6). "
        "Các sơ đồ trong chương mô tả cấu hình triển khai thực tế của đồ án, bổ sung cho biểu đồ triển khai UML ở Chương 2.",
    )

    # 2. Section 5.1 (old 4.1.1)
    # Remove old 4.1 heading and promote 4.1.1 -> 5.1
    h_41 = find_one(pars, "4.1 Môi trường cài đặt và triển khai")
    body.remove(h_41)
    h_411 = find_one(pars, "4.1.1 Công nghệ và cấu hình triển khai")
    h_51 = h2("5.1 Môi trường và công nghệ cài đặt")
    h_411.addprevious(h_51)
    body.remove(h_411)

    p_b51 = find_one(pars, "Bảng 4.1 phân biệt")
    set_text(
        p_b51,
        "Bảng 5.1 phân biệt cổng bên trong container với cổng ánh xạ ra máy chủ theo cấu hình tham chiếu của đồ án; "
        "các chi tiết về phạm vi mạng và gắn địa chỉ cổng được trình bày ở mục 5.6. Các phép đo thời gian trích xuất "
        "và đối sánh được nêu ở Chương 3 sử dụng RTX 3090.",
    )

    # 3. Section 5.2 (old 4.1.2 + 4.1.3 -> 5.2 with 5.2.1 and 5.2.2)
    h_412 = find_one(pars, "4.1.2 Mô hình triển khai theo container")
    h_52 = h2("5.2 Mô hình triển khai")
    h_412.addprevious(h_52)
    set_text(h_412, "5.2.1 Mô hình triển khai theo container")

    p_fig51_cap = find_one(pars, "Hình 4.1:")
    p_fig51_img = p_fig51_cap.getprevious()
    assert p_fig51_img is not None and p_fig51_img.find(".//" + qn("w:drawing")) is not None
    replace_picture(p_fig51_img, FIG / "H5-1_trien_khai_container.png")

    h_413 = find_one(pars, "4.1.3 Bố trí dịch vụ AI trên máy GPU")
    set_text(h_413, "5.2.2 Bố trí dịch vụ AI trên máy GPU")

    p_gpu_ref = find_one(pars, "Phần suy luận cần GPU được tách sang một máy thuê theo giờ")
    set_text(
        p_gpu_ref,
        text(p_gpu_ref).replace("ở mục 4.2.3.", "ở mục 5.4."),
    )

    # 4. Section 5.3 (old 4.2.1, removing old 4.2 wrapper)
    h_42 = find_one(pars, "4.2 Tổ chức cài đặt và tích hợp")
    p_42_intro = find_one(pars, "Mục này trình bày phần cài đặt thực tế:")
    body.remove(h_42)
    body.remove(p_42_intro)

    h_421 = find_one(pars, "4.2.1 Tổ chức mã nguồn thực tế")
    h_53 = h2("5.3 Tổ chức thành phần hệ thống")
    h_421.addprevious(h_53)
    body.remove(h_421)

    p_repo = find_one(pars, "Mã nguồn được đặt trong một kho chung (monorepo)")
    set_text(
        p_repo,
        "Mã nguồn được đặt trong một kho chung (monorepo) và chia theo trách nhiệm xử lý. Hình 5.3 trình bày các nhóm "
        "thư mục chính (xem Phụ lục, Đoạn mã PL.1 cho cây thư mục rút gọn tới các tệp liên quan đến việc dựng và "
        "triển khai); Bảng 5.2 nêu nhiệm vụ của từng nhóm thành phần.",
    )

    p_maven = find_one(pars, "Phần máy chủ là một dự án Maven đa mô-đun:")
    set_text(
        p_maven,
        text(p_maven).replace(
            "Các dịch vụ phụ thuộc trực tiếp vào mô-đun common, nên cách xác thực JWT, cấu trúc phản hồi lỗi và cơ "
            "chế outbox chỉ được cài đặt một lần.",
            "Bốn dịch vụ nghiệp vụ phụ thuộc trực tiếp vào mô-đun common, nên cách xác thực JWT, cấu trúc phản hồi lỗi "
            "và cơ chế outbox chỉ được cài đặt một lần; api-gateway không phụ thuộc mô-đun này.",
        ),
    )

    # 5. Section 5.4 (merged 4.2.2 + 4.2.3, condensed)
    h_422 = find_one(pars, "4.2.2 Cài đặt các dịch vụ nghiệp vụ")
    h_54 = h2("5.4 Cài đặt dịch vụ nghiệp vụ và dịch vụ AI")
    h_422.addprevious(h_54)
    body.remove(h_422)

    h_423 = find_one(pars, "4.2.3 Cài đặt và triển khai các dịch vụ AI")
    body.remove(h_423)

    p_df = find_one(pars, "Cổng API và bốn dịch vụ nghiệp vụ dùng chung một Dockerfile")
    set_text(
        p_df,
        "Cổng API và bốn dịch vụ nghiệp vụ dùng chung một Dockerfile nhiều giai đoạn (xem Phụ lục, Đoạn mã PL.2): "
        "giai đoạn đầu đóng gói tệp JAR, giai đoạn sau chỉ chép tệp JAR sang image chứa JRE và chạy tiến trình dưới "
        "tài khoản không có quyền quản trị. Mỗi dịch vụ nghiệp vụ quản lý lược đồ cơ sở dữ liệu của mình bằng Flyway; "
        "các tệp migration được áp dụng khi dịch vụ khởi động nên không cần chạy SQL thủ công. Trong "
        "docker-compose.yml, các dịch vụ nghiệp vụ và cơ sở dữ liệu khai báo healthcheck, còn khóa depends_on với "
        "điều kiện service_healthy buộc một dịch vụ chỉ khởi động sau khi các thành phần nó phụ thuộc đã sẵn sàng "
        "(xem Phụ lục, Đoạn mã PL.3 và Bảng PL.1).",
    )

    for prefix in ("Mỗi dịch vụ nghiệp vụ quản lý lược đồ cơ sở dữ liệu của mình bằng Flyway.",
                   "Đoạn mã 4.3 trích khai báo của dịch vụ tuyển dụng"):
        body.remove(find_one(pars, prefix))

    p_fastapi = find_one(pars, "Ba mô-đun AI được cài đặt thành ba dịch vụ FastAPI độc lập")
    body.remove(p_fastapi)

    p_model_load = find_one(pars, "Mô hình được nạp một lần khi tiến trình khởi động")
    set_text(
        p_model_load,
        "Ba mô-đun AI được cài đặt thành ba dịch vụ FastAPI độc lập. Mô hình được nạp một lần khi tiến trình khởi "
        "động, không nạp lại theo từng yêu cầu; nếu điểm kiểm tra /health đã nhận được yêu cầu mà mô hình chưa sẵn "
        "sàng, dịch vụ trả mã 503. Dịch vụ trích xuất đọc tệp GGUF từ thư mục được gắn vào container ở chế độ chỉ "
        "đọc; trọng số BGE-M3 và BERT của hai dịch vụ còn lại được tải từ Hugging Face vào thư mục đệm gắn volume và "
        "được tái sử dụng ở các lần khởi động sau nếu còn trong bộ nhớ đệm.",
    )

    p_gpu_compose = find_one(pars, "Trên máy GPU, cấu hình được ghép từ ba tệp Docker Compose")
    set_text(
        p_gpu_compose,
        "Trên máy GPU, cấu hình được ghép từ ba tệp: docker-compose.yml khai báo các dịch vụ, docker-compose.gpu.yml "
        "cấp GPU cho dịch vụ trích xuất và dịch vụ đối sánh, còn docker-compose.remote.yml mở cổng dịch vụ ra ngoài và "
        "trỏ dịch vụ đối sánh về cơ sở dữ liệu tại máy chủ ứng dụng qua đường hầm SSH ngược đã nêu ở mục 5.2.2 (xem "
        "Phụ lục, Đoạn mã PL.4, PL.5 và Bảng PL.1). Các bước triển khai được tự động hóa bằng tập lệnh setup.sh chạy "
        "từ máy chủ ứng dụng; Hình 5.4 nhóm quy trình của tập lệnh thành 11 bước thuộc ba giai đoạn: chuẩn bị tại máy "
        "chủ ứng dụng; đồng bộ mã, ghi cấu hình và dựng image trên máy GPU; mở đường hầm, khởi chạy và kiểm tra "
        "/health của ba dịch vụ AI.",
    )

    p_remote_compose = find_one(pars, "Tệp thứ ba (Đoạn mã 4.5)")
    body.remove(p_remote_compose)

    body.remove(find_one(pars, "Các thao tác trên được tự động hóa bằng tập lệnh setup.sh"))

    # Real screenshots captured from the local Docker Compose run on 05/12/2026 (see ../logs and capture_ui.py)
    def img(name, width_cm=15.5):
        para = d.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.add_run().add_picture(str(FIG / name), width=Cm(width_cm))
        return para._p

    p_fig54_cap = find_one(pars, "Hình 4.4:")
    p_fig54_img = p_fig54_cap.getprevious()
    assert p_fig54_img is not None and p_fig54_img.find(".//" + qn("w:drawing")) is not None
    replace_picture(p_fig54_img, FIG / "H5-4_quy_trinh_trien_khai_gpu.png")

    p_setup_end = find_one(pars, "Các bước còn lại mở đường hầm cơ sở dữ liệu")
    body.remove(p_setup_end)
    insert_after(
        p_fig54_cap,
        body_p(
            "Các Hình 5.5 đến 5.9 ghi nhận lần chạy toàn bộ hệ thống bằng Docker Compose trên máy phát triển ngày "
            "05/12/2026: ba dịch vụ AI chạy CPU (bản dựng Dockerfile thường của dịch vụ trích xuất và "
            "CVMATCH_DEVICE=cpu), dịch vụ đối sánh dùng cvmatch-db cục bộ trong cùng stack thay vì đường hầm SSH, và "
            "thư điện tử được nhận bằng Mailpit thay cho máy chủ SMTP thật. Hình 5.5 (dựng từ đầu ra lệnh docker "
            "compose ps) liệt kê các container đang chạy: các container có khai báo healthcheck hiển thị trạng thái "
            "healthy, còn cv-extraction-ai và gotenberg không khai báo healthcheck nên chỉ hiển thị trạng thái Up."
        ),
        img("H5-5_docker_compose_ps.png"),
        cap_fig("Hình 5.5: Trạng thái các container khi chạy hệ thống bằng Docker Compose"),
        body_p(
            "Hình 5.6 (dựng từ đầu ra lệnh docker stats) ghi nhận mức sử dụng bộ nhớ tại một thời điểm của toàn "
            "container đối với ba dịch vụ AI sau khi nạp mô hình và chưa nhận yêu cầu: cv-extraction-ai chiếm 2,083 GiB, "
            "cvmatch-ai chiếm 667,2 MiB và interview-ai chiếm 427,6 MiB."
        ),
        img("H5-6_docker_stats_ai.png", 13),
        cap_fig("Hình 5.6: Bộ nhớ và CPU của ba container AI ở trạng thái chờ (docker stats)"),
        body_p(
            "Hình 5.7 (dựng từ đầu ra lệnh curl kết hợp jq; phần đối sánh lọc các trường trạng thái chính) trình bày "
            "phản hồi của điểm kiểm tra /health ở ba dịch vụ AI sau khi nạp xong mô hình. Phản hồi cho thấy chế độ "
            "chấm mặc định bertscore của dịch vụ chấm câu trả lời, tệp mô hình GGUF của dịch vụ trích xuất, phiên bản "
            "bộ mã hóa BGE-M3 và kết nối cơ sở dữ liệu của dịch vụ đối sánh."
        ),
        img("H5-7_health_ai.png", 13),
        cap_fig("Hình 5.7: Kết quả gọi /health của ba dịch vụ AI"),
    )

    # 6. Section 5.5 (old 4.2.4)
    h_424 = find_one(pars, "4.2.4 Tích hợp giữa các thành phần")
    h_55 = h2("5.5 Tích hợp giữa các thành phần")
    h_424.addprevious(h_55)
    body.remove(h_424)

    p_notif = find_one(pars, "Thông báo trong ứng dụng được truyền tới trình duyệt qua kết nối SSE")
    insert_after(
        p_notif,
        body_p(
            "Hình 5.8 là giao diện quản lý RabbitMQ trong lần chạy trên. Hàng đợi notification.events nhận sự kiện "
            "do các dịch vụ nghiệp vụ chuyển từ bảng outbox, còn notification.events.dlq là hàng đợi thư lỗi (dead "
            "letter) giữ các thông điệp bị từ chối khi không phân tích hoặc xử lý được ở bước tiêu thụ (không chứa "
            "lỗi gửi SMTP vốn do tác vụ nền riêng thử lại). Tại thời điểm chụp, hàng đợi chính không có thông điệp "
            "chờ hoặc chưa xác nhận (Ready = 0, Unacked = 0)."
        ),
        img("H5-8_rabbitmq_queues.png"),
        cap_fig("Hình 5.8: Các hàng đợi sự kiện trên giao diện quản lý RabbitMQ"),
        body_p(
            "Để kiểm tra luồng gửi thư trên dữ liệu khởi tạo, tài khoản nhà tuyển dụng chuyển một đơn ứng tuyển sang "
            "trạng thái đang xem xét. Sự kiện đi qua outbox và RabbitMQ tới dịch vụ thông báo; khi kênh email được "
            "bật, consumer lập bản ghi chờ gửi để tác vụ nền gửi qua SMTP tới địa chỉ ứng viên trong dữ liệu khởi "
            "tạo. Trong môi trường phát triển, Mailpit đóng vai trò hộp thư thử nghiệm thay cho máy chủ SMTP thật, "
            "ghi nhận thư có tiêu đề “Đơn ứng tuyển Đang xem xét” (Hình 5.9)."
        ),
        img("H5-9_mailpit_email.png"),
        cap_fig("Hình 5.9: Thư thông báo thay đổi trạng thái đơn ứng tuyển trong Mailpit"),
    )

    # Update Table 5.3 (old Table 4.3: AI unavailability handling)
    tbls = [e for e in body if e.tag == qn("w:tbl")]
    assert len(tbls) == 3, f"Expected 3 tables, got {len(tbls)}"
    t53_rows = tbls[2].findall(qn("w:tr"))
    assert len(t53_rows) == 5

    def set_cell(row, col_idx: int, s: str) -> None:
        cell = row.findall(qn("w:tc"))[col_idx]
        p = cell.find(qn("w:p"))
        assert p is not None
        set_text(p, s)

    set_cell(
        t53_rows[1],
        1,
        "Dịch vụ tuyển dụng chờ kết nối tối đa 3 giây, thời gian chờ của yêu cầu HTTP tối đa 180 giây. Mất kết nối "
        "hoặc quá thời gian: 503; CV vượt ngữ cảnh mô hình: 413; lỗi HTTP khác từ AI: 502. Bước trích xuất chạy trước "
        "khi ghi tệp và hồ sơ, nên không tạo ra CV ở trạng thái hoàn tất khi trích xuất thất bại.",
    )
    set_cell(
        t53_rows[2],
        1,
        "Khi gọi đối sánh, phản hồi 404 hoặc 409 từ AI được chuyển thành 409; lỗi HTTP khác: 502; mất kết nối/quá "
        "thời gian: 503. Đồng bộ CV và tin tuyển dụng bị lỗi tạm thời được đánh dấu FAILED; tác vụ định kỳ 60 giây "
        "thử lại với khoảng chờ 1, 2, 4… tối đa 60 phút và dừng tự thử lại khi bộ đếm lỗi đạt 12 (bộ đếm tính cả lần "
        "lỗi đầu; bản ghi INVALID không tự thử lại).",
    )
    set_cell(
        t53_rows[2],
        2,
        "Không tính được kết quả mới khi AI mất kết nối; kết quả đã lưu có thể vẫn xem được. Bản ghi lỗi tạm thời "
        "được thử lại đến giới hạn.",
    )
    set_cell(
        t53_rows[3],
        1,
        "Không có cơ chế chấm thay thế. Luồng chính qua giao diện dùng API hàng đợi trả mã 202 và lưu câu trả lời "
        "ở trạng thái PENDING; tác vụ nền gọi AI để chấm và chuyển sang FAILED nếu lỗi (API đồng bộ riêng biệt mới "
        "hoàn tác giao dịch và trả 503 khi mất kết nối).",
    )
    set_cell(
        t53_rows[3],
        2,
        "Giao diện đọc trạng thái chấm và báo ứng viên gửi lại câu trả lời khi dịch vụ hoạt động.",
    )
    set_cell(
        t53_rows[4],
        1,
        "db-tunnel.sh đợi 5 giây sau khi phiên SSH thoát rồi thử kết nối lại. Trong thời gian mất kết nối DB, "
        "/health của cvmatch-ai trả mã 503 với trạng thái degraded; lời gọi đối sánh gặp lỗi HTTP từ dịch vụ AI có "
        "thể trả mã 502.",
    )
    set_cell(
        t53_rows[4],
        2,
        "Không tính hoặc đồng bộ được dữ liệu mới qua cvmatch-ai trong lúc mất kết nối; kết quả đã lưu có thể vẫn "
        "xem được.",
    )

    # 7. Section 5.6 (old 4.2.5)
    h_425 = find_one(pars, "4.2.5 Bảo mật và quản lý cấu hình")
    h_56 = h2("5.6 Bảo mật và quản lý cấu hình")
    h_425.addprevious(h_56)
    body.remove(h_425)

    p_cfg = find_one(pars, "Cấu hình được tách theo ba mức.")
    set_text(
        p_cfg,
        "Cấu hình tách theo ba mức. Tệp application.yml đặt mặc định trỏ tới localhost để chạy trực tiếp khi gỡ lỗi; "
        "khi chạy Docker Compose, biến môi trường trong docker-compose.yml ghi đè bằng tên container. Trên máy GPU, "
        "tệp .env do setup.sh sinh ra chứa cổng, phiên bản mô hình, thiết bị tính toán cùng COMPOSE_FILE và "
        "COMPOSE_PROFILES nên lệnh docker compose không cần nhắc lại danh sách tệp cấu hình. Khi chuyển AI sang máy "
        "GPU, dịch vụ tuyển dụng đọc CV_EXTRACTION_URL và CVMATCH_URL từ .env; interview-service gán cứng "
        "AI_URL=http://interview-ai:8000 trong docker-compose.yml nên cần ghi đè biến này (chạy Java trực tiếp thì "
        "cả ba biến lấy từ .env).",
    )

    p_sec = find_one(pars, "Khóa ký JWT, token xác thực giữa các dịch vụ")
    set_text(
        p_sec,
        "Khóa ký JWT, SERVICE_TOKEN, mật khẩu cơ sở dữ liệu, khóa Cloudflare R2 và khóa HMAC của dịch vụ đối sánh "
        "được truyền qua biến môi trường khi triển khai; giá trị mặc định trong docker-compose.yml và application.yml "
        "chỉ dùng cho phát triển cục bộ và phải thay khi vận hành thật. Một số cấu hình bắt buộc được kiểm tra lúc "
        "khởi động: dịch vụ tuyển dụng không khởi động nếu thiếu thông tin R2, và setup.sh dừng nếu SERVICE_TOKEN "
        "hoặc CVMATCH_HMAC_KEY trống.",
    )

    p_net = find_one(pars, "Về phạm vi mạng, trên máy chủ ứng dụng")
    set_text(
        p_net,
        "Về phạm vi mạng, ở cấu hình chuẩn (không bật profile legacy vốn mở thêm cổng 3306), máy chủ ứng dụng chỉ "
        "mở cổng API 8080; các dịch vụ nghiệp vụ, cơ sở dữ liệu và hạ tầng gắn với 127.0.0.1. Trên máy GPU, cấu hình "
        "từ xa mở ba dịch vụ AI trên 0.0.0.0 qua dải cổng công khai của nhà cung cấp. Dịch vụ đối sánh yêu cầu token "
        "nội bộ trong header X-Service-Token ở mọi yêu cầu trừ /health; hai dịch vụ AI còn lại chưa có lớp xác thực "
        "riêng. Khi cần hạn chế truy cập, người vận hành dùng lệnh chuyển tiếp cổng SSH do setup.sh in sẵn và bỏ mục "
        "ports trong docker-compose.remote.yml. Thư mục mô hình và snapshot tri thức được gắn ở chế độ chỉ đọc.",
    )

    # 8. Section 5.7 (Conclusion)
    h_57 = h2("5.7 Kết luận chương")
    p_conc = body_p(
        "Chương này trình bày cách HireLens cài đặt và triển khai: các dịch vụ nghiệp vụ và ba dịch vụ AI được khởi "
        "chạy bằng Docker Compose, giao diện web được dựng riêng bằng Vite, còn phần AI được triển khai lên máy GPU "
        "bằng tập lệnh. Các thành phần tích hợp theo ranh giới Chương 2 qua HTTP, AMQP "
        "và kho tệp, kèm giới hạn thời gian chờ, báo lỗi và thử lại ở các luồng có hỗ trợ khi dịch vụ AI hoặc kết "
        "nối cơ sở dữ liệu gián đoạn."
    )
    body.insert(list(body).index(final_sect), h_57)
    body.insert(list(body).index(final_sect), p_conc)

    # 9. Renumber remaining old Hình 4.1..4.4 -> 5.1..5.4 and Bảng 4.1..4.3 -> 5.1..5.3
    for t in body.iter(qn("w:t")):
        if t.text:
            t.text = re.sub(r"Hình 4\.([1-4])\b", r"Hình 5.\1", t.text)
            t.text = re.sub(r"Bảng 4\.([1-3])\b", r"Bảng 5.\1", t.text)

    # Assert no stray '4.' caption/cross-reference remains in Chapter 5
    full_txt = "\n".join(text(e) for e in body)
    stray = re.findall(r"(?:Hình|Bảng|Đoạn mã|mục|Mục)\s+4\.\d+|4\.\d+\.\d+", full_txt)
    assert not stray, f"Unexpected 4.x references left in Chapter 5: {stray}"

    drop_unused_images(d)
    d.core_properties.title = "Chương 5. Cài đặt và triển khai hệ thống"
    return d, extracted_codes


def build_param_table(tpl_tbl, rows_data: list[tuple[str, str, str]]):
    """Clone a 3-column styled table from src_doc and populate header + data rows."""
    tbl = copy.deepcopy(tpl_tbl)
    trs = tbl.findall(qn("w:tr"))
    assert len(trs) >= 2
    hdr_tpl = trs[0]
    row_tpl = copy.deepcopy(trs[1])
    for tr in trs[1:]:
        tbl.remove(tr)

    def fill_row(tr, vals: tuple[str, str, str]) -> None:
        cells = tr.findall(qn("w:tc"))
        assert len(cells) == 3
        for idx, val in enumerate(vals):
            p = cells[idx].find(qn("w:p"))
            assert p is not None
            set_text(p, val)

    fill_row(hdr_tpl, ("Tham số/tùy chọn", "Giá trị", "Ý nghĩa"))
    for row_vals in rows_data:
        tr = strip_bookmarks(copy.deepcopy(row_tpl))
        fill_row(tr, row_vals)
        tbl.append(tr)
    return tbl


def build_appendix(
    src_doc: docx.Document,
    extracted_codes: list[tuple[str, object, str]],
) -> docx.Document:
    d = copy.deepcopy(src_doc)
    body = d.element.body
    els = list(body)
    pars = [e for e in body if e.tag == qn("w:p")]

    T_TITLE = copy.deepcopy(find_one(pars, "CHƯƠNG 4."))
    T_BODY = copy.deepcopy(find_one(pars, "HireLens được triển khai theo hai nhóm"))
    T_CAP = copy.deepcopy(find_one(pars, "Hình 4.1:"))
    T_TBL_CAP = copy.deepcopy(find_one(pars, "Bảng 4.1:"))
    T_TBL = copy.deepcopy(src_doc.tables[0]._element)

    final_sect = els[-1]
    assert final_sect.tag == qn("w:sectPr")
    for e in els:
        if e is not final_sect:
            body.remove(e)

    def insert_end(el):
        body.insert(list(body).index(final_sect), el)

    insert_end(clone(T_TITLE, "PHỤ LỤC. CÁC ĐOẠN MÃ VÀ CẤU HÌNH TRIỂN KHAI"))
    insert_end(
        clone(
            T_BODY,
            "Phụ lục này tập hợp cây thư mục kho mã nguồn, các đoạn cấu hình và bảng tham số triển khai được trích "
            "từ hệ thống HireLens (rút gọn những dòng không liên quan trực tiếp), tương ứng với các tham chiếu tại "
            "Chương 5.",
        )
    )

    for lead, code_p, new_cap in extracted_codes:
        insert_end(clone(T_BODY, lead))
        insert_end(strip_bookmarks(code_p))
        insert_end(clone(T_CAP, new_cap))

    insert_end(
        clone(
            T_BODY,
            "Bảng PL.1 tổng hợp các tham số, tùy chọn tập lệnh và ngưỡng kiểm tra trạng thái khi triển khai dịch vụ "
            "AI trên máy GPU cùng cấu hình healthcheck trong Docker Compose.",
        )
    )
    insert_end(clone(T_TBL_CAP, "Bảng PL.1: Tham số triển khai dịch vụ AI trên máy GPU"))
    pl1_rows = [
        (
            "--no-build",
            "Cờ dòng lệnh (BUILD=0)",
            "Bỏ qua bước dựng lại image trên máy GPU, chỉ đồng bộ mã nguồn và khởi chạy lại dịch vụ "
            "(infra/gpu-remote/setup.sh).",
        ),
        (
            "--no-wait",
            "Cờ dòng lệnh (WAIT=0)",
            "Bỏ qua vòng lặp chờ kiểm tra /health của ba dịch vụ AI sau khi khởi chạy "
            "(infra/gpu-remote/setup.sh).",
        ),
        (
            "--no-deps và depends_on: !reset {}",
            "Tùy chọn docker compose up -d --no-deps; depends_on: !reset {}",
            "Chỉ khởi chạy ba dịch vụ AI và xóa phụ thuộc Compose vào cvmatch-db vì cơ sở dữ liệu đặt ở máy chủ "
            "ứng dụng (infra/gpu-remote/setup.sh, infra/gpu-remote/docker-compose.remote.yml).",
        ),
        (
            "Kiểm tra /health trong setup.sh",
            "Tối đa 80 lần/dịch vụ; giới hạn 5 giây/lần (--max-time 5); nghỉ 10 giây sau mỗi lần lỗi",
            "Thăm dò tuần tự /health của từng dịch vụ AI; khi hết 80 lần vẫn báo lệnh xem nhật ký và in ra "
            "AI_URL, CV_EXTRACTION_URL, CVMATCH_URL để cấu hình backend (infra/gpu-remote/setup.sh).",
        ),
        (
            "healthcheck trong Docker Compose",
            "Nghiệp vụ: interval 10s, timeout 5s, retries 30, start_period 30s (api-gateway: 20s); "
            "interview-ai: 15s / 10s / 120 / 120s; cvmatch-ai: 15s / 10s / 10 / 600s",
            "Kiểm tra trạng thái sẵn sàng làm điều kiện service_healthy cho depends_on; các cơ sở dữ liệu hiện dùng "
            "(MySQL, PostgreSQL) dùng interval 5s, timeout 5s, retries 30 (docker-compose.yml).",
        ),
        (
            "CUDA_ARCH (qua CV_CUDA_ARCH)",
            "75 (mặc định docker-compose.gpu.yml); 86 (mặc định setup.sh qua --cuda-arch)",
            "Compute capability GPU dùng khi biên dịch llama.cpp với CUDA cho cv-extraction-ai, ví dụ 86 cho "
            "RTX 3090/A4000/A10 (docker-compose.gpu.yml, infra/gpu-remote/setup.sh).",
        ),
        (
            "N_GPU_LAYERS (qua CV_N_GPU_LAYERS)",
            "99",
            "Số lớp mô hình GGUF nạp lên GPU cho cv-extraction-ai; giá trị 99 đưa toàn bộ các lớp lên GPU "
            "(docker-compose.gpu.yml).",
        ),
        (
            "TORCH_INDEX",
            "https://download.pytorch.org/whl/cu130",
            "Chỉ mục cài đặt PyTorch hỗ trợ CUDA khi dựng cvmatch-ai trên máy GPU; cấu hình gốc mặc định dùng bản "
            "CPU .../whl/cpu (docker-compose.gpu.yml, docker-compose.yml).",
        ),
        (
            "CVMATCH_DEVICE",
            "cuda (trên máy GPU); cpu (mặc định cục bộ)",
            "Chọn thiết bị suy luận cho cvmatch-ai trong docker-compose.gpu.yml và .env do setup.sh sinh ra "
            "(docker-compose.yml mặc định cpu).",
        ),
        (
            "Cấp GPU NVIDIA (deploy.resources)",
            "deploy.resources.reservations.devices: driver nvidia, count 1, capabilities [gpu]",
            "Cấp 1 GPU NVIDIA cho cv-extraction-ai và cvmatch-ai; interview-ai chạy trên CPU "
            "(docker-compose.gpu.yml).",
        ),
        (
            "Quyền tệp .env trên máy GPU",
            "600 (chmod 600 /root/recruit_system/.env)",
            "Giới hạn quyền đọc và ghi tệp chứa token, khóa HMAC và mật khẩu cho riêng chủ sở hữu "
            "(infra/gpu-remote/setup.sh).",
        ),
        (
            "Tự kết nối lại đường hầm SSH",
            "5 giây (sleep 5)",
            "Chờ 5 giây sau khi phiên SSH thoát rồi kết nối lại đường hầm ngược tới cổng 15433 trên cầu nối "
            "docker0 về 127.0.0.1:5433 ở máy chủ ứng dụng (infra/gpu-remote/db-tunnel.sh).",
        ),
    ]
    insert_end(build_param_table(T_TBL, pl1_rows))

    drop_unused_images(d)
    d.core_properties.title = "Phụ lục. Các đoạn mã và cấu hình triển khai"
    return d


def main() -> None:
    assert SRC.exists(), f"Missing source docx: {SRC}"
    OUT_C5.parent.mkdir(parents=True, exist_ok=True)

    src_doc = docx.Document(str(SRC))
    c5_doc, extracted_codes = build_chapter_5(src_doc)
    c5_doc.save(str(OUT_C5))
    print("Saved", OUT_C5)

    app_doc = build_appendix(src_doc, extracted_codes)
    app_doc.save(str(OUT_APP))
    print("Saved", OUT_APP)


if __name__ == "__main__":
    main()
