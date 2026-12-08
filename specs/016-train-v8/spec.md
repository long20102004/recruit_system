# Feature Specification: Train mô hình trích xuất v8 với test 50 CV và CV tổng hợp nhắm điểm yếu

**Feature Branch**: không tạo; làm trên `dev_hocnv`

**Created**: 2026-12-05

**Status**: Draft

**Input**: "Giờ đổi sang train một model mới, tăng tập test và train lên, tập test khoảng 50 CV, tập train thì ngoài CV thật thì lấy thêm CV sinh dựa trên các điểm yếu của aug2 kém hơn so với base để thu được model v8 vượt trội hơn hẳn base"

**Phụ thuộc**: spec 015 (công cụ ghép, render, trích văn bản), các bản sửa N2-1 và N2-3 (`docs/note.md`), phân tích điểm yếu (`evidence/ft-compare-v7b/diagnosis/gaps/`).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Chia lại dữ liệu với tập test 50 CV thật (Priority: P1)

**Quyết định của người dùng (2026-12-05):** tập test là **50 CV thật có format đẹp nhất**, để kết quả trực quan nhất. Cách chọn:

- Xếp hạng toàn bộ 181 CV thật dùng được (147 CV của train và dev v7, cộng 34 CV test cũ) theo điểm chất lượng:
  - văn bản trích không lỗi (readability, không trộn cột, ít dòng vỡ);
  - nhãn chuẩn (qua schema, không có giá trị thiếu căn cứ, không nằm trong danh sách sửa tay hay OCR ranh giới);
  - format rõ (tiêu đề mục chuẩn, một cột).
- Lấy top 50, theo người: một người chỉ nằm ở một tập.
- Mọi nhãn test dùng **một quy ước v7**: 34 CV cũ lấy bản `gold_reviewed_unseen_v7conv`, CV còn lại lấy `labels_v7/out`.
- Dev giữ 15 CV. CV dev nào lọt vào test thì được thay bằng CV ngẫu nhiên theo seed. Train là toàn bộ phần còn lại.
- Tập test được khóa sha256 sau khi người dùng rà nhãn.

**Hạn chế phải nêu trong báo cáo:** tập test thiên về CV dễ, nên điểm số cao hơn so với CV thực tế và không đại diện cho các CV bố cục khó. Không so trực tiếp được với kết quả v7 trên 34 CV cũ, vì một phần 34 CV đó có thể chuyển sang train. Sẽ báo kèm điểm trên phần giao giữa 34 CV cũ và test mới (nếu có).

**Why this priority**: Chưa chia lại thì không xác định được CV nào được phép làm nguồn cho CV tổng hợp.

**Independent Test**: Chạy bước chia, rồi kiểm:

- đủ 50 / 15 / 116 CV;
- không có người nào nằm ở hai tập;
- 34 CV test cũ vẫn còn trong tập test;
- chạy lại cho kết quả giống hệt.

**Acceptance Scenarios**:

1. **Given** 147 CV thật (train và dev v7) và 34 CV test, **When** chia với seed cố định, **Then** có file split mới cùng manifest sha256, và nhãn của 16 CV mới đã qua rà soát như nhãn test.
2. **Given** split đã khóa, **When** có ai sửa nhãn test, **Then** kiểm sha256 báo lỗi.

### User Story 2 - Sinh CV tổng hợp nhắm vào điểm yếu của aug2 (Priority: P1)

Các nhóm CV tổng hợp được chọn theo bảng điểm yếu: những trường mà v7-aug2 kém base. Hồ sơ chỉ được ghép từ 116 CV thật của tập train mới. Số lượng tối đa 30% số dòng train.

**Independent Test**: File tóm tắt cho thấy:

- mỗi nhóm điểm yếu có đủ số hồ sơ theo cấu hình;
- 0 CV nguồn thuộc dev hoặc test;
- tỷ lệ CV tổng hợp ≤30%.

### User Story 3 - Train v8 và chọn checkpoint (Priority: P1)

Tập train v8 gồm CV thật, dữ liệu tăng cường đã sửa N2-1 và CV tổng hợp. Mô hình train theo cấu hình LoRA Qwen3-1.7B như v7, trên máy GPU. Checkpoint được chọn theo F1 trên tập dev, rồi xuất GGUF Q4_K_M.

### User Story 4 - So sánh v8 với base trên test 50, cùng phần cứng (Priority: P1)

Chạy base và v8 trên cùng máy, cùng llama.cpp, cùng cấu hình giải mã. Chấm cả đầu ra trực tiếp (A) và sau hậu kiểm (B), bootstrap ghép cặp. Báo cáo thêm kết quả trên phần 34 CV cũ để nối tiếp kết quả v7 đã có.

## Edge Cases

- Một trong 16 CV mới có nhãn chưa đủ tin cậy: thay bằng CV khác theo cùng seed và ghi lý do.
- CV tổng hợp không đủ cho một nhóm điểm yếu, vì không đủ CV nguồn phù hợp: ghi thiếu hụt, không bịa thêm.
- v8 không vượt base: vẫn báo cáo trung thực, kèm phân tích lỗi.

## Requirements *(mandatory)*

- **FR-001**: Split v8 = test 50 CV có điểm chất lượng cao nhất (tiêu chí ở US1, công thức điểm ghi trong `split.json`), dev 15, train là phần còn lại (khoảng 116 CV). Chia theo người, tái lập được, có manifest sha256.
- **FR-002**: CV tổng hợp và dữ liệu tăng cường chỉ được tạo từ CV thuộc train v8.
- **FR-003**: Các nhóm CV tổng hợp và số lượng phải truy được về bảng điểm yếu trong `gap_analysis.md`.
- **FR-004**: CV tổng hợp chiếm ≤30% số dòng train. Không dùng aug2 (recombine, header_swap, oversample).
- **FR-005**: Base và v8 chạy cùng phần cứng khi chấm. Base không cần train.
- **FR-006**: Không ghi đè `data/retrain_v7*`, `data/labels_v7/out`, `data/ft_compare/` và các bằng chứng cũ. Dữ liệu v8 nằm trong `data/retrain_v8/` và `data/synth_v8/`.
- **FR-007**: Mọi kết quả ghi vào `evidence/ft-compare-v8/` (report, results, claims), cùng định dạng với `ft-compare-v7b`.

## Success Criteria *(mandatory)*

- **SC-001**: Split đúng 50/15/116, 0 người trùng giữa các tập, tái lập được.
- **SC-002**: Mục tiêu "vượt trội": macro F1 của v8 cao hơn base với CI95 không chứa 0, ở **cả** biến thể A và B, trên test 50.
- **SC-003**: Không trường nào mà v8 kém base có ý nghĩa thống kê (CI95 của chênh lệch không nằm hẳn dưới 0).
- **SC-004**: Tỷ lệ bịa của v8 ≤ base, và tỷ lệ đầu ra hợp lệ = 100%.

SC-002 và SC-003 là mục tiêu, không phải điều kiện bảo đảm. Nếu không đạt, báo cáo trung thực.

## Assumptions

- Có máy GPU để train và chấm, giống lúc train v7 (`infra/gpu-remote/train-v7.sh`, `ft-compare.sh`).
- Nhãn của 16 CV chuyển sang test là nhãn v7 đã rà, có áp dụng N2-3. Trước khi khóa, người dùng xem lại 16 nhãn này.
- Ngoài phạm vi: đổi mô hình nền (Qwen3-4B), đổi prompt, đổi API dịch vụ, đánh giá chéo 5 fold.
