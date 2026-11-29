# Phân quyền RBAC: hướng dẫn cho dev

Hệ thống phân quyền theo **RBAC0 dựa trên permission**: mỗi API yêu cầu một *quyền* (permission), mỗi *vai trò* (role) có một tập quyền, mỗi người dùng có đúng một vai trò. Ma trận Role → Permission lưu trong database của identity-service và admin sửa được trên giao diện.

Thiết kế chi tiết và lý do: [`specs/004-rbac/spec.md`](../specs/004-rbac/spec.md), [`specs/004-rbac/plan.md`](../specs/004-rbac/plan.md).

## Quy tắc ngắn gọn

1. **Kiểm tra quyền bằng permission, không bằng role.** Dùng `@PreAuthorize("hasAuthority('job:create')")`, không viết `if (role == ADMIN)` và không gọi `SecurityUtils.requireRole(...)` (đã đánh dấu `@Deprecated`).
2. **Backend là nơi chặn thật.** Ẩn nút hay chặn route ở FE chỉ để giao diện gọn hơn.
3. **Quyền sở hữu dữ liệu vẫn kiểm tra trong service.** Có `job:update` chỉ có nghĩa là được sửa tin, còn "tin này có phải của bạn không" thì service tự kiểm tra.
4. **Thêm quyền mới bằng migration Flyway của identity**, không sửa trực tiếp trong database.

## 1. Mô hình dữ liệu (DB `hirelens_identity`)

| Bảng | Nội dung |
|---|---|
| `roles` | `CANDIDATE`, `RECRUITER`, `ADMIN` |
| `permissions` | `code` dạng `resource:action` (vd `job:create`), `resource`, `description` |
| `role_permissions` | Ma trận: role nào có permission nào |
| `users.role` | Vai trò của người dùng (khoá ngoại tới `roles.code`). Mỗi user một role |

Migration tạo bảng và dữ liệu ban đầu: [`V5__rbac.sql`](../backend/identity-service/src/main/resources/db/migration/V5__rbac.sql).

Đặt tên permission:
- `resource:action`, viết thường, nối bằng `-`: `application:read-received`.
- Hậu tố `-own`: chỉ dữ liệu của chính mình (`cv:manage-own`).
- Hậu tố `-all`: dữ liệu của mọi người (`matching:read-all`), thường dành cho ADMIN.

## 2. Luồng một request

```mermaid
sequenceDiagram
    participant FE
    participant GW as API Gateway
    participant SVC as recruitment / interview
    participant RD as Redis
    participant ID as identity-service

    FE->>ID: POST /api/auth/login
    ID-->>FE: JWT (id, email, role) + user.permissions
    FE->>GW: GET /api/jobs/mine (Bearer JWT)
    GW->>SVC: chuyển tiếp
    SVC->>SVC: JwtAuthenticationFilter kiểm tra chữ ký JWT
    SVC->>RD: HGETALL auth:user:v2:{id}
    alt có trong cache
        RD-->>SVC: role, status, permissions
    else chưa có
        SVC->>ID: GET /internal/users/{id} (X-Service-Token)
        ID-->>SVC: UserSnapshot kèm permissions
        SVC->>RD: lưu cache, TTL 60 giây
    end
    SVC->>SVC: UserPrincipal.getAuthorities() = ROLE_X + từng permission
    SVC->>SVC: @PreAuthorize("hasAuthority('job:read-own')")
    SVC->>SVC: service kiểm tra quyền sở hữu dữ liệu
    SVC-->>FE: 200, hoặc 403 nếu thiếu quyền
```

Lưu ý:
- **JWT không chứa permission.** Quyền đọc lại ở mỗi request (qua cache), nên admin sửa ma trận là có hiệu lực ngay, không cần đăng nhập lại.
- **identity-service** tự đọc quyền từ database qua `RbacService.permissionsOf(role)`, có cache trong bộ nhớ.
- Thiếu quyền thì Spring ném `AccessDeniedException`, và `GlobalExceptionHandler` trả **403**. Không có hoặc sai token thì nhận **401**.

