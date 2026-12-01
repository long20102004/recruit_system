# 012 · RBAC theo menu, màn hình, hành động; vai trò hệ thống và vai trò công ty

Cập nhật 2026-11-30, thay bản 2026-11-27. Hiện tại (spec 004): mỗi người một vai trò cố định (`users.role`), ma trận
vai trò × quyền API, menu FE viết cứng, dữ liệu tuyển dụng kiểm tra theo **người tạo tin**.

## Quyết định đã chốt (2026-11-30)

| Chủ đề | Quyết định |
|---|---|
| Vai trò chính | `SUPER_ADMIN` (quản trị nền tảng, trước là `ADMIN`), `ADMIN` (chủ công ty, trước là `RECRUITER`), `CANDIDATE` |
| `ADMIN` | Vai trò **mặc định** của công ty, cấp cho người đăng ký công ty; công ty không sửa, xoá được |
| Sửa, xoá vai trò ở site hệ thống | SUPER_ADMIN sửa thông tin và quyền của **mọi** vai trò, kể cả `ADMIN`, `CANDIDATE`; xoá được mọi vai trò trừ `SUPER_ADMIN` (chỉ sửa) |
| Vai trò công ty | `ADMIN` tạo vai trò riêng cho công ty mình bằng ma trận màn hình × hành động |
| Vai trò hệ thống | `SUPER_ADMIN` tạo sẵn cho mọi công ty dùng, vd `HR`, `MANAGER` |
| Hành động | Cố định `VIEW`, `EDIT`, `DELETE`; `EDIT` = thêm + sửa |
| Ý nghĩa một ô | Có `EDIT` ở một màn → gọi được **mọi** API thêm/sửa của màn đó; `VIEW`, `DELETE` tương tự |
| Backend | **Chặn thật** theo màn hình:hành động; FE ẩn menu/nút chỉ để gọn giao diện |

Giữ từ bản trước: một người nhiều vai trò, quyền là **hợp** các vai trò; SUPER_ADMIN CRUD menu và màn hình.

Thay đổi so với bản trước: bỏ gói quyền API (`screen_action_permissions`), bỏ ràng buộc "tập quyền API không đổi".

### Chốt thêm (2026-11-30)

| # | Chủ đề | Quyết định |
|---|---|---|
| Q1 | Phạm vi dữ liệu | HR và mọi thành viên thấy dữ liệu của **cả công ty** |
| Q2 | Số công ty | Một người thuộc **một** công ty (thường dùng email công ty cấp) |
| Q3 | Mời thành viên | Như mời vào repo GitHub: ADMIN nhập email → hệ thống gửi email **và** thông báo trên hệ thống nếu email đã có tài khoản; người nhận chấp nhận hoặc từ chối |
| Q4 | Vai trò mặc định | Công ty **không sửa** vai trò do SUPER_ADMIN tạo, chỉ tạo thêm vai trò riêng |
| Q5 | ADMIN công ty | Là một vai trò mặc định, **nhiều người** cùng có được; ADMIN gán vai trò cho tài khoản, một tài khoản nhiều vai trò, quyền là hợp các vai trò |
| Q6 | Chức danh | **Chức danh chính là vai trò**; không có bảng, API riêng |

Quy tắc lời mời (đã duyệt):

- Email chưa có tài khoản: đăng ký bằng đúng email đó rồi chấp nhận; bỏ qua bước chọn vai trò và không tạo công ty riêng.
- Chấp nhận phải bằng đúng tài khoản của email được mời; liên kết dùng một lần, hết hạn sau 7 ngày, ADMIN gửi lại hoặc huỷ được.
- Tài khoản đã thuộc công ty khác hoặc là ứng viên → 409. Một email chỉ có một lời mời đang chờ ở mỗi công ty.
- Vai trò được chọn lúc mời, có hiệu lực khi chấp nhận; người mời không cấp vượt quyền mình (FR-007).

## Khái niệm

- **Khu** (portal): `SYSTEM` (SUPER_ADMIN), `COMPANY` (ADMIN và vai trò công ty), `CANDIDATE`.
- **Loại tài khoản**: quyết định khu. Thành viên công ty (HR…) có loại `COMPANY`, quyền lấy từ vai trò được gán.
- **Phạm vi vai trò**: `DEFAULT` (SUPER_ADMIN, ADMIN, CANDIDATE; cấp tự động theo loại tài khoản), `SYSTEM` (dùng chung cho mọi công ty), `COMPANY` (thuộc một công ty).
- **Màn hình**: có mã bất biến dùng trong code, vd `COM_JOBS`; gồm nhiều route. Danh sách: [seed-data.md](seed-data.md).

## User stories

- **US1** SUPER_ADMIN quản lý menu, màn hình; xem hành động.
- **US2** SUPER_ADMIN tạo/sửa/ẩn/xoá vai trò hệ thống và ma trận của nó (chỉ màn khu COMPANY).
- **US3** Người đăng ký công ty tự động là `ADMIN` của công ty đó.
- **US4** ADMIN tạo/sửa/xoá vai trò riêng của công ty bằng ma trận; xem (không sửa) vai trò mặc định.
- **US5** ADMIN mời thành viên qua email, gửi lại/huỷ lời mời, gán một hoặc nhiều vai trò, gỡ thành viên; người được mời chấp nhận hoặc từ chối từ email hoặc thông báo.
- **US6** Menu, route, nút hiển thị theo quyền; vào thẳng URL thiếu VIEW → 403.

## Yêu cầu

- FR-001 Quyền hiệu lực = hợp các ô của mọi vai trò đang hoạt động được gán trong công ty hiện tại.
- FR-002 EDIT hoặc DELETE kéo theo VIEW; bỏ VIEW bỏ cả hai. Áp dụng cả khi lưu ở backend.
- FR-003 Mọi API cần phân quyền khai báo màn hình:hành động; API không khai báo và không nằm trong danh sách cho phép
  làm test thất bại.
- FR-004 `SUPER_ADMIN` không xoá, không ẩn được và luôn giữ quyền sửa ở màn Vai trò; mã vai trò không đổi được. Màn hình mới
  không tự cấp cho vai trò nào. Vai trò mặc định bị xoá thì đăng ký loại tài khoản đó báo 409.
- FR-005 Vai trò chỉ chứa ô của khu mình; ADMIN không cấp được ô khu SYSTEM.
- FR-006 ADMIN chỉ thấy và thao tác vai trò, thành viên của **công ty mình**; sai công ty → 404.
- FR-007 Người có `COM_ROLES:EDIT` mà không phải ADMIN chỉ cấp được ô mình đang có, không gán được `ADMIN`.
- FR-008 Xoá vai trò đang gán → 409; công ty không sửa, xoá vai trò phạm vi `DEFAULT`/`SYSTEM`. Công ty luôn còn ít nhất một `ADMIN`.
- FR-009 Sau migration, SUPER_ADMIN/ADMIN/CANDIDATE dùng được mọi chức năng như trước; `ADMIN` công ty **không** nhận
  bất kỳ quyền nào của `ADMIN` hệ thống cũ.
- FR-010 Thay đổi có hiệu lực ngay, không cần đăng nhập lại; ghi `audit_logs`.
- FR-011 Quyền màn hình không thay kiểm tra dữ liệu: service vẫn giới hạn theo công ty hoặc theo người dùng.
- FR-012 Mã màn hình không đổi được; màn do code dùng không xoá được, chỉ ẩn.

## Ngoài phạm vi

Thêm loại hành động; phân quyền theo dòng dữ liệu trong cùng công ty; chuyển công ty.
