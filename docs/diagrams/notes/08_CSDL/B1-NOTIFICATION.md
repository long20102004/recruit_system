# B1-NOTIFICATION — Thiết kế CSDL notification-service

## Các bước suy ra biểu đồ

- **Bước 1. Xác định các bảng thuộc CSDL `hirelens_notification`:** Áp dụng tuần tự các migration Flyway của `notification-service` (`V1__notifications.sql`, `V2__email_backoff.sql`) và đối chiếu với `NotificationEntity.java`, `EmailDeliveryEntity.java`, thu được đúng 2 bảng: `notifications` và `email_deliveries`.
- **Bước 2. Xác định các cột và kiểu dữ liệu thật:** Giữ nguyên kiểu SQL MySQL, ràng buộc `NOT NULL`/`NULL`, `DEFAULT` và các cột bổ sung ở `V2__email_backoff.sql` (`email_deliveries.next_attempt_at` kiểu `TIMESTAMP NULL`). Cả hai bảng đều có ràng buộc duy nhất phức hợp `(event_id, user_id)` để chống xử lý trùng sự kiện RabbitMQ.
- **Bước 3. Xác định quan hệ giữa các bảng:** `notifications` `1` – `n` `email_deliveries` qua `notification_id` (mỗi thông báo có thể tạo tác vụ gửi email tương ứng, hoặc gửi email độc lập khi `notification_id` là `NULL`).
- **Bước 4. Xác định khóa chính, khóa ngoại và tham chiếu chéo service:**
  - Khóa chính: `notifications.id` và `email_deliveries.id` (`BIGINT AUTO_INCREMENT`).
  - DDL không khai báo `FOREIGN KEY` vật lý trên `email_deliveries.notification_id`, do đó biểu diễn quan hệ bằng `logical: true`.
  - Tham chiếu liên service: `user_id` ở cả hai bảng trỏ logic tới `users.id` của `identity-service` (`hirelens_identity`), không vẽ quan hệ trên sơ đồ.
- **Bước 5. Kiểm tra thuộc tính dư thừa:** Không có cột dư thừa; `email_deliveries` lưu bản chụp `recipient_email`, `recipient_name`, `subject`, `body_text` để worker gửi lại độc lập theo lịch backoff mà không phụ thuộc RPC sang `identity-service`.

Ta được biểu đồ thiết kế CSDL notification-service:

## Bảng truy vết phần tử

| Phần tử | Loại | Nguồn truy vết |
|---|---|---|
| `notifications` | Bảng | `backend/notification-service/src/main/resources/db/migration/V1__notifications.sql:1-16`; `backend/notification-service/src/main/java/recruit/demo/entity/NotificationEntity.java:13-55` |
| `email_deliveries` | Bảng | `backend/notification-service/src/main/resources/db/migration/V1__notifications.sql:18-35`; `V2__email_backoff.sql:2`; `EmailDeliveryEntity.java:10-66` |
| `email_deliveries.notification_id → notifications.id` | Quan hệ logic (`1 – n`) | `backend/notification-service/src/main/resources/db/migration/V1__notifications.sql:20` |

## Mâu thuẫn / khác biệt tài liệu và source

- `docs/schema.dbml` chưa bao gồm hai bảng của `notification-service` do dịch vụ thông báo được tách bổ sung sau bản schema cũ.
- Nội dung `docs/reports/report_src/content_missing.py:85-89` và `content_ch2.py:862` khớp hoàn toàn với DDL `V1__notifications.sql` + `V2__email_backoff.sql`.

## Open questions

- Không có.
