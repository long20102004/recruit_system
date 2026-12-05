"""Build a standalone chapter-4 docx from docs/reports/base.docx.

    <venv with python-docx>/python build_ch4.py ../../../base.docx ../figures <out.docx>
"""
from __future__ import annotations

import copy
import re
import sys

import docx
from docx.oxml.ns import qn
from PIL import Image

SRC, FIG, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
d = docx.Document(SRC)
body = d.element.body


def text(e):
    return "".join(t.text or "" for t in e.iter(qn("w:t")))


els = list(body)
h = next(i for i, e in enumerate(els) if e.tag == qn("w:p") and text(e).startswith("CHƯƠNG 4."))
end = next(i for i, e in enumerate(els) if e.tag == qn("w:p") and text(e).startswith("KẾT LUẬN VÀ HƯỚNG"))
start = h
while els[start - 1].tag == qn("w:bookmarkStart"):
    start -= 1
while els[end - 1].tag == qn("w:bookmarkStart"):
    end -= 1

# footer (page numbers) of the main body section, re-attached to the final section
footer = None
for sp in body.iter(qn("w:sectPr")):
    for r in sp.findall(qn("w:footerReference")):
        footer = copy.deepcopy(r)
final_sect = els[-1]
assert final_sect.tag == qn("w:sectPr")
for i, e in enumerate(els):
    if not (start <= i < end) and e is not final_sect:
        body.remove(e)
if footer is not None and final_sect.find(qn("w:footerReference")) is None:
    final_sect.insert(0, footer)
for pg in final_sect.findall(qn("w:pgNumType")):
    final_sect.remove(pg)
for pm in final_sect.findall(qn("w:pgMar")):
    pm.set(qn("w:gutter"), pm.get(qn("w:gutter"), "0"))
pg = final_sect.makeelement(qn("w:pgNumType"), {qn("w:start"): "1"})
final_sect.append(pg)

# ------------------------------------------------------------------ helpers
pars = [e for e in body if e.tag == qn("w:p")]


def find(prefix):
    hits = [p for p in pars if text(p).startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0]


def set_text(p, s):
    runs = [r for r in p.findall(qn("w:r")) if r.find(qn("w:t")) is not None]
    for r in runs[1:]:
        p.remove(r)
    runs[0].find(qn("w:t")).text = s
    runs[0].find(qn("w:t")).set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def strip_bookmarks(p):
    for t in ("w:bookmarkStart", "w:bookmarkEnd"):
        for b in p.findall(qn(t)):
            p.remove(b)
    return p


T_BODY = find("HireLens được triển khai theo hai nhóm")
T_H2 = find("4.2 Tổ chức cài đặt")
T_H3 = find("4.3.1 Giao diện ứng viên")
T_CAP_T = find("Bảng 4.1:")
T_IMG = next(p for p in pars if p.find(".//" + qn("w:drawing")) is not None)
T_CAP_F = find("Hình 4.1:")


def clone(tpl, s):
    p = strip_bookmarks(copy.deepcopy(tpl))
    set_text(p, s)
    return p


def body_p(s):
    return clone(T_BODY, s)


def h3(s):
    return clone(T_H3, s)


def cap_fig(s):
    return clone(T_CAP_F, s)


def cap_tab(s):
    return clone(T_CAP_T, s)


_docpr = [9000]


def img_p(path, width_emu=5760000):
    p = copy.deepcopy(T_IMG)
    rid, _ = d.part.get_or_add_image(path)
    w, hh = Image.open(path).size
    cy = int(width_emu * hh / w)
    p.find(".//" + qn("a:blip")).set(qn("r:embed"), rid)
    ext = p.find(".//" + qn("wp:extent"))
    ext.set("cx", str(width_emu)); ext.set("cy", str(cy))
    a_ext = p.find(".//" + qn("a:xfrm")).find(qn("a:ext"))
    a_ext.set("cx", str(width_emu)); a_ext.set("cy", str(cy))
    _docpr[0] += 1
    p.find(".//" + qn("wp:docPr")).set("id", str(_docpr[0]))
    p.find(".//" + qn("wp:docPr")).set("name", path.rsplit("/", 1)[-1])
    return p


def after(anchor, *new):
    for e in new:
        anchor.addnext(e)
        anchor = e
    return anchor


def before(anchor, *new):
    for e in new:
        anchor.addprevious(e)


# ------------------------------------------------- 1. renumber old figures
# old Hình 4.1 -> 4.2 ; old 4.2..4.16 -> 4.5..4.19 (three new figures inserted)
def renum(m):
    n = int(m.group(1))
    return f"Hình 4.{2 if n == 1 else n + 3}"


for t in body.iter(qn("w:t")):
    if t.text and "Hình 4." in t.text:
        t.text = re.sub(r"Hình 4\.(\d+)", renum, t.text)

# ------------------------------------------------- 2. chapter title + intro
ch = find("CHƯƠNG 4.")
set_text(ch, "CHƯƠNG 4. CÀI ĐẶT, TRIỂN KHAI VÀ KIỂM THỬ HỆ THỐNG")
h41 = find("4.1 Môi trường triển khai")
before(h41, body_p(
    "Chương 3 đã trình bày thiết kế và kết quả đánh giá các mô-đun AI. Chương này trình bày phần hiện thực hóa "
    "HireLens: môi trường và cấu hình triển khai, tổ chức mã nguồn và cách tích hợp các thành phần, giao diện của "
    "từng nhóm người dùng và các mức kiểm thử đã áp dụng. Các sơ đồ trong chương mô tả cấu hình triển khai thực tế "
    "của đồ án và bổ sung cho sơ đồ triển khai theo ký pháp UML ở mục 2.9."))
