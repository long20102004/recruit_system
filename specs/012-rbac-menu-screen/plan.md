# Plan · 012 RBAC menu / màn hình / hành động

## Mô hình

```
users ──< user_roles >── roles (user_type, system, status)
                            │
                            └──< role_screen_actions >── screens ──> menus (cây 2 cấp)
                                       (action)              │
                                                             └──< screen_action_permissions >── permissions (quyền API)

Quyền API hiệu lực(user) = ∪ { p | r ∈ roles(user), r ACTIVE, (r, s, a) ∈ role_screen_actions, (s, a, p) ∈ screen_action_permissions }
```

Dịch vụ khác **không đổi**: vẫn nhận `UserSnapshot.permissions` (qua Redis `auth:user:v2:{id}`) và kiểm tra
`@PreAuthorize("hasAuthority('job:create')")`. Chỉ identity-service tính quyền theo mô hình mới.

## Dữ liệu (identity, `V10__rbac_menu_screen.sql`)

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `roles` (sửa) | + `user_type` (CANDIDATE/RECRUITER/ADMIN), `is_system`, `status` (ACTIVE/HIDDEN), `created_at`, `updated_at` | 3 vai trò cũ thành vai trò hệ thống, `user_type` = chính nó |
| `user_roles` (mới) | `user_id`, `role_code` PK kép | Migrate từ `users.role` |
| `users.role` | giữ cột, **nghĩa = loại tài khoản** | Không đổi JWT, luồng chọn vai trò khi đăng ký, hồ sơ |
| `action_types` (mới) | `code` VIEW/EDIT/DELETE, `name`, `sort_order` | Seed cố định |
| `menus` (mới) | `id`, `code` UNIQUE, `name`, `parent_id`, `portal`, `position` (SIDEBAR/HEADER), `icon`, `sort_order`, `visible`, `main_screen_id` | Tối đa 2 cấp (kiểm tra ở service) |
| `screens` (mới) | `id`, `code` UNIQUE, `name`, `path`, `portal`, `menu_id`, `description`, `active` | UNIQUE (`portal`, `path`) |
| `screen_action_permissions` (mới) | `screen_id`, `action_code`, `permission_code` | Gói quyền API |
| `role_screen_actions` (mới) | `role_code`, `screen_id`, `action_code` | Ma trận |
| `role_permissions` | giữ lại, **không dùng nữa** (xoá ở migration sau khi ổn định) | |

**Seed và tương đương (FR-009):** migration tạo menu/màn hình từ menu FE hiện có (header ứng viên 5 mục, sidebar NTD 9,
admin 7 + màn hình phụ: sửa tin, chi tiết đơn, C03/C04…), gói quyền ánh xạ về quyền API đang dùng, và ma trận của 3 vai trò
hệ thống sao cho quyền API hiệu lực **bằng đúng** `role_permissions` hiện tại. Test so sánh tập quyền trước/sau cho từng vai trò.

Màn hình quản trị phân quyền mới (seed, khu ADMIN, nhóm "Phân quyền"): Vai trò, Ma trận phân quyền, Menu, Màn hình truy cập,
Loại hành động (chỉ VIEW). Gói quyền API mới tương ứng: `rbac:read`, `rbac:manage` (thay `role:manage`), `user:assign-role`.

## identity-service

- `RbacService` (viết lại):
  - `effectiveAccess(userId) → {screens: {code → [actions]}, permissions: Set}`; cache theo user (Caffeine, xoá khi đổi).
  - `permissionsOf(role)` giữ cho chỗ cũ, tính từ ma trận mới.
  - Quy tắc FR-002 (EDIT/DELETE ⇒ VIEW), FR-004 (vai trò ADMIN hệ thống luôn đủ quyền ở nhóm Phân quyền).
- Thay đổi bất kỳ (ma trận, vai trò, trạng thái, gán vai trò, gói quyền, xoá màn hình) → `UserCacheInvalidator` xoá cache
  Redis của **những người dùng bị ảnh hưởng** (theo `user_roles`) + cache nội bộ; ghi `audit_logs` (FR-008).
- `/internal/users/{id}`: `UserSnapshot.permissions` = quyền API hiệu lực; thêm `roles[]`.

### API (gateway: thêm `/api/admin/rbac/**`, `/api/me/**` vào route identity)

