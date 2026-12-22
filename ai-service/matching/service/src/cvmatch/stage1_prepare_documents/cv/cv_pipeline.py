"""Luồng xử lý MỘT CV, từ JSON thô tới phiếu `CvRecord` (chưa có vector, chưa lưu DB).

Thứ tự các bước (mỗi bước một file `stepNN_*.py` cùng thư mục):

    step01  kiểm tra đầu vào: đổi tên trường về chuẩn, kiểm kiểu dữ liệu, đưa ngày về "YYYY-MM"
    step02  chống trùng: CV giống hệt CV đã có -> dừng; CV mới của cùng người -> phiên bản mới
    step03  ẩn danh: bỏ tên, email, điện thoại, địa chỉ chi tiết
    step04  chuẩn hoá chữ (chữ thường, bỏ ký tự trang trí), phát hiện CV gõ không dấu
    step05  tìm kỹ năng
    step06  đọc thông tin tổng quát: số năm kinh nghiệm, cấp bậc, nhóm nghề, học vấn, ngoại ngữ
    step07  tách mô tả công việc thành từng gạch đầu dòng
    step08  tính sẵn dữ liệu cho tìm kiếm và chấm điểm (kinh nghiệm theo nhóm nghề, bằng chứng kỹ năng...)

Hai bước còn lại chạy theo lô trong `cv_import_service.py`: step09 tính vector (cần GPU, chạy cả lô một lần cho
nhanh) và step10 lưu vào PostgreSQL.

Hàm ở file này không đụng database hay GPU. Việc tra CV trùng đi qua `context.dedup`.
Dừng sớm bằng ngoại lệ: `InvalidCV` (sai định dạng, step01), `DuplicateCV` (trùng, step02).
"""

from __future__ import annotations

from typing import Any

from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord
from cvmatch.stage1_prepare_documents.cv.step01_check_input import check_cv_input
from cvmatch.stage1_prepare_documents.cv.step01_unwrap_input import unwrap_envelope
from cvmatch.stage1_prepare_documents.cv.step02_find_duplicates import find_duplicate_cv
from cvmatch.stage1_prepare_documents.cv.step03_anonymize import anonymize_cv
from cvmatch.stage1_prepare_documents.cv.step04_normalize import normalize_cv
from cvmatch.stage1_prepare_documents.cv.step05_find_skills import find_cv_skills
from cvmatch.stage1_prepare_documents.cv.step06_extract_profile import extract_cv_profile
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import split_cv_bullets
from cvmatch.stage1_prepare_documents.cv.step08_annotate_for_matching import annotate_cv_for_matching

# Bước 7 về dữ liệu có thể chạy trước bước 5, 6, nhưng giữ đúng thứ tự cho dễ đọc: khi cần vị trí gạch đầu dòng,
# bước 5 và 6 tự gọi lại hàm tách gạch của bước 7 (hàm thuần, chạy lại luôn ra cùng kết quả).
STEPS_AFTER_NORMALIZE = (find_cv_skills, extract_cv_profile, split_cv_bullets, annotate_cv_for_matching)


def build_cv_record(raw_input: Any, context: CvContext) -> CvRecord:
    # Bỏ lớp vỏ {message, code, data} của API (nếu có) trước khi kiểm tra và băm: mã băm tính trên CV, không trên vỏ
    raw_input = unwrap_envelope(raw_input)
    record = check_cv_input(raw_input, context)
    record = find_duplicate_cv(record, raw_input, context)
    record = anonymize_cv(record, context)
    record = normalize_cv(record, context)
    for step in STEPS_AFTER_NORMALIZE:
        record = step(record, context)
    return record
