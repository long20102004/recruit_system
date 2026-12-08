# 014 · HR tải CV hàng loạt và ghép với tin đang mở

Ngày 2026-12-01, cập nhật 2026-12-08 (chốt cho thêm file vào đợt cũ). Trạng thái: **đã triển khai (tasks.md T001–T015), chưa commit**; Q1–Q5 theo phương án đề xuất.


## Bối cảnh

HR nhận CV qua email, tải các file PDF về máy rồi tự đọc từng file để đoán CV hợp tin nào. Hệ thống đã trích xuất CV và ghép
CV với tin, nhưng chỉ cho ứng viên có tài khoản, và chỉ xếp hạng người đã nộp đơn. Người gửi CV qua email không có tài khoản.

## Luồng chính

1. HR mở màn **Nhập CV hàng loạt**, kéo thả nhiều file PDF. Hệ thống tạo một **đợt nhập**.
2. Mỗi file được kiểm tra, lưu và xếp hàng trích xuất. HR thấy tiến độ từng file, có thể rời trang rồi quay lại.
3. Khi có ít nhất một CV `Sẵn sàng`, nút **Chạy matching** bật. HR bấm nút.
4. Hệ thống ghép các CV sẵn sàng với **mọi tin đang mở của công ty HR**.
5. HR xem kết quả theo hai chiều: mỗi CV hợp tin nào nhất, và mỗi tin có những CV nào hợp. Mở được giải thích và file gốc.
6. Có CV mới (ví dụ vài ngày sau), HR mở lại đúng đợt đó và thả thêm file. File mới đi lại từ bước 2; CV cũ giữ nguyên,
   không trích xuất lại. Màn hình báo số CV chưa được ghép cho tới khi HR chạy matching lại.

## Yêu cầu

**Tải lên**
- FR-001 Nhận PDF ≤ 10MB, ≤ 10 trang, kiểm tra cả đuôi và nội dung (`%PDF-`). Mỗi đợt tối đa 50 file, xem FR-018.
- FR-002 File lỗi không làm hỏng file khác. Mỗi file có trạng thái và lý do lỗi đọc được.
- FR-003 File trùng nội dung trong cùng công ty không trích xuất lại, báo đã có ở đợt nào.
- FR-004 PDF ảnh quét không có lớp chữ báo `Không đọc được chữ (cần OCR)`; không tính là lỗi hệ thống.
- FR-018 Thêm file vào đợt đã có, bất kỳ lúc nào. Giới hạn 50 tính trên **tổng số file đang có trong đợt**, gồm cả file lỗi;
  file trùng (FR-003) không tạo dòng mới nên không tính. Vượt giới hạn thì từ chối file đó với lý do `Đợt đã đủ 50 CV, hãy tạo
  đợt mới`. Xoá file trong đợt thì trả lại chỗ.
- FR-019 Đang chạy matching vẫn tải thêm được. Lượt đang chạy chỉ xét CV đã `Sẵn sàng` lúc bấm nút; file mới chờ lượt sau.

**Trích xuất**
- FR-005 Chạy nền, tiếp tục được sau khi service khởi động lại; lỗi tạm thời tự thử lại tối đa 3 lần, HR thử lại bằng tay được.
- FR-006 Không làm ứng viên tải CV bị lỗi vì hàng đợi của HR.

**Matching**
- FR-007 Chỉ xét tin đang mở: đã đăng, không bị khoá, chưa hết hạn, thuộc công ty của người gọi. Tin thiếu nội dung thì báo, không chặn tin khác.
- FR-008 Chạy nền, có tiến độ theo tin. Một đợt chỉ có một lượt đang chạy. Chạy lại thay kết quả cũ.
- FR-009 Nếu còn CV đang trích xuất, vẫn cho chạy và báo rõ số CV chưa được xét. Sau lượt ghép, CV `Sẵn sàng` chưa nằm trong
  lượt gần nhất (thêm sau, hoặc trích xuất xong sau) được đếm và báo `N CV chưa được ghép, hãy chạy lại matching`.
- FR-010 Kết quả gồm điểm, mức (cao / trung bình / thấp), kỹ năng có / gần đúng / thiếu. Giải thích lấy khi mở.
- FR-011 Không có tin đang mở: báo rõ và dẫn tới màn Tin tuyển dụng.
- FR-012 Tin đóng sau khi ghép: ẩn khỏi kết quả. Tin sửa sau khi ghép: đánh dấu kết quả cũ.

