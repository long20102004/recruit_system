> **Lỗi thời (2026-12-03):** biểu đồ đã vẽ lại theo làn tác nhân (Candidate/HR/System) theo mẫu `template.pdf`; bảng đối chiếu dưới đây mô tả bản cũ theo lớp code. Spec hiện hành: `specs/10_HoatDong/ACT-M6.json` (trường `src` của từng node).

# ACT-M6 — Biểu đồ hoạt động: Xử lý đơn ứng tuyển

**Bước 1.** Xác định 3 làn (swimlane) cho chức năng xử lý đơn ứng tuyển: `Nhà tuyển dụng`, `recruitment-service`, và `notification-service`.

**Bước 2.** Xác định các hoạt động trong từng làn:
- **Nhà tuyển dụng:** bắt đầu từ danh sách đơn (`RecruiterCandidatesPage.tsx`), chọn đơn để xem chi tiết (`RecruiterApplicationDetailPage.tsx`); có thể chọn xem đối sánh hoặc tải CV PDF trước khi chọn trạng thái mới và ghi chú; nhận thông báo lỗi hoặc trạng thái mới trên giao diện.
- **recruitment-service:**
  - Nếu xem đối sánh: `MatchingController.refreshForJob()` / `matchesForJob()`.
  - Nếu tải CV: `ApplicationServiceImpl.loadCvFile()` gọi `StorageService.presignGet()` tạo link ký tạm R2.
  - Khi cập nhật trạng thái: `ApplicationsController.updateStatus()` gọi `ApplicationServiceImpl.updateStatus()` → `transitionStatus()`. Nếu bước chuyển không hợp lệ thì ném `ApiException(BAD_REQUEST)`; nếu hợp lệ thì lưu `JobApplication`, lưu `ApplicationStatusHistory`, và gọi `NotificationOutbox.publish()` → `OutboxWriter.add()` ghi vào `outbox_events` trong cùng giao dịch.
- **notification-service:** nhận sự kiện từ RabbitMQ (do `OutboxRelay` đẩy), tạo thông báo in-app và gửi email cho ứng viên.

Ta được biểu đồ hoạt động xử lý đơn ứng tuyển:

## Bảng truy vết

| Phần tử | Nguồn (`file:dòng`) |
|---|---|
| `RecruiterCandidatesPage.tsx` | `frontend/src/pages/recruiter/RecruiterCandidatesPage.tsx:43` |
| `RecruiterApplicationDetailPage.tsx` | `frontend/src/pages/recruiter/RecruiterApplicationDetailPage.tsx:50, 127-170` |
| `MatchingController.refreshForJob()` | `backend/recruitment-service/src/main/java/recruit/demo/controller/MatchingController.java:48` |
| `ApplicationServiceImpl.loadCvFile()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:237-255` |
| `StorageService.presignGet()` | `backend/recruitment-service/src/main/java/recruit/demo/storage/StorageService.java:23` |
| `ApplicationsController.updateStatus()` | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:100-103` |
| `ApplicationServiceImpl.updateStatus()` / `transitionStatus()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:158-165, 257-301` |
| `NotificationOutbox.publish()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/NotificationOutbox.java:16-39` |
| `OutboxWriter.add()` | `backend/common/src/main/java/recruit/demo/messaging/OutboxWriter.java:21-39` |

### Câu hỏi mở
- `[cần xác nhận]` `RecruiterApplicationDetailPage.tsx` dòng 131 hiện gọi `updateMockApplicationStatus()` (dữ liệu mock) thay vì `applicationsApi.updateStatus()` (`client.ts:366`); biểu đồ bám luồng thật qua `ApplicationsController.updateStatus()`.
