# Dữ liệu seed: menu, màn hình, API → màn hình:hành động

Lấy từ FE (`SiteHeader`, `RecruiterLayout`, `App.tsx`) và controller backend. Script kiểm tra: cả 114 API đã xét đều được ánh xạ (111 theo ô, 3 chỉ cần đăng nhập); mọi ô dùng trong ánh xạ đều tồn tại; mã không trùng.

Trang thêm/sửa/chi tiết **không** là màn riêng trong ma trận mà là route của màn chính, kèm hành động cần có.

## 1. Menu

`→ /đường-dẫn`: mục liên kết tới trang không phân quyền, chỉ cần vào đúng khu.

### CANDIDATE (HEADER)

| Thứ tự | Mã | Tên | Nhóm cha | Icon | Màn hình |
|---|---|---|---|---|---|
| 10 | `CAN_M_HOME` | Tổng quan |  | home | `CAN_HOME` |
| 20 | `CAN_M_MATCHING` | Việc phù hợp |  | matching | `CAN_MATCHING` |
| 30 | `CAN_M_CV` | CV của tôi |  | cv | `CAN_CV` |
| 40 | `CAN_M_APPLICATIONS` | Đơn ứng tuyển |  | applications | `CAN_APPLICATIONS` |
| 50 | `CAN_M_INTERVIEW` | Phỏng vấn |  | interview | `CAN_INTERVIEW` |
| 60 | `CAN_M_COMPANIES` | Công ty |  | companies | `→ /companies` |

### COMPANY (SIDEBAR)

| Thứ tự | Mã | Tên | Nhóm cha | Icon | Màn hình |
|---|---|---|---|---|---|
| 10 | `COM_M_HOME` | Tổng quan |  | home | `COM_HOME` |
| 20 | `COM_G_RECRUIT` | Tuyển dụng |  |  |  |
| 30 | `COM_M_JOBS` | Tin tuyển dụng | `COM_G_RECRUIT` | jobs | `COM_JOBS` |
| 40 | `COM_M_APPLICATIONS` | Đơn ứng tuyển | `COM_G_RECRUIT` | candidates | `COM_APPLICATIONS` |
| 50 | `COM_M_MATCHING` | Xếp hạng matching | `COM_G_RECRUIT` | matching | `COM_MATCHING` |
| 60 | `COM_M_INTERVIEW_RESULTS` | Kết quả phỏng vấn | `COM_G_RECRUIT` | interviewResults | `COM_INTERVIEW_RESULTS` |
| 70 | `COM_M_QUESTIONS` | Ngân hàng câu hỏi | `COM_G_RECRUIT` | interviews | `COM_QUESTIONS` |
| 80 | `COM_M_CV_SEARCH` | Tìm & lưu CV | `COM_G_RECRUIT` | cvSearch | `COM_CV_SEARCH` |
| 90 | `COM_G_COMPANY` | Công ty |  |  |  |
| 100 | `COM_M_COMPANY` | Hồ sơ công ty | `COM_G_COMPANY` | company | `COM_COMPANY` |
| 110 | `COM_M_MEMBERS` | Thành viên | `COM_G_COMPANY` | team | `COM_MEMBERS` |
| 120 | `COM_M_ROLES` | Vai trò & phân quyền (mới) | `COM_G_COMPANY` | roles | `COM_ROLES` |
| 130 | `COM_G_OTHER` | Khác |  |  |  |
| 140 | `COM_M_NOTIFICATIONS` | Thông báo | `COM_G_OTHER` | notifications | `→ /notifications` |
| 150 | `COM_M_PUBLIC_JOBS` | Việc làm công khai | `COM_G_OTHER` | publicJobs | `→ /jobs` |

### SYSTEM (SIDEBAR)

