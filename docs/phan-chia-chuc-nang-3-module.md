# Phân chia công việc nhóm HireLens

HireLens là hệ thống hỗ trợ tuyển dụng cho ngành công nghệ thông tin, gồm ba mô-đun AI. Mỗi thành viên phụ trách trọn một mô-đun, từ phần AI đến các chức năng người dùng và chức năng nền liên quan.

| Thành viên | Mã sinh viên | Vai trò | Mô-đun phụ trách |
|---|---|---|---|
| Nguyễn Văn Học | B22DCCN352 | Thành viên | 1. Trích xuất thông tin từ CV |
| Nguyễn Hữu Lộc | B22DCCN508 | Thành viên | 2. Đối sánh CV với tin tuyển dụng |
| Hoàng Hải Long | B22DCCN496 | Trưởng nhóm | 3. Luyện phỏng vấn |

## 1. Nguyễn Văn Học: Trích xuất thông tin từ CV

**Mục tiêu:** ứng viên tải CV lên, hệ thống tự điền hồ sơ để ứng viên kiểm tra lại.

| Nhóm việc | Nội dung |
|---|---|
| AI | Trích xuất liên hệ, học vấn, kinh nghiệm, kỹ năng từ CV PDF/DOCX bằng Qwen3-1.7B đã tinh chỉnh; đối chiếu với văn bản gốc để loại giá trị mô hình tự bịa; chuẩn hoá tên kỹ năng |
| Ứng viên | Tải CV (tối đa 5 bản), xác nhận và sửa kết quả trích xuất, chọn CV chính, tải về hoặc xoá CV; tạo CV từ mẫu và xuất file |
| Nhà tuyển dụng | Nhập CV hàng loạt và xem kết quả trích xuất |
| Quản trị viên | Quản lý mẫu CV; quản lý người dùng |
| Chức năng nền | Đăng ký, đăng nhập (mật khẩu hoặc Google), xác thực email, quên mật khẩu, chọn vai trò; phân quyền theo vai trò, màn hình và hành động |

## 2. Nguyễn Hữu Lộc: Đối sánh CV với tin tuyển dụng

**Mục tiêu:** gợi ý việc phù hợp cho ứng viên và xếp hạng ứng viên cho nhà tuyển dụng.

| Nhóm việc | Nội dung |
|---|---|
| AI | Truy hồi CV và tin tuyển dụng phù hợp (bge-m3, pgvector, cơ sở tri thức kỹ năng); xếp hạng bằng BERTScore và LightGBM; cho điểm kèm kỹ năng khớp, kỹ năng thiếu và lý do |
| Ứng viên | Xem việc phù hợp với CV chính; tìm và lọc việc, lưu tin, theo dõi công ty, nhận cảnh báo việc mới; ứng tuyển, theo dõi và rút đơn |
| Nhà tuyển dụng | Xếp hạng ứng viên của một tin; tạo, sửa, đăng, đóng, gia hạn tin; xử lý đơn ứng tuyển; quản lý hồ sơ công ty và thành viên |
| Quản trị viên | Duyệt, từ chối hoặc khoá công ty; khoá tin vi phạm |
| Chức năng nền | Tin tuyển dụng, đơn ứng tuyển, công ty |

## 3. Hoàng Hải Long: Luyện phỏng vấn

**Mục tiêu:** ứng viên luyện trả lời và biết mình thiếu ý nào; nhà tuyển dụng có thêm dữ liệu khi đánh giá.

| Nhóm việc | Nội dung |
|---|---|
| AI | Chấm câu trả lời theo barem: so với đáp án mẫu bằng BERTScore rồi hiệu chỉnh điểm; chỉ ra ý đạt và ý thiếu của từng câu |
| Ứng viên | Tự luyện theo tin tuyển dụng (kết quả riêng tư) hoặc làm bài khi được mời; trả lời bằng chữ hoặc giọng nói; xem điểm và nhận xét |
| Nhà tuyển dụng | Mời ứng viên phỏng vấn với AI; xem kết quả của ứng viên được mời sau khi họ hoàn thành |
| Quản trị viên | Quản lý ngân hàng câu hỏi và barem, nhập câu hỏi bằng Excel |
| Chức năng nền | Thông báo trong ứng dụng theo thời gian thực và qua email |

## Đối chiếu với use case ở chương 2

| Thành viên | Use case |
|---|---|
| Học | UC-M1, UC-M2, UC-M8 |
| Lộc | UC-M3, UC-M5, UC-M6, UC-M7 |
| Long | UC-M4 |
