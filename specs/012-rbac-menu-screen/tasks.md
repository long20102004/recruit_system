# Tasks · 012 RBAC menu / màn hình / hành động

## Phase 1 · Dữ liệu (identity)
- [ ] T001 `V10__rbac_menu_screen.sql`: sửa `roles`, tạo `user_roles` (migrate từ `users.role`), `action_types`, `menus`,
      `screens`, `screen_action_permissions`, `role_screen_actions`; quyền `rbac:read`, `rbac:manage`, `user:assign-role`
- [ ] T002 Seed menu/màn hình/gói quyền/ma trận 3 vai trò hệ thống từ menu FE hiện tại
- [ ] T003 Test tương đương: quyền API hiệu lực mỗi vai trò hệ thống = `role_permissions` cũ (FR-009)

## Phase 2 · Lõi phân quyền (identity)
- [ ] T004 Entity + repository; `RbacService.effectiveAccess`, hợp nhiều vai trò, EDIT/DELETE ⇒ VIEW, FR-004; cache
- [ ] T005 `UserSnapshot` thêm `roles[]`, `permissions` từ mô hình mới; `/api/auth/me` trả `roles`; xoá cache đúng người dùng
- [ ] T006 Nhật ký thay đổi phân quyền vào `audit_logs`

## Phase 3 · API quản trị (identity)
- [ ] T007 Vai trò: CRUD, trạng thái, chặn xoá vai trò hệ thống / đang dùng
- [ ] T008 Ma trận: GET cây + PUT thay toàn bộ
- [ ] T009 Menu: CRUD, thứ tự, tối đa 2 cấp, chặn xoá khi còn con / đang gắn màn hình
- [ ] T010 Màn hình: CRUD + gói quyền theo hành động; danh mục hành động, quyền API
- [ ] T011 Gán vai trò cho người dùng (cùng loại tài khoản, ≥ 1 vai trò); `/api/me/access`
- [ ] T012 Gateway route `/api/admin/rbac/**`, `/api/me/**`; cập nhật `docs/RBAC.md`

## Phase 4 · Frontend [P] (sau T008, T011)
- [ ] T013 `AccessContext` + `useAccess().can()`; `RequireAuth` theo mã màn hình; trang 403; `ROUTE_SCREENS`
- [ ] T014 Menu động cho `SiteHeader` và `RecruiterLayout` (dự phòng menu tĩnh)
- [ ] T015 Màn Ma trận phân quyền (cây nhóm, chọn cả cột / cả nhóm, tự tick XEM)
- [ ] T016 Màn Vai trò, Menu, Màn hình truy cập (gói quyền), Loại hành động
- [ ] T017 Popup Phân vai trò ở trang Người dùng; ẩn nút theo EDIT/DELETE ở các trang có thao tác; bỏ `AdminRolesPage` cũ

## Phase 5 · Kiểm chứng
- [ ] T018 `mvn test` (identity, common, services), FE lint + build, review diff
- [ ] T019 Chạy thật: tạo vai trò "Admin nội dung" (chỉ Mẫu CV, Câu hỏi), gán cùng "Admin hỗ trợ" cho 1 tài khoản → thấy đúng
      menu hợp lại; bỏ vai trò → mất menu + API 403 ngay; tạo màn hình/menu mới; tự khoá quyền bị chặn
