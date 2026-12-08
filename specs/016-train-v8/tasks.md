# Tasks: 016-train-v8

Mọi đường dẫn tính từ `ai-service/extraction/`. Công cụ tái dùng từ spec 015: `compose_v7c`, `extract_v7c`, `render.py` (I1, W1), `augment_v7` đã sửa N2-1.

**Hạ tầng**:

- Dữ liệu chuẩn bị ở máy local.
- **Train trên Google Colab**: notebook mới, chép từ `training/retrain_v7_colab.ipynb`. Dùng Unsloth, LoRA Qwen3-1.7B 4-bit. Checkpoint lưu trên Drive để chạy tiếp khi bị ngắt. Chọn checkpoint theo F1 trên tập dev. Xuất GGUF Q4_K_M.
- **Chấm base và v8 ở máy local trên CPU, cùng phần cứng** (llama.cpp, `eval.run_models --n-gpu-layers 0`). Khoảng 1 phút mỗi CV, nên mỗi mô hình mất khoảng 50 phút cho 50 CV.

## Phase 1: Chia lại dữ liệu (US1)

- [x] T001 Viết `training/split_v8.py` và test. Script chấm điểm chất lượng cho 181 CV, gồm 3 thành phần (văn bản, nhãn, format), có công thức minh bạch và ghi điểm từng CV. Sau đó chọn top 50 theo người, thay CV dev nếu cần (seed `20261206`). Đầu ra `data/retrain_v8/split.json` và `quality_scores.json`.
- [x] T002 Tạo gold test 50 theo một quy ước v7:
  - 34 CV cũ lấy nhãn `gold_reviewed_unseen_v7conv`;
  - các CV còn lại lấy nhãn `labels_v7/out`;
  - đầu ra `data/retrain_v8/test50/{cases.jsonl,gold.jsonl}` và `review/README.md` liệt kê 50 doc kèm đường dẫn PDF.
  - **Điểm dừng: người dùng rà nhãn 50 CV rồi mới khóa sha256.**

## Phase 2: CV tổng hợp v8 (US2)

- [x] T003 Chỉnh `compose_v7c`, ưu tiên thêm tham số thay vì viết lại:
  - nhận danh sách doc train từ `split.json`;
  - họ tên hư cấu theo kiểu **Việt Nam**; email và GitHub không có tiền tố `synth-`, nhìn giống CV thật;
  - vẫn kiểm không trùng giá trị thật.
- [x] T004 Phân bố nhóm theo `evidence/ft-compare-v7b/diagnosis/gaps/gap_analysis.md`, tổng khoảng 100, ≤30% số dòng train:
  - `multi_exp_interleaved` (I1): khoảng 35;
  - `wrapped` (W1, hai cột, bảng): khoảng 25;
  - `languages`: khoảng 35, trong đó ≥15 hồ sơ có ngoại ngữ đặt cạnh ngôn ngữ lập trình;
  - `header_links`: khoảng 10, GitHub nằm ở header hoặc dòng liên hệ dạng icon;
  - `education_multi`: khoảng 10, có trung tâm đào tạo hoặc khóa học bên cạnh trường đại học.

  Một hồ sơ có thể thuộc nhiều nhóm. Tỷ lệ vi/en theo đúng tỷ lệ của CV nguồn.
- [x] T005 Chạy ghép, render, trích văn bản vào `data/synth_v8/`. Kiểm SC của spec 015 cho bản v8.

## Phase 3: Build và đóng gói (US3)

- [x] T006 `training/build_dataset_v8.py` và test:
  - train = 116 CV thật + aug tạo lại bằng `augment_v7` (đã sửa N2-1) chỉ từ 116 CV đó + synth (≤30%);
  - dev = 15 CV;
  - không dùng aug2;
  - đầu ra `data/retrain_v8/full/{train.jsonl,dev.jsonl,summary.json}`.
