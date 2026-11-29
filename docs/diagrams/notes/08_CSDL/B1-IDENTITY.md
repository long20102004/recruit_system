# B1-IDENTITY — Thiết kế CSDL identity-service

## Các bước suy ra biểu đồ

- **Bước 1. Xác định các bảng thuộc CSDL `hirelens_identity`:** Áp dụng tuần tự các migration Flyway của `identity-service` (`V1__schema.sql`, `V3__role_chosen_once.sql`, `V4__auth_flow.sql`, `V5__rbac.sql`, `V6__google_login.sql`, `V7__account_settings.sql`, `V9__cv_template_permission.sql`; bỏ qua `V2__seed.sql` và dữ liệu seed) kết hợp đối chiếu các JPA entity (`User.java`, `AppRole.java`, `AppPermission.java`, `NotificationPreference.java`, `AuditLog.java`), thu được 6 bảng: `users`, `roles`, `permissions`, `role_permissions`, `notification_preferences`, `audit_logs`.
- **Bước 2. Xác định các cột và kiểu dữ liệu thật:** Giữ nguyên tên cột, kiểu SQL MySQL, ràng buộc `NOT NULL`/`NULL`, `UNIQUE` và giá trị `DEFAULT` theo DDL mới nhất sau khi gộp tất cả các lệnh `ALTER TABLE` (bảng `users` nhận thêm `role_chosen`, `email_verified_at`, `locked_reason`, `locked_at`, `sessions_valid_after`, `google_sub`, `date_of_birth`, `gender`, `password_set`).
- **Bước 3. Xác định quan hệ giữa các bảng:**
  - `roles` 1 – n `users` (mỗi tài khoản gán một vai trò qua `users.role`).
  - `roles` 1 – n `role_permissions` và `permissions` 1 – n `role_permissions` (bảng trung gian phân quyền n – n giữa vai trò và quyền).
  - `users` 1 – n `notification_preferences` (mỗi người dùng cấu hình bật/tắt theo từng `type`).
  - `users` 1 – n `audit_logs` (quan hệ logic qua `actor_user_id`, lưu vết thao tác quản trị).
- **Bước 4. Xác định khóa chính, khóa ngoại và tham chiếu chéo service:**
  - Khóa chính: `users.id`, `audit_logs.id` (`INT AUTO_INCREMENT`); `roles.code`, `permissions.code`; khóa chính phức hợp `role_permissions(role_code, permission_code)` và `notification_preferences(user_id, type)`.
  - Khóa ngoại vật lý trong DDL (`logical: false`): `fk_users_role`, `fk_role_permissions_role`, `fk_role_permissions_permission`, `fk_notif_pref_user`.
  - Tham chiếu liên service từ các CSDL khác (`candidate_profiles.user_id`, `recruiter_profiles.user_id`, `jobs.created_by`, `interview_sessions.candidate_user_id`, `notifications.user_id`) chỉ là liên kết logic qua ID, không vẽ trên sơ đồ.
- **Bước 5. Kiểm tra thuộc tính dư thừa:** Các cột đều ánh xạ trực tiếp tới entity JPA đang vận hành (`ddl-auto=validate`), không loại bỏ cột.

Ta được biểu đồ thiết kế CSDL identity-service:

## Bảng truy vết phần tử

| Phần tử | Loại | Nguồn truy vết |
|---|---|---|
| `users` | Bảng | `backend/identity-service/src/main/resources/db/migration/V1__schema.sql:1-14`; `V3__role_chosen_once.sql:2`; `V4__auth_flow.sql:3-6`; `V6__google_login.sql:3`; `V7__account_settings.sql:3-6` |
| `roles` | Bảng | `backend/identity-service/src/main/resources/db/migration/V5__rbac.sql:2-6` |
| `permissions` | Bảng | `backend/identity-service/src/main/resources/db/migration/V5__rbac.sql:8-12` |
| `role_permissions` | Bảng | `backend/identity-service/src/main/resources/db/migration/V5__rbac.sql:14-20` |
| `notification_preferences` | Bảng | `backend/identity-service/src/main/resources/db/migration/V7__account_settings.sql:9-16` |
| `audit_logs` | Bảng | `backend/identity-service/src/main/java/recruit/demo/entity/AuditLog.java:10-44` |
| `users.role → roles.code` | FK vật lý (`fk_users_role`) | `backend/identity-service/src/main/resources/db/migration/V5__rbac.sql:59` |
| `role_permissions.role_code → roles.code` | FK vật lý (`fk_role_permissions_role`) | `backend/identity-service/src/main/resources/db/migration/V5__rbac.sql:18` |
| `role_permissions.permission_code → permissions.code` | FK vật lý (`fk_role_permissions_permission`) | `backend/identity-service/src/main/resources/db/migration/V5__rbac.sql:19` |
| `notification_preferences.user_id → users.id` | FK vật lý (`fk_notif_pref_user`) | `backend/identity-service/src/main/resources/db/migration/V7__account_settings.sql:15` |
| `audit_logs.actor_user_id → users.id` | Quan hệ logic | `backend/identity-service/src/main/java/recruit/demo/entity/AuditLog.java:35` |

## Mâu thuẫn / khác biệt tài liệu và source

1. **`docs/schema.dbml` đã lỗi thời:** Chỉ mô tả bảng `users` ở trạng thái V3, thiếu các cột V4/V6/V7 và thiếu 5 bảng `roles`, `permissions`, `role_permissions`, `notification_preferences`, `audit_logs`; đồng thời gộp nhầm bảng của `recruitment-service` vào nhóm `nguoi_dung`.
2. **`users.updated_at` giữa DDL và JPA entity:** `V1__schema.sql:10` khai báo `NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP`, trong khi `User.java:87` ghi `@Column(name = "updated_at", nullable = false)`. Spec giữ `nullable: true` theo DDL Flyway.
3. **`UserStatus` trong báo cáo:** `docs/reports/report_src/content_ch2.py:317` viết `(ACTIVE, LOCKED)`, trong khi DDL `V1__schema.sql:12` và `UserStatus.java` dùng `('ACTIVE', 'INACTIVE', 'BANNED')`.

## Open questions

- Chưa đọc được file Flyway V8 tạo bảng `audit_logs` (không chạy shell để liệt kê thư mục); cấu trúc `audit_logs` suy từ `AuditLog.java`, cần kiểm tra lại DDL V8 để xác nhận `actor_user_id` có ràng buộc `FOREIGN KEY` vật lý hay không.
