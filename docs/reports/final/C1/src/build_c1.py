"""Tạo Chương 1 từ bản nguồn; không sửa tài liệu đầu vào."""
from copy import deepcopy
from pathlib import Path
import re

from docx import Document
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "ch1/Chuong1_TongQuan_BaiToan_CongNghe.docx"
doc = Document(SOURCE)
body = doc.element.body


def text(p):
    return "".join(t.text or "" for t in p.iter(qn("w:t")))


def find(prefix):
    hits = [p for p in body if p.tag == qn("w:p") and text(p).startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0]


def set_text(p, value):
    nodes = list(p.iter(qn("w:t")))
    assert nodes, text(p)
    nodes[0].text = value
    nodes[0].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    for node in nodes[1:]:
        node.text = ""


originals = [text(find(prefix)) for prefix in (
    "Như vậy, HireLens không đề xuất mô hình",
    "Trong tên đề tài, BERTScore là phương pháp",
)]
(OUT / "chuyen_sang_MO_DAU.md").write_text(
    "# Các đoạn gốc chuyển sang Mở đầu\n\n" + "\n\n".join(originals) + "\n",
    encoding="utf-8",
)

opening = deepcopy(find("Hệ thống tuyển dụng trực tuyến là môi trường"))
for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
    for element in opening.findall(".//" + qn(tag)):
        element.getparent().remove(element)
set_text(opening, "Chương này trình bày bối cảnh bài toán và cơ sở công nghệ của hệ thống HireLens. "
         "Nội dung bắt đầu bằng tổng quan tuyển dụng trực tuyến, khảo sát các nền tảng và các hướng tiếp cận liên quan. "
         "Tiếp theo, chương xác định các bài toán cần giải quyết và cơ sở lựa chọn phương pháp xử lý nội dung. "
         "Cuối cùng, chương giới thiệu các công nghệ và nền tảng triển khai hệ thống.")
title = find("CHƯƠNG 1. TỔNG QUAN BÀI TOÁN VÀ CÔNG NGHỆ")
title.addnext(opening)