set_text(h41, "4.1 Môi trường cài đặt và triển khai")
after(h41, h3("4.1.1 Công nghệ và cấu hình triển khai"))

# ------------------------------------------------- 3. table 4.1 fixes
tbl1 = T_CAP_T.getnext()
assert tbl1.tag == qn("w:tbl")


def rows(tbl):
    return tbl.findall(qn("w:tr"))


def cell_set(tc, s):
    ps = tc.findall(qn("w:p"))
    for extra in ps[1:]:
        tc.remove(extra)
    set_text(ps[0], s)


def row_by(tbl, first):
    r = [r for r in rows(tbl) if text(r.findall(qn("w:tc"))[0]).startswith(first)]
    assert len(r) == 1, first
    return r[0]


def new_row(tbl, after_first, cells):
    src = row_by(tbl, after_first)
    r = copy.deepcopy(src)
    for tc, s in zip(r.findall(qn("w:tc")), cells):
        cell_set(tc, s)
    src.addnext(r)
    return r


cell_set(row_by(tbl1, "Giao diện web").findall(qn("w:tc"))[1],
         "React 19; TypeScript 6; Vite 8. Cổng 5173 ở môi trường phát triển.")
cell_set(row_by(tbl1, "Dịch vụ AI").findall(qn("w:tc"))[1],
         "Python; FastAPI; PyTorch; Hugging Face Transformers; llama.cpp. Cổng 8000 trong container; cổng ánh xạ "
         "8000, 8001, 8003 trên máy phát triển và 42000, 42001, 42003 trên máy GPU.")
new_row(tbl1, "Truyền sự kiện", [
    "Thư điện tử",
    "Mailpit 1.27; SMTP cổng 1025 và giao diện web 8025 ở môi trường phát triển.",
    "Nhận thư do dịch vụ thông báo gửi để kiểm tra nội dung; môi trường triển khai dùng máy chủ SMTP theo cấu hình."])
new_row(tbl1, "Kho tệp", [
    "Dịch vụ bên ngoài",
    "Deepgram; Groq.",
    "Chuyển giọng nói thành văn bản trong phiên luyện phỏng vấn; phân loại tên kỹ năng khi xây dựng tri thức ngoại tuyến."])

p977 = find("Bảng 4.1 phân biệt cổng dịch vụ")
set_text(p977,
         "Bảng 4.1 phân biệt cổng dịch vụ bên trong container với cổng được ánh xạ ra máy chủ; đây là các giá trị của "
         "cấu hình triển khai được sử dụng trong đồ án. Cổng ánh xạ của các dịch vụ nghiệp vụ, cơ sở dữ liệu và hạ tầng "
         "chỉ gắn với địa chỉ 127.0.0.1, nên từ bên ngoài máy chủ, yêu cầu của người dùng chỉ đi vào qua cổng API 8080. "
         "Các phép đo AI ở Chương 3 sử dụng GPU RTX 3090.")

# ------------------------------------------------- listing + table helpers
def listing(lines):
    """Monospace code block: one paragraph, lines separated by <w:br/>."""
    p = strip_bookmarks(copy.deepcopy(T_BODY))
    for r in p.findall(qn("w:r")):
        p.remove(r)
    old = p.find(qn("w:pPr"))
    style = old.find(qn("w:pStyle")) if old is not None else None
    if old is not None:
        p.remove(old)
    ppr = p.makeelement(qn("w:pPr"), {})
    if style is not None:
        ppr.append(style)
    ppr.append(ppr.makeelement(qn("w:keepLines"), {}))
    bdr = ppr.makeelement(qn("w:pBdr"), {})
    for side in ("top", "left", "bottom", "right"):
        bdr.append(bdr.makeelement(qn(f"w:{side}"), {qn("w:val"): "single", qn("w:sz"): "4",
                                                      qn("w:space"): "4", qn("w:color"): "A6A6A6"}))
    ppr.append(bdr)
    ppr.append(ppr.makeelement(qn("w:shd"), {qn("w:val"): "clear", qn("w:color"): "auto", qn("w:fill"): "F2F2F2"}))
    ppr.append(ppr.makeelement(qn("w:spacing"), {qn("w:before"): "120", qn("w:after"): "60",
                                                  qn("w:line"): "240", qn("w:lineRule"): "auto"}))
    ppr.append(ppr.makeelement(qn("w:ind"), {qn("w:left"): "113", qn("w:right"): "113",
                                              qn("w:firstLine"): "0"}))
    ppr.append(ppr.makeelement(qn("w:jc"), {qn("w:val"): "left"}))
    p.insert(0, ppr)
    for i, line in enumerate(lines):
        r = p.makeelement(qn("w:r"), {})
        rpr = r.makeelement(qn("w:rPr"), {})
        rpr.append(rpr.makeelement(qn("w:rFonts"), {qn("w:ascii"): "Courier New", qn("w:hAnsi"): "Courier New",
                                                    qn("w:cs"): "Courier New"}))
        rpr.append(rpr.makeelement(qn("w:noProof"), {}))
        rpr.append(rpr.makeelement(qn("w:sz"), {qn("w:val"): "19"}))
        rpr.append(rpr.makeelement(qn("w:szCs"), {qn("w:val"): "19"}))
        r.append(rpr)
        if i:
            r.append(r.makeelement(qn("w:br"), {}))
        t = r.makeelement(qn("w:t"), {})
        t.text = line
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        r.append(t)
        p.append(r)
    return p


TBL1 = T_CAP_T.getnext()
assert TBL1.tag == qn("w:tbl")


