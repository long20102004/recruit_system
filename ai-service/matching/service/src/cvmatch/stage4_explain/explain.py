"""Bước 4: lời giải thích kết quả match, cho HR (có điểm) và cho ứng viên (không có điểm).

Lời giải thích được dựng từ kết quả đã lưu ở bước 3 (trạng thái tiêu chí, câu bằng chứng, đóng góp feature) theo
mẫu Jinja2 cố định trong `config/templates/`; không dùng mô hình ngôn ngữ, nên cùng dữ liệu luôn ra cùng câu chữ.

Thứ tự đọc:
    load_saved_result.py   đọc kết quả đã lưu, tính lại phần tô màu, lưu đệm lời giải thích
    build_explanation.py   dựng từng dòng tiêu chí (trạng thái, câu trích dẫn, chữ tô màu) và render mẫu
    for_hr.py / for_candidate.py   nội dung riêng cho từng đối tượng
    highlight_words.py     chữ nào trong câu CV được tô màu, chữ nào của JD CV chưa nhắc tới
    safety_checks.py       kiểm tra lời giải thích trước khi trả về (không bịa bằng chứng, không từ nhạy cảm...)
"""

from cvmatch.stage4_explain.for_candidate import build_candidate_analysis
from cvmatch.stage4_explain.for_hr import build_hr_explanation
from cvmatch.stage4_explain.load_saved_result import explain_from_run

__all__ = ["build_hr_explanation", "build_candidate_analysis", "explain_from_run"]
