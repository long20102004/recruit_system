# Research: 015-synth-cv-gaps

## R1. Trích văn bản từ PDF tổng hợp

- **Decision**: dùng `PdfTextDumpRunner` của `backend/recruitment-service`:
  `mvn -q test -Dtest=PdfTextDumpRunner -Dpdf.dir=<pdf> -Dout.dir=<out>`.
  Runner gọi `PdfTextExtractor` column-aware, đúng bộ trích của hệ thống. Không cần backend đang chạy.
- **Rationale**: `render.py` gọi `POST /api/v1/cv/extract-text`, nhưng backend hiện chưa chạy (chỉ có các DB container). Runner offline cho cùng kết quả mà không phải dựng cả stack.
- **Cần xác minh (T002)**: chạy runner trên 3 PDF thật đã có trong `labels_v7/inputs` (chọn từ `dataset/all_pdf`), so với văn bản đã lưu. Nếu khác (ví dụ inputs được tạo ở chế độ `legacy`), dùng đúng chế độ đã tạo inputs.
- **Alternatives**:
  - endpoint backend: phải chạy stack;
  - `pdftotext`: khác bộ trích thật, bị loại.

## R2. Danh tính hư cấu

- **Decision**: sinh từ danh sách họ, tên đệm, tên tiếng Việt và tên tiếng Anh tự soạn trong code, cộng email `<slug>@example.com`, SĐT dạng `09x xxx xxxx` ngẫu nhiên và `github.com/<slug>`, tất cả theo seed.
  - Kiểm: không trùng (sau khi chuẩn hóa) với bất kỳ giá trị `personal_info` nào trong toàn bộ `labels_v7/out`, gồm cả dev và test.
- **Rationale**: domain `example.com` là domain dành riêng, không trỏ tới người thật.

## R3. Ghép mục

- **Decision**: chọn một CV "khung" cho các mục education, objective và skills. Lấy experience, languages, projects, certificates và honours từ 1–3 CV khác **cùng ngôn ngữ**, trong cùng tập train.
  - Mốc thời gian kinh nghiệm: giữ nguyên chuỗi ngày gốc nếu không chồng nhau. Nếu chồng nhau thì sắp mới nhất lên đầu và loại mục chồng lấn, không sửa chuỗi ngày, vì nhãn yêu cầu chép nguyên văn.
- **Nhóm mục tiêu** (FR-004):
  - `multi_exp_interleaved`: từ 2 kinh nghiệm trở lên, render bằng I1;
  - `languages`: có ít nhất 1 ngoại ngữ. Ưu tiên CV mà mục kỹ năng có ngôn ngữ lập trình, để tạo đối chứng ngoại ngữ thật đặt cạnh Java/Python;
  - `wrapped`: render bằng W1 hoặc bố cục hai cột hay bảng sẵn có.
- **Giới hạn**: mỗi CV nguồn dùng trong tối đa 4 hồ sơ. Loại hồ sơ có tập mục trùng hơn 80% với một CV thật.

## R4. Tỷ lệ và build

- **Decision**: `build_dataset_v7c` đọc `retrain_v7/full/train.jsonl` (dòng thật) và nhãn `labels_v7/out` mới, đã có N2-3.
  - Tạo lại aug bằng `augment_v7` đã sửa N2-1, cùng seed với builder v7.
  - Thêm synth với n_synth ≤ 0,30 × tổng. Cách tính: n_synth ≤ 0,3/0,7 × (real + aug).
- **Bỏ aug2** (recombine, header_swap, oversample): CV tổng hợp thay vai trò của recombine. Audit N1-2 cho thấy recombine sinh nhãn thiếu English.
- dev và test lấy nguyên từ `retrain_v7/full/dev.jsonl` và tập test 34 CV; sha256 phải không đổi.
- **Alternatives**: giữ aug2. Bị loại, vì tổng dữ liệu không thật sẽ vượt 70%.
