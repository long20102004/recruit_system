# Tasks: 015-synth-cv-gaps

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`

Mọi đường dẫn tính từ `ai-service/extraction/`. `[P]` nghĩa là chạy song song được.

## Phase 1: Setup

- [x] T001 Ghi sha256 của `data/retrain_v7/**`, `data/labels_v7/out/**` và tập test 34 CV (`data/ft_compare/cases_34.jsonl`, `gold_reviewed_unseen*.jsonl`) vào `data/synth_v7c/baseline_sha256.json`.
- [x] T002 Xác minh bộ trích (research R1):
  - chạy `PdfTextDumpRunner` trên 3 PDF thật có trong `labels_v7/inputs`, so với `labels_v7/inputs/<doc>.txt`;
  - chọn chế độ (mặc định hay `legacy`) khớp nhất;
  - ghi kết quả vào `data/synth_v7c/extractor_check.json`.

## Phase 2: US1. Ghép hồ sơ (P1)

- [x] T003 [P] Test `tests/training/test_compose_v7c.py`, dùng fixture hư cấu, không dùng CV thật. Các ca cần có:
  - chỉ dùng doc train;
  - `personal_info` không trùng giá trị thật;
  - mỗi doc dùng ≤4 lần;
  - tái lập theo seed;
  - loại hồ sơ trùng >80% với CV thật;
  - đạt phân bố nhóm mục tiêu.
- [x] T004 Viết `training/synth/compose_v7c.py` theo research R2–R3. Đầu ra: `profiles.jsonl`, kèm `summary.json` (không chứa thông tin cá nhân).

## Phase 3: US2. Render và trích văn bản (P1)

- [x] T005 Thêm 2 bố cục I1 (mục chen giữa) và W1 (xuống dòng) vào `training/synth/render.py`. Phải giữ nguyên HTML của 15 bố cục cũ; chạy lại test synth cũ để chứng minh.
- [x] T006 [P] Test `tests/training/test_extract_v7c.py`:
  - đối chiếu loại giá trị không còn trong văn bản;
  - hồ sơ mất trọn một mục bị loại;
  - status và lý do ghi đúng.
- [x] T007 Viết `training/synth/extract_v7c.py`: render HTML → PDF (LibreOffice), gọi `PdfTextDumpRunner` theo chế độ chọn ở T002, `ground_label`, lọc. Đầu ra: `rendered.jsonl`, kèm `summary.json` có số giá trị bị loại theo trường và bố cục.
- [x] T008 Chạy thật US1 và US2 với `--n 110 --seed 20261205`. Kiểm SC-001, SC-002, SC-003. Claude rà 10 PDF và văn bản mẫu.

  Kết quả chạy: 97 `ok`, 13 `rejected` (11,82%); SC-001..003 đạt.
  Agent hiện tại đã rà ảnh 20 trang của 10 PDF mẫu và kiểm văn bản; danh sách ID
  trong `data/synth_v7c/summary.json` để Claude rà tiếp (không gọi agent khác).
  Toàn bộ 299 test training đạt; hash HTML 15 bố cục cũ ở vi/en không đổi;
  869 file baseline không đổi. Phase 4–5 chưa triển khai.

## Phase 4: US3. Build tập train v7c (P2)

- [ ] T009 [P] Test `tests/training/test_build_dataset_v7c.py`:
  - giới hạn tỷ lệ synth ≤30% (cắt bớt hoặc báo lỗi);
  - dev và test giữ nguyên;
  - không ghi vào `retrain_v7/`;
  - định dạng dòng đúng.
- [ ] T010 Viết `training/build_dataset_v7c.py` theo research R4: real (nhãn có N2-3), aug tạo lại bằng `augment_v7` đã sửa N2-1, synth. Không dùng aug2.
- [ ] T011 Build `data/retrain_v7c/`. Kiểm SC-004 và SC-005, so lại baseline ở T001.

## Phase 5: Polish

- [ ] T012 Cập nhật `docs/note.md` (N2-4) và `docs/ft-improve-plan.md` (nhật ký).
- [ ] T013 Chạy toàn bộ `tests/training`. Kiểm sha256 các tập dữ liệu cũ không đổi.

## Dependencies

T001, T002 → US1 → US2 → US3 → Polish. Trong mỗi phase, viết test trước code.
