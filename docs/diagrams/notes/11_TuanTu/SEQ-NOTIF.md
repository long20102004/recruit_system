# SEQ-NOTIF — Biểu đồ tuần tự Gửi thông báo qua Transactional Outbox và RabbitMQ

**Bước 1.** Xác định 7 lifeline tham gia luồng gửi thông báo bất đồng bộ đảm bảo tin cậy bằng mẫu Transactional Outbox (giới hạn đọc trên một trang A4):
1. `:ApplicationServiceImpl` (`control`): dịch vụ nghiệp vụ cập nhật trạng thái đơn ứng tuyển.
2. `:OutboxWriter` (`control`): thành phần dùng chung (`common`) ghi bản ghi sự kiện vào bảng `outbox_events` trong cùng giao dịch CSDL.
3. `:OutboxRelay` (`control`): tác vụ định kỳ đọc hàng chờ `outbox_events` và đẩy sang RabbitMQ.
4. `:RabbitMQ (hirelens.events)` (`control`): broker nhận thông điệp tại exchange `hirelens.events` với publisher confirm.
5. `:NotificationConsumer` (`control`): bộ lắng nghe hàng đợi `notification.events` trong `notification-service`.
6. `:SseHub` (`control`): bộ quản lý kết nối `SseEmitter` đẩy thông báo thời gian thực.
7. `Trình duyệt` (`actor`): client người dùng nhận luồng SSE.

**Bước 2.** Kịch bản tương tác chi tiết:
1. `:ApplicationServiceImpl` thực thi `transitionStatus()` cập nhật trạng thái đơn và gọi `NotificationOutbox.publish()` → `OutboxWriter.add(rk, event)`.
2. `:OutboxWriter` thực hiện `INSERT INTO outbox_events` trong cùng transaction với nghiệp vụ rồi trả về `eventId`.
3. Định kỳ, `:OutboxRelay` chạy `relayBatch()` truy vấn các dòng chưa gửi với `SELECT ... FOR UPDATE SKIP LOCKED`, sau đó gọi `rabbitTemplate.send(hirelens.events, routingKey, msg)`.
4. Khối `alt` kiểm tra kết quả publisher confirm: nếu broker `ack` và route thành công (`[ack && routed]`), `:OutboxRelay` cập nhật `published_at`; nếu `nack` hoặc bị trả về (`[lỗi hoặc unroutable]`), gọi `recordFailure()` tăng `attempts` để thử lại lượt sau.
5. `:RabbitMQ` đẩy thông điệp bất đồng bộ tới `:NotificationConsumer.onMessage(Message)`.
6. `:NotificationConsumer` giải mã `parseEvent()` và gọi `identityServiceClient.getNotificationContext()` lấy cấu hình kênh nhận và email người dùng.
7. Khối `opt [ctx.isInApp()]`: lưu `NotificationEntity` (kiểm tra trùng theo `event_id, user_id`), gọi `:SseHub.pushNotification()`, và `:SseHub` đẩy sự kiện SSE `notification` + `unread` tới `Trình duyệt`.
8. Khối `opt [ctx.isEmailEnabled()]`: lưu `EmailDeliveryEntity` với trạng thái `PENDING` để `EmailDeliveryWorker` gửi SMTP định kỳ (mỗi 5 giây, tối đa 5 lần với backoff 30s–4m).

Ta được biểu đồ tuần tự Gửi thông báo qua Transactional Outbox và RabbitMQ:

| Phần tử / Thông điệp | Mã nguồn (`file:dòng`) |
|---|---|
| `ApplicationServiceImpl.transitionStatus()` & `NotificationOutbox.publish()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:257-300` |
| `OutboxWriter.add()` (`INSERT outbox_events`) | `backend/common/src/main/java/recruit/demo/messaging/OutboxWriter.java:21-39` |
| `OutboxRelay.relayBatch()` (`FOR UPDATE SKIP LOCKED`) | `backend/common/src/main/java/recruit/demo/messaging/OutboxRelay.java:39-56` |
| `OutboxRelay.publishOne()` (publisher confirm & `recordFailure`) | `backend/common/src/main/java/recruit/demo/messaging/OutboxRelay.java:59-93` |
| `NotificationConstants.EXCHANGE` (`hirelens.events`) | `backend/common/src/main/java/recruit/demo/messaging/NotificationConstants.java:8` |
| `NotificationConsumer.onMessage()` & `processRecipient()` | `backend/notification-service/src/main/java/recruit/demo/service/NotificationConsumer.java:39-135` |
| `NotificationEntity` | `backend/notification-service/src/main/java/recruit/demo/entity/NotificationEntity.java:19-63` |
| `EmailDeliveryEntity` | `backend/notification-service/src/main/java/recruit/demo/entity/EmailDeliveryEntity.java:16-77` |
| `SseHub.pushNotification()` | `backend/notification-service/src/main/java/recruit/demo/service/SseHub.java:41-55` |
| `EmailDeliveryWorker.processPendingEmails()` (ghi chú) | `backend/notification-service/src/main/java/recruit/demo/service/EmailDeliveryWorker.java:31-66` |