| Method | Path | Quyền API |
|---|---|---|
| GET | `/api/me/access` | đăng nhập: `{userType, roles, screens{code: actions}, menus: cây đã lọc theo VIEW của khu mình}` |
| GET/POST/PUT/DELETE | `/api/admin/rbac/roles[/{code}]` | `rbac:read` / `rbac:manage` |
| GET | `/api/admin/rbac/roles/{code}/matrix` | `rbac:read`: cây menu → màn hình, ô đã tick |
| PUT | `/api/admin/rbac/roles/{code}/matrix` | `rbac:manage`: `[{screenCode, actions[]}]` thay toàn bộ (1 transaction) |
| GET/POST/PUT/DELETE | `/api/admin/rbac/menus[/{id}]`, `PATCH .../order` | `rbac:read` / `rbac:manage` |
| GET/POST/PUT/DELETE | `/api/admin/rbac/screens[/{id}]` (kèm gói quyền theo hành động) | `rbac:read` / `rbac:manage` |
| GET | `/api/admin/rbac/actions`, `/api/admin/rbac/permissions` | `rbac:read` (danh mục quyền API để chọn khi cấu hình gói) |
| GET/PUT | `/api/admin/users/{id}/roles` | `user:read` / `user:assign-role` |

DTO viết dạng class Lombok.

## Frontend

- `useAccess()` (context): tải `/api/me/access` sau đăng nhập, cung cấp `can(screenCode, action)`, `menus`; tải lại khi
  nhận 403 hoặc khi admin sửa quyền của chính mình.
- **Menu động:** `SiteHeader` (header ứng viên) và `RecruiterLayout` (sidebar NTD/admin) render từ `menus`; giữ danh sách
  tĩnh làm dự phòng khi API lỗi.
- **Route guard:** `RequireAuth` đổi từ `perm` sang `screen` (mã màn hình); thiếu VIEW → trang 403. Bảng `ROUTE_SCREENS`
  (route → mã màn hình) ở FE; route mới do admin tạo mà FE chưa có trang → 404 (màn Màn hình truy cập cảnh báo đường dẫn
  không có trong danh sách route FE).
- **Nút theo hành động:** `can(screen, "EDIT")`/`"DELETE"` ẩn nút thêm/sửa/xoá ở các trang có thao tác.
- **Màn quản trị mới** (khu admin, nhóm "Phân quyền"):
  - Vai trò: bảng + form (mã, tên, loại tài khoản, mô tả, trạng thái).
  - Ma trận phân quyền: chọn vai trò; bảng STT (La Mã cho nhóm) · Tên chức năng · THÊM/SỬA · XEM · XOÁ; ô tiêu đề cột
    chọn cả cột; dòng nhóm chọn cả nhóm (3 trạng thái); tự tick XEM khi tick THÊM/SỬA/XOÁ; nút Lưu / Huỷ thay đổi.
  - Menu: cây kéo thả hoặc nút lên/xuống, form (tên, cha, khu, vị trí, icon, hiện, màn hình chính).
  - Màn hình truy cập: bảng + form (mã, tên, đường dẫn có gợi ý từ `ROUTE_SCREENS`, khu, menu) + 3 ô chọn quyền API
    cho VIEW/EDIT/DELETE.
  - Loại hành động: bảng chỉ xem.
  - Người dùng: nút "Phân vai trò" → popup (STT · chọn · Mã vai trò · Tên vai trò, chọn tất cả) như ảnh tham khảo.
- Bỏ `AdminRolesPage` cũ (ma trận theo quyền API).

## Kiểm chứng

- Unit identity: hợp quyền nhiều vai trò; vai trò ẩn không cấp quyền; EDIT/DELETE ⇒ VIEW; chặn tự khoá (FR-004);
  không gán vai trò khác loại tài khoản; xoá vai trò đang dùng 409; menu > 2 cấp 400; cache bị xoá đúng người dùng.
- **Test tương đương migration (FR-009):** quyền API hiệu lực của 3 vai trò hệ thống sau seed = `role_permissions` cũ.
- Tích hợp: người dùng 2 vai trò gọi API của cả hai vai trò được 200; bỏ một vai trò → 403 ngay (không đăng nhập lại).
- `mvn test` (identity, common, các service), FE lint + build; chạy thật theo `docs/KICH_BAN_CHAY_FULL_LUONG.md` mục 9 (mở rộng).

## Rủi ro

| Rủi ro | Xử lý |
|---|---|
| Admin cấu hình gói quyền sai → mở API ngoài ý muốn | Chỉ `rbac:manage`; nhật ký; màn hình hiện rõ quyền API mỗi ô cấp |
| Tự khoá quyền quản trị | FR-004: vai trò ADMIN hệ thống luôn đủ quyền nhóm Phân quyền |
| Migration làm đổi quyền người dùng hiện tại | Test tương đương; giữ `role_permissions` tới khi ổn định |
| Menu động lỗi → mất điều hướng | FE giữ menu tĩnh dự phòng |
| Route FE và màn hình DB lệch nhau | `ROUTE_SCREENS` + cảnh báo khi tạo màn hình; test FE kiểm tra mọi route có màn hình |
