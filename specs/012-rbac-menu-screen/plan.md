# Plan · 012 RBAC

## Mô hình

```
users (account_type, company_id) ──< user_roles >── roles (scope, portal, company_id)
                                                      └──< role_screen_actions >── screens ──< screen_routes
                                                                (action)             └── menus (2 cấp)
```

Authority gửi xuống các service: `"<SCREEN>:<ACTION>"`, vd `COM_JOBS:EDIT`.

## Dữ liệu (identity, `V10__rbac_menu_screen.sql`)

| Bảng | Cột chính |
|---|---|
| `users` | `role` → `account_type` SYSTEM/COMPANY/CANDIDATE; thêm `company_id` NULL |
| `roles` | `id`, `code`, `name`, `description`, `scope` DEFAULT/SYSTEM/COMPANY, `portal`, `company_id` NULL, `status`; UNIQUE (`company_id`, `code`), mã DEFAULT/SYSTEM duy nhất toàn cục (kiểm tra ở service vì MySQL coi NULL là khác nhau) |
| `user_roles` | `user_id`, `role_id` |
| `action_types` | VIEW, EDIT, DELETE |
| `menus` | `id`, `code`, `name`, `parent_id`, `portal`, `position`, `icon`, `sort_order`, `visible`, `screen_id` hoặc `link_path` |
| `screens` | `id`, `code`, `name`, `portal`, `actions` hỗ trợ, `active`, `built_in` |
| `screen_routes` | `screen_id`, `path`, `action_code` |
| `role_screen_actions` | `role_id`, `screen_id`, `action_code` |
| `company_invitations` | `company_id`, `email`, `invited_by`, `token_hash`, `expires_at`, `status` PENDING/ACCEPTED/DECLINED/REVOKED |
| `company_invitation_roles` | `invitation_id`, `role_id` |

`company_id` trỏ tới recruitment, không có FK. **Nguồn gốc thành viên là `users.company_id`**; `recruiter_profiles` chỉ còn để
chép sang một lần qua `POST /internal/users/{id}/company` (`CompanyLinkBackfill`, cột `linked`). Dòng đã chép không chép lại,
nếu không người bị gỡ sẽ tự vào lại công ty.

**Đổi tên vai trò theo đúng thứ tự:** `ADMIN` → `SUPER_ADMIN` **trước**, `RECRUITER` → `ADMIN` **sau**.

## Backend

- Dùng thẳng `@PreAuthorize("hasAnyAuthority('COM_JOBS:EDIT')")` trên từng API theo `seed-data.md`; `UserPrincipal` không phát
  `ROLE_*`, nên `hasRole(...)` còn sót (nếu có) luôn bị từ chối.
- Thay các kiểm tra trong service: `InterviewServiceImpl`, `MatchingServiceImpl`, `ApplicationServiceImpl`
  (`matching:run`, `matching:run-pool`, `matching:read-all`, `interview:read-*`).
- `UserSnapshot`/`UserPrincipal`: `accountType`, `companyId`, `grants`; cache Redis đổi tiền tố `auth:user:v4:`.
- Dữ liệu theo công ty: thay `createdById = người gọi` bằng `job.company = công ty của người gọi` ở `JobServiceImpl`,
  `ApplicationServiceImpl`, `MatchingServiceImpl`, `DashboardServiceImpl`, `InternalRecruitmentController`,
  các query trong `JobRepository`, `JobApplicationRepository`. Thông báo vẫn gửi người tạo tin.
- `ProfileProvisioningServiceImpl`: chỉ tạo công ty cho người tự đăng ký, không cho người vào bằng lời mời.
- Lời mời: email theo cơ chế sẵn có của identity; thông báo trên hệ thống qua outbox + RabbitMQ
  (`NotificationType.COMPANY_INVITE`, mặc định chỉ hiện trên hệ thống vì email do identity gửi). identity-service chưa có bảng `outbox_events` (mới chỉ recruitment có) nên `V14` tạo và bật relay. Nếu người nhận chưa có tài khoản thì chỉ gửi email.

