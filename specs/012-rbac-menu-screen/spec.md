# 012 · RBAC theo menu, màn hình và hành động; một người nhiều vai trò

Hiện tại (spec 004): mỗi người dùng **một** vai trò cố định (`users.role` = CANDIDATE | RECRUITER | ADMIN); ma trận
vai trò × ~25 quyền API (`job:create`, `cv:manage-own`…), sửa ở `/admin/roles`; menu FE viết cứng trong
`SiteHeader.tsx` / `RecruiterLayout.tsx`.

Mục tiêu: phân quyền theo **menu → màn hình → hành động** (VIEW / EDIT / DELETE) như ma trận tham khảo; một người dùng
có **nhiều vai trò**, quyền hiệu lực = **hợp** quyền của các vai trò.

## Quyết định đã chốt (2026-11-27)

| Câu hỏi | Chọn |
|---|---|
| Quan hệ với quyền API | **Màn hình gói quyền API**: mỗi ô (màn hình, hành động) ánh xạ tới tập quyền API. Backend giữ nguyên `@PreAuthorize` |
| Loại tài khoản | **Giữ 1 loại tài khoản** (ứng viên / nhà tuyển dụng / quản trị: quyết định khu giao diện, hồ sơ); **nhiều vai trò cùng loại** |
| Menu, màn hình | **Admin CRUD đầy đủ** (kể cả gói quyền API của từng hành động) |
| Loại hành động | **Cố định** VIEW, EDIT (thêm + sửa), DELETE; màn "Loại hành động" chỉ xem |
| Chức danh | **Làm sau** |

Ngoài phạm vi: chức danh; vai trò theo công ty (thành viên công ty R10); phân quyền theo dòng dữ liệu (vẫn do service
kiểm tra quyền sở hữu như hiện tại); thêm loại hành động mới.

## Khái niệm

- **Menu**: mục trên sidebar (nhà tuyển dụng, admin) hoặc header (ứng viên). Cây 2 cấp: **nhóm** (vd "III. Danh mục,
  cấu hình") và **mục**. Mỗi mục gắn **một màn hình chính**.
- **Màn hình**: một trang (route) của FE, vd `/recruiter/jobs`. Màn hình phụ (chi tiết, sửa) gắn vào cùng menu,
  vd `/recruiter/jobs/:id/edit`.
- **Hành động**: VIEW (mở màn hình, xem), EDIT (thêm, sửa), DELETE (xoá).
- **Gói quyền**: ô (màn hình, hành động) → các quyền API, vd "Tin tuyển dụng · EDIT" → `job:create`, `job:update`.
- **Vai trò**: thuộc một loại tài khoản; có ma trận màn hình × hành động. Vai trò hệ thống (`CANDIDATE`, `RECRUITER`,
  `ADMIN`) không xoá được.

## User stories

- **US1. Ma trận phân quyền.** Admin chọn vai trò → bảng cây menu/màn hình × VIEW/EDIT/DELETE; tick từng ô, tick cả
  cột (ô tiêu đề), tick cả nhóm (ô của dòng nhóm, trạng thái 3 trạng thái khi chọn một phần). Lưu → có hiệu lực ngay.
- **US2. Quản lý vai trò.** Tạo/sửa/ẩn/xoá vai trò tuỳ chỉnh (mã, tên, loại tài khoản, mô tả).
- **US3. Gán nhiều vai trò cho tài khoản.** Ở trang Người dùng, "Phân vai trò": danh sách vai trò cùng loại tài khoản
  (STT, chọn, mã, tên), có chọn tất cả.
- **US4. Quản lý menu.** CRUD cây menu: tên, nhóm cha, vị trí (sidebar/header), khu (ứng viên / NTD / admin), icon,
  thứ tự, ẩn/hiện, màn hình chính.
- **US5. Quản lý màn hình truy cập.** CRUD màn hình: mã, tên, đường dẫn, menu, khu; cấu hình gói quyền API cho từng hành động.
- **US6. Giao diện theo quyền.** Sidebar/header chỉ hiện mục có VIEW; vào thẳng URL không có VIEW → trang 403;
  nút thêm/sửa ẩn nếu thiếu EDIT, nút xoá ẩn nếu thiếu DELETE.

## Yêu cầu

- FR-001 Quyền hiệu lực của người dùng = hợp các ô được tick của **mọi vai trò đang hoạt động** của họ; quyền API
  hiệu lực = hợp gói quyền của các ô đó.
- FR-002 Tick EDIT hoặc DELETE tự tick VIEW; bỏ VIEW tự bỏ EDIT/DELETE (cả FE và kiểm tra khi lưu).
- FR-003 Mỗi tài khoản có ≥ 1 vai trò, tất cả cùng loại tài khoản của họ; vai trò bị ẩn không còn cấp quyền.
- FR-004 Vai trò `ADMIN` hệ thống luôn đủ quyền ở các màn hình phân quyền (không tự khoá mất quyền quản trị);
  không xoá/ẩn vai trò hệ thống; xoá vai trò đang gán cho người dùng → 409.
- FR-005 Mã màn hình, mã menu, mã vai trò duy nhất; đường dẫn màn hình duy nhất trong một khu; menu tối đa 2 cấp.
- FR-006 Xoá màn hình/menu: xoá kèm ô quyền và gói quyền; menu còn mục con hoặc đang là menu của màn hình → 409.
- FR-007 Thay đổi ma trận, vai trò, gán vai trò, gói quyền có hiệu lực ngay (xoá cache quyền), không cần đăng nhập lại.
- FR-008 Mọi thay đổi phân quyền ghi nhật ký (`audit_logs` có sẵn): ai, lúc nào, vai trò/màn hình nào, trước/sau.
- FR-009 Sau migration, **quyền API hiệu lực của mỗi người dùng hiện có không đổi** (CANDIDATE/RECRUITER/ADMIN).
- FR-010 Backend vẫn là nơi chặn thật; FE ẩn menu/nút chỉ để gọn giao diện.

## Thay đổi contract

- identity: API mới `/api/admin/rbac/**` (vai trò, ma trận, menu, màn hình, hành động, gán vai trò), `/api/me/access`.
- `UserSnapshot`/`/api/auth/me`: thêm `roles[]` (mã vai trò); `role` giữ nghĩa **loại tài khoản**; `permissions` = quyền API hiệu lực.
- `/api/admin/roles` (ma trận cũ theo quyền API) ngừng dùng, thay bằng ma trận màn hình.
- FE: menu và route guard theo dữ liệu từ API thay cho danh sách viết cứng.