def make_table(header, data, widths):
    """3-column table cloned from table 4.1 (keeps the report's table style)."""
    tbl = copy.deepcopy(TBL1)
    tr = tbl.findall(qn("w:tr"))
    for r in tr[2:]:
        tbl.remove(r)
    hdr, tpl_row = tr[0], tr[1]
    for gc_parent in tbl.iter(qn("w:tblGrid")):
        for gc, w in zip(gc_parent.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(w))

    def fill(row, vals):
        for tc, s, w in zip(row.findall(qn("w:tc")), vals, widths):
            ps = tc.findall(qn("w:p"))
            for extra in ps[1:]:
                tc.remove(extra)
            set_text(ps[0], s)
            tcw = tc.find(qn("w:tcPr")).find(qn("w:tcW"))
            if tcw is not None:
                tcw.set(qn("w:w"), str(w)); tcw.set(qn("w:type"), "dxa")

    fill(hdr, header)
    for vals in data:
        r = copy.deepcopy(tpl_row)
        fill(r, vals)
        tbl.append(r)
    tbl.remove(tpl_row)
    return tbl


# ------------------------------------------------- 4. 4.1.2 - 4.1.3 (environment only)
p978 = find("Các khóa ký, thông tin xác thực")
p979 = find("Ba tác vụ AI chính được thực hiện")
img_old = p979.getnext()
while img_old.find(".//" + qn("w:drawing")) is None:
    img_old = img_old.getnext()
cap_old = find("Hình 4.2: Triển khai dịch vụ AI")
for e in (p978, p979, img_old, cap_old):
    e.getparent().remove(e)

after(
    p977,
    h3("4.1.2 Mô hình triển khai theo container"),
    body_p("Hình 4.1 trình bày cấu hình triển khai theo nhóm container. Máy chủ ứng dụng chạy bằng Docker Compose và "
           "gồm bốn nhóm: cổng truy cập, dịch vụ nghiệp vụ, lưu trữ dữ liệu và hạ tầng dùng chung. Ba dịch vụ AI chạy "
           "trên máy GPU thuê theo giờ; kho tệp, dịch vụ nhận dạng giọng nói và máy chủ thư là các dịch vụ bên ngoài. "
           "Các đường nối được phân biệt theo giao thức để thể hiện loại phụ thuộc giữa các thành phần."),
    img_p(f"{FIG}/H4-1_trien_khai_container.png"),
    cap_fig("Hình 4.1: Sơ đồ triển khai tổng thể theo nhóm container"),
    body_p("Trình duyệt giao tiếp với hệ thống qua api-gateway ở cổng 8080, gồm các yêu cầu REST và kết nối SSE nhận "
           "thông báo. Cổng API chuyển yêu cầu theo tiền tố đường dẫn tới bốn dịch vụ nghiệp vụ. Mỗi dịch vụ truy cập "
           "cơ sở dữ liệu MySQL riêng qua JDBC và dùng chung Redis để lưu đệm thông tin tài khoản và quyền."),
    body_p("Dịch vụ định danh và dịch vụ tuyển dụng ghi sự kiện vào bảng outbox trong cùng giao dịch nghiệp vụ, sau đó "
           "chuyển sang RabbitMQ; dịch vụ thông báo tiêu thụ sự kiện, lưu thông báo và gửi email qua SMTP. Dịch vụ "
           "tuyển dụng gọi Gotenberg để chuyển CV từ mẫu Word sang PDF, gọi cv-extraction-ai và cvmatch-ai trên máy "
           "GPU, đồng thời lưu tệp trên Cloudflare R2. Dịch vụ phỏng vấn gọi interview-ai để chấm câu trả lời."),
    body_p("Khi ứng viên trả lời bằng giọng nói, dịch vụ phỏng vấn chỉ cấp cho trình duyệt một token Deepgram có thời "
           "hạn ngắn; âm thanh được trình duyệt gửi thẳng tới Deepgram qua WebSocket và văn bản nhận lại được đưa vào ô "
           "trả lời. Cách bố trí này giữ khóa API ở phía máy chủ và không chuyển luồng âm thanh qua các dịch vụ nghiệp vụ."),
    h3("4.1.3 Bố trí dịch vụ AI trên máy GPU"),
    body_p("Phần suy luận cần GPU được tách sang một máy thuê theo giờ có GPU RTX 3090. Hình 4.2 mô tả cách bố trí: ba "
           "dịch vụ AI chạy trong container trên máy GPU và được mở ra ngoài qua dải cổng 42000–42003; dịch vụ nghiệp vụ "
           "gọi tới các cổng này qua HTTP. Cơ sở dữ liệu đối sánh vẫn đặt tại máy chủ ứng dụng và được dịch vụ đối sánh "
           "truy cập qua đường hầm SSH ngược, nên dữ liệu đối sánh không phải lưu lâu dài trên máy thuê. Cách cài đặt và "
           "khởi chạy cụ thể được trình bày ở mục 4.2.3."),
    img_old,
    cap_old,
)

# ------------------------------------------------- 5. 4.2 implementation
h42 = find("4.2 Tổ chức cài đặt")
after(h42, body_p(
    "Mục này trình bày phần cài đặt thực tế: cách tổ chức mã nguồn, cách đóng gói và khởi chạy dịch vụ nghiệp vụ và "
    "dịch vụ AI, cách các thành phần tích hợp và xử lý khi một dịch vụ AI không sẵn sàng, cùng cách quản lý cấu hình và "
    "thông tin bí mật. Các đoạn cấu hình được trích từ kho mã nguồn, lược bớt những dòng không liên quan tới quyết "
    "định kỹ thuật đang trình bày."))