### API mới

| API | Cần |
|---|---|
| `GET /api/account/menus` (menu của mình; quyền nằm trong `/api/auth/me`) | đăng nhập |
| `/api/admin/rbac/menus`, `/screens` (GET/POST/PUT/DELETE), `GET /actions` | `SYS_MENUS`, `SYS_SCREENS`, `SYS_ACTIONS` |
| `/api/admin/rbac/roles` (tạo/sửa kèm ma trận), `GET /{id}/matrix`, `GET /matrix-template` | `SYS_ROLES` |
| `GET`/`PUT /api/admin/users/{id}/roles` (≥ 1 vai trò, đúng khu), `POST /{id}/reset-password` (gửi liên kết qua email) | `SYS_USERS` |
| `POST /api/admin/users/admins` (email chưa có tài khoản, gửi liên kết đặt mật khẩu 24 giờ); khoá/mở khoá tài khoản `SYSTEM` khác (không tự khoá, luôn còn ≥ 1) | `SYS_USERS:EDIT` + người gọi là `SUPER_ADMIN` |
| `/api/company/roles`, `/{id}/matrix` (vai trò mặc định chỉ đọc) | `COM_ROLES` |
| `/api/company/members`, `/{userId}/roles` | `COM_MEMBERS` |
| `POST /api/company/leave` (thay `DELETE /api/recruiter/companies/{id}/membership`) | đăng nhập |
| `/api/company/invitations` (GET, POST, `POST /{id}/resend`, DELETE) | `COM_MEMBERS` |
| `GET /api/invitations/token/{token}` (tên công ty, email được mời) | công khai |
| `GET /api/invitations/mine`, `POST /{id}/accept`, `POST /{id}/decline` | đăng nhập, đúng email |

GET → VIEW; POST, PUT, PATCH → EDIT; DELETE → DELETE.

## Frontend

`useMenus()` từ `/api/account/menus`; menu động (có menu tĩnh dự phòng); guard route khai báo trong `App.tsx`; ẩn nút theo EDIT/DELETE; đổi mọi
`role === "ADMIN" | "RECRUITER"` (16 file) sang loại tài khoản; màn Menu, Màn hình, Vai trò & ma trận (dùng chung cho
hệ thống và công ty), Thành viên (bỏ dữ liệu mẫu).

## Kiểm chứng

- Test quét mọi controller: API nào thiếu ô màn hình:hành động và không thuộc danh sách cho phép thì thất bại (FR-003).
- Test leo thang: token của `ADMIN` công ty gọi **từng** API `SYS_*` → 403. Công ty A đọc/sửa vai trò, thành viên, tin của B → 404.
- Vai trò chỉ VIEW gọi API EDIT/DELETE → 403; bỏ quyền → 403 ở request kế tiếp.
- Công ty không sửa được vai trò DEFAULT/SYSTEM, không gán `ADMIN` khi không phải ADMIN, không gỡ ADMIN cuối.
- `mvn test`, FE lint + build, chạy thật hai công ty.

## Rủi ro

| Rủi ro | Xử lý |
|---|---|
| **Còn sót `hasRole('ADMIN')` sau khi đổi nghĩa → chủ công ty có quyền hệ thống** | Xoá hết trước khi đổi dữ liệu; test quét + test leo thang; không dùng lại hằng `Role.ADMIN` (đổi enum để lỗi biên dịch) |
| Dịch vụ cũ và mới chạy lẫn khi triển khai | Dừng toàn bộ, migrate, chạy lại cùng lúc; tiền tố cache v4 (JWT cũ vẫn dùng được, quyền luôn đọc lại từ DB) |
| Mở dữ liệu theo công ty làm lộ dữ liệu chéo công ty | Test hai công ty cho từng service |
| SUPER_ADMIN xoá màn đang dùng | `built_in` không xoá được, mã bất biến |
