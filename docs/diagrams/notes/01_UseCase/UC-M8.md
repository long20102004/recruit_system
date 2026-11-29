# UC-M8 — Ứng viên tạo CV từ mẫu

## Bước 1. Sao chép use case và actor liên quan
Actor là **Ứng viên** (kế thừa actor cha **Thành viên** bằng generalization), tương tác với chức năng chính **Tạo CV từ mẫu** trên trang `CandidateCvListPage.tsx` và `CandidateCvEditorPage.tsx`.

## Bước 2. Xác định các use case chi tiết theo giao diện
Từ trang danh sách CV (`CandidateCvListPage.tsx`), ứng viên mở bộ chọn mẫu CV đang hiển thị (`ACTIVE`) kèm ảnh xem trước, sau đó chuyển sang trình soạn `CandidateCvEditorPage.tsx` để nhập nội dung CV theo từng mục (thông tin cá nhân, mục tiêu, học vấn, kinh nghiệm, dự án, kỹ năng, chứng chỉ, ngoại ngữ, giải thưởng) và bấm **Lưu CV**. Sau khi lưu, ứng viên có thể tùy chọn **Sinh lại PDF khi sửa CV**, **Tải PDF** hoặc **Đặt làm CV chính**.

## Bước 3. Xác định quan hệ với use case chính
- `<<include>>` từ **Tạo CV từ mẫu** tới: **Chọn mẫu CV (xem trước)**, **Nhập nội dung CV theo mục**, **Lưu CV**.
- `<<extend>>` tới **Tạo CV từ mẫu** tại các extension point tương ứng: **Sinh lại PDF**, **Tải PDF**, **Đặt làm CV chính**.
- Ràng buộc: tối đa 5 CV mỗi ứng viên; chỉ chọn được mẫu đang hiển thị (`ACTIVE`).

## Bước 4. Mô tả các use case
- **Tạo CV từ mẫu:** cho phép ứng viên tạo mới và biên tập CV theo mẫu dựng sẵn mà không cần tải tệp có sẵn.
- **Chọn mẫu CV (xem trước):** cho phép ứng viên chọn một mẫu đang hiển thị (`CONFIG` hoặc `DOCX`) và xem trước giao diện CV.
- **Nhập nội dung CV theo mục:** cho phép ứng viên điền và chỉnh sửa từng mục hồ sơ trong trình soạn CV.
- **Lưu CV:** cho phép hệ thống tạo CV trống gắn mẫu (`createBlank`), lưu nội dung (`confirm`) và sinh PDF lưu lên R2.
- **Sinh lại PDF khi sửa CV:** cho phép ứng viên yêu cầu hệ thống render lại PDF theo mẫu sau khi chỉnh sửa nội dung.
- **Tải PDF:** cho phép ứng viên tải tệp PDF đã sinh từ kho lưu trữ R2 qua link ký tạm.
- **Đặt làm CV chính:** cho phép ứng viên chọn CV vừa tạo làm CV chính để dùng cho đối sánh.

Ta được biểu đồ use case chi tiết chức năng “Ứng viên tạo CV từ mẫu”:

### Truy vết
| Phần tử/quan hệ | Nguồn |
|---|---|
| Actor Thành viên, Ứng viên | `frontend/src/App.tsx:51`, `frontend/src/App.tsx:118` |
| Tạo CV từ mẫu | `frontend/src/pages/candidate/CandidateCvEditorPage.tsx:38` |
| Chọn mẫu CV (xem trước) | `frontend/src/pages/candidate/CandidateCvListPage.tsx:51`, `CvController.java:87` |
| Nhập nội dung CV theo mục | `frontend/src/pages/candidate/CandidateCvEditorPage.tsx:164` |
| Lưu CV | `frontend/src/pages/candidate/CandidateCvEditorPage.tsx:261`, `CvController.java:79` |
| Sinh lại PDF khi sửa CV | `backend/recruitment-service/src/main/java/recruit/demo/controller/CvController.java:107`, `CvRenderServiceImpl.java:39` |
| Tải PDF | `backend/recruitment-service/src/main/java/recruit/demo/controller/CvController.java:129`, `CandidateCvListPage.tsx:114` |
| Đặt làm CV chính | `backend/recruitment-service/src/main/java/recruit/demo/controller/CvController.java:117`, `CandidateCvListPage.tsx:83` |
