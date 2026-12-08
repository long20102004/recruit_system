# Feature Specification: Bổ sung CV tổng hợp có chủ đích cho tập train trích xuất CV

**Feature Branch**: không tạo branch; làm trên `dev_hocnv`

**Created**: 2026-12-05

**Status**: Draft

**Input**: Người dùng: "Tôi đã thu thập tối đa rồi, giờ chuyển sang sinh những loại CV cần thiết để hoàn thiện dataset, step là sinh dữ liệu sau đó map lại thành PDF". Các lựa chọn đã chốt:

- CV tổng hợp chỉ dùng cho train; tập test và tập dev chỉ gồm CV thật.
- Nội dung ghép từ nhãn CV thật trong tập train, danh tính hư cấu.
- Khoảng 100 CV, chiếm tối đa 30% tập train.

Bối cảnh:

- `docs/ft-improve-plan.md` và `docs/note.md` (bước 1, N2-4).
- `evidence/ft-compare-v7b/diagnosis/`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Sinh hồ sơ tổng hợp lấp đúng chỗ yếu (Priority: P1)

Người làm đồ án cần thêm ví dụ train cho các kiểu CV mà mô hình v7-aug2 đang bỏ sót. Kết quả chẩn đoán bước 1 chỉ ra ba kiểu chính:

- nhiều nơi làm việc nằm dưới một mục, có mục khác (vd SKILLS) chen giữa;
- tên công ty hoặc ngày bị tách dòng;
- CV có ngoại ngữ.

Không thể thu thêm CV thật, nên hệ thống ghép hồ sơ mới từ các phần nhãn CV thật đã rà soát và thay toàn bộ danh tính bằng giá trị hư cấu.

**Why this priority**: Đây là nguồn dữ liệu mới duy nhất còn lại. Nếu không có bước này thì không còn gì để render hay train.

**Independent Test**: Chạy bước sinh với seed cố định rồi kiểm ba điều:

- có khoảng 100 hồ sơ, đúng phân bố mục tiêu;
- mọi giá trị nội dung đều truy được về nhãn train thật;
- không còn họ tên, email, SĐT hay GitHub thật nào.

**Acceptance Scenarios**:

1. **Given** nhãn v7 thật của tập train (đã áp dụng N2-3) và một seed, **When** chạy sinh hồ sơ, **Then** tạo đúng số hồ sơ yêu cầu. Mỗi hồ sơ ghi lại các CV nguồn, thuộc loại mục tiêu nào, và chỉ dùng CV nguồn thuộc tập train.
2. **Given** cùng đầu vào và cùng seed, **When** chạy lại, **Then** kết quả giống hệt từng byte.
3. **Given** một hồ sơ đã sinh, **When** so với nhãn thật, **Then** `personal_info` hoàn toàn hư cấu và không trùng bất kỳ giá trị `personal_info` thật nào.

---

### User Story 2 - Render hồ sơ sang PDF có bố cục khó và lấy văn bản như hệ thống thật (Priority: P1)

Mỗi hồ sơ được render sang PDF với bố cục gây khó, rồi trích văn bản bằng đúng đường đi mà hệ thống dùng cho CV thật. Bố cục gồm:

- hai cột hoặc bảng;
- mục chen giữa;
- tên công ty hoặc ngày xuống dòng;
- tiêu đề mục tiếng Việt và tiếng Anh.

Sau đó nhãn được đối chiếu với văn bản đã trích ("grounding"): giá trị nào không còn đọc được trong văn bản thì bị loại khỏi nhãn và được ghi lại.

**Why this priority**: Mô hình học từ văn bản trích ra, không học từ HTML. Nếu văn bản train khác cách hệ thống đọc PDF thật thì dữ liệu mất tác dụng.

**Independent Test**: Render và trích văn bản cho 10 hồ sơ, rồi kiểm:

- mọi nhãn qua kiểm schema;
- không còn giá trị nào thiếu căn cứ trong văn bản;
- báo cáo nêu số giá trị bị loại theo trường và theo bố cục.

