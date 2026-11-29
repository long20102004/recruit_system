# UC-M6 — Nhà tuyển dụng xử lý đơn ứng tuyển

## Bước 1. Sao chép use case và actor liên quan
Actor là **Nhà tuyển dụng** (kế thừa actor cha **Thành viên** bằng generalization), tương tác với chức năng chính **Xử lý đơn ứng tuyển** trên trang `RecruiterCandidatesPage.tsx` và `RecruiterApplicationDetailPage.tsx`.

## Bước 2. Xác định các use case chi tiết theo giao diện
Nhà tuyển dụng mở danh sách đơn ứng tuyển theo tin, xem chi tiết một đơn cùng CV gửi kèm, và thực hiện chuyển trạng thái đơn (`REVIEWING`, `INTERVIEW`, `HIRED`, `REJECTED`). Ngoài luồng chính, nhà tuyển dụng có thể tùy chọn ghi chú và đánh giá đơn, tải tệp CV qua link ký tạm, chạy xếp hạng ứng viên bằng AI (`cvmatch`), hoặc chuyển trạng thái hàng loạt cho nhiều đơn.

## Bước 3. Xác định quan hệ với use case chính
- `<<include>>` từ **Xử lý đơn ứng tuyển** tới: **Xem danh sách đơn**, **Xem chi tiết đơn và CV**, **Chuyển trạng thái đơn**.
- `<<extend>>` tới **Xử lý đơn ứng tuyển** tại các extension point tương ứng: **Ghi chú đơn**, **Tải CV (link ký tạm)**, **Xếp hạng ứng viên (cvmatch)**, **Chuyển trạng thái hàng loạt**.

## Bước 4. Mô tả các use case
- **Xử lý đơn ứng tuyển:** cho phép nhà tuyển dụng theo dõi, đánh giá và cập nhật trạng thái đơn ứng tuyển của tin thuộc công ty mình.
- **Xem danh sách đơn:** cho phép nhà tuyển dụng lọc và xem danh sách đơn đã nộp theo tin và trạng thái.
- **Xem chi tiết đơn và CV:** cho phép nhà tuyển dụng xem thông tin ứng viên, thư giới thiệu, CV và lịch sử trạng thái.
- **Chuyển trạng thái đơn:** cho phép nhà tuyển dụng chuyển trạng thái hợp lệ, ghi lịch sử và phát sự kiện outbox thông báo cho ứng viên.
- **Ghi chú đơn:** cho phép nhà tuyển dụng lưu điểm đánh giá (0–5) và ghi chú nội bộ cho đơn.
- **Tải CV (link ký tạm):** cho phép nhà tuyển dụng lấy URL ký tạm từ R2 để tải tệp CV của ứng viên.
- **Xếp hạng ứng viên (cvmatch):** cho phép nhà tuyển dụng gọi dịch vụ đối sánh để xếp hạng các đơn của tin.
- **Chuyển trạng thái hàng loạt:** cho phép nhà tuyển dụng cập nhật cùng lúc trạng thái cho nhiều đơn đã chọn.

Ta được biểu đồ use case chi tiết chức năng “Nhà tuyển dụng xử lý đơn ứng tuyển”:

### Truy vết
| Phần tử/quan hệ | Nguồn |
|---|---|
| Actor Thành viên, Nhà tuyển dụng | `frontend/src/App.tsx:51`, `frontend/src/App.tsx:207` |
| Xử lý đơn ứng tuyển | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:257` |
| Xem danh sách đơn | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:41`, `RecruiterCandidatesPage.tsx:56` |
| Xem chi tiết đơn và CV | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:94`, `RecruiterApplicationDetailPage.tsx:50` |
| Chuyển trạng thái đơn | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:100` |
| Ghi chú đơn | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:119`, `ApplicationServiceImpl.java:211` |
| Tải CV (link ký tạm) | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:132`, `ApplicationServiceImpl.java:237` |
| Xếp hạng ứng viên (cvmatch) | `backend/recruitment-service/src/main/java/recruit/demo/controller/MatchingController.java:48` |
| Chuyển trạng thái hàng loạt | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:107`, `ApplicationServiceImpl.java:169` |
