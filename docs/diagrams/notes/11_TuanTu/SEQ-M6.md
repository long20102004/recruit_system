# SEQ-M6 — Biểu đồ tuần tự: Nhà tuyển dụng xử lý đơn ứng tuyển

**Bước 1.** Xác định 7 lifeline từ trái sang phải:
- `Nhà tuyển dụng` (`actor`)
- `:RecruiterApplicationDetailPage.tsx` (`boundary`)
- `:ApplicationsController` (`control`)
- `:ApplicationServiceImpl` (`control`)
- `:JobApplication` (`entity`)
- `:ApplicationStatusHistory` (`entity`)
- `:OutboxWriter` (`control`)

**Bước 2. Kịch bản V3 (kèm khung `alt` cho bước chuyển không hợp lệ):**
1–5. Nhà tuyển dụng chọn trạng thái mới và bấm cập nhật; `RecruiterApplicationDetailPage.tsx` gửi `PATCH /api/applications/{id}/status` tới `ApplicationsController.updateStatus()` → `ApplicationServiceImpl.transitionStatus(app, next, note, actor)`.
6–15 (`[Chuyển trạng thái hợp lệ]`): `ApplicationServiceImpl` cập nhật `JobApplication` (`setStatus(next)` / `save(app)`), ghi `ApplicationStatusHistory` (`builder()` / `save(history)`), gọi `NotificationOutbox.publish()` → `OutboxWriter.add(event)` thực hiện `INSERT INTO outbox_events`, rồi trả `ApplicationDetailResponse` (HTTP 200) về giao diện hiển thị cho nhà tuyển dụng.
16–18 (`[Bước chuyển không hợp lệ]`): `ApplicationServiceImpl` ném `ApiException(400)`, trả HTTP 400 về giao diện để hiển thị toast lỗi.

Ta được biểu đồ tuần tự xử lý đơn ứng tuyển:

## Bảng truy vết

| Phần tử | Nguồn (`file:dòng`) |
|---|---|
| `:RecruiterApplicationDetailPage.tsx` | `frontend/src/pages/recruiter/RecruiterApplicationDetailPage.tsx:50, 127-143` |
| `:ApplicationsController` | `backend/recruitment-service/src/main/java/recruit/demo/controller/ApplicationsController.java:19, 100-103` |
| `:ApplicationServiceImpl` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:40, 158-165, 257-301` |
| `:JobApplication` | `backend/recruitment-service/src/main/java/recruit/demo/entity/JobApplication.java:18` |
| `:ApplicationStatusHistory` | `backend/recruitment-service/src/main/java/recruit/demo/entity/ApplicationStatusHistory.java:16` |
| `:OutboxWriter` | `backend/common/src/main/java/recruit/demo/messaging/OutboxWriter.java:11, 21-39` |

### Câu hỏi mở
- `[cần xác nhận]` `RecruiterApplicationDetailPage.tsx` hiện gọi `updateMockApplicationStatus()` ở dòng 131 thay vì `applicationsApi.updateStatus()` (`client.ts:366`); biểu đồ bám luồng thật của backend.