# 4.2.1 source organisation
p985 = find("Mã nguồn được tổ chức theo trách nhiệm")
set_text(p985,
         "Mã nguồn được đặt trong một kho chung (monorepo) và chia theo trách nhiệm xử lý. Hình 4.3 trình bày các nhóm "
         "thư mục chính; Đoạn mã 4.1 là cây thư mục thực tế, rút gọn tới các tệp liên quan đến việc dựng và triển khai; "
         "Bảng 4.2 nêu nhiệm vụ của từng nhóm mã nguồn.")
before(p985, h3("4.2.1 Tổ chức mã nguồn thực tế"))
after(
    p985,
    img_p(f"{FIG}/H4-3_to_chuc_ma_nguon.png"),
    cap_fig("Hình 4.3: Tổ chức mã nguồn của HireLens"),
    listing([
        "recruit_system/",
        "├── backend/                  # dự án Maven đa mô-đun",
        "│   ├── pom.xml               # khai báo 6 mô-đun",
        "│   ├── Dockerfile            # dùng chung, chọn mô-đun qua ARG SERVICE",
        "│   ├── common/               # JWT, phản hồi lỗi, outbox",
        "│   ├── api-gateway/",
        "│   ├── identity-service/     # src/main/resources/db/migration (Flyway)",
        "│   ├── recruitment-service/",
        "│   ├── interview-service/",
        "│   └── notification-service/",
        "├── frontend/                 # React + Vite: package.json, vite.config.ts",
        "│   └── src/                  # pages, components, api, context, hooks",
        "├── ai-service/",
        "│   ├── extraction/           # Dockerfile, Dockerfile.gpu, app, training",
        "│   ├── matching/service/     # Dockerfile, src/cvmatch",
        "│   ├── matching/kb-builder/  # out/snapshot: tri thức kỹ năng",
        "│   ├── interview/service/    # Dockerfile, src",
        "│   └── models/cv-extraction/ # tệp GGUF, không đưa vào Git",
        "├── docker-compose.yml        # toàn bộ dịch vụ, profile ai/cv-ai/match",
        "├── docker-compose.gpu.yml    # cấp GPU cho dịch vụ AI",
        "└── infra/gpu-remote/        # setup.sh, db-tunnel.sh,",
        "                             # docker-compose.remote.yml",
    ]),
    cap_fig("Đoạn mã 4.1: Cây thư mục chính của kho mã nguồn (rút gọn)"),
    body_p("Phần máy chủ là một dự án Maven đa mô-đun: tệp pom.xml gốc khai báo sáu mô-đun gồm common, api-gateway và "
           "bốn dịch vụ nghiệp vụ. Các dịch vụ phụ thuộc trực tiếp vào mô-đun common, nên cách xác thực JWT, cấu trúc "
           "phản hồi lỗi và cơ chế outbox chỉ được cài đặt một lần. Mỗi mô-đun AI có Dockerfile và tệp phụ thuộc riêng, "
           "nên được dựng và chạy độc lập với phần máy chủ. Tệp trọng số của mô hình trích xuất không được đưa vào Git; "
           "khi triển khai, tệp này được tải từ kho Hugging Face của nhóm hoặc sao chép từ máy chủ ứng dụng."),
)

