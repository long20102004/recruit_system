# ST-APP — Biểu đồ trạng thái Đơn ứng tuyển

**Bước 1.** Căn cứ enum `ApplicationStatus` và lớp dịch vụ `ApplicationServiceImpl` trong `recruitment-service`, xác định các trạng thái trong vòng đời của thực thể `JobApplication`:
- `SUBMITTED` (Đã nộp): trạng thái khởi tạo khi ứng viên nộp đơn qua `apply()`.
- `REVIEWING` (Đang xem xét): nhà tuyển dụng bắt đầu xem xét hồ sơ.
- `INTERVIEW` (Phỏng vấn): nhà tuyển dụng mời ứng viên tham gia phỏng vấn.
- `HIRED` (Đã tuyển): trạng thái kết thúc khi ứng viên được tuyển.
- `REJECTED` (Từ chối): trạng thái kết thúc khi đơn bị từ chối.
- `WITHDRAWN` (Đã rút): trạng thái kết thúc khi ứng viên chủ động rút đơn.

**Bước 2.** Xác định các bước chuyển trạng thái hợp lệ theo `transitionStatus()` và `withdraw()` trong `ApplicationServiceImpl`:
- Khi ứng viên gọi `apply()` vào tin `PUBLISHED` (chưa từng ứng tuyển tin đó), hệ thống tạo đơn ở trạng thái `SUBMITTED` và ghi nhận vào `ApplicationStatusHistory`.
- Tại `SUBMITTED`, nhà tuyển dụng sở hữu tin có thể chuyển sang `REVIEWING`, `INTERVIEW` hoặc `REJECTED`.
- Tại `REVIEWING`, nhà tuyển dụng có thể chuyển sang `INTERVIEW`, `HIRED` hoặc `REJECTED`.
- Tại `INTERVIEW`, nhà tuyển dụng có thể chuyển sang `HIRED` hoặc `REJECTED`.
- Tại bất kỳ trạng thái nào chưa kết thúc (`SUBMITTED`, `REVIEWING`, `INTERVIEW`), ứng viên chủ đơn có thể gọi `withdraw()` để chuyển sang `WITHDRAWN`.
- Mọi lần chuyển qua `transitionStatus()` đều lưu lịch sử `ApplicationStatusHistory`; riêng các trạng thái `REVIEWING`, `INTERVIEW`, `HIRED`, `REJECTED` còn ghi sự kiện vào `NotificationOutbox` để thông báo cho ứng viên.
- Ba trạng thái `HIRED`, `REJECTED`, `WITHDRAWN` là trạng thái kết thúc, không thể chuyển tiếp hoặc rút đơn.

Ta được biểu đồ trạng thái Đơn ứng tuyển:

| Phần tử | Mã nguồn (`file:dòng`) |
|---|---|
| `initial`, `apply()` -> `SUBMITTED` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:64-95` |
| `SUBMITTED` | `backend/recruitment-service/src/main/java/recruit/demo/enums/ApplicationStatus.java:4` |
| `REVIEWING` | `backend/recruitment-service/src/main/java/recruit/demo/enums/ApplicationStatus.java:5` |
| `INTERVIEW` | `backend/recruitment-service/src/main/java/recruit/demo/enums/ApplicationStatus.java:6` |
| `REJECTED` | `backend/recruitment-service/src/main/java/recruit/demo/enums/ApplicationStatus.java:7` |
| `HIRED` | `backend/recruitment-service/src/main/java/recruit/demo/enums/ApplicationStatus.java:8` |
| `WITHDRAWN` | `backend/recruitment-service/src/main/java/recruit/demo/enums/ApplicationStatus.java:9` |
| `withdraw()` (`SUBMITTED`/`REVIEWING`/`INTERVIEW` -> `WITHDRAWN`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:184-207` |
| `transitionStatus()` & `NotificationOutbox.publish()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:257-300` |