**Acceptance Scenarios**:

1. **Given** 100 hồ sơ, **When** render và trích văn bản, **Then** mỗi hồ sơ có một PDF, một văn bản và một nhãn đã đối chiếu. Báo cáo tóm tắt nêu phân bố bố cục và số giá trị bị loại.
2. **Given** một bố cục làm mất cả một mục (ví dụ mất hết kinh nghiệm), **When** đối chiếu, **Then** hồ sơ đó bị loại hẳn hoặc được ghi rõ lý do, để không tạo ra ví dụ "dạy bỏ sót" như lỗi drop đã sửa ở N2-1.

---

### User Story 3 - Gộp vào tập train mới có kiểm soát tỷ lệ (Priority: P2)

Builder tạo một phiên bản tập train mới (ví dụ v7c). Thành phần:

- CV thật;
- dữ liệu tăng cường đã sửa (N2-1);
- CV tổng hợp, tối đa 30% số dòng.

Tập dev và tập test giữ nguyên, chỉ gồm CV thật. Không ghi đè bất kỳ tập dữ liệu cũ nào.

**Why this priority**: Phải có bước này mới train lại được. Tuy vậy, nó phụ thuộc US1 và US2 và có thể làm sau.

**Independent Test**: Build vào thư mục mới rồi kiểm:

- tỷ lệ CV tổng hợp không vượt 30%;
- dev và test trùng sha256 với bản hiện tại;
- sha256 của `data/retrain_v7/` không đổi.

**Acceptance Scenarios**:

1. **Given** các thành phần trên, **When** build, **Then** có file tóm tắt nêu số dòng theo nguồn (real, aug, synth) cùng tỷ lệ, và không dòng nào vượt giới hạn độ dài token.
2. **Given** tỷ lệ CV tổng hợp vượt 30%, **When** build, **Then** builder chỉ lấy mẫu đủ 30% hoặc báo lỗi. Builder không âm thầm vượt ngưỡng.

---

### Edge Cases

- CV nguồn có mục rỗng hoặc chỉ có một kinh nghiệm thì không đủ để ghép. Khi đó lấy phần ghép từ CV nguồn khác cùng ngôn ngữ (vi/en).
- Phần ghép có ngày chồng chéo phi lý: sắp lại mốc thời gian mới nhất lên đầu, không để hai mốc chồng nhau.
- Một CV nguồn bị lấy quá nhiều lần làm lệch phân phối: giới hạn mỗi CV nguồn chỉ xuất hiện trong tối đa N hồ sơ.
- Văn bản trích ra bị lỗi (rỗng hoặc vỡ dòng nặng): loại hồ sơ đó và ghi lý do.
- Hồ sơ tổng hợp trùng gần như hoàn toàn với một CV thật: loại.
- Ngoại ngữ không có trong nhãn thật nào, ví dụ một ngôn ngữ hiếm: không tự bịa. Chỉ dùng các ngoại ngữ đã có trong nhãn thật.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Hệ thống PHẢI sinh hồ sơ tổng hợp chỉ từ nhãn CV thật thuộc tập train. Không được dùng CV của tập dev hay tập test (34 CV), kể cả các CV cùng người.
- **FR-002**: Mọi giá trị trong `personal_info` PHẢI là giá trị hư cấu và không trùng bất kỳ giá trị thật nào. Các trường còn lại (công ty, chức danh, trường học, kỹ năng, dự án, ngoại ngữ, chứng chỉ, giải thưởng) PHẢI lấy nguyên văn từ nhãn thật.
- **FR-003**: Mỗi hồ sơ PHẢI ghi lại nguồn gốc: id các CV nguồn, mục nào lấy từ CV nào, loại mục tiêu, seed.
- **FR-004**: Phân bố mục tiêu (mặc định, chỉnh được bằng cấu hình), tính trên khoảng 100 hồ sơ:
  - ≥40% có từ 2 kinh nghiệm trở lên, trong đó có mục khác chen giữa;
  - ≥40% có ít nhất 1 ngoại ngữ, trong đó có ví dụ đặt ngoại ngữ cạnh ngôn ngữ lập trình;
  - phần còn lại trải đều các bố cục khó.

  Một hồ sơ có thể thuộc nhiều nhóm.
