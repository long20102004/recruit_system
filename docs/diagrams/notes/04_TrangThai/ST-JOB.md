# ST-JOB — Biểu đồ trạng thái Tin tuyển dụng

**Bước 1.** Căn cứ enum `JobStatus`, lớp `JobServiceImpl` và tác vụ định kỳ `JobExpirationScheduler` trong `recruitment-service`, xác định các trạng thái của thực thể `Job`:
- `DRAFT` (Nháp): tin mới tạo chưa đăng hoặc được lưu nháp.
- `PUBLISHED` (Đang tuyển): tin đang mở hiển thị công khai và cho phép ứng viên nộp đơn (yêu cầu công ty ở trạng thái `ACTIVE`).
- `CLOSED` (Đã đóng): tin do nhà tuyển dụng chủ động đóng lại.
- `EXPIRED` (Hết hạn): tin đã quá hạn nộp hồ sơ (`deadline < hiện tại`).
- `LOCKED` (Bị khoá): tin bị quản trị viên khoá do vi phạm quy định.

**Bước 2.** Xác định các chuyển trạng thái theo mã nguồn hiện tại:
- Khi nhà tuyển dụng gọi `create()`, tin được tạo ở trạng thái `DRAFT` (mặc định) hoặc `PUBLISHED` nếu công ty đang `ACTIVE`.
- Từ `DRAFT`, tin có thể chuyển sang `PUBLISHED` qua `updateStatus()` hoặc `renew()` (khi công ty `ACTIVE`), hoặc bị xoá vĩnh viễn qua `delete()` nếu chưa có ứng viên nộp đơn.
- Tại `PUBLISHED`, nhà tuyển dụng có thể đóng tin sang `CLOSED` qua `updateStatus()`, hoặc hệ thống tự động chuyển sang `EXPIRED` qua `JobExpirationScheduler.expireOverdueJobs()` khi quá `deadline`.
- Từ `CLOSED` hoặc `EXPIRED`, nhà tuyển dụng có thể mở lại hoặc gia hạn hạn nộp mới ở tương lai qua `renew()` (hoặc `updateStatus()`) để đưa về `PUBLISHED` nếu công ty đang `ACTIVE`.
- Quản trị viên có thể gọi `lockJob()` (bắt buộc nhập lý do) để chuyển tin sang `LOCKED`, đồng thời ghi nhật ký quản trị và gửi thông báo qua `NotificationOutbox`. Khi ở trạng thái `LOCKED`, nhà tuyển dụng bị chặn sửa, đổi trạng thái hoặc gia hạn.
- Khi quản trị viên gọi `unlockJob()`, hệ thống xoá thông tin khoá và khôi phục về `EXPIRED` (nếu đã quá `deadline`) hoặc `PUBLISHED` (nếu còn hạn).
- *Ghi chú đối chiếu tài liệu:* Tài liệu mô tả cũ coi trạng thái khoá là cờ riêng; trong mã nguồn hiện tại `LOCKED` là một giá trị chính thức của enum `JobStatus`.

Ta được biểu đồ trạng thái Tin tuyển dụng:

| Phần tử | Mã nguồn (`file:dòng`) |
|---|---|
| Enum `JobStatus` (`DRAFT`, `PUBLISHED`, `CLOSED`, `EXPIRED`, `LOCKED`) | `backend/recruitment-service/src/main/java/recruit/demo/enums/JobStatus.java:3-8` |
| `create()` -> `DRAFT` / `PUBLISHED` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:129-169` |
| `delete()` (`DRAFT` -> kết thúc) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:234-245` |
| `updateStatus()` (`DRAFT` ↔ `PUBLISHED` ↔ `CLOSED`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:249-270` |
| `renew()` (`EXPIRED`/`CLOSED`/`DRAFT` -> `PUBLISHED`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:274-296` |
| `expireOverdueJobs()` (`PUBLISHED` -> `EXPIRED`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobExpirationScheduler.java:27-38` |
| `lockJob()` (-> `LOCKED`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:332-366` |
| `unlockJob()` (`LOCKED` -> `PUBLISHED` / `EXPIRED`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:370-388` |