- [x] T007 Notebook `training/retrain_v8_colab.ipynb`, chép từ v7. Chỉ đổi đường dẫn và tên run, `SELECT_BY=f1`, chấm dev. Đóng gói `data/upload_v8/{retrain_v8.zip,extraction_v8.zip}` và viết hướng dẫn upload.

### Ghi chú thực thi Phase 1–3 (2026-12-05)

- Theo US1 cập nhật, xếp hạng toàn bộ 181 CV: 116 train / 15 dev / 50 test.
  Giữ 18 test cũ, chuyển 32 CV từ train/dev cũ vào test (không phải 16);
  thay 6 CV dev theo seed `20261206`, chia theo cả nhóm người.
- T002 chỉ hoàn tất **tạo bộ rà**. Người dùng chưa rà 50 nhãn; không có
  `test50/LOCK.json`. Manifest hiện tại là checksum tạm, không phải khóa test.
- Readability càng cao càng tốt, đối chiếu log loại CV vì “readability thấp”.
  Không tìm thấy script tạo điểm ban đầu; 34 test cũ thiếu điểm được bù bằng
  trung vị và đánh cờ riêng. `borderline_ocr` chỉ có số lượng 30, không có ID:
  dùng 30 điểm thấp nhất (gồm hòa điểm) làm proxy bảo thủ. Các giới hạn này và
  công thức được ghi trong `quality_scores.json`; format vẫn cần người xem PDF.
- Synth ghép 110 hồ sơ, 109 hợp lệ, 1 bị loại (0,91%).
  Train lấy 99 synth để đạt 29,91%; 116 real + 116 aug + 99 synth = 331 dòng.
  Không dùng aug2. Nguồn chỉ thuộc train v8, mỗi doc dùng tối đa 4 lần.
  Nhóm trong train: I1=35, wrapped=64, languages=65 (31 cạnh ngôn ngữ lập trình),
  header_links=12, education_multi=13. Không thiếu nhóm; nhóm có thể chồng nhau.
- Notebook v7 chưa có `SELECT_BY`: giữ nguyên các cell cấu hình model/LoRA/trainer,
  bổ sung chọn macro F1 A trên toàn bộ 15 dev cho từng checkpoint (hòa lấy bước sớm).
  ZIP train không chứa test50; chưa xác minh chạy GPU/Colab (T008).
- Script tái lập/đóng gói: `training/package_v8.py`; hướng dẫn tiếng Việt:
  `data/upload_v8/README.md`. Các lần synth thử trước nằm trong `synth_v8/attempt*`,
  không được builder đọc.
- Kiểm chứng: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest tests/training -q`
  → 314 passed (2 cảnh báo FastAPI có sẵn). Split, profiles, HTML và builder tái lập;
  đã đối chiếu văn bản trích giữa hai lượt render cùng nội dung.
  1.437 file được bảo vệ giữ nguyên, không thêm file trong các cây đó.
  ZIP đã kiểm CRC/nội dung: `retrain_v8.zip` 611.107 byte,
  `extraction_v8.zip` 198.977 byte. Nhãn test vẫn chờ người dùng rà;
  `readability` thiếu và proxy format/borderline là các hạn chế đã công khai.

## Phase 4: Train trên Colab (US3), người dùng làm

- [ ] T008 Upload, chạy notebook, tải `model-v8-q4_k_m.gguf` cùng sha256, log train và file chọn checkpoint về `merged_model/` và `evidence/ft-compare-v8/training/`.

## Phase 5: Chấm và báo cáo (US4)

- [ ] T009 Chạy base và v8 trên test 50 bằng CPU local, cùng cấu hình. Chấm A và B bằng bootstrap 2000 vòng. Báo cáo cả phần 34 CV cũ. Đầu ra `evidence/ft-compare-v8/{report.md,results.json}` và claims.
- [ ] T010 Đánh giá SC-002..004. Cập nhật `docs/note.md` và `docs/ft-improve-plan.md`.