# 4.2.2 - 4.2.3 go between the "responsibility" paragraph and the integration paragraphs
p_resp = find("Các quy tắc nghiệp vụ được thực thi")
last = after(
    p_resp,
    h3("4.2.2 Cài đặt các dịch vụ nghiệp vụ"),
    body_p("Cổng API và bốn dịch vụ nghiệp vụ dùng chung một Dockerfile đặt tại thư mục backend (Đoạn mã 4.2). Tham số "
           "SERVICE cho biết mô-đun cần dựng; Maven chỉ biên dịch mô-đun đó cùng các mô-đun mà nó phụ thuộc (tùy chọn "
           "-pl và -am). Quá trình dựng gồm hai giai đoạn: giai đoạn đầu dùng image có Maven để đóng gói tệp JAR, giai "
           "đoạn sau chỉ chép tệp JAR sang image chứa JRE. Image chạy vì vậy không chứa mã nguồn hay công cụ dựng, và "
           "tiến trình Java chạy dưới tài khoản hirelens không có quyền quản trị."),
    listing([
        "FROM maven:3.9.9-eclipse-temurin-17 AS build",
        "WORKDIR /build",
        "COPY pom.xml ./",
        "COPY common/pom.xml common/pom.xml",
        "...                       # pom.xml và src/ của từng mô-đun",
        "ARG SERVICE",
        "RUN mvn -B -pl ${SERVICE} -am package -DskipTests",
        "",
        "FROM eclipse-temurin:17-jre",
        "ARG SERVICE",
        "WORKDIR /app",
        "RUN useradd --system --uid 10001 hirelens \\",
        " && mkdir /app/uploads && chown hirelens /app/uploads",
        "COPY --from=build /build/${SERVICE}/target/${SERVICE}-0.0.1-SNAPSHOT.jar \\",
        "     /app/app.jar",
        "USER hirelens",
        "ENTRYPOINT [\"java\", \"-jar\", \"/app/app.jar\"]",
    ]),
    cap_fig("Đoạn mã 4.2: Dockerfile dùng chung của các dịch vụ Java (backend/Dockerfile, rút gọn)"),
    body_p("Mỗi dịch vụ nghiệp vụ quản lý lược đồ cơ sở dữ liệu của mình bằng Flyway. Các tệp migration đặt trong thư "
           "mục src/main/resources/db/migration của từng dịch vụ và được áp dụng khi dịch vụ khởi động, nên một cơ sở dữ "
           "liệu mới được tạo đúng lược đồ mà không cần chạy tệp SQL thủ công."),
    body_p("Đoạn mã 4.3 trích khai báo của dịch vụ tuyển dụng trong docker-compose.yml. Địa chỉ của các thành phần phụ "
           "thuộc được truyền bằng biến môi trường và dùng tên container làm tên máy trong mạng nội bộ của Docker "
           "Compose. Cổng ánh xạ chỉ gắn với 127.0.0.1. Khóa depends_on với điều kiện service_healthy buộc dịch vụ chỉ "
           "khởi động sau khi Redis, cơ sở dữ liệu và dịch vụ định danh đã vượt qua bước kiểm tra sức khỏe. Bản thân "
           "dịch vụ cũng khai báo healthcheck gửi yêu cầu tới /health của chính nó; các dịch vụ khác phụ thuộc vào dịch "
           "vụ tuyển dụng dùng kết quả này để chờ đến lượt khởi động."),
    listing([
        "recruitment-service:",
        "  build:",
        "    context: ./backend",
        "    args:",
        "      SERVICE: recruitment-service",
        "  environment:",
        "    DB_URL: jdbc:mysql://recruitment-db:3306/hirelens_recruitment?...",
        "    AI_URL: http://interview-ai:8000",
        "    CV_EXTRACTION_URL: ${CV_EXTRACTION_URL:-http://cv-extraction-ai:8000}",
        "    CVMATCH_URL: ${CVMATCH_URL:-http://cvmatch-ai:8000}",
        "    R2_PRIVATE_BUCKET: ${R2_PRIVATE_BUCKET:-}",
        "  ports:",
        "    - \"127.0.0.1:8082:8082\"",
        "  depends_on:",
        "    redis:            { condition: service_healthy }",
        "    recruitment-db:   { condition: service_healthy }",
        "    identity-service: { condition: service_healthy }",
        "  healthcheck:        # gửi GET /health tới cổng 8082, chờ mã 200",
        "    interval: 10s",
        "    retries: 30",
        "    start_period: 30s",
    ]),
    cap_fig("Đoạn mã 4.3: Khai báo dịch vụ tuyển dụng trong docker-compose.yml (rút gọn)"),
    body_p("Giao diện web được dựng bằng lệnh npm run build, gồm bước kiểm tra kiểu bằng tsc và bước đóng gói bằng "
           "Vite. Ở môi trường phát triển, máy chủ Vite chuyển các yêu cầu có tiền tố /api tới cổng API 8080; khi giao "
           "diện được triển khai ở nơi khác, địa chỉ API được đặt bằng biến VITE_API_URL. Trong phạm vi đồ án, giao "
           "diện web chưa được đóng gói thành container."),
    h3("4.2.3 Cài đặt và triển khai các dịch vụ AI"),
    body_p("Ba mô-đun AI được cài đặt thành ba dịch vụ FastAPI độc lập, mỗi dịch vụ có Dockerfile riêng và lắng nghe "
           "cổng 8000 trong container. Mỗi dịch vụ thuộc một profile riêng của Docker Compose (cv-ai, match, ai), nên "
           "chỉ được khởi động khi profile tương ứng được bật."),
    body_p("Mô hình được nạp một lần khi tiến trình khởi động, không nạp lại theo từng yêu cầu. Dịch vụ trích xuất đọc "
           "tệp GGUF từ thư mục ai-service/models/cv-extraction, được gắn vào container ở chế độ chỉ đọc; phiên bản mô "
           "hình được chọn bằng biến CV_MODEL_VERSION. Trước khi nạp xong mô hình, điểm kiểm tra /health của dịch vụ "
           "trả mã 503, nên tập lệnh triển khai phân biệt được dịch vụ đang khởi động với dịch vụ đã sẵn sàng. Dịch vụ "
           "đối sánh khởi tạo các thành phần xử lý, trong đó có bộ mã hóa BGE-M3, trong hàm lifespan của FastAPI; dịch "
           "vụ chấm câu trả lời dùng mô hình BERT. Trọng số của hai mô hình này được tải từ Hugging Face vào thư mục "
           "đệm gắn volume, nên chỉ phải tải ở lần khởi động đầu tiên."),
    body_p("Trên máy GPU, cấu hình được ghép từ ba tệp Docker Compose: tệp gốc, docker-compose.gpu.yml và "
           "docker-compose.remote.yml. Tệp thứ hai (Đoạn mã 4.4) yêu cầu Docker cấp một GPU NVIDIA cho dịch vụ trích "
           "xuất và dịch vụ đối sánh. Dịch vụ trích xuất được dựng từ Dockerfile.gpu, biên dịch llama.cpp với CUDA và "
           "đưa toàn bộ các lớp mô hình lên GPU (N_GPU_LAYERS=99); dịch vụ đối sánh dùng bản PyTorch cho CUDA. Dịch vụ "
           "chấm câu trả lời chạy trên CPU."),
    listing([
        "services:",
        "  cv-extraction-ai:",
        "    build:",
        "      dockerfile: Dockerfile.gpu",
        "      args:",
        "        CUDA_ARCH: ${CV_CUDA_ARCH:-75}",
        "    environment:",
        "      N_GPU_LAYERS: ${CV_N_GPU_LAYERS:-99}",
        "    deploy:",
        "      resources:",
        "        reservations:",
        "          devices:",
        "            - driver: nvidia",
        "              count: 1",
        "              capabilities: [gpu]",
        "  cvmatch-ai:",
        "    build:",
        "      args:",
        "        TORCH_INDEX: https://download.pytorch.org/whl/cu130",
        "    environment:",
        "      CVMATCH_DEVICE: cuda",
        "    deploy: ...          # cấp GPU như cv-extraction-ai",
    ]),
    cap_fig("Đoạn mã 4.4: Cấp GPU cho dịch vụ AI (docker-compose.gpu.yml, rút gọn)"),
    body_p("Tệp thứ ba (Đoạn mã 4.5) mở ba dịch vụ ra dải cổng 42000–42003 của nhà cung cấp và nối dịch vụ đối sánh "
           "với cơ sở dữ liệu tại máy chủ ứng dụng. Thay vì chạy cvmatch-db trên máy GPU, chuỗi kết nối trỏ tới "
           "host.docker.internal:15433, tức địa chỉ cầu nối docker0 của máy GPU. Tập lệnh db-tunnel.sh mở đường hầm "
           "SSH ngược từ cổng này về cổng 5433 của máy chủ ứng dụng. Đường hầm chỉ gắn trên cầu nối docker0 nên không "
           "mở ra Internet, và tự kết nối lại sau 5 giây khi bị ngắt."),
    listing([
        "# infra/gpu-remote/docker-compose.remote.yml",
        "cvmatch-ai:",
        "  depends_on: !reset {}        # không chạy cvmatch-db trên máy GPU",
        "  extra_hosts:",
        "    - \"host.docker.internal:host-gateway\"",
        "  environment:",
        "    CVMATCH_DB_URL: >-",
        "      postgresql://cvmatch:***@host.docker.internal:15433/cvmatch",
        "  ports:",
        "    - \"0.0.0.0:${GPU_CVMATCH_PORT:-42003}:8000\"",
        "",
        "# infra/gpu-remote/db-tunnel.sh (trong vòng lặp tự kết nối lại)",
        "ssh -N -R \"$bridge:$REMOTE_PORT:127.0.0.1:$LOCAL_PORT\" \"$USER_NAME@$HOST\"",
    ]),
    cap_fig("Đoạn mã 4.5: Kết nối dịch vụ đối sánh với cơ sở dữ liệu qua đường hầm SSH ngược (rút gọn)"),
    body_p("Các thao tác trên được tự động hóa bằng tập lệnh setup.sh, chạy từ máy chủ ứng dụng; Hình 4.4 trình bày 11 "
           "bước của tập lệnh. Các bước 1–3 chuẩn bị tại máy chủ ứng dụng: cài khóa SSH của nhóm, kiểm tra mô hình GGUF "
           "và snapshot tri thức, bật cvmatch-db. Các bước 4–7 thực hiện trên máy GPU: kiểm tra GPU và NVIDIA runtime; "
           "đồng bộ mã nguồn bằng rsync và tải tệp GGUF từ Hugging Face, đối chiếu mã băm SHA-256 (nếu không tải được "
           "thì sao chép từ máy chủ ứng dụng); ghi tệp .env với quyền 600; dựng image. Tùy chọn --no-build bỏ qua bước "
           "dựng khi image đã có sẵn."),
    img_p(f"{FIG}/H4-4_quy_trinh_trien_khai_gpu.png"),
    cap_fig("Hình 4.4: Quy trình triển khai dịch vụ AI lên máy GPU"),
    body_p("Các bước còn lại mở đường hầm cơ sở dữ liệu, khởi động ba dịch vụ và gọi /health của từng dịch vụ mỗi 10 "
           "giây, tối đa 80 lần, tức khoảng 13 phút, vì lần khởi động đầu phải tải mô hình BGE-M3 và BERT. Dịch vụ chưa "
           "sẵn sàng được báo kèm lệnh xem nhật ký. Cuối cùng, tập lệnh in ra ba biến AI_URL, CV_EXTRACTION_URL và "
           "CVMATCH_URL để người vận hành đưa vào tệp .env của phần nghiệp vụ. Nhờ đó, khi thuê một máy GPU mới, nhóm "
           "cài đặt lại toàn bộ phần AI bằng một lệnh, không phải thao tác thủ công trên máy thuê."),
    h3("4.2.4 Tích hợp giữa các thành phần"),
)

