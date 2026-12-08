# Phân quyền RBAC: hướng dẫn cho dev

Quyền được cấp theo **màn hình × hành động**. Một người có nhiều vai trò, quyền là **hợp** các vai trò. Vai trò và ma trận lưu
trong database của identity-service, sửa được trên giao diện và có hiệu lực ngay.

Thiết kế: [`spec.md`](../specs/012-rbac-menu-screen/spec.md), [`plan.md`](../specs/012-rbac-menu-screen/plan.md);
danh sách menu, màn hình và ô của từng API: [`seed-data.md`](../specs/012-rbac-menu-screen/seed-data.md).

## Quy tắc ngắn gọn

1. **Mỗi API khai báo ô của màn hình**: `@PreAuthorize("hasAuthority('COM_JOBS:EDIT')")`. Không dùng `hasRole(...)`; không có `ROLE_*`.
2. **GET → `VIEW`; POST, PUT, PATCH → `EDIT` (thêm + sửa); DELETE → `DELETE`.** Có `EDIT` ở một màn thì gọi được mọi API thêm/sửa của màn đó.
3. **Backend là nơi chặn thật.** Ẩn menu, nút, route ở FE chỉ để giao diện gọn.
4. **Service vẫn kiểm tra phạm vi dữ liệu** theo công ty hoặc theo người dùng.
5. **`ADMIN` là chủ công ty**, quản trị nền tảng là `SUPER_ADMIN`.

## 1. Mô hình dữ liệu (DB `hirelens_identity`)

| Bảng | Nội dung |
|---|---|
| `users.account_type` | Khu: `CANDIDATE`, `COMPANY`, `SYSTEM` |
| `users.company_id` | Công ty của tài khoản `COMPANY`; một người một công ty. Đây là nguồn gốc thành viên |
| `roles`, `user_roles` | Vai trò và người được gán |
| `menus`, `screens`, `screen_routes`, `screen_actions` | Menu 2 cấp, màn hình, route FE, hành động màn hỗ trợ |
| `role_screen_actions` | Ma trận vai trò × màn hình × hành động |
| `company_invitations`, `company_invitation_roles` | Lời mời vào công ty |

| Phạm vi vai trò | Ai tạo | Ai sửa |
|---|---|---|
| `DEFAULT` (`SUPER_ADMIN`, `ADMIN`, `CANDIDATE`) | Có sẵn, cấp tự động theo loại tài khoản | SUPER_ADMIN; riêng `SUPER_ADMIN` không xoá được |
| `SYSTEM` (vd `HR`, `MANAGER`) | SUPER_ADMIN, dùng chung mọi công ty | SUPER_ADMIN |
| `COMPANY` | Công ty | Công ty đó |

## 2. Luồng một request

1. `JwtAuthenticationFilter` kiểm tra chữ ký JWT. **JWT không chứa quyền.**
2. Dịch vụ đọc `UserSnapshot` (loại tài khoản, `companyId`, vai trò, quyền) từ Redis `auth:user:v4:{id}` (TTL 60 giây); không có thì gọi
   identity `/internal/users/{id}`. identity đọc thẳng từ database.
3. `UserPrincipal.getAuthorities()` là các ô dạng `COM_JOBS:EDIT`; `@PreAuthorize` kiểm tra.
4. Service kiểm tra phạm vi dữ liệu. Thiếu quyền → 403; dữ liệu của công ty khác → 404; không có token → 401.

## 3. Dữ liệu theo công ty

Mọi thành viên thấy dữ liệu của cả công ty, không chỉ tin mình tạo:

```java
if (!SecurityUtils.currentUser().belongsTo(job.getCompany().getId())) {
    throw new ApiException(HttpStatus.NOT_FOUND, "Job not found");
}
```

- `belongsTo` trả `false` khi người gọi chưa thuộc công ty nào.
- Lấy công ty của người gọi hoặc danh sách thành viên ở recruitment: `CompanyScope`.
- Người tự đăng ký công ty được `ProfileProvisioningServiceImpl` tạo công ty ở request đầu tiên. Người vào bằng lời mời hoặc đã bị gỡ thì không.
- `recruiter_profiles` chỉ còn để chép dữ liệu cũ sang `users.company_id`; không đọc bảng này để kiểm tra quyền.

## 4. Quản lý trong công ty

| Quy tắc | Nơi kiểm tra |
|---|---|
| Chỉ thấy vai trò, thành viên, lời mời của công ty mình | `CompanyRoleServiceImpl`, `CompanyMemberServiceImpl`, `InvitationServiceImpl` |
| Người không phải ADMIN chỉ cấp ô mình đang có, không gán `ADMIN`, không thao tác trên ADMIN | `CompanyAccess` |
| Công ty luôn còn ít nhất một ADMIN hoạt động (kể cả khi hai người gỡ nhau cùng lúc) | `CompanyAccess.requireAdminLeft` |
| Không xoá vai trò đang gán hoặc đang có trong lời mời chờ | `CompanyRoleServiceImpl`, `RbacAdminServiceImpl` |

