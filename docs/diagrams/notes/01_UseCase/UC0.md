# Biểu đồ use case tổng quan hệ thống tuyển dụng HireLens

**Bước 1. Xác định hệ thống:** Hệ thống tuyển dụng HireLens bao phủ đầy đủ các nhóm chức năng của cả 4 vai trò người dùng theo mục 2.1.2 của báo cáo và mã nguồn hiện hành (`frontend/src/App.tsx`, các controller tại `identity-service`, `recruitment-service`, `interview-service`, `notification-service`).

**Bước 2. Xác định actor:**
- **Thành viên** là actor khái quát cho người dùng đã đăng nhập; **Ứng viên**, **Nhà tuyển dụng** và **Quản trị viên** là ba actor con kế thừa Thành viên bằng quan hệ Generalization.
- **Khách** là người dùng chưa đăng nhập, truy cập các trang công khai (xem việc làm, công ty), đăng ký hoặc đăng nhập.
- Ba dịch vụ AI (`cv-extraction-ai`, `cvmatch-ai`, `interview-ai`) là thành phần triển khai nội bộ trong phạm vi hệ thống HireLens, không vẽ thành actor ngoài.

**Bước 3. Xác định use case và quan hệ:**
Gộp các chức năng chi tiết thành 21 use case đại diện theo đúng các nhóm yêu cầu chức năng ở mục 2.1.2:
- **Khách & Thành viên:** Đăng ký tài khoản, Đăng nhập, Tìm và xem việc làm/công ty công khai, Quản lý tài khoản và chọn vai trò, Nhận thông báo.
- **Ứng viên:** Quản lý CV (tải lên và tạo từ mẫu), Tìm việc/lưu tin và theo dõi công ty, Xem việc làm phù hợp với CV, Ứng tuyển và theo dõi đơn, Luyện tập và chấm phỏng vấn.
- **Nhà tuyển dụng:** Đăng ký và quản lý hồ sơ công ty, Quản lý tin tuyển dụng, Xử lý đơn ứng tuyển, Xếp hạng ứng viên bằng AI, Xem kết quả phỏng vấn ứng viên.
- **Quản trị viên:** Quản lý người dùng, Kiểm duyệt công ty, Kiểm duyệt tin tuyển dụng, Quản lý mẫu CV, Quản lý ngân hàng câu hỏi, Phân quyền và nhật ký hoạt động.

**Bước 4. Mô tả use case:**
- **Đăng ký tài khoản / Đăng nhập:** cho phép khách tạo tài khoản hoặc đăng nhập (mật khẩu/Google).
- **Quản lý tài khoản và chọn vai trò:** cho phép thành viên chọn vai trò lần đầu, cập nhật thông tin và cài đặt thông báo.
- **Nhận thông báo:** cho phép thành viên nhận thông báo thời gian thực (SSE) và qua email.
- **Quản lý CV:** cho phép ứng viên tải CV PDF/DOCX để trích xuất AI hoặc tạo/sửa CV từ mẫu, đặt CV chính.
- **Tìm việc, lưu tin và theo dõi công ty / Xem việc làm phù hợp với CV / Ứng tuyển / Luyện tập và chấm phỏng vấn:** nhóm chức năng cốt lõi của ứng viên.
- **Đăng ký và quản lý hồ sơ công ty / Quản lý tin tuyển dụng / Xử lý đơn ứng tuyển / Xếp hạng ứng viên / Xem kết quả phỏng vấn:** nhóm chức năng cốt lõi của nhà tuyển dụng.
- **Quản lý người dùng / Kiểm duyệt công ty / Kiểm duyệt tin tuyển dụng / Quản lý mẫu CV / Quản lý ngân hàng câu hỏi / Phân quyền và nhật ký hoạt động:** nhóm chức năng quản trị hệ thống của quản trị viên.

Ta được biểu đồ use case tổng quan hệ thống tuyển dụng HireLens:

## Truy vết nguồn

| Nội dung | Nguồn |
|---|---|
| Khung route & phân quyền 4 nhóm actor | `frontend/src/App.tsx:51`, `frontend/src/App.tsx:88`, `frontend/src/App.tsx:101`, `frontend/src/App.tsx:167`, `frontend/src/App.tsx:232` |
| Đăng ký, đăng nhập, chọn vai trò | `frontend/src/pages/RegisterPage.tsx:32`, `frontend/src/pages/LoginPage.tsx:32`, `frontend/src/pages/ChooseRolePage.tsx:25` |
| Việc làm công khai & thông báo | `frontend/src/pages/PublicHomePage.tsx:41`, `frontend/src/pages/NotificationsPage.tsx:14` |
| Nhóm chức năng Ứng viên | `frontend/src/pages/candidate/CandidateCvListPage.tsx:19`, `CandidateMatchingPage.tsx:30`, `CandidateInterviewPage.tsx:31`, `ApplicationsController.java:25` |
| Nhóm chức năng Nhà tuyển dụng | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:134`, `JobsController.java:83`, `ApplicationsController.java:100`, `MatchingController.java:48` |
| Nhóm chức năng Quản trị viên | `frontend/src/pages/admin/AdminUsersPage.tsx:16`, `AdminCompanyController.java:18`, `JobsController.java:39`, `AdminCvTemplatesPage.tsx:1`, `AdminQuestionBankPage.tsx:36`, `AdminRolesPage.tsx:11` |