# failure handling at the end of 4.2.4, then 4.2.5
p_files = find("CV và giấy phép doanh nghiệp được lưu trong vùng riêng tư")
tbl_fail = make_table(
    ["Tình huống", "Cách hệ thống xử lý", "Ảnh hưởng tới người dùng"],
    [
        ("cv-extraction-ai không phản hồi (tải CV lên)",
         "Dịch vụ tuyển dụng chờ kết nối tối đa 3 giây, chờ kết quả tối đa 180 giây. Lỗi kết nối trả mã 503, lỗi do "
         "dịch vụ AI trả về được chuyển thành mã 502. Bước trích xuất chạy trước khi ghi tệp và hồ sơ, nên không tạo ra "
         "CV ở trạng thái hoàn tất khi trích xuất thất bại.",
         "Thao tác tải CV báo lỗi; ứng viên tải lại khi dịch vụ hoạt động. Các CV đã có không bị ảnh hưởng."),
        ("cvmatch-ai không phản hồi (gợi ý việc làm, xếp hạng hồ sơ)",
         "Lời gọi đối sánh bị lỗi hoặc quá thời gian trả mã 503 kèm thông báo dịch vụ ghép hồ sơ tạm ngưng. Việc đồng "
         "bộ CV và tin tuyển dụng sang cvmatch được đánh dấu FAILED; tác vụ định kỳ 60 giây thử lại với khoảng chờ "
         "tăng dần 1, 2, 4… tối đa 60 phút.",
         "Chức năng đối sánh tạm thời không dùng được; dữ liệu được đồng bộ bù khi dịch vụ hoạt động trở lại."),
        ("interview-ai không phản hồi (chấm câu trả lời)",
         "Không dùng cơ chế chấm thay thế (fallback-to-rule: false). Lưu câu trả lời và chấm điểm nằm trong cùng một "
         "giao dịch, nên khi lời gọi lỗi, giao dịch được hoàn tác và dịch vụ trả mã 503.",
         "Câu trả lời không bị lưu ở trạng thái chấm dở; ứng viên gửi lại khi dịch vụ hoạt động."),
        ("Đường hầm SSH tới cvmatch-db bị ngắt",
         "db-tunnel.sh tự kết nối lại sau 5 giây. Trong thời gian mất kết nối, /health của cvmatch-ai trả mã 503 với "
         "trạng thái degraded.",
         "Như trường hợp cvmatch-ai không phản hồi."),
    ],
    [2000, 4300, 2771],
)
after(
    p_files,
    body_p("Vì máy GPU được thuê theo giờ và có thể bị tắt, mọi lời gọi từ dịch vụ nghiệp vụ tới dịch vụ AI đều có "
           "giới hạn thời gian: chờ kết nối tối đa 3 giây, sau đó trả lỗi cho người dùng thay vì giữ yêu cầu chờ. Bảng "
           "4.3 tổng hợp cách hệ thống xử lý khi từng dịch vụ AI không sẵn sàng. Các chức năng không gọi AI như đăng "
           "nhập, quản lý tin tuyển dụng và xử lý đơn ứng tuyển vẫn hoạt động bình thường."),
    cap_tab("Bảng 4.3: Xử lý khi dịch vụ AI không sẵn sàng"),
    tbl_fail,
    h3("4.2.5 Bảo mật và quản lý cấu hình"),
    body_p("Cấu hình được tách theo ba mức. Tệp application.yml của mỗi dịch vụ đặt giá trị mặc định trỏ tới "
           "localhost, phục vụ việc chạy dịch vụ trực tiếp trong môi trường lập trình khi gỡ lỗi. Khi chạy bằng Docker "
           "Compose, biến môi trường trong docker-compose.yml ghi đè các giá trị này bằng tên container. Trên máy GPU, "
           "tệp .env do setup.sh sinh ra chứa cổng, phiên bản mô hình, thiết bị tính toán và hai biến COMPOSE_FILE, "
           "COMPOSE_PROFILES, nên các lệnh docker compose trên máy này không phải nhắc lại danh sách tệp cấu hình. Khi "
           "chuyển phần AI giữa máy phát triển và máy GPU, phần nghiệp vụ chỉ đổi ba biến địa chỉ."),
    p978,
    body_p("Về phạm vi mạng, trên máy chủ ứng dụng chỉ cổng API 8080 được mở ra ngoài; các dịch vụ nghiệp vụ, cơ sở dữ "
           "liệu và hạ tầng chỉ gắn với 127.0.0.1. Trên máy GPU, ba dịch vụ AI được mở qua dải cổng công khai của nhà "
           "cung cấp. Dịch vụ đối sánh yêu cầu token nội bộ trong header X-Service-Token ở mọi yêu cầu trừ /health; dịch "
           "vụ trích xuất và dịch vụ chấm câu trả lời chưa có lớp xác thực riêng. Khi cần hạn chế truy cập, setup.sh "
           "in sẵn lệnh chuyển tiếp cổng qua SSH để dùng thay cho địa chỉ công khai. Ngoài ra, thư mục mô hình và "
           "snapshot tri thức được gắn vào container ở chế độ chỉ đọc."),
    p979,
)
set_text(p978,
         "Khóa ký JWT, token xác thực giữa các dịch vụ (SERVICE_TOKEN), mật khẩu cơ sở dữ liệu, khóa truy cập Cloudflare "
         "R2 và khóa HMAC của dịch vụ đối sánh chỉ được cung cấp qua biến môi trường, không ghi trong mã nguồn. Các giá "
         "trị mặc định trong docker-compose.yml chỉ dùng cho môi trường phát triển và được đặt tên rõ là phải thay "
         "trước khi triển khai. Một số cấu hình bắt buộc được kiểm tra ngay khi khởi động: dịch vụ tuyển dụng không "
         "khởi động nếu thiếu thông tin R2, và setup.sh dừng nếu SERVICE_TOKEN hoặc CVMATCH_HMAC_KEY còn trống.")