## 3. Ma trận hiện tại

| Permission | Dùng cho | CANDIDATE | RECRUITER | ADMIN |
|---|---|:-:|:-:|:-:|
| `cv:manage-own` | GET/POST/PUT `/api/cvs` | ✓ | | |
| `application:apply` | POST `/api/applications/jobs/{id}` | ✓ | | |
| `application:read-own` | GET `/api/applications/mine` | ✓ | | |
| `matching:read-own` | `/api/matching/mine`, giải thích kết quả của mình | ✓ | | |
| `interview:practice` | tạo / làm / xem phiên phỏng vấn của mình | ✓ | | |
| `job:create` | POST `/api/jobs` | | ✓ | |
| `job:update` | PATCH `/api/jobs/{id}/status` (tin của mình) | | ✓ | |
| `job:read-own` | GET `/api/jobs/mine` | | ✓ | |
| `application:read-received` | GET `/api/applications/recruiter` | | ✓ | |
| `matching:run` | xếp hạng ứng viên cho tin của mình | | ✓ | |
| `interview:read-result` | xem phiên của ứng viên vào tin của mình | | ✓ | |
| `dashboard:recruiter` | GET `/api/dashboard/recruiter` | | ✓ | ✓ |
| `question:read` | GET `/api/interviews/questions` | | ✓ | ✓ |
| `matching:read-all` | xem matching của mọi tin | | | ✓ |
| `matching:run-pool` | xếp hạng toàn bộ kho CV (`scope=pool`) | | | ✓ |
| `interview:read-all` | xem mọi phiên phỏng vấn | | | ✓ |
| `user:read` | GET `/api/admin/users` | | | ✓ |
| `user:lock` | khoá / mở khoá tài khoản | | | ✓ |
| `role:manage` | xem và sửa ma trận (`/api/admin/roles`) | | | ✓ |
| `cv-template:manage` | quản lý mẫu CV hệ thống (`/api/admin/cv-templates`) | | | ✓ |

Đây là ma trận lúc khởi tạo; ma trận đang dùng thật xem ở trang **Quản trị → Phân quyền** (`/admin/roles`).

**API không cần permission:**
- Công khai: `/api/auth/login`, `register`, `verify-email`, `forgot-password`, `reset-password`; GET `/api/jobs`, GET `/api/jobs/{id}`; `/health`.
- Chỉ cần đăng nhập: GET `/api/auth/me`, POST `/api/auth/role`.
- `/internal/**` dùng `X-Service-Token` và bị gateway chặn từ bên ngoài.

## 4. Backend: các việc thường gặp

### Thêm endpoint dùng quyền có sẵn

Đặt annotation trên method của controller:

```java
@GetMapping("/mine")
@PreAuthorize("hasAuthority('job:read-own')")
public List<JobDtos.JobResponse> myJobs() { ... }
```

Endpoint dùng chung cho nhiều loại người dùng thì dùng `hasAnyAuthority`:

```java
@GetMapping("/{matchId}/explanation")
@PreAuthorize("hasAnyAuthority('matching:read-own', 'matching:run', 'matching:read-all')")
```

Không dùng `hasRole('ADMIN')`; quyền phải là permission để admin còn chỉnh được trên giao diện.

### Thêm permission mới

1. Tạo migration mới trong identity, ví dụ `V6__perm_company.sql`:
   ```sql
   INSERT INTO permissions (code, resource, description) VALUES
   ('company:approve', 'company', 'Duyệt / từ chối công ty');
   INSERT INTO role_permissions (role_code, permission_code) VALUES ('ADMIN', 'company:approve');
   ```
2. Gắn `@PreAuthorize("hasAuthority('company:approve')")` lên endpoint.
3. FE: thêm `perm` cho route hoặc mục menu, bọc nút bằng `<Can>` (xem mục 5).
4. Cập nhật bảng ở mục 3 của tài liệu này.