| Thứ tự | Mã | Tên | Nhóm cha | Icon | Màn hình |
|---|---|---|---|---|---|
| 10 | `SYS_M_HOME` | Tổng quan |  | adminHome | `SYS_HOME` |
| 20 | `SYS_M_COMPANIES` | Duyệt công ty |  | companies | `SYS_COMPANIES` |
| 30 | `SYS_M_JOBS` | Tin tuyển dụng |  | adminJobs | `SYS_JOBS` |
| 40 | `SYS_M_USERS` | Người dùng |  | users | `SYS_USERS` |
| 50 | `SYS_M_QUESTIONS` | Ngân hàng câu hỏi |  | questions | `SYS_QUESTIONS` |
| 60 | `SYS_M_CV_TEMPLATES` | Mẫu CV |  | templates | `SYS_CV_TEMPLATES` |
| 70 | `SYS_G_RBAC` | Phân quyền |  |  |  |
| 80 | `SYS_M_ROLES` | Vai trò & ma trận | `SYS_G_RBAC` | roles | `SYS_ROLES` |
| 90 | `SYS_M_MENUS` | Menu (mới) | `SYS_G_RBAC` | menus | `SYS_MENUS` |
| 100 | `SYS_M_SCREENS` | Màn hình (mới) | `SYS_G_RBAC` | screens | `SYS_SCREENS` |
| 110 | `SYS_M_ACTIONS` | Hành động (mới) | `SYS_G_RBAC` | actions | `SYS_ACTIONS` |
| 120 | `SYS_G_OTHER` | Khác |  |  |  |
| 130 | `SYS_M_NOTIFICATIONS` | Thông báo | `SYS_G_OTHER` | notifications | `→ /notifications` |
| 140 | `SYS_M_PUBLIC_JOBS` | Việc làm công khai | `SYS_G_OTHER` | publicJobs | `→ /jobs` |

## 2. Màn hình

### CANDIDATE

| Mã | Tên | VIEW | EDIT | DELETE | Route (hành động cần có) |
|---|---|:-:|:-:|:-:|---|
| `CAN_HOME` | Tổng quan | ✓ | — | — | `/candidate` (VIEW), `/candidate/alerts` (VIEW) |
| `CAN_SAVED_JOBS` | Việc đã lưu | ✓ | ✓ | ✓ | `/candidate/saved` (VIEW) |
| `CAN_MATCHING` | Việc phù hợp | ✓ | ✓ | — | `/candidate/matching` (VIEW), `/candidate/jobs/:jobId` (VIEW) |
| `CAN_CV` | CV của tôi | ✓ | ✓ | ✓ | `/candidate/cvs` (VIEW), `/candidate/cv` (EDIT), `/candidate/cv/edit` (EDIT) |
| `CAN_APPLICATIONS` | Đơn ứng tuyển | ✓ | ✓ | ✓ | `/candidate/applications` (VIEW) |
| `CAN_INTERVIEW` | Phỏng vấn | ✓ | ✓ | — | `/candidate/interview` (VIEW) |

### COMPANY

| Mã | Tên | VIEW | EDIT | DELETE | Route (hành động cần có) |
|---|---|:-:|:-:|:-:|---|
| `COM_HOME` | Tổng quan tuyển dụng | ✓ | — | — | `/recruiter` (VIEW) |
| `COM_JOBS` | Tin tuyển dụng | ✓ | ✓ | ✓ | `/recruiter/jobs` (VIEW), `/recruiter/jobs/new` (EDIT), `/recruiter/jobs/:id/edit` (EDIT) |
| `COM_APPLICATIONS` | Đơn ứng tuyển | ✓ | ✓ | — | `/recruiter/candidates` (VIEW), `/recruiter/candidates/:id` (VIEW) |
| `COM_MATCHING` | Xếp hạng matching | ✓ | ✓ | — | `/recruiter/matching` (VIEW) |
| `COM_INTERVIEW_RESULTS` | Kết quả phỏng vấn | ✓ | — | — | `/recruiter/interview-results` (VIEW) |
| `COM_QUESTIONS` | Ngân hàng câu hỏi | ✓ | — | — | `/recruiter/interviews` (VIEW) |
| `COM_CV_SEARCH` | Tìm & lưu CV | ✓ | — | — | `/recruiter/cv-search` (VIEW) |
| `COM_COMPANY` | Hồ sơ công ty | ✓ | ✓ | — | `/recruiter/company` (VIEW), `/recruiter/company/register` (EDIT) |
| `COM_MEMBERS` | Thành viên | ✓ | ✓ | ✓ | `/recruiter/team` (VIEW) |
| `COM_ROLES` | Vai trò & phân quyền công ty | ✓ | ✓ | ✓ | `/recruiter/roles` (VIEW), `/recruiter/roles/new` (EDIT), `/recruiter/roles/:id` (VIEW) |