set_text(p979,
         "Ba tác vụ AI chính là trích xuất CV, đối sánh và chấm câu trả lời; cả ba chạy trên các máy do nhóm triển khai. "
         "Hai dịch vụ bên ngoài chỉ hỗ trợ các bước phụ: Deepgram chuyển âm thanh thành văn bản trước khi câu trả lời "
         "được chấm; Groq hỗ trợ phân loại tên kỹ năng trong bước xây dựng tri thức ngoại tuyến. Bước này sử dụng dữ "
         "liệu kỹ năng, không sử dụng hồ sơ ứng viên.")

tbl2 = find("Bảng 4.2:").getnext()
for first, s in [("Giao diện web", "Giao diện web (frontend/)"),
                 ("Dịch vụ nghiệp vụ", "Dịch vụ nghiệp vụ (backend/*-service)"),
                 ("Thành phần dùng chung", "Thành phần dùng chung (backend/common)"),
                 ("Trích xuất CV", "Trích xuất CV (ai-service/extraction)"),
                 ("Đối sánh CV–JD", "Đối sánh CV–JD (ai-service/matching)"),
                 ("Chấm câu trả lời", "Chấm câu trả lời (ai-service/interview)"),
                 ("Cấu hình triển khai", "Cấu hình triển khai (docker-compose*.yml, infra/)")]:
    cell_set(row_by(tbl2, first).findall(qn("w:tc"))[0], s)

# ------------------------------------------------- 6. 4.4 testing
p1074 = find("Kiểm thử tích hợp xem xét")
set_text(p1074,
         "Kiểm thử tích hợp tự động tập trung vào ranh giới giữa các thành phần: định tuyến và thời gian chờ của cổng "
         "API, lời gọi giữa các dịch vụ, hợp đồng dữ liệu với dịch vụ đối sánh và việc chuyển sự kiện qua outbox. Sự "
         "phối hợp giữa tài khoản, hồ sơ, tin tuyển dụng, đơn ứng tuyển và thông báo được kiểm tra thủ công trên giao "
         "diện trong quá trình phát triển.")