Không sửa `V5__rbac.sql`; Flyway sẽ báo lỗi checksum trên các database đã chạy migration đó.

### Kiểm tra quyền trong service

Chỉ dùng khi logic **rẽ nhánh theo quyền**, còn chặn cả endpoint thì đã có `@PreAuthorize`:

```java
// ADMIN có matching:read-all được xem mọi tin, còn lại chỉ tin của mình
if (!SecurityUtils.hasPermission("matching:read-all")
        && !job.getCreatedById().equals(SecurityUtils.currentUser().getId())) {
    throw new ApiException(HttpStatus.FORBIDDEN, "Not your job");
}
```

So sánh role vẫn được phép khi chỉ để **chọn luồng xử lý**, không để cấp quyền. Ví dụ `explanation()` chạy luồng ứng viên hoặc luồng recruiter tuỳ `principal.getRole()`.

### Các file chính

| Vai trò | File |
|---|---|
| Đọc / sửa ma trận | `identity-service/.../service/impl/RbacServiceImpl.java` |
| API quản trị ma trận | `identity-service/.../controller/AdminRoleController.java` |
| Gắn permission vào user | `CustomUserDetailsService` (identity), `InternalUserController` (`/internal/users`) |
| Principal và authorities | `common/.../security/UserPrincipal.java` |
| Cache quyền dùng chung | `common/.../security/UserSnapshotCache.java` (key `auth:user:v2:{id}`) |
| Nạp principal ở service khác | `common/.../security/RemotePrincipalLookup.java` |

## 5. Frontend

`/api/auth/me` và phản hồi đăng nhập có `user.permissions`.

| Nhu cầu | Cách dùng |
|---|---|
| Kiểm tra trong code | `const { can } = useAuth(); if (can("job:create")) …` |
| Ẩn / hiện phần giao diện | `<Can perm="job:create"><Button>…</Button></Can>` |
| Chặn route | `<RequireAuth perm="user:read">…</RequireAuth>` trong `App.tsx` |
| Mục menu bên trái | thêm `perm` cho mục trong `ENTRIES` ở `RecruiterLayout.tsx`; mục thiếu quyền tự ẩn |
| Trang đầu sau đăng nhập | `utils/account.ts` chọn theo quyền |

`perm` nhận một chuỗi, hoặc một mảng (có một trong số đó là đủ): `perm={["matching:run", "matching:read-all"]}`.

Trang quản trị:
- `/admin/users` cần `user:read`; nút khoá / mở khoá cần `user:lock`.
- `/admin/roles` cần `role:manage`; ô `role:manage` của ADMIN bị khoá, không bỏ chọn được.

## 6. Cache và thời điểm có hiệu lực

| Thay đổi | Hiệu lực |
|---|---|
| Admin sửa ma trận qua API / trang Phân quyền | Ngay ở request kế tiếp. identity xoá cache trong bộ nhớ và mọi key `auth:user:v2:*` |
| Admin khoá tài khoản | Ngay, vì key cache của user đó bị xoá |
| Sửa thẳng bảng `role_permissions` trong DB | **Không tự cập nhật.** Phải khởi động lại identity-service và chờ tối đa 60 giây cho cache Redis hết hạn. Nên dùng API |

Khi thay đổi cấu trúc dữ liệu lưu trong cache, đổi luôn tiền tố key (hiện là `v2`) để các entry cũ bị bỏ qua sau khi deploy.

## 7. Kiểm thử

- **Unit:**
  - `PermissionAuthoritiesTest` (common): authorities gồm `ROLE_X` và từng permission.
  - `RbacServiceImplTest` (identity): cache ma trận, chặn gỡ `role:manage` của ADMIN, từ chối permission không tồn tại.
  - `AdminControllersSecurityTest` (identity): mẫu kiểm tra `@PreAuthorize` trên controller bằng context Spring nhỏ có `@EnableMethodSecurity`. Endpoint mới quan trọng nên có test theo mẫu này.