### SYSTEM

| Mã | Tên | VIEW | EDIT | DELETE | Route (hành động cần có) |
|---|---|:-:|:-:|:-:|---|
| `SYS_HOME` | Tổng quan quản trị | ✓ | — | — | `/admin` (VIEW) |
| `SYS_COMPANIES` | Duyệt công ty | ✓ | ✓ | — | `/admin/companies` (VIEW) |
| `SYS_JOBS` | Tin tuyển dụng | ✓ | ✓ | — | `/admin/jobs` (VIEW) |
| `SYS_USERS` | Người dùng | ✓ | ✓ | — | `/admin/users` (VIEW) |
| `SYS_QUESTIONS` | Ngân hàng câu hỏi | ✓ | ✓ | ✓ | `/admin/questions` (VIEW) |
| `SYS_CV_TEMPLATES` | Mẫu CV | ✓ | ✓ | ✓ | `/admin/cv-templates` (VIEW) |
| `SYS_ROLES` | Vai trò hệ thống & ma trận | ✓ | ✓ | ✓ | `/admin/roles` (VIEW) |
| `SYS_MENUS` | Menu | ✓ | ✓ | ✓ | `/admin/rbac/menus (mới)` (VIEW) |
| `SYS_SCREENS` | Màn hình | ✓ | ✓ | ✓ | `/admin/rbac/screens (mới)` (VIEW) |
| `SYS_ACTIONS` | Hành động | ✓ | — | — | `/admin/rbac/actions (mới)` (VIEW) |
| `SYS_DATA_ACCESS` | Truy cập dữ liệu toàn hệ thống (không có trang) | ✓ | ✓ | — |  |

Không đưa vào ma trận (công khai hoặc chỉ cần đăng nhập): `/`, `/jobs`, `/companies`, `/companies/:id`, các trang đăng nhập/đăng ký, `/choose-role`, `/candidate/profile`, `/notifications`.

## 3. API → màn hình:hành động

Nhiều ô: có **một trong số đó** là đủ. `LOGIN`: chỉ cần đăng nhập, service tự giới hạn vào dữ liệu của chính người gọi.

