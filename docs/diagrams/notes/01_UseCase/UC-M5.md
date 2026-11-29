# UC-M5 — Nhà tuyển dụng đăng tin tuyển dụng

## Bước 1. Sao chép use case và actor liên quan
Actor là **Nhà tuyển dụng** (kế thừa actor cha **Thành viên** bằng generalization), tương tác với chức năng chính **Đăng tin tuyển dụng** trên trang `RecruiterJobEditorPage.tsx` và `RecruiterJobsPage.tsx`.

## Bước 2. Xác định các use case chi tiết theo giao diện
Trên `RecruiterJobEditorPage.tsx`, nhà tuyển dụng nhập thông tin tin tuyển dụng (tiêu đề, mô tả, yêu cầu, trách nhiệm, hình thức làm việc, địa điểm, cấp bậc, mức lương, số năm kinh nghiệm, số lượng tuyển, quyền lợi, hạn nộp, kỹ năng bắt buộc và ưu tiên), sau đó chọn **Lưu nháp** (`DRAFT`) hoặc **Đăng tin** (`PUBLISHED`). Từ trang danh sách `RecruiterJobsPage.tsx`, nhà tuyển dụng có thể tùy chọn **Sửa tin**, **Đóng tin** hoặc **Gia hạn tin**.

## Bước 3. Xác định quan hệ với use case chính
- `<<include>>` từ **Đăng tin tuyển dụng** tới: **Nhập thông tin tin tuyển dụng**, **Lưu nháp**, **Đăng tin**.
- `<<extend>>` tới **Đăng tin tuyển dụng** tại các extension point tương ứng: **Sửa tin**, **Đóng tin**, **Gia hạn tin**.
- Ràng buộc: chỉ công ty ở trạng thái Hoạt động (`ACTIVE`) mới đăng được tin (`ensureCompanyActiveForPublish`); công ty chưa duyệt chỉ được lưu nháp.

## Bước 4. Mô tả các use case
- **Đăng tin tuyển dụng:** cho phép nhà tuyển dụng tạo tin tuyển dụng mới và đồng bộ sang dịch vụ đối sánh.
- **Nhập thông tin tin tuyển dụng:** cho phép nhà tuyển dụng điền đầy đủ thông tin và kỹ năng của tin.
- **Lưu nháp:** cho phép nhà tuyển dụng lưu tin ở trạng thái `DRAFT` để chỉnh sửa sau.
- **Đăng tin:** cho phép nhà tuyển dụng xuất bản tin ở trạng thái `PUBLISHED` khi công ty đang hoạt động.
- **Sửa tin:** cho phép nhà tuyển dụng cập nhật nội dung tin chưa bị khóa.
- **Đóng tin:** cho phép nhà tuyển dụng chuyển trạng thái tin sang `CLOSED`.
- **Gia hạn tin:** cho phép nhà tuyển dụng cập nhật hạn nộp mới và mở lại tin ở trạng thái `PUBLISHED`.

Ta được biểu đồ use case chi tiết chức năng “Nhà tuyển dụng đăng tin tuyển dụng”:

### Truy vết
| Phần tử/quan hệ | Nguồn |
|---|---|
| Actor Thành viên, Nhà tuyển dụng | `frontend/src/App.tsx:51`, `frontend/src/App.tsx:175` |
| Đăng tin tuyển dụng | `backend/recruitment-service/src/main/java/recruit/demo/controller/JobsController.java:83` |
| Nhập thông tin tin tuyển dụng | `frontend/src/pages/recruiter/RecruiterJobEditorPage.tsx:47` |
| Lưu nháp | `frontend/src/pages/recruiter/RecruiterJobEditorPage.tsx:225` |
| Đăng tin | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/JobServiceImpl.java:135` |
| Sửa tin | `backend/recruitment-service/src/main/java/recruit/demo/controller/JobsController.java:89`, `JobServiceImpl.java:173` |
| Đóng tin | `backend/recruitment-service/src/main/java/recruit/demo/controller/JobsController.java:103`, `RecruiterJobsPage.tsx:91` |
| Gia hạn tin | `backend/recruitment-service/src/main/java/recruit/demo/controller/JobsController.java:110`, `JobServiceImpl.java:274` |