- **Thử nhanh bằng curl** qua gateway, dùng tài khoản seed (mật khẩu `demo1234`): `candidate@`, `recruiter@`, `admin@hirelens.local`.
  ```bash
  T=$(curl -s localhost:8080/api/auth/login -H 'content-type: application/json' \
      -d '{"email":"recruiter@hirelens.local","password":"demo1234"}' | jq -r .token)
  curl -s -o /dev/null -w '%{http_code}\n' localhost:8080/api/cvs -H "Authorization: Bearer $T"   # 403
  curl -s localhost:8080/api/auth/me -H "Authorization: Bearer $T" | jq .permissions
  ```

## 8. Lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp |
|---|---|
| Endpoint mới trả 403 với mọi user | Quên `INSERT INTO role_permissions` cho permission mới, hoặc gõ sai mã permission trong `@PreAuthorize` |
| Endpoint mới ai đăng nhập cũng gọi được | Quên `@PreAuthorize` |
| Trả 500 thay vì 403 | Ném exception khác trong service; thiếu quyền thì để `@PreAuthorize` xử lý, hoặc ném `ApiException(HttpStatus.FORBIDDEN, …)` |
| Sửa ma trận xong FE vẫn hiện nút cũ | FE lấy permission từ `/me` lúc tải trang; tải lại trang. Backend thì đã chặn ngay |
| Đã thêm quyền trong DB nhưng vẫn 403 | Sửa DB trực tiếp: khởi động lại identity-service (xem mục 6) |

## 9. Chưa có (làm ở các đợt sau)

- Vai trò trong công ty (OWNER / MANAGER / RECRUITER / VIEWER). Đây là quyền theo phạm vi từng công ty, sẽ làm cùng nhóm task RC-07…10.
- Một user nhiều role, phân quyền theo menu / màn hình / hành động: **đã lên kế hoạch**, xem mục 10.
- Trang tổng hợp dữ liệu toàn hệ thống cho ADMIN (mọi tin, mọi đơn): task JB-10, DB-02.

## 10. Kế hoạch: RBAC theo menu, màn hình, hành động (spec 012, chưa triển khai)

> Mục này mô tả thiết kế **sắp làm**, chưa có trong code. Mục 1–8 vẫn là cách hệ thống đang chạy.
> Chi tiết: [`specs/012-rbac-menu-screen/spec.md`](../specs/012-rbac-menu-screen/spec.md),
> [`plan.md`](../specs/012-rbac-menu-screen/plan.md), [`tasks.md`](../specs/012-rbac-menu-screen/tasks.md).

### 10.1 Thay đổi so với hiện tại

| | Hiện tại (spec 004) | Sau spec 012 |
|---|---|---|
| Vai trò của một người | Đúng một (`users.role`) | **Nhiều** vai trò (`user_roles`), cùng loại tài khoản |
| `users.role` | Vai trò | **Loại tài khoản** (CANDIDATE / RECRUITER / ADMIN): quyết định khu giao diện, hồ sơ, JWT |
| Admin phân quyền theo | Vai trò × quyền API | Vai trò × **màn hình** × hành động (VIEW / EDIT / DELETE) |
| Menu FE | Viết cứng trong `SiteHeader`, `RecruiterLayout` | Lấy từ API, lọc theo quyền VIEW |
| Vai trò | 3 vai trò cố định | 3 vai trò hệ thống + vai trò tuỳ chỉnh do admin tạo |
| Kiểm tra ở backend | `@PreAuthorize("hasAuthority('job:create')")` | **Không đổi** |

### 10.2 Khái niệm