**Lời mời:** gửi email kèm liên kết (7 ngày, dùng một lần); email đã có tài khoản thì thêm thông báo qua outbox. Chấp nhận phải bằng đúng tài
khoản của email được mời. Ứng viên, quản trị nền tảng hoặc người của công ty khác → 409. Đăng ký từ liên kết mời thì email coi như đã xác thực.

## 5. Thêm chức năng mới

1. Chọn màn hình có sẵn, hoặc thêm màn mới bằng migration identity (`screens`, `screen_actions`, `screen_routes`, menu nếu cần). Không sửa migration đã chạy.
2. Gắn `@PreAuthorize` lên endpoint; nhiều màn cùng dùng thì `hasAnyAuthority('COM_JOBS:VIEW','COM_HOME:VIEW')`.
3. Cấp ô cho vai trò trong migration hoặc trên màn **Vai trò & ma trận**. Màn mới không tự cấp cho ai.
4. FE: `RequireAuth perm` trong `App.tsx`, `KNOWN_PATHS` trong `useMenus.ts`, bọc nút bằng `<Can>`.
5. Chạy `RbacCoverageTest`; API thiếu khai báo làm test thất bại. Test tự đọc ô quyền từ các migration `V*.sql`; khi thêm ô mới, cập nhật số đếm tổng trong test.

| Vai trò | File |
|---|---|
| Đọc quyền, vai trò | `identity-service/.../service/impl/RbacServiceImpl.java` |
| Menu, màn hình, vai trò hệ thống | `RbacAdminServiceImpl.java`, controller `Rbac*Controller` (`/api/admin/rbac/**`) |
| Vai trò, thành viên, lời mời của công ty | `CompanyRoleController`, `CompanyMemberController`, `InvitationController` |
| Principal, cache | `common/.../security/UserPrincipal.java`, `UserSnapshotCache.java` |

### Màn nhập CV hàng loạt

| Mã màn | Ô quyền | Route | Menu | Vai trò mặc định |
|---|---|---|---|---|
| `COM_CV_IMPORT` — Nhập CV hàng loạt (`COMPANY`) | `VIEW`, `EDIT`, `DELETE` | `/recruiter/cv-imports`, `/recruiter/cv-imports/:id` (`VIEW`) | `COM_M_CV_IMPORT` — Nhập CV hàng loạt, dưới `COM_G_RECRUIT` | `ADMIN` (`COMPANY`): cả 3 ô |

Khi AI/model bận, API tải CV ứng viên trả **503** (`AI service busy`) thay vì **502**.

## 6. Frontend

`/api/auth/me` trả `accountType`, `companyId`, `roles`, `permissions`; menu lấy từ `/api/account/menus`.

| Nhu cầu | Cách dùng |
|---|---|
| Kiểm tra trong code | `const { can } = useAuth(); if (can("COM_JOBS:EDIT")) …` |
| Ẩn / hiện | `<Can perm="COM_JOBS:EDIT">…</Can>` |
| Chặn route | `<RequireAuth perm="SYS_USERS:VIEW">…</RequireAuth>` |

Site hệ thống: `/admin/users`, `/admin/roles`, `/admin/rbac/{menus,screens,actions}`. Site công ty: `/recruiter/team`, `/recruiter/roles`.
Người được mời: `/invitation?token=…` (từ email), `/invitations`. Tài khoản công ty không thuộc công ty nào được đưa về `/invitations`.

## 7. Thời điểm có hiệu lực

| Thay đổi | Hiệu lực |
|---|---|
| Sửa vai trò, ma trận, màn hình, menu qua API | Ngay ở request kế tiếp (xoá mọi key `auth:user:v4:*`) |
| Gán vai trò, gỡ thành viên, khoá tài khoản | Ngay với người đó |
| Sửa thẳng database | Tối đa 60 giây (hết hạn cache); nên dùng API |

Đổi cấu trúc dữ liệu trong cache thì đổi luôn tiền tố key.

## 8. Kiểm thử

- `RbacCoverageTest`: mọi controller khai báo ô hợp lệ, API `/admin` chỉ nhận ô `SYS_*`, không còn `hasRole`.
- `AdminControllersSecurityTest`, `AdminUserServiceTest`, `AuthServiceTest` (identity); `JobLifecycleAndModerationTest`, `ProfileProvisioningServiceImplTest` (recruitment).
- Các câu SQL của vai trò công ty, thành viên, lời mời chưa có test tự động với MySQL; đã kiểm bằng kịch bản hai công ty trên bản sao database.

## 9. Lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| API mới trả 403 với mọi người | Chưa cấp ô cho vai trò, hoặc gõ sai mã màn hình |
| Cả khu công ty trả 403 "Bạn chưa thuộc công ty nào" | `users.company_id` còn trống: recruitment chưa chạy phần chép, hoặc người đó đã rời công ty |
| Menu không hiện | Thiếu `VIEW`, menu đang ẩn, hoặc đường dẫn chưa có trong `KNOWN_PATHS` |
| Lời mời không hiện thông báo | RabbitMQ hoặc notification-service chưa chạy; sự kiện chờ trong `outbox_events` và được gửi sau |
