# Kiểm thử nhập CV hàng loạt

## Test hợp đồng cvmatch thật

Dùng môi trường cvmatch phát triển với cơ sở dữ liệu thử riêng, không dùng dữ liệu sản xuất. Cần JDK/Maven như backend, cvmatch đang chạy, URL và service token hợp lệ. Đặt `CVMATCH_IT_URL` và `CVMATCH_IT_TOKEN` trong môi trường shell theo cách an toàn; không đưa token vào lệnh, log hay mã nguồn. Nếu URL không được đặt, JUnit sẽ **skip** test; token được gửi qua `X-Service-Token` khi có giá trị.

Từ thư mục gốc dự án:

```sh
cd backend
mvn -q -pl recruitment-service test -Dmaven.compiler.proc=full -Dtest=CvImportCvmatchLiveTest -Dsurefire.failIfNoSpecifiedTests=false
```

Kiểm tra `recruitment-service/target/surefire-reports/recruit.demo.cvimport.CvImportCvmatchLiveTest.txt`: phải có `Tests run: 4`, `Failures: 0`, `Errors: 0`, `Skipped: 0`. Test tạo CV/JD tổng hợp, kiểm tra AC3, AC4, AC7 và điểm khi chia lô; sau mỗi test xoá các CV đã tạo và chuyển JD sang `closed`, kể cả khi assertion lỗi. Nếu dọn thất bại, test báo lỗi kèm ID cần xử lý thủ công. JD đóng vẫn có thể còn trong cơ sở dữ liệu cvmatch; matching run cũng có thể được lưu ở phía cvmatch. Nếu tiến trình bị ngắt hoặc mạng lỗi sau khi máy chủ đã ghi nhưng trước khi trả ID, cần kiểm tra và dọn thủ công trong môi trường thử.

Chạy toàn bộ test recruitment-service (vẫn bật test live khi URL được đặt):

```sh
mvn -q -pl recruitment-service test -Dmaven.compiler.proc=full -Dsurefire.failIfNoSpecifiedTests=false
```

## Thử tay trên giao diện

Chuẩn bị môi trường ứng dụng, cơ sở dữ liệu, object storage, dịch vụ trích xuất AI và cvmatch hoạt động; tài khoản công ty có quyền `COM_CV_IMPORT:VIEW`, `EDIT` (và `DELETE` nếu muốn dọn); ít nhất một tin tuyển dụng đang mở thuộc công ty. Chuẩn bị 1–2 CV PDF **tổng hợp**, có văn bản đọc được, tối đa 10 MB và 10 trang mỗi file, không dùng thông tin cá nhân thật. Mỗi đợt tối đa 50 CV. Cần có sự đồng ý phù hợp trước khi tải CV thực tế.

1. Đăng nhập cổng công ty, mở **Nhập CV hàng loạt** (`/recruiter/cv-imports`), chọn **Tạo đợt**, nhập tên và xác nhận đồng ý xử lý CV.
2. Mở đợt, chọn hoặc kéo thả PDF vào vùng tải lên. Đợi hàng đợi gửi xong và trạng thái từng CV chuyển từ **Đang chờ / Đang trích xuất** sang **Sẵn sàng**; xem lý do và thử lại nếu có lỗi phù hợp.
3. Chọn **Chạy matching**. Theo dõi tiến độ số tin đã xử lý; cần ít nhất một CV sẵn sàng và một tin đang mở.
4. Khi lượt kết thúc, xem kết quả **Theo CV** hoặc **Theo tin**, điểm, mức phù hợp và phần giải thích; chọn **Hiện tất cả** để thấy cả mức thấp. Kiểm tra CV mới thêm sau lượt trước được báo chưa ghép và chạy lại nếu cần.
5. Nếu có quyền xoá, xoá CV hoặc đợt thử sau khi hoàn tất; kiểm tra trạng thái dọn trong môi trường thử nếu dịch vụ ngoài gặp lỗi.

Test live ở trên chỉ xác nhận hợp đồng với cvmatch; không thay thế kiểm thử UI, phân quyền hay cách ly dữ liệu giữa hai công ty trong ứng dụng.
