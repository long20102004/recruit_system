# Tasks · 012 RBAC

## Phase 0 · Chốt yêu cầu
- [x] T000 Danh sách menu, màn hình, ánh xạ API (`seed-data.md`)
- [x] T001 Chốt Q1–Q6 trong `spec.md`

## Phase 1 · Nền tảng (phải làm trước khi đổi tên vai trò)
- [x] T002 `common`: mã màn hình, `UserPrincipal`/`UserSnapshot` mới, cache v3
- [x] T003 Thay `hasRole`/`hasAuthority` của 111 API và kiểm tra trong service; test quét controller
- [x] T004 `V10` + seed; đổi tên `ADMIN`→`SUPER_ADMIN` rồi `RECRUITER`→`ADMIN`; test leo thang

## Phase 2 · Dữ liệu theo công ty
- [x] T005 `company_id` cho người dùng; chép từ `recruiter_profiles`
- [x] T006 Đổi kiểm tra theo người tạo sang theo công ty; test hai công ty

## Phase 3 · API
- [x] T007 Menu, màn hình, hành động
- [x] T008 Vai trò hệ thống + ma trận
- [x] T009 Vai trò công ty + ma trận
- [x] T010a Gán vai trò cho tài khoản, gửi liên kết đặt lại mật khẩu (site hệ thống)
- [x] T010c Thêm quản trị viên, khoá/mở khoá quản trị viên khác (chỉ SUPER_ADMIN)
- [x] T010 Thành viên công ty, gán vai trò trong công ty
- [x] T010b Lời mời: gửi email + thông báo, chấp nhận/từ chối, gửi lại, huỷ, hết hạn
- [x] T011 `/api/account/menus`, gateway, `audit_logs`

## Phase 4 · Frontend
- [x] T012 Menu động, guard, nút; bỏ so sánh `role`
- [x] T013 Màn Menu, Màn hình, Hành động
- [x] T014 Màn Vai trò & ma trận (hệ thống)
- [x] T014b Màn Vai trò & ma trận của công ty
- [x] T015 Màn Thành viên dùng API thật; trang chấp nhận lời mời; luồng đăng ký từ lời mời

## Phase 5 · Kiểm chứng
- [x] T016 Test backend, FE lint, chạy thật hai công ty; cập nhật `docs/RBAC.md`
- [ ] T017 FE build: `CandidateCvPage.tsx:196` hỏng từ trước, ngoài phạm vi spec này