- **FR-005**: Hệ thống PHẢI render mỗi hồ sơ sang PDF bằng ít nhất 4 bố cục khó: hai cột, bảng, mục chen giữa, xuống dòng giữa tên hoặc ngày. Tiêu đề mục có cả tiếng Việt và tiếng Anh.
- **FR-006**: Văn bản dùng cho train PHẢI được trích từ PDF bằng cùng cơ chế mà hệ thống dùng cho CV thật.
- **FR-007**: Nhãn cuối PHẢI qua đối chiếu với văn bản đã trích:
  - giá trị không còn trong văn bản thì bị loại và đếm lại;
  - hồ sơ mất hết một mục mà văn bản vẫn còn mục đó thì bị loại.
- **FR-008**: Builder PHẢI tạo tập train mới trong thư mục mới, giới hạn CV tổng hợp ≤30% số dòng, và giữ nguyên tập dev, tập test cùng mọi tập dữ liệu cũ.
- **FR-009**: Toàn bộ quy trình PHẢI tái lập được bằng seed, và PHẢI xuất báo cáo tóm tắt: số lượng, phân bố nhóm và bố cục, số giá trị bị loại, tỷ lệ theo nguồn, sha256.
- **FR-010**: Dữ liệu sinh ra và mọi văn bản lấy từ CV thật PHẢI nằm trong thư mục bị gitignore. Không commit dữ liệu CV.

### Key Entities

- **Hồ sơ tổng hợp**: một CV hư cấu. Gồm `personal_info` hư cấu, các mục ghép từ CV thật, ngôn ngữ (vi/en), nhóm mục tiêu và thông tin nguồn gốc.
- **Bản render**: một hồ sơ cộng một bố cục. Sinh ra PDF, văn bản trích và nhãn đã đối chiếu.
- **Tập train v7c**: CV thật, dữ liệu tăng cường và CV tổng hợp. Kèm file tóm tắt tỷ lệ và sha256.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Có 90–110 hồ sơ tổng hợp hợp lệ sau đối chiếu. Mỗi nhóm mục tiêu đạt ít nhất 90% tỷ lệ cấu hình.
- **SC-002**: 0 giá trị `personal_info` trùng với dữ liệu thật. 100% giá trị nội dung truy được về CV nguồn thuộc tập train. 0 CV nguồn thuộc tập dev hoặc test.
- **SC-003**: 100% nhãn cuối qua kiểm schema và kiểm căn cứ trong văn bản. Tối đa 15% hồ sơ bị loại khi đối chiếu.
- **SC-004**: CV tổng hợp chiếm ≤30% số dòng tập train mới. Tập dev, tập test và `data/retrain_v7/` không đổi sha256.
- **SC-005**: Chạy lại với cùng seed cho kết quả giống hệt.

## Assumptions

- Tái dùng pipeline có sẵn của feature 007/014: `training/synth/render.py` (HTML → PDF bằng LibreOffice, trích văn bản qua `POST /api/v1/cv/extract-text` của backend, `ground_label`) và `training/synth/variants.py`. Bổ sung các bố cục còn thiếu nếu 15 bố cục hiện có chưa đủ.
- Lúc render, backend có `extract-text` đang chạy được, cục bộ hoặc qua docker compose.
- Ngoài phạm vi: train lại, chấm điểm, thay đổi API của dịch vụ, sửa tập test. Đó là các bước sau, nằm ở bước 3 của `docs/ft-improve-plan.md`.
- Báo cáo đồ án sẽ nêu rõ CV tổng hợp chỉ dùng cho train và được ghép từ nhãn CV thật, kèm tỷ lệ.