**Quyền và dữ liệu cá nhân**
- FR-013 Quyền `COM_CV_IMPORT:VIEW|EDIT|DELETE`. Dữ liệu thuộc công ty; công ty khác nhận 404.
- FR-014 CV nhập **không** tạo tài khoản, không tạo đơn ứng tuyển, không xuất hiện ở "Tìm & lưu CV", kho CV hay gợi ý việc làm.
- FR-015 CV nhập **không được làm thay đổi** CV của ứng viên có tài khoản, kể cả khi trùng email hoặc trùng nội dung.
- FR-016 Xoá CV hoặc đợt thì xoá cả file, hồ sơ, kết quả và bản bên cvmatch. Tự xoá sau thời hạn lưu, tính
  **theo ngày tải lên của từng file**, không theo ngày tạo đợt. Đợt không còn file nào sau khi dọn thì xoá luôn.
- FR-017 Không ghi nội dung CV, email, điện thoại vào log. Link file là link ký tạm.

## Tiêu chí nghiệm thu

| Mã | Kịch bản | Kết quả |
|---|---|---|
| AC1 | 10 PDF, trong đó 1 ảnh quét, 1 hỏng, 1 trùng | 7 sẵn sàng, 3 file còn lại hiện đúng lý do |
| AC2 | 7 CV, công ty có 3 tin mở, 1 nháp, 1 hết hạn | Đúng 3 tin được ghép, tối đa 21 kết quả |
| AC3 | CV nhập có email trùng ứng viên thật đang nộp đơn | Kết quả ghép của ứng viên thật **không đổi** trước và sau |
| AC4 | Hai công ty nhập cùng một file, một bên xoá | Bên kia còn nguyên CV và kết quả |
| AC5 | Khởi động lại service giữa lúc trích xuất | Đợt chạy tiếp, không mất và không trùng CV |
| AC6 | Tài khoản công ty B gọi API với id của công ty A | 404 |
| AC7 | Admin xếp hạng cả kho CV | Không có CV nhập trong kết quả, không chiếm chỗ |
| AC8 | Ứng viên tải CV lúc HR đang chạy đợt 50 CV | Không bị lỗi do hàng đợi |
| AC9 | Xoá đợt | Không còn dữ liệu ở MySQL, R2, cvmatch |
| AC10 | Đợt có 20 CV đã ghép, thêm 8 file | 20 CV cũ không trích xuất lại; báo 8 CV chưa được ghép; chạy lại thì có kết quả cho đủ 28 CV |
| AC11 | Đợt có 45 file, thả thêm 8 file | 5 file được nhận, 3 file bị từ chối với lý do đợt đã đủ; xoá 1 file thì nhận thêm được 1 |
| AC12 | Tải thêm file trong lúc matching đang chạy | Tải thành công; lượt đang chạy không xét file mới; file mới được báo chưa ghép |
| AC13 | File A tải ngày 1, file B tải ngày 80 cùng đợt | Ngày 91 chỉ A bị xoá; B còn tới ngày 170 |

## Cần chốt

| # | Câu hỏi | Đề xuất | Nếu chọn khác |
|---|---|---|---|
| Q1 | Ai trong công ty thấy đợt nhập? | Mọi thành viên có quyền | Chỉ người tạo: thêm lọc theo `created_by`, đồng nghiệp không dùng chung được |
| Q2 | Lưu CV bao lâu? | 90 ngày kể từ ngày tải file lên (FR-016), HR xoá sớm được | Không lưu: mất xem lại, phải trích xuất lại mỗi lần |
| Q3 | Sau khi ghép HR làm gì tiếp? | Đợt này chỉ xem, mở file, sao chép liên hệ | Đưa vào quy trình ứng tuyển: `job_applications` đòi hồ sơ ứng viên có tài khoản, là một tính năng riêng |
| Q4 | Có nhận DOCX, ZIP không? | Không, đúng yêu cầu là PDF | DOCX rẻ (bộ đọc đã có); ZIP cần chống zip bomb |
| Q5 | Có ẩn cặp điểm thấp không? | Mặc định ẩn mức thấp, có nút hiện tất cả | Hiện hết: 50 CV × 10 tin = 500 dòng |

Cần xác nhận ngoài kỹ thuật: ứng viên gửi CV qua email chưa chắc đã đồng ý để hệ thống lưu và chấm điểm. Đề xuất một ô xác nhận
của HR khi tạo đợt; nội dung pháp lý cần người có chuyên môn duyệt.

## Ngoài phạm vi

Đọc hộp thư email tự động, OCR, DOCX/ZIP, tạo tài khoản hoặc mời ứng viên, sửa hồ sơ trích xuất, ghép với tin công ty khác.