replacements = {
    "Nguồn: Tổng hợp": "Nguồn: Tổng hợp từ các trang chức năng và hướng dẫn của TopCV (https://www.topcv.vn), ITviec (https://itviec.com) và LinkedIn (https://www.linkedin.com). “Không ghi nhận” nghĩa là nguồn đã khảo sát không đề cập chức năng; điều này không khẳng định nền tảng không hỗ trợ chức năng đó.",
    "Freire và de Castro phân loại": "Freire và de Castro phân loại các hệ gợi ý trong tuyển dụng trực tuyến thành các nhóm dựa trên nội dung, lọc cộng tác, dựa trên tri thức và lai [32]. Lọc cộng tác cần lịch sử tương tác giữa người dùng và tin tuyển dụng. Các mô hình học sâu cho bài toán phù hợp giữa người và công việc (person–job fit) học biểu diễn yêu cầu công việc và kinh nghiệm ứng viên từ dữ liệu tuyển dụng. Hai hướng này phụ thuộc vào dữ liệu tương tác hoặc kết quả tuyển dụng mà một hệ thống mới chưa có.",
    "Trong nhóm dựa trên nội dung": "Trong nhóm dựa trên nội dung, BM25 so khớp từ vựng và nhận biết chính xác tên công nghệ, chứng chỉ, nhưng bỏ sót những cách diễn đạt khác [6]. Mô hình mã hóa hai nhánh (bi-encoder) biểu diễn mỗi văn bản bằng một vector, cho phép tính trước vector và so sánh bằng cosine. Mô hình mã hóa chéo (cross-encoder) đưa cả cặp văn bản vào một mô hình để tính điểm, nhưng phải chạy lại cho từng cặp. Do chênh lệch chi phí, các hệ thống tìm kiếm thường dùng tầng truy hồi nhanh để chọn tập kết quả tiềm năng, sau đó mới áp dụng phép so sánh chi tiết.",
    "Như vậy, HireLens không đề xuất mô hình": "Như vậy, HireLens lựa chọn và tích hợp các phương pháp đã có vào quy trình tuyển dụng, không đề xuất mô hình hoặc thuật toán mới.",
    "Trong tên đề tài, BERTScore là phương pháp": "Trong tên đề tài, BERTScore là phương pháp so sánh ngữ nghĩa ở mức token, được dùng làm đặc trưng trong đối sánh CV–JD và chấm câu trả lời ở chế độ ngữ nghĩa. Đồ án không nhằm chứng minh BERTScore tốt hơn các phương pháp khác; chất lượng xếp hạng trên tập CV–JD có nhãn phù hợp độc lập và mức đóng góp riêng của BERTScore chưa được đánh giá.",
    "Spring Boot được sử dụng cho phần nghiệp vụ": "Spring Boot được sử dụng cho phần nghiệp vụ và kiểm soát truy cập; React được sử dụng để xây dựng giao diện. Mỗi dịch vụ nghiệp vụ dùng một cơ sở dữ liệu MySQL riêng, còn dịch vụ đối sánh dùng PostgreSQL với pgvector để lưu vector cùng dữ liệu CV và JD trong một hệ quản trị. RabbitMQ chuyển các sự kiện như thay đổi trạng thái đơn sang dịch vụ thông báo theo cơ chế bất đồng bộ, nên thao tác của người dùng không phải chờ việc gửi thông báo. Các mô-đun AI được viết bằng Python và cung cấp qua FastAPI dưới dạng dịch vụ HTTP, nhờ đó dịch vụ nghiệp vụ Java gọi mô hình mà không phụ thuộc thư viện học máy. Kiến trúc hệ thống được trình bày ở Chương 2; môi trường cài đặt và triển khai được trình bày ở Chương 5.",
    "Trên cơ sở các hướng nghiên cứu liên quan": "Trên cơ sở các hướng nghiên cứu liên quan, chương đã xác định ba bài toán và lựa chọn phương pháp theo yêu cầu của từng bài toán: mô hình sinh có cấu trúc kết hợp hậu kiểm cho trích xuất, đối sánh hai tầng có BERTScore ở bước xếp hạng lại, và chấm điểm theo bộ tiêu chí có hiệu chỉnh bằng hồi quy. Các nhận định về BERTScore chỉ giới hạn trong phạm vi thực nghiệm trình bày ở Chương 3. Chương 2 cụ thể hóa các nội dung này thành yêu cầu và thiết kế hệ thống.",
}
for prefix, value in replacements.items():
    set_text(find(prefix), value)

# Apply to all text nodes, including tables, without remapping already-replaced numbers.
mapping = {3: 1, 14: 2, 4: 3, 5: 4, 6: 5, 7: 6, 19: 7,
           24: 8, 25: 9, 31: 10, 32: 11, 36: 12}
seen = set()
for node in body.iter(qn("w:t")):
    def replace(match):
        old = int(match.group(1))
        assert old in mapping, f"Unmapped citation [{old}]"
        seen.add(old)
        return f"[{mapping[old]}]"
    node.text = re.sub(r"\[(\d+)\]", replace, node.text or "")
assert {3, 14, 4, 5, 6, 19, 24, 25, 31, 32, 36} <= seen, seen

# Bảng 1.1: HireLens also supports a cover letter when applying (frontend ApplyModal.tsx coverLetter)
hits = [t for t in body.iter(qn("w:t")) if t.text == "Chọn một trong các CV đã lưu."]
assert len(hits) == 1, len(hits)
hits[0].text = "Chọn một trong các CV đã lưu; bổ sung thư giới thiệu."
doc.save(OUT / "Chuong1_TongQuan.docx")
print("Đã tạo", OUT / "Chuong1_TongQuan.docx")