# 4.4.2 (end-to-end scenario) is removed: delete it up to 4.5, drop the lone 4.4.1 heading, fix references
h442, h45 = find("4.4.2 Kịch bản kiểm tra xuyên suốt"), find("4.5 Kết luận chương")
kids = list(body)
for e in kids[kids.index(h442):kids.index(h45)]:
    assert e.tag in (qn("w:p"), qn("w:bookmarkStart"), qn("w:bookmarkEnd")), e.tag
    body.remove(e)
body.remove(find("4.4.1 Các mức kiểm thử"))
set_text(find("4.4 Kiểm thử và kịch bản sử dụng"), "4.4 Kiểm thử hệ thống")
p_ui = find("Giao diện ứng viên hỗ trợ chuẩn bị hồ sơ")
set_text(p_ui, text(p_ui).replace(" Kịch bản kiểm tra liên kết dữ liệu giữa các chức năng được trình bày ở mục 4.4.2.", ""))

DATA = [
    ("api-gateway (JUnit)", "7", "Định tuyến theo đường dẫn, chuyển tiếp SSE, thời gian chờ."),
    ("common (JUnit)", "29", "Hợp đồng JWT, cấu trúc phản hồi và xử lý lỗi, outbox, phân trang."),
    ("identity-service (JUnit)", "58", "Đăng nhập, giới hạn đăng nhập sai, thu hồi phiên, phân quyền RBAC, quản trị người dùng."),
    ("recruitment-service (JUnit)", "146", "CV và mẫu CV, sinh tệp Word/PDF, tin tuyển dụng, đơn ứng tuyển, đồng bộ và gọi đối sánh, lưu trữ R2."),
    ("interview-service (JUnit)", "10", "Vòng đời phiên phỏng vấn, chọn câu hỏi."),
    ("notification-service (JUnit)", "19", "Tiêu thụ sự kiện, lưu thông báo, gửi email, cấu hình kênh."),
    ("Trích xuất CV (pytest)", "464", "Hậu kiểm theo văn bản nguồn, phát hiện đầu ra lặp, chọn cơ chế suy luận, ngân sách token, dữ liệu huấn luyện."),
    ("Đối sánh CV–JD (pytest)", "329", "Tiền xử lý CV và tin, truy hồi, xếp hạng lại, giải thích, xây dựng tri thức, hợp đồng API."),
    ("Chấm câu trả lời (pytest)", "25", "Tính BERTScore, hồi quy theo bảng tiêu chí, giao diện API."),
    ("Giao diện web (tsc, oxlint, Vite)", "–", "Kiểm tra kiểu TypeScript, quy tắc mã nguồn và đóng gói."),
]
tbl3 = make_table(["Mô-đun (công cụ)", "Số ca", "Nội dung kiểm tra chính"], DATA, [3000, 1100, 4971])

after(p1074,
      body_p("Bảng 4.4 tổng hợp các ca kiểm thử tự động theo mô-đun. Với phần máy chủ, số ca là số ca được thực thi "
             "trong lần chạy Maven; với các mô-đun Python, số ca là số hàm kiểm thử, một hàm có thể chạy với nhiều bộ "
             "tham số. Trong lần chạy toàn bộ bộ kiểm thử phía máy chủ ngày 04/12/2026, 267 ca đạt, không có ca lỗi; hai "
             "ca được bỏ qua vì cần kết nối thật tới Cloudflare R2 và dịch vụ đối sánh."),
      cap_tab("Bảng 4.4: Tổng hợp kiểm thử tự động theo mô-đun"),
      tbl3)

# ------------------------------------------------- 7. conclusion
set_text(find("Chương này trình bày cách bố trí môi trường"),
         "Chương này trình bày cách HireLens được cài đặt và triển khai. Máy chủ ứng dụng chạy các dịch vụ nghiệp vụ, "
         "cơ sở dữ liệu và hạ tầng truyền sự kiện bằng Docker Compose; ba dịch vụ AI được tách sang máy GPU và triển khai "
         "bằng một tập lệnh tự động. Mã nguồn được tổ chức thành dự án Maven đa mô-đun, giao diện web và ba dịch vụ AI "
         "đóng gói riêng; các thành phần tích hợp qua HTTP, AMQP và kho tệp theo các ranh giới đã thiết kế ở Chương 2, "
         "và mọi lời gọi tới dịch vụ AI có giới hạn thời gian để phần nghiệp vụ không bị ảnh hưởng khi máy GPU tắt. Các màn hình cho thấy cách ứng viên chuẩn bị hồ sơ "
         "và ứng tuyển, cách nhà tuyển dụng xử lý đơn và cách quản trị viên quản lý hệ thống. Kiểm thử được tổ chức theo "
         "hành vi của từng thành phần và ranh giới tích hợp giữa các thành phần; các kết quả định lượng về AI được diễn giải "
         "theo dữ liệu và điều kiện thực nghiệm ở Chương 3.")

# ------------------------------------------------- 8. drop unused parts (images of other chapters)
xml = body.xml if hasattr(body, "xml") else ""
from lxml import etree
doc_xml = etree.tostring(d.element, encoding="unicode")
for rid, rel in list(d.part.rels.items()):
    if rel.reltype.endswith("/image") and f'"{rid}"' not in doc_xml:
        d.part.drop_rel(rid)
d.core_properties.title = "Chương 4. Cài đặt, triển khai và kiểm thử hệ thống"
d.save(OUT)
print("saved", OUT)
