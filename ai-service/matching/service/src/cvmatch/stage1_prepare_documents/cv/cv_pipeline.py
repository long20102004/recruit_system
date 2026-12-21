"""Luong A, buoc A1-A9: CV JSON -> CvRecord (chua co vector). Ham thuan: khong DB, khong GPU.

Tra cuu trung (A2) qua `ctx.dedup` (interface); T05 noi Postgres, A10 embedding va A11 ghi.
Dung som: `InvalidCV` (A1), `DuplicateCV` (A2).
"""

from __future__ import annotations

from typing import Any

from cvmatch.stage1_prepare_documents.cv.step01_check_input import step_a01
from cvmatch.stage1_prepare_documents.cv.step01_unwrap_input import unwrap_envelope
from cvmatch.stage1_prepare_documents.cv.step02_find_duplicates import step_a02
from cvmatch.stage1_prepare_documents.cv.step03_anonymize import step_a03
from cvmatch.stage1_prepare_documents.cv.step04_normalize import step_a04
from cvmatch.stage1_prepare_documents.cv.step05_find_skills import step_a05
from cvmatch.stage1_prepare_documents.cv.step06_extract_profile import step_a06
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import step_a07
from cvmatch.stage1_prepare_documents.cv.step08_annotate_for_matching import step_v2
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord

# A7 chay truoc A5/A6 ve mat du lieu khong can, nhung giu dung thu tu thiet ke cho de doc:
# A5 va A6 tu goi lai ham tach gach cua A7 (thuan, tat dinh) khi can vi tri gach.
# step_v2: matching v2 (M02) - span, the, bang chung, thoi luong vai tro
STEPS_AFTER_A04 = (step_a05, step_a06, step_a07, step_v2)


def build_cv_record(raw_input: Any, context: CvContext) -> CvRecord:
    # bo vo ApiResponse {message, code, data} (neu co) truoc A1/A2: hash tinh tren CV, khong tren vo
    raw_input = unwrap_envelope(raw_input)
    record = step_a01(raw_input, context)
    record = step_a02(record, raw_input, context)
    record = step_a03(record, context)
    record = step_a04(record, context)
    for step in STEPS_AFTER_A04:
        record = step(record, context)
    return record