- **Menu**: mục trên sidebar (NTD, admin) hoặc header (ứng viên); cây 2 cấp: nhóm → mục. Mỗi mục gắn một **màn hình chính**.
- **Màn hình**: một route FE (vd `/recruiter/jobs`); màn hình phụ (sửa, chi tiết) gắn vào cùng menu.
- **Hành động** (cố định): `VIEW` xem / mở màn hình; `EDIT` thêm + sửa; `DELETE` xoá. Tick `EDIT`/`DELETE` tự tick `VIEW`.
- **Gói quyền**: mỗi ô (màn hình, hành động) ánh xạ tới các quyền API có sẵn, vd *Tin tuyển dụng · EDIT* → `job:create`, `job:update`.

Quyền hiệu lực của một người:

```
quyền API = ∪ { gói quyền của ô (màn hình, hành động) | ô được tick ở bất kỳ vai trò ACTIVE nào của người đó }
```

identity-service tính tập này và trả trong `UserSnapshot.permissions` như hiện nay, nên recruitment / interview /
notification **không cần sửa**; `@PreAuthorize` vẫn là nơi chặn thật.

### 10.3 Bảng mới (identity, migration `V10__rbac_menu_screen.sql`)

| Bảng | Nội dung |
|---|---|
| `user_roles` | Người dùng ↔ vai trò (nhiều-nhiều), migrate từ `users.role` |
| `roles` (thêm cột) | `user_type`, `is_system`, `status` |
| `action_types` | VIEW, EDIT, DELETE |
| `menus` | Cây menu: `code`, `name`, `parent_id`, `portal`, `position` (SIDEBAR/HEADER), `icon`, `sort_order`, `visible`, `main_screen_id` |
| `screens` | `code`, `name`, `path`, `portal`, `menu_id`, `active` |
| `screen_action_permissions` | Gói quyền: (màn hình, hành động) → quyền API |
| `role_screen_actions` | Ma trận: vai trò được làm hành động nào trên màn hình nào |

`role_permissions` giữ lại tới khi chạy ổn định. Migration seed menu / màn hình từ menu FE hiện có và có test bảo đảm
quyền API hiệu lực của CANDIDATE / RECRUITER / ADMIN **không đổi** sau khi chuyển.

### 10.4 Màn hình quản trị (nhóm "Phân quyền")

| Màn | Việc |
|---|---|
| Ma trận phân quyền | Chọn vai trò; cây nhóm / màn hình × THÊM/SỬA · XEM · XOÁ; chọn cả cột, cả nhóm |
| Vai trò | Thêm / sửa / ẩn / xoá vai trò tuỳ chỉnh; vai trò hệ thống không xoá được |
| Menu | Thêm / sửa / xoá, sắp xếp cây menu |
| Màn hình truy cập | Thêm / sửa / xoá màn hình và gói quyền API cho từng hành động |
| Loại hành động | Chỉ xem |
| Người dùng → Phân vai trò | Gán nhiều vai trò (cùng loại tài khoản, ít nhất 1) |

Quyền API mới cho các màn này: `rbac:read`, `rbac:manage` (thay `role:manage`), `user:assign-role`.

### 10.5 Quy tắc

1. Backend vẫn là nơi chặn thật; FE ẩn menu / nút chỉ để gọn giao diện.
2. Vai trò `ADMIN` hệ thống luôn đủ quyền ở nhóm Phân quyền (tránh tự khoá mất quyền quản trị).
3. Đổi ma trận, vai trò, gán vai trò, gói quyền → xoá cache quyền của người bị ảnh hưởng, có hiệu lực ngay, ghi `audit_logs`.
4. Quyền sở hữu dữ liệu ("tin này có phải của bạn không") vẫn kiểm tra trong service như mục 4.
5. Thêm endpoint mới: vẫn tạo quyền API + `@PreAuthorize` như mục 4, **rồi** gắn quyền đó vào gói của màn hình phù hợp
   (migration hoặc màn "Màn hình truy cập"); nếu không, chưa vai trò nào được cấp quyền đó.

### 10.6 Ngoài phạm vi spec 012

Chức danh (bộ vai trò mặc định), vai trò theo từng công ty (OWNER / MANAGER / … ở R10), phân quyền theo dòng dữ liệu,
thêm loại hành động mới.
