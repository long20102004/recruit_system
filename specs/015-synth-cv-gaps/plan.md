# Implementation Plan: Bổ sung CV tổng hợp có chủ đích cho tập train trích xuất CV

**Branch**: không tạo; làm trên `dev_hocnv` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/015-synth-cv-gaps/spec.md`

## Summary

Sinh khoảng 100 hồ sơ CV tổng hợp. Mỗi hồ sơ ghép nguyên văn các mục từ nhãn v7 của CV thật trong tập train, còn `personal_info` thì hư cấu. Hồ sơ được render ra PDF với các bố cục khó, sau đó trích văn bản bằng `PdfTextExtractor` của backend, tức đúng bộ trích mà hệ thống dùng cho CV thật. Nhãn được đối chiếu lại với văn bản trích ra. Cuối cùng build tập train mới `data/retrain_v7c/`: CV thật, dữ liệu tăng cường đã sửa (N2-1) và CV tổng hợp, trong đó CV tổng hợp chiếm tối đa 30%.

Pipeline tái dùng `training/synth/render.py` (feature 007/014) và chỉ thêm các phần còn thiếu.

## Technical Context

**Language/Version**: Python 3.14 (`ai-service/extraction/.venv`); Java 17 / Maven để trích văn bản offline.

**Primary Dependencies**:

- Có sẵn: `training/synth/render.py` (`render_html`, `ground_label`, 15 bố cục, LibreOffice headless), `training/label_check.py`, `training/augment_v7.py` (đã sửa N2-1), `training/build_dataset_v7.py`.
- `PdfTextDumpRunner` (backend, test runner): trích văn bản column-aware mà không cần chạy backend.

**Storage**: file JSONL, HTML, PDF trong `ai-service/extraction/data/synth_v7c/` và `data/retrain_v7c/` (bị gitignore).

**Testing**: pytest (`tests/training/…`).

**Target Platform**: máy dev Linux, chạy offline, không cần GPU.

**Project Type**: script tạo dữ liệu (CLI module Python).

**Performance Goals**: toàn bộ khoảng 100 hồ sơ render và trích xong trong dưới 15 phút.

**Constraints**:

- Tái lập được theo seed.
- Không ghi đè `data/retrain_v7/` hay `data/labels_v7/`.
- Không commit dữ liệu CV.
- Không dùng CV của tập dev hay tập test.

**Scale/Scope**: khoảng 100 hồ sơ; tập train mới khoảng 330–360 dòng.

## Constitution Check

| Nguyên tắc | Đánh giá |
|---|---|
| I. Minimal Scope | Đạt. Chỉ thêm module mới trong `training/synth/` và một builder mới. Không đổi API, không đổi dịch vụ. Chỉ thêm bố cục vào `render.py` nếu thực sự thiếu, và thêm dưới dạng tùy chọn. |
| II. Explicit Contracts | Đạt. Không đổi `POST /api/v1/extract-cv` hay bất kỳ endpoint nào. Định dạng dòng train giữ đúng như `build_dataset_v7`. |
| III. Proportionate Verification | Đạt. Có test cho ghép, ẩn danh, đối chiếu, giới hạn tỷ lệ và tái lập; ngoài ra kiểm sha256 các tập dữ liệu cũ. |
| IV. CV Data Security | Có rủi ro, đã xử lý: <br>• Dữ liệu sinh ra có nội dung lấy từ CV thật (công ty, dự án), nên chỉ để trong `data/` bị gitignore. <br>• Test chỉ dùng fixture hư cấu. <br>• Báo cáo không chứa họ tên, email, SĐT. <br>• `personal_info` hư cấu, kiểm không trùng giá trị thật. |
| V. Maintainable | Đạt. Tái dùng `render.py` và `label_check`, không thêm dependency mới. |

Không có vi phạm cần biện minh.

## Project Structure

### Documentation (this feature)

```text
specs/015-synth-cv-gaps/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/requirements.md
└── tasks.md
```

`contracts/` không cần vì không có interface ngoài. CLI được mô tả trong `quickstart.md`.

### Source Code

```text
ai-service/extraction/
├── training/synth/
│   ├── compose_v7c.py      # MỚI: ghép hồ sơ từ nhãn train thật + personal_info hư cấu (US1)
│   ├── render.py           # SỬA tối thiểu nếu cần: thêm bố cục khó còn thiếu (US2)
│   └── extract_v7c.py      # MỚI: gọi PdfTextDumpRunner, đối chiếu nhãn, lọc (US2)
├── training/build_dataset_v7c.py   # MỚI: gộp real + aug (N2-1) + synth ≤30% (US3)
└── tests/training/
    ├── test_compose_v7c.py
    ├── test_extract_v7c.py
    └── test_build_dataset_v7c.py
```

**Structure Decision**: đặt cạnh pipeline synth sẵn có. Builder mới tách riêng để không động vào `build_dataset_v7.py` và `build_dataset_v7b.py`, vốn tạo ra bằng chứng của các mô hình đã train.

## Phase 0: Research

Xem [research.md](research.md). Các quyết định chính:

1. Trích văn bản bằng `PdfTextDumpRunner`, chế độ column-aware mặc định. Bộ trích này phải khớp với cách đã tạo `labels_v7/inputs`; task T002 kiểm điều đó trước.
2. Danh tính hư cấu lấy từ danh sách tên, họ và domain tự soạn, tạo theo seed. Kiểm không trùng mọi giá trị `personal_info` thật.
3. Bố cục: dùng lại các bố cục hai cột và bảng trong 15 bố cục hiện có, thêm 2 bố cục mới:
   - **I1, mục chen giữa:** SKILLS hoặc LANGUAGES nằm giữa hai khối kinh nghiệm, dưới cùng một tiêu đề kinh nghiệm, giống CV test pdf-055;
   - **W1, xuống dòng:** tên công ty hoặc khoảng ngày bị ngắt xuống dòng, giống pdf-038.
4. Mỗi CV nguồn được dùng trong tối đa 4 hồ sơ. Mỗi hồ sơ lấy mục từ 2–4 CV nguồn cùng ngôn ngữ.

## Phase 1: Design

- [data-model.md](data-model.md): các thực thể SynthProfile, Rendered, TrainRow v7c.
- [quickstart.md](quickstart.md): lệnh chạy và cách kiểm tra.

**Constitution re-check sau thiết kế**: vẫn đạt. Không có interface ngoài mới, và dữ liệu nhạy cảm vẫn chỉ nằm trong `data/`.

## Complexity Tracking

Không có.
