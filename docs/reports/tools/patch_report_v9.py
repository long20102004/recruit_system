"""Tạo report_v9.docx từ report.docx: thay số liệu, quá trình dữ liệu và huấn luyện của mô-đun trích xuất bằng v9.

    python3 docs/reports/tools/patch_report_v9.py
Không ghi đè report.docx. Số liệu lấy từ evidence/ft-compare-v9/{results,chart_data}.json (xem docs/reports/figures/src/chart_data_v9.py).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from docx_edit import Doc  # noqa: E402

REP = HERE.parent
ROOT = REP.parents[1]
R = json.loads((ROOT / "evidence/ft-compare-v9/results.json").read_text())
V = R["variants"]
d = Doc(str(REP / "report.docx"))


def f3(x):
    return f"{x:.3f}".replace(".", ",")


def sgn(x):
    return ("+" if x > 0.0005 else "−" if x < -0.0005 else "") + f3(abs(x) if abs(x) >= 0.0005 else 0.0)


def num(x):  # có dấu − cho số âm, dùng trong KTC
    return ("−" if x < -0.0005 else "") + f3(abs(x) if abs(x) >= 0.0005 else 0.0)


def ci(c):
    return f"[{num(c[0])}; {num(c[1])}]"


# ------------------------------------------------------------------ tóm tắt đầu báo cáo, chương 1
d.sub(534, "chuẩn bị dữ liệu huấn luyện từ CV thật, mẫu tăng cường và CV tổng hợp; chuẩn bị 50 CV thật để đánh giá",
      "chuẩn bị dữ liệu huấn luyện từ CV thật; chuẩn bị 60 CV thật để đánh giá")

# ------------------------------------------------------------------ danh mục hình/bảng và mục lục
d.sub(134, "trên 50 CV", "trên 60 CV")
d.sub(223, "325 mẫu tinh chỉnh", "479 mẫu tinh chỉnh")
d.sub(223, "Nguồn dữ liệu và độ dài", "Thành phần và độ dài")
d.sub(228, "trên 50 CV", "trên 60 CV")
d.sub(279, "50 CV của D4", "50 CV của tập chọn mô hình nền")
d.sub(282, "trên 50 CV", "trên 60 CV")
d.sub(283, "trên 50 CV", "trên 60 CV")
d.sub(284, "trên 50 CV, RTX 3090 và llama.cpp", "trên 60 CV, RTX 3090 và Unsloth")

# ------------------------------------------------------------------ 3.2.1 phương pháp
d.sub(1099, "trên 50 CV thật theo F1", "trên 60 CV thật theo F1")

# ------------------------------------------------------------------ 3.2.2 yêu cầu dữ liệu
d.sub(1104, "(755 token)", "(750 token)")
d.sub(1108, "Số mẫu không đặt thành mục tiêu cố định vì số CV thật gán nhãn được có hạn; nhóm bổ sung mẫu tăng cường và CV tổng hợp để nhắm vào các tình huống khó.",
      "Số mẫu không đặt thành mục tiêu cố định. Lần tinh chỉnh này chỉ dùng CV thật, không dùng mẫu tăng cường hay CV tổng hợp.")
t = d.tbl_after(1109)
cells = {
    (1, 2): "569 CV thật; lời nhắc của 569/569 mẫu trùng với lời nhắc do dịch vụ dựng",
    (2, 2): "569/569 mẫu của tập huấn luyện, tập theo dõi và tập đánh giá đạt",
    (3, 1): "Loại bản trùng người (cùng email, số điện thoại, GitHub hoặc nội dung) trước khi chia; mỗi CV chỉ nằm trong một tập",
    (3, 2): "582 CV sau làm sạch chia thành 479 / 30 / 60; đã loại 14 CV trùng người; không có email, số điện thoại hay GitHub xuất hiện ở hai tập",
    (4, 1): "Chỉ chọn CV có nhãn chất lượng tốt vào tập đánh giá; người đối chiếu nhãn với PDF gốc",
    (4, 2): "60 CV; nhãn được sửa ở 8 CV",
    (5, 1): "Tập huấn luyện giữ cả CV scan có lỗi nhận dạng chữ và CV bị mất phần đầu",
    (5, 2): "121 CV scan; 143 CV nhiễu chữ và 67 CV bị cắt (theo phân loại của người gán nhãn)",
    (6, 2): "Mẫu huấn luyện dài nhất 6.122 token, thấp hơn giới hạn 6.144",
}
for (r, c), v in cells.items():
    d.set_cell(t, r, c, v)

# ------------------------------------------------------------------ 3.2.3 xây dựng dữ liệu
d.set_para(1132, "Tập huấn luyện dùng để tinh chỉnh mô hình Qwen3-1.7B cho nhiệm vụ trích xuất thông tin từ CV. Mỗi mẫu gồm văn bản CV và một bản JSON chứa thông tin cần trích xuất, như học vấn hoặc kinh nghiệm làm việc. Nguồn dữ liệu gồm 693 CV thật dạng PDF: 210 CV thu thập ở giai đoạn trước và 483 CV IT mẫu hiện đại thu thập thêm [MISSING: nguồn thu thập, điều kiện sử dụng và cách ẩn danh của 483 CV mới, do tác giả bổ sung], với văn bản đầu vào lấy bằng chính bộ đọc PDF của hệ thống. Sau khi lọc theo số trang và mẫu thiết kế còn 667 CV, rồi loại 14 CV trùng người và 71 CV ngoài ngành IT hoặc không đọc được, 582 CV còn lại. Sau khi bỏ thêm 7 CV có nhãn không dùng được và 6 CV dài hơn giới hạn huấn luyện, 569 CV được chia thành 479 CV huấn luyện, 30 CV theo dõi quá trình học và 60 CV đánh giá. Mỗi CV là một người, nên CV của cùng một người chỉ nằm trong một tập.", "Nguồn dữ liệu")
d.set_para(1134, "Quy trình xây dựng dữ liệu gồm sáu bước (Hình 3.4). Các CV thu thập được gộp và lọc theo số trang và mẫu thiết kế, sau đó loại CV trùng người, CV ngoài ngành IT và CV có văn bản không đọc được. Văn bản của các CV còn lại được lấy bằng bộ đọc PDF của hệ thống để dữ liệu huấn luyện có cùng dạng đầu vào với lúc vận hành. Nhãn JSON theo lược đồ quy ước được gán bằng hai mô hình ngôn ngữ lớn (gpt-6.3-astra cho 261 CV và gemini-4-hydrogen-high cho 308 CV trong 569 CV được dùng) theo cùng bản hướng dẫn gán nhãn, rồi kiểm tra tự động về lược đồ và độ bám nguyên văn. Các CV được chia thành ba tập theo ngôn ngữ, số trang và dạng PDF. Cuối cùng, một thành viên của nhóm đối chiếu nhãn của 60 CV đánh giá với PDF gốc.", "Quy trình xây dựng")
d.set_para(1137, "Tập huấn luyện có 479 mẫu, toàn bộ là CV thật; lần này không dùng mẫu tăng cường hay CV tổng hợp. Có 149 CV từ bộ CV cũ và 330 CV từ bộ CV mới; 301 CV tiếng Anh và 178 CV tiếng Việt; 358 PDF có lớp chữ gốc và 121 PDF scan đã nhận dạng chữ; theo số trang có 147 CV một trang, 149 CV hai trang và 183 CV từ ba trang trở lên. Theo phân loại chất lượng văn bản do người gán nhãn ghi, 269 CV đạt, 143 CV nhiễu chữ và 67 CV bị cắt mất phần đầu. Hình 3.5", "Hình 3.5")
d.set_para(1138, "Hình 3.5 trình bày thành phần và độ dài của tập huấn luyện. Tập theo dõi và tập đánh giá chỉ gồm CV có văn bản đọc được và nhãn chất lượng tốt; hai tập này không dùng để tạo mẫu nào cho tập huấn luyện.", "CV thật chiếm")
d.sub(1140, "Nguồn dữ liệu và độ dài của 325 mẫu tinh chỉnh", "Thành phần và độ dài của 479 mẫu tinh chỉnh")
d.set_para(1141, "Tập đánh giá gồm 60 CV thật, được chọn có phân tầng theo ngôn ngữ, số trang và dạng PDF từ những CV có nhãn chất lượng tốt. Vì vậy tập này thiên về CV có văn bản sạch: chỉ 2 CV scan (3,3%), so với 121 CV scan (25,3%) ở tập huấn luyện, và điểm đo có thể cao hơn trên CV gặp trong thực tế. Tập theo dõi gồm 30 CV chọn theo cách tương tự.", "Tập đánh giá")
d.set_para(1142, "Nhãn đối chiếu là thông tin dùng làm đáp án khi chấm kết quả trích xuất. Nhãn của tập đánh giá theo cùng quy ước với dữ liệu tinh chỉnh và được mô hình ngôn ngữ lớn gán trước (23 CV bởi gpt-6.3-astra, 37 CV bởi gemini-4-hydrogen-high). Một thành viên của nhóm sau đó đối chiếu toàn bộ 60 CV với tệp PDF gốc và sửa nhãn ở 8 CV (4 chỗ ở kinh nghiệm, 2 ở dự án, 1 ở kỹ năng, 1 ở mục tiêu nghề nghiệp). Người đối chiếu cũng đánh dấu 3 CV có lớp chữ của PDF bị lỗi; các CV này vẫn được giữ trong tập đánh giá. Giao diện dùng để đối chiếu không hiển thị dự đoán của hai mô hình. Việc này chỉ do một người thực hiện trên nhãn có sẵn, nên F1 phản ánh mức khớp với bộ nhãn đã đối chiếu này. Nhãn của tập huấn luyện và tập theo dõi chưa được người đối chiếu; chúng được kiểm tra tự động và sửa theo một lượt rà soát các lỗi phổ biến.", "Nhãn đối chiếu")
d.set_para(1144, "Bảng 3.3 đặt ba tập dữ liệu cạnh nhau theo nguồn, nhãn, vai trò và độ dài văn bản. Nhãn của tập đánh giá là nhãn đã được người đối chiếu, còn tập huấn luyện và tập theo dõi giữ nhãn gán trước theo cùng quy ước.", "Bảng 3.3")
t = d.tbl_after(1145)
rows33 = {1: ["Huấn luyện", "479", "CV thật: 149 CV cũ, 330 CV mới; 301 tiếng Anh, 178 tiếng Việt", "Gán trước theo lược đồ quy ước, chưa đối chiếu thủ công", "Huấn luyện", "3.715"],
          2: ["Theo dõi", "30", "CV thật: 11 CV cũ, 19 CV mới; 22 tiếng Anh, 8 tiếng Việt", "Gán trước theo cùng quy ước, chưa đối chiếu thủ công", "Chọn checkpoint", "3.510"],
          3: ["Đánh giá", "60", "CV thật: 11 CV cũ, 49 CV mới; 39 tiếng Anh, 21 tiếng Việt", "Gán trước, người đối chiếu và sửa ở 8 CV", "Đánh giá", "3.896"]}
for r, vals in rows33.items():
    for c, v in enumerate(vals):
        d.set_cell(t, r, c, v)
d.del_rows(t, [4, 5])
d.set_para(1182, "Hình 3.6 so sánh số mục trung bình mỗi CV và tỉ lệ CV không có mục ở từng trường. Các trường nhiều mục có phân bố gần nhau giữa các tập: kỹ năng từ 15,8 đến 16,5 mục mỗi CV và kinh nghiệm từ 2,9 đến 3,0 mục. Tập huấn luyện vì vậy không lệch rõ so với tập đánh giá ở hai trường này. Các trường chứng chỉ, giải thưởng và ngoại ngữ thưa ở mọi tập: trong tập đánh giá, 58% CV không có chứng chỉ, 90% không có giải thưởng và 42% không có ngoại ngữ; tập theo dõi còn thưa hơn (73% không có chứng chỉ, 90% không có giải thưởng). F1 ở những trường này vì vậy dựa trên ít mục và dao động lớn, khớp với nhận xét về KTC ở Bảng 3.8.", "Hình 3.6")
d.set_para(1185, "Về dạng PDF và ngôn ngữ, tập huấn luyện có 25,3% CV scan đã nhận dạng chữ (121 trên 479), còn tập đánh giá chỉ có 3,3% (2 trên 60) và tập theo dõi có 1 CV scan trên 30. Tiếng Việt chiếm 37,2% tập huấn luyện, 26,7% tập theo dõi và 35,0% tập đánh giá. Tập huấn luyện vì vậy có nhiều CV nhiễu chữ hơn hai tập còn lại, và điểm trên tập đánh giá chưa đo được khả năng chịu lỗi nhận dạng chữ của mô hình.", "CV tổng hợp có nhiều")
d.set_para(1187, "Trước khi huấn luyện, bộ dữ liệu được kiểm tra ba mặt: định dạng, độ dài và mức bao phủ. Về định dạng, cả 569 mẫu của ba tập có đầu ra là JSON hợp lệ với cùng thứ tự khóa, và lời nhắc của từng mẫu trùng với lời nhắc do dịch vụ dựng từ cùng văn bản CV.", "Trước khi huấn luyện")
d.set_para(1188, "Về độ dài, Bảng 3.4 thống kê số token theo bộ đếm của Qwen3. Tập huấn luyện có 479 mẫu với tổng 1.311.465 token, trung bình 2.738 token mỗi mẫu; mẫu ngắn nhất có 1.263 token và dài nhất có 6.122 token, thấp hơn giới hạn 6.144. Sáu CV dài hơn giới hạn đã bị loại khỏi tập huấn luyện và tập theo dõi. Lời nhắc cố định chiếm 750 token, văn bản CV trung bình 1.031 token và JSON đầu ra trung bình 939 token, tức khoảng 34,3% số token của mẫu; phần còn lại là các token đánh dấu vai trò trong khuôn mẫu hội thoại. Phần JSON là phần được tính hàm mất mát (mục 3.2.5).", "Về độ dài")
t = d.tbl_after(1189)
rows34 = [["Huấn luyện (lời nhắc, CV và JSON)", "479", "1.311.465", "2.738", "1.263", "6.122"],
          ["    CV cũ", "149", "341.692", "2.293", "1.307", "5.199"],
          ["    CV mới", "330", "969.773", "2.939", "1.263", "6.122"],
          ["Theo dõi (lời nhắc, CV và JSON)", "30", "75.564", "2.519", "1.389", "4.341"],
          ["Đánh giá (lời nhắc, CV và JSON)", "60", "164.990", "2.750", "1.320", "6.253"],
          ["Văn bản CV, tập huấn luyện", "479", "494.012", "1.031", "285", "3.132"],
          ["JSON đầu ra, tập huấn luyện", "479", "449.581", "939", "197", "2.582"],
          ["Văn bản CV, tập đánh giá", "60", "63.486", "1.058", "279", "3.005"]]
for r, vals in enumerate(rows34, start=1):
    for c, v in enumerate(vals):
        d.set_cell(t, r, c, v)
d.set_para(1244, "Về mức bao phủ, tập huấn luyện gồm 358 PDF có lớp chữ gốc và 121 PDF scan, với 143 CV nhiễu chữ và 67 CV bị cắt theo phân loại của người gán nhãn. Tập đánh giá gồm 60 CV thật không được dùng để huấn luyện. Văn bản CV của tập đánh giá có độ dài gần với tập huấn luyện (trung bình 1.058 so với 1.031 token).", "Về mức bao phủ")

# ------------------------------------------------------------------ 3.2.4 (giữ Bảng 3.5, chỉ đổi tên tập)
d.sub(1247, "trên cùng 50 CV của D4 (Bảng 3.5)", "trên cùng 50 CV của tập chọn mô hình nền (Bảng 3.5), là bộ CV đánh giá dùng trước khi xây dựng dữ liệu v9")
d.sub(1248, "50 CV của D4", "50 CV của tập chọn mô hình nền")
d.sub(1330, "tăng từ 0,612 lên 0,795, Bảng 3.8", "tăng từ 0,558 lên 0,852, Bảng 3.8")
d.sub(1330, "Phép đo này dùng llama-server trực tiếp, trong khi Bảng 3.8 dùng bộ sinh của hệ thống; vì vậy F1 trước hậu kiểm của Qwen3-1.7B nền ở đây là 0,635 chứ không phải 0,612.",
      "Phép đo này dùng llama-server trực tiếp trên 50 CV của tập chọn mô hình nền, trong khi Bảng 3.8 dùng 60 CV của tập đánh giá và bộ sinh của thư viện Transformers; vì vậy F1 trước hậu kiểm của Qwen3-1.7B nền ở đây là 0,635 chứ không phải 0,558.")

# ------------------------------------------------------------------ 3.2.5 huấn luyện
t = d.tbl_after(1344)
d.set_cell(t, 6, 1, "3 epoch (180 bước); chọn checkpoint ở bước 180 theo F1 trên 30 CV theo dõi")
d.set_cell(t, 12, 1, "1 GPU RTX 3090 24 GB; VRAM đỉnh 12,85 GB")
d.set_cell(t, 13, 1, "553 giây (khoảng 9,2 phút); mất mát huấn luyện trung bình 0,045")
d.set_cell(t, 14, 1, "torch 2.14.1, transformers 5.18.0, trl 1.19.0, unsloth 2026.12.8, peft 0.22.0")
d.sub(1379, "Tập theo dõi 15 CV", "Tập theo dõi 30 CV")
d.sub(1380, "ab3cea6a", "c6d41111")
d.set_para(1382, "Mất mát huấn luyện được ghi mỗi 5 bước và mất mát trên tập theo dõi được đo mỗi 10 bước (Hình 3.9). Mất mát huấn luyện giảm từ 0,270 ở bước 5 xuống 0,017 ở bước 180. Mất mát trên 30 CV theo dõi giảm từ 0,306 ở bước 0 xuống 0,0386 ở bước 120, rồi đi ngang quanh 0,039 đến bước 180. Độ lớn gradient giảm từ 0,94 xuống khoảng 0,07 và không có đột biến lớn. Huấn luyện kéo dài 553 giây (khoảng 9,2 phút) trên một GPU RTX 3090 24 GB với VRAM đỉnh 12,85 GB.", "Mất mát huấn luyện được ghi")
d.set_para(1385, "Bảng 3.7 liệt kê ba checkpoint ứng viên ở cuối mỗi epoch. Checkpoint có mất mát thấp nhất (bước 120) không phải checkpoint trích xuất tốt nhất: F1 trung bình theo trường trên tập theo dõi là 0,766, so với 0,797 ở bước 180. Vì vậy nhóm chọn checkpoint theo F1 thay vì theo mất mát. Mất mát trên tập theo dõi gần như không đổi sau bước 120 trong khi mất mát huấn luyện vẫn giảm; tập theo dõi chỉ có 30 CV và nhãn chưa được người đối chiếu, nên chênh lệch giữa các checkpoint chưa đủ để kết luận.", "Bảng 3.7")
t = d.tbl_after(1386)
for r, vals in {2: ["60", "1", "0,0460", "0,632"], 3: ["120", "2", "0,0386", "0,766"], 4: ["180 (được chọn)", "3", "0,0394", "0,797"]}.items():
    for c, v in enumerate(vals):
        d.set_cell(t, r, c, v)
d.del_rows(t, [1])

# ------------------------------------------------------------------ 3.2.6 cách đánh giá và Bảng 3.8
d.set_para(1408, "Thử nghiệm so sánh Qwen3-1.7B nền với mô hình sau tinh chỉnh trên 60 CV của tập đánh giá. Hai mô hình dùng cùng văn bản đầu vào và cùng lời nhắc đã dùng khi huấn luyện, không kèm ví dụ mẫu. Cả hai được nạp ở dạng lượng tử hóa 4 bit bằng Unsloth, giải mã tham lam, ngân sách 2.048 token đầu ra và bộ phân tích JSON; mỗi lượt sinh bốn CV. Phép đo không dùng cơ chế chặn lặp và khôi phục JSON của dịch vụ, nên đầu ra không phân tích được tính là không hợp lệ. Khoảng tin cậy (KTC) 95% của chênh lệch được tính bằng bootstrap ghép cặp 2.000 lần theo CV.", "Thử nghiệm so sánh")
d.sub(1412, "Phép so sánh trên D4", "Phép so sánh trên tập đánh giá")
t = d.tbl_after(1413)
keys38 = ["experience.company F1", "experience.job_title F1", "education.school F1", "personal_projects.name F1", "skills F1", "skills_canonical F1",
          "certificates F1", "honours F1", "languages F1", "F1 trung bình (macro)", "full_name Acc", "email Acc", "phone Acc", "github_url Acc"]
A = V["A"]
for r, k in enumerate(keys38, start=1):
    b, v9, df, c = A["values"]["base"][k], A["values"]["v9"][k], A["diff"][k], A["ci95"][k]
    for col, txt in ((1, f3(b)), (2, f3(v9)), (3, sgn(df)), (4, ci(c))):
        d.set_cell(t, r, col, txt)
d.set_para(1489, "Bảng 3.8 so sánh đầu ra trực tiếp của hai mô hình trên 60 CV của tập đánh giá, trước khi hậu kiểm. Mô hình nền sinh JSON hợp lệ cho 50 trên 60 CV (83,3%), còn mô hình sau tinh chỉnh cho cả 60 CV. F1 trung bình theo trường tăng từ 0,558 lên 0,852 và KTC của chênh lệch không chứa 0. Mức tăng ở cả tám trường danh sách và F1 kỹ năng theo mã KB đều có KTC không chứa 0. Trong đó, F1 giải thưởng tăng từ 0,000 lên 0,780, F1 dự án từ 0,550 lên 0,859 và F1 kỹ năng từ 0,575 lên 0,833.", "Bảng 3.8")
d.set_para(1490, "Chứng chỉ là trường có F1 thấp nhất của mô hình sau tinh chỉnh, đạt 0,588 so với 0,231 của mô hình nền; trường này có ít mục nên KTC của chênh lệch còn rộng. Trường học và chức danh tăng nhưng mức tăng của chức danh nhỏ vì F1 của mô hình nền đã cao (0,924). Với các trường đơn, họ tên tăng từ 0,833 lên 0,983, điện thoại và GitHub đều đạt 1,000 ở cả hai mô hình, còn email giảm từ 1,000 xuống 0,909; chênh lệch này có KTC chứa 0 và chỉ dựa trên một số ít CV có email.", "Chứng chỉ là trường")

# ------------------------------------------------------------------ 3.2.7 Bảng 3.9
d.sub(1491, "trên 50 CV", "trên 60 CV")
t = d.tbl_after(1493)
B = V["B"]
rows39 = [("F1 trung bình (macro)", "A"), ("F1 trung bình (macro)", "B"), ("hallucination_rate", "A"), ("hallucination_rate", "B")]
for r, (k, var) in enumerate(rows39, start=1):
    X = V[var]
    for col, txt in ((1, f3(X["values"]["base"][k])), (2, f3(X["values"]["v9"][k])), (3, sgn(X["diff"][k])), (4, ci(X["ci95"][k]))):
        d.set_cell(t, r, col, txt)
d.set_para(1519, "Hậu kiểm loại hết giá trị ngoài nguồn: tỷ lệ còn 0,000 ở cả hai mô hình. Chênh lệch F1 giữa hai mô hình thu hẹp từ 0,295 xuống 0,276 nhưng KTC vẫn không chứa 0. Một giá trị vẫn có thể được gán sai trường dù xuất hiện trong CV. Chẳng hạn, tên công ty có trong văn bản nhưng bị gắn nhầm với mục kinh nghiệm khác.", "Hậu kiểm")
d.set_para(1521, "Hình 3.10 đặt F1 theo trường trước và sau hậu kiểm cạnh nhau. Sau hậu kiểm, kỹ năng, kỹ năng theo mã KB, chứng chỉ, giải thưởng và ngoại ngữ vẫn giữ mức cải thiện có KTC không chứa 0. Công ty tăng từ 0,753 lên 0,910 và trường học từ 0,775 lên 0,934, cả hai có KTC không chứa 0. Không trường nào của mô hình sau tinh chỉnh thấp hơn mô hình nền ở hai trường danh sách. Hậu kiểm nâng F1 ngoại ngữ của mô hình nền (0,667 lên 0,759) nhiều hơn so với mô hình sau tinh chỉnh (không đổi ở 0,923).", "Hình 3.10")
d.sub(1523, "trên 50 CV", "trên 60 CV")
d.set_para(1524, "Sau hậu kiểm, mô hình sau tinh chỉnh có 43 CV đạt F1 từ 0,8 trở lên, so với 11 của mô hình nền. Số CV có F1 dưới 0,5 là 2 ở mô hình sau tinh chỉnh và 16 ở mô hình nền. Trung bình F1 theo CV là 0,854, so với 0,560 của mô hình nền.", "Sau hậu kiểm")
d.sub(1525, "Kiểm tra với cùng lời nhắc", "Lời nhắc và đầu ra không hợp lệ")
d.set_para(1526, "Khác với giai đoạn trước, ở lần đo này cả hai mô hình đều dùng lời nhắc đã dùng khi huấn luyện, nên chênh lệch F1 không đến từ khác biệt về lời nhắc. Đổi lại, phép đo không có cơ chế chặn lặp và khôi phục JSON của dịch vụ, nên 10 trên 60 đầu ra của mô hình nền không phân tích được thành JSON (16,7%), trong khi mô hình sau tinh chỉnh không có trường hợp nào. Điều này làm chênh lệch lớn hơn so với khi chạy trong dịch vụ đầy đủ, nên kết quả chủ yếu xác nhận chiều cải thiện.", "Trong phép đo chính")

# ------------------------------------------------------------------ Bảng 3.10 và 3.2.8
d.sub(1528, "trên 50 CV, RTX 3090 và llama.cpp", "trên 60 CV, RTX 3090 và Unsloth")
t = d.tbl_after(1528)
rows310 = [("Thời gian trung bình (s/CV)", "7,65", "6,70"), ("Trung vị (s)", "6,10", "5,11"), ("Phân vị 95 (s)", "14,20", "15,92"),
           ("Số token đầu ra trung bình", "1.081", "926"), ("Số CV chạm giới hạn 2.048 token", "4", "2")]
for r, vals in enumerate(rows310, start=1):
    for c, v in enumerate(vals):
        d.set_cell(t, r, c, v)
d.set_para(1547, "Trong cấu hình đo, mô hình chạy trên một GPU RTX 3090 và bốn CV được sinh cùng lúc; thời gian mỗi CV là thời gian của lô chia đều, nên không so sánh trực tiếp với số đo bằng llama.cpp. Mô hình sau tinh chỉnh có thời gian trung bình 6,70 giây/CV, thấp hơn mức 7,65 giây/CV của mô hình nền, và sinh ít token hơn (926 so với 1.081). Phân vị 95 tăng nhẹ từ 14,20 lên 15,92 giây. Mô hình sau tinh chỉnh có 2 CV chạm giới hạn 2.048 token, còn mô hình nền có 4 CV và thêm 10 đầu ra không phân tích được thành JSON. Khi triển khai, cần theo dõi riêng các đầu ra bị cắt hoặc lặp và trường chứng chỉ, vì F1 của trường này còn thấp. Thời gian khi phục vụ bằng llama.cpp trên 60 CV chưa được đo ở lần huấn luyện này.", "Trong cấu hình đo")
d.sub(1553, "Phép đo ở Bảng 3.10 không bật prompt-lookup và dùng cùng cấu hình phục vụ cho cả hai mô hình.",
      "Phép đo ở Bảng 3.10 chạy bằng Unsloth chứ không phải llama.cpp, nên chưa phản ánh thời gian khi phục vụ.")

# ------------------------------------------------------------------ tóm tắt mô-đun, kết luận (chỉ đổi số liệu)
d.set_para(1559, "Mô-đun trích xuất dùng Qwen3-1.7B tinh chỉnh bằng QLoRA trên 479 CV thật. Trên 60 CV thật của tập đánh giá, F1 trung bình theo trường tăng từ 0,558 lên 0,852 trước hậu kiểm và từ 0,572 lên 0,848 sau hậu kiểm. Mức tăng ở kỹ năng, chứng chỉ, giải thưởng và ngoại ngữ có KTC không chứa 0 ở cả hai lượt đo. Hậu kiểm theo văn bản nguồn đưa tỉ lệ thông tin ngoài nguồn xuống 0,000 ở cả hai mô hình, nên chênh lệch F1 thu hẹp từ 0,295 xuống 0,276. Mô hình sau tinh chỉnh có thời gian xử lý thấp hơn (6,70 so với 7,65 giây mỗi CV trong phép đo bằng Unsloth) và 2 CV chạm giới hạn token, và F1 của chứng chỉ còn thấp (0,588). Tập đánh giá thiên về CV có văn bản sạch nên điểm đo có thể cao hơn trên CV gặp trong thực tế.", "Mô-đun trích xuất")
d.set_para(1788, "Mô hình sau tinh chỉnh tăng F1 trung bình theo trường trên 60 CV, từ 0,558 lên 0,852 trước hậu kiểm và từ 0,572 lên 0,848 sau hậu kiểm; KTC của hai chênh lệch không chứa 0.", "Mô hình sau tinh chỉnh")
d.set_para(1789, "F1 chứng chỉ còn thấp (0,588). Tập đánh giá chỉ có 60 CV và thiên về CV có văn bản sạch.", "F1 chứng chỉ")
d.set_para(1801, "Phép so sánh mô hình sau tinh chỉnh với mô hình nền chỉ dựa trên 60 CV, với nhãn do một người đối chiếu. Mức đồng thuận giữa nhiều người gán nhãn chưa được đo, nên mức tuyệt đối của F1 cần được kiểm tra lại khi có thêm người gán nhãn. Nhãn của tập huấn luyện và tập theo dõi do mô hình ngôn ngữ lớn gán và chưa được người đối chiếu.", "Phép so sánh")
d.set_para(1802, "Tập đánh giá nhỏ (60 CV) và thiên về CV có văn bản sạch, nên các trường ít mục như chứng chỉ, giải thưởng có độ dao động lớn.", "Tập D4")
d.set_para(2081, "Đối với trích xuất CV, mô hình Qwen3-1.7B được tinh chỉnh bằng QLoRA trên 479 CV thật, rồi kết hợp hậu kiểm theo văn bản nguồn. Trên 60 CV thật dùng để đánh giá, F1 trung bình theo trường sau hậu kiểm đạt 0,848 ở mô hình tinh chỉnh và 0,572 ở mô hình nền; trước hậu kiểm là 0,852 và 0,558. So sánh này sử dụng cùng bước hậu kiểm và phản ánh mức tổng hợp theo trường; lợi ích không đồng đều giữa các loại thông tin hoặc giữa từng CV.", "Đối với trích xuất CV")
d.set_para(2086, "Đánh giá trích xuất chỉ dùng 60 CV nên khoảng tin cậy còn rộng. Tập này thiên về CV có văn bản sạch và nhãn chỉ do một người đối chiếu. Phép đo bắt đầu từ văn bản đã trích nên chưa bao quát sai sót do đọc bố cục tệp. Mô hình tinh chỉnh có 2 CV chạm giới hạn token trên 60 CV, và F1 chứng chỉ chỉ đạt 0,588.", "Đánh giá trích xuất")
d.set_para(3291, "[MISSING: ví dụ F.2 và F.3 trước đây là một CV của tập đánh giá cũ và đầu ra của mô hình v8; cần chọn một CV của tập đánh giá 60 CV, ẩn danh thông tin cá nhân rồi thay bằng đầu ra của mô hình v9 trong evidence/ft-compare-v9]", "Đoạn mã F.2")


# ------------------------------------------------------------------ chú thích còn sót và Hình 3.3
d.sub(1413, "trên 50 CV", "trên 60 CV")
d.sub(1493, "trên 50 CV", "trên 60 CV")
d.sub(1103, "Hình 3.3 minh họa một mẫu tổng hợp với danh tính hư cấu.", "Hình 3.3 minh họa cấu trúc một mẫu bằng một CV minh họa có danh tính hư cấu.")
d.sub(1107, "(CV tổng hợp, danh tính hư cấu)", "(CV minh họa, danh tính hư cấu)")
d.sub(221, "(CV tổng hợp, danh tính hư cấu)", "(CV minh họa, danh tính hư cấu)")

# ------------------------------------------------------------------ hình
for name, fig in (("image28.png", "EX-13"), ("image29.png", "EX-14"), ("image30.png", "EX-12"), ("image31.png", "EX-1"), ("image32.png", "EX-10"), ("image35.png", "EX-9"), ("image36.png", "EX-4")):
    d.replace_media(name, (REP / f"figures/{fig}-v9.png").read_bytes())

out = REP / "report_v9.docx"
d.save(str(out))
print("đã ghi", out)