| API | Cần |
|---|---|
| `POST /api/admin/audit-logs` | `SYS_COMPANIES:EDIT`, `SYS_JOBS:EDIT` |
| `GET /api/admin/companies` | `SYS_COMPANIES:VIEW` |
| `GET /api/admin/companies/{id}` | `SYS_COMPANIES:VIEW` |
| `POST /api/admin/companies/{id}/approve` | `SYS_COMPANIES:EDIT` |
| `GET /api/admin/companies/{id}/license` | `SYS_COMPANIES:VIEW` |
| `POST /api/admin/companies/{id}/lock` | `SYS_COMPANIES:EDIT` |
| `POST /api/admin/companies/{id}/reject` | `SYS_COMPANIES:EDIT` |
| `POST /api/admin/companies/{id}/unlock` | `SYS_COMPANIES:EDIT` |
| `GET /api/admin/cv-templates` | `SYS_CV_TEMPLATES:VIEW` |
| `POST /api/admin/cv-templates` | `SYS_CV_TEMPLATES:EDIT` |
| `POST /api/admin/cv-templates/docx` | `SYS_CV_TEMPLATES:EDIT` |
| `GET /api/admin/cv-templates/docx-sample` | `SYS_CV_TEMPLATES:VIEW` |
| `GET /api/admin/cv-templates/options` | `SYS_CV_TEMPLATES:VIEW` |
| `POST /api/admin/cv-templates/preview` | `SYS_CV_TEMPLATES:VIEW` |
| `DELETE /api/admin/cv-templates/{id}` | `SYS_CV_TEMPLATES:DELETE` |
| `PUT /api/admin/cv-templates/{id}` | `SYS_CV_TEMPLATES:EDIT` |
| `POST /api/admin/cv-templates/{id}/default` | `SYS_CV_TEMPLATES:EDIT` |
| `PUT /api/admin/cv-templates/{id}/docx` | `SYS_CV_TEMPLATES:EDIT` |
| `GET /api/admin/cv-templates/{id}/preview-pdf` | `SYS_CV_TEMPLATES:VIEW` |
| `PATCH /api/admin/cv-templates/{id}/status` | `SYS_CV_TEMPLATES:EDIT` |
| `GET /api/admin/dashboard` | `SYS_HOME:VIEW` |
| `GET /api/admin/jobs` | `SYS_JOBS:VIEW` |
| `GET /api/admin/jobs/locks` | `SYS_JOBS:VIEW` |
| `POST /api/admin/jobs/{id}/lock` | `SYS_JOBS:EDIT` |
| `POST /api/admin/jobs/{id}/unlock` | `SYS_JOBS:EDIT` |
| `GET /api/admin/roles` | `SYS_ROLES:VIEW` |
| `PUT /api/admin/roles/{code}/permissions` | `SYS_ROLES:EDIT` |
| `GET /api/admin/users` | `SYS_USERS:VIEW` |
| `PATCH /api/admin/users/{id}/lock` | `SYS_USERS:EDIT` |
| `PATCH /api/admin/users/{id}/unlock` | `SYS_USERS:EDIT` |
| `PATCH /api/applications/bulk-status` | `COM_APPLICATIONS:EDIT` |
| `POST /api/applications/jobs/{jobId}` | `CAN_APPLICATIONS:EDIT` |
| `GET /api/applications/mine` | `CAN_APPLICATIONS:VIEW`, `CAN_HOME:VIEW` |
| `GET /api/applications/mine/notifications` | `CAN_APPLICATIONS:VIEW` |
| `GET /api/applications/mine/notifications/unread` | `CAN_APPLICATIONS:VIEW` |
| `PATCH /api/applications/mine/notifications/{id}` | `CAN_APPLICATIONS:VIEW` |
| `GET /api/applications/recruiter` | `COM_APPLICATIONS:VIEW`, `COM_HOME:VIEW`, `COM_JOBS:VIEW`, `COM_INTERVIEW_RESULTS:VIEW` |
| `GET /api/applications/recruiter/{id}` | `COM_APPLICATIONS:VIEW` |
| `GET /api/applications/recruiter/{id}/interview` | `COM_APPLICATIONS:VIEW`, `COM_INTERVIEW_RESULTS:VIEW` |
| `GET /api/applications/recruiter/{id}/matching` | `COM_APPLICATIONS:VIEW` |
| `GET /api/applications/recruiter/{id}/review` | `COM_APPLICATIONS:VIEW` |
| `PUT /api/applications/recruiter/{id}/review` | `COM_APPLICATIONS:EDIT` |
| `PATCH /api/applications/recruiter/{id}/status` | `COM_APPLICATIONS:EDIT` |
| `GET /api/applications/{id}` | `COM_APPLICATIONS:VIEW`, `CAN_APPLICATIONS:VIEW` |
| `GET /api/applications/{id}/cv-file` | `COM_APPLICATIONS:VIEW`, `CAN_APPLICATIONS:VIEW` |
| `GET /api/applications/{id}/history` | `COM_APPLICATIONS:VIEW`, `CAN_APPLICATIONS:VIEW` |
| `PUT /api/applications/{id}/note` | `COM_APPLICATIONS:EDIT` |
| `PATCH /api/applications/{id}/status` | `COM_APPLICATIONS:EDIT` |
| `POST /api/applications/{id}/withdraw` | `CAN_APPLICATIONS:DELETE` |
| `GET /api/cv-templates` | `CAN_CV:VIEW` |
| `DELETE /api/cvs` | `CAN_CV:DELETE` |
| `GET /api/cvs` | `CAN_CV:VIEW` |
| `POST /api/cvs` | `CAN_CV:EDIT` |
| `PUT /api/cvs` | `CAN_CV:EDIT` |
| `GET /api/cvs/documents` | `CAN_CV:VIEW`, `CAN_APPLICATIONS:EDIT` |
| `POST /api/cvs/documents` | `CAN_CV:EDIT` |
| `POST /api/cvs/documents/blank` | `CAN_CV:EDIT` |
| `DELETE /api/cvs/documents/{id}` | `CAN_CV:DELETE` |
| `PATCH /api/cvs/documents/{id}` | `CAN_CV:EDIT` |
| `GET /api/cvs/documents/{id}/file` | `CAN_CV:VIEW` |
| `POST /api/cvs/documents/{id}/file` | `CAN_CV:EDIT` |
| `POST /api/cvs/documents/{id}/main` | `CAN_CV:EDIT` |
| `POST /api/cvs/documents/{id}/pdf` | `CAN_CV:EDIT` |
| `PUT /api/cvs/documents/{id}/template` | `CAN_CV:EDIT` |
| `POST /api/cvs/preview` | `CAN_CV:VIEW` |
| `GET /api/cvs/search` | `COM_CV_SEARCH:VIEW` |
| `GET /api/cvs/visibility` | `CAN_CV:VIEW` |
| `PUT /api/cvs/visibility` | `CAN_CV:EDIT` |
| `GET /api/dashboard/recruiter` | `COM_HOME:VIEW`, `SYS_DATA_ACCESS:VIEW` |
| `GET /api/interviews/admin/questions` | `SYS_QUESTIONS:VIEW` |
| `POST /api/interviews/admin/questions` | `SYS_QUESTIONS:EDIT` |
| `DELETE /api/interviews/admin/questions/{id}` | `SYS_QUESTIONS:DELETE` |
| `PATCH /api/interviews/admin/questions/{id}` | `SYS_QUESTIONS:EDIT` |
| `PUT /api/interviews/admin/questions/{id}` | `SYS_QUESTIONS:EDIT` |
| `GET /api/interviews/questions` | `COM_QUESTIONS:VIEW`, `SYS_QUESTIONS:VIEW` |
| `POST /api/interviews/sessions` | `CAN_INTERVIEW:EDIT` |
| `GET /api/interviews/sessions/mine` | `CAN_INTERVIEW:VIEW` |
| `GET /api/interviews/sessions/{id}` | `CAN_INTERVIEW:VIEW`, `COM_INTERVIEW_RESULTS:VIEW`, `SYS_DATA_ACCESS:VIEW` |
| `POST /api/interviews/sessions/{id}/responses` | `CAN_INTERVIEW:EDIT` |
| `POST /api/interviews/sessions/{id}/responses/queued` | `CAN_INTERVIEW:EDIT` |
| `GET /api/interviews/sessions/{id}/responses/{questionId}/status` | `CAN_INTERVIEW:VIEW` |
| `GET /api/interviews/sessions/{id}/summary` | `CAN_INTERVIEW:VIEW`, `COM_INTERVIEW_RESULTS:VIEW`, `SYS_DATA_ACCESS:VIEW` |
| `POST /api/interviews/speech/token` | `CAN_INTERVIEW:EDIT` |
| `POST /api/jobs` | `COM_JOBS:EDIT` |
| `GET /api/jobs/mine` | `COM_JOBS:VIEW`, `COM_HOME:VIEW`, `COM_MATCHING:VIEW` |
| `GET /api/jobs/mine/{id}` | `COM_JOBS:VIEW` |
| `GET /api/jobs/moderation` | `SYS_JOBS:VIEW` |
| `DELETE /api/jobs/moderation/{id}/lock` | `SYS_JOBS:EDIT` |
| `PUT /api/jobs/moderation/{id}/lock` | `SYS_JOBS:EDIT` |
| `GET /api/jobs/saved` | `CAN_SAVED_JOBS:VIEW` |
| `DELETE /api/jobs/saved/{jobId}` | `CAN_SAVED_JOBS:DELETE` |
| `GET /api/jobs/saved/{jobId}` | `CAN_SAVED_JOBS:VIEW` |
| `PUT /api/jobs/saved/{jobId}` | `CAN_SAVED_JOBS:EDIT` |
| `DELETE /api/jobs/{id}` | `COM_JOBS:DELETE` |
| `PUT /api/jobs/{id}` | `COM_JOBS:EDIT` |
| `POST /api/jobs/{id}/renew` | `COM_JOBS:EDIT` |
| `GET /api/jobs/{id}/similar` | LOGIN |
| `PATCH /api/jobs/{id}/status` | `COM_JOBS:EDIT` |
| `GET /api/matching/jobs/{jobId}` | `COM_MATCHING:VIEW`, `COM_APPLICATIONS:VIEW`, `SYS_DATA_ACCESS:VIEW` |
| `POST /api/matching/jobs/{jobId}/refresh` | `COM_MATCHING:EDIT`, `SYS_DATA_ACCESS:EDIT` |
| `GET /api/matching/mine` | `CAN_MATCHING:VIEW`, `CAN_HOME:VIEW` |
| `POST /api/matching/mine/refresh` | `CAN_MATCHING:VIEW` |
| `POST /api/matching/run` | `CAN_MATCHING:EDIT`, `COM_MATCHING:EDIT` |
| `GET /api/matching/{matchId}/explanation` | `CAN_MATCHING:VIEW`, `COM_MATCHING:VIEW`, `COM_APPLICATIONS:VIEW`, `SYS_DATA_ACCESS:VIEW` |
| `GET /api/recruiter/companies` | LOGIN |
| `POST /api/company/leave` | LOGIN |
| `GET /api/company/roles` | `COM_ROLES:VIEW`, `COM_MEMBERS:VIEW` |
| `GET /api/company/roles/{id}/matrix` | `COM_ROLES:VIEW` |
| `GET /api/company/roles/matrix-template`, `POST /api/company/roles`, `PUT /api/company/roles/{id}` | `COM_ROLES:EDIT` |
| `DELETE /api/company/roles/{id}` | `COM_ROLES:DELETE` |
| `GET /api/company/members`, `/members/{userId}/roles`, `/invitations` | `COM_MEMBERS:VIEW` |
| `PUT /api/company/members/{userId}/roles`, `POST /api/company/invitations`, `POST /invitations/{id}/resend` | `COM_MEMBERS:EDIT` |
| `DELETE /api/company/members/{userId}`, `DELETE /api/company/invitations/{id}` | `COM_MEMBERS:DELETE` |
| `GET /api/invitations/token/{token}` | công khai |
| `GET /api/invitations/mine`, `POST /{id}/accept`, `POST /{id}/decline` | LOGIN (đúng email) |
| `GET /api/recruiter/company` | `COM_COMPANY:VIEW` |
| `PUT /api/recruiter/company` | `COM_COMPANY:EDIT` |
| `PUT /api/recruiter/company/draft` | `COM_COMPANY:EDIT` |
| `POST /api/recruiter/company/files` | `COM_COMPANY:EDIT` |
| `POST /api/recruiter/company/submit` | `COM_COMPANY:EDIT` |
| `GET /api/saved-jobs` | `CAN_SAVED_JOBS:VIEW`, `CAN_HOME:VIEW` |
| `DELETE /api/saved-jobs/{id}` | `CAN_SAVED_JOBS:DELETE` |
| `POST /api/saved-jobs/{jobId}` | `CAN_SAVED_JOBS:EDIT` |

Ngoại lệ so với HTTP method: `POST .../preview`, `POST /api/matching/mine/refresh`, `PATCH /api/applications/mine/notifications/{id}` là VIEW (không sửa dữ liệu nghiệp vụ); `POST /api/applications/{id}/withdraw` là DELETE; mở khoá tin bằng `DELETE .../lock` là EDIT.

API mới của spec 012 xem `plan.md`.
