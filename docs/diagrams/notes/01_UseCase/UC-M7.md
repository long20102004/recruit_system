# UC-M7 — Quản trị viên kiểm duyệt công ty

## Bước 1. Sao chép use case và actor liên quan
Actor là **Quản trị viên** (kế thừa actor cha **Thành viên** bằng generalization), tương tác với chức năng chính **Kiểm duyệt công ty** trên trang `AdminCompaniesPage.tsx` và API `AdminCompanyController.java`.

## Bước 2. Xác định các use case chi tiết theo giao diện
Quản trị viên xem danh sách công ty theo tab trạng thái (mặc định là `PENDING` — chờ duyệt), chọn một công ty để xem chi tiết thông tin, mã số thuế và giấy phép kinh doanh (qua link ký tạm). Từ đó quản trị viên thực hiện một trong các hành động: **Duyệt công ty**, **Từ chối công ty (bắt buộc lý do)**, **Khoá công ty** hoặc **Mở khoá công ty**.

## Bước 3. Xác định quan hệ với use case chính
- `<<include>>` từ **Kiểm duyệt công ty** tới: **Xem danh sách công ty chờ duyệt**, **Xem chi tiết và giấy phép**.
- `<<extend>>` tới **Kiểm duyệt công ty** tại các extension point tương ứng: **Duyệt**, **Từ chối**, **Khoá**, **Mở khoá**.

## Bước 4. Mô tả các use case
- **Kiểm duyệt công ty:** cho phép quản trị viên xem xét hồ sơ đăng ký doanh nghiệp và quyết định trạng thái hoạt động của công ty.
- **Xem danh sách công ty chờ duyệt:** cho phép quản trị viên lọc và tìm kiếm các công ty theo trạng thái.
- **Xem chi tiết và giấy phép:** cho phép quản trị viên xem hồ sơ công ty và mở tệp giấy phép kinh doanh qua link ký tạm.
- **Duyệt công ty:** cho phép quản trị viên chuyển công ty từ `PENDING` sang `ACTIVE`, ghi nhật ký quản trị và gửi thông báo.
- **Từ chối công ty (bắt buộc lý do):** cho phép quản trị viên chuyển công ty từ `PENDING` sang `REJECTED` kèm lý do từ chối, ghi nhật ký và gửi thông báo.
- **Khoá công ty:** cho phép quản trị viên chuyển công ty đang `ACTIVE` sang `LOCKED`.
- **Mở khoá công ty:** cho phép quản trị viên khôi phục công ty đang `LOCKED` về `ACTIVE`.

Ta được biểu đồ use case chi tiết chức năng “Quản trị viên kiểm duyệt công ty”:

### Truy vết
| Phần tử/quan hệ | Nguồn |
|---|---|
| Actor Thành viên, Quản trị viên | `frontend/src/App.tsx:51`, `frontend/src/App.tsx:339` |
| Kiểm duyệt công ty | `backend/recruitment-service/src/main/java/recruit/demo/controller/AdminCompanyController.java:18`, `AdminCompaniesPage.tsx:40` |
| Xem danh sách công ty chờ duyệt | `backend/recruitment-service/src/main/java/recruit/demo/controller/AdminCompanyController.java:23` |
| Xem chi tiết và giấy phép | `backend/recruitment-service/src/main/java/recruit/demo/controller/AdminCompanyController.java:58`, `CompanyServiceImpl.java:359` |
| Duyệt công ty | `backend/recruitment-service/src/main/java/recruit/demo/controller/AdminCompanyController.java:38`, `CompanyServiceImpl.java:280` |
| Từ chối công ty | `backend/recruitment-service/src/main/java/recruit/demo/controller/AdminCompanyController.java:43`, `CompanyServiceImpl.java:295` |
| Khoá công ty | `backend/recruitment-service/src/main/java/recruit/demo/controller/AdminCompanyController.java:48`, `CompanyServiceImpl.java:331` |
| Mở khoá công ty | `backend/recruitment-service/src/main/java/recruit/demo/controller/AdminCompanyController.java:53`, `CompanyServiceImpl.java:345` |

**Mâu thuẫn / Điểm cần xác nhận:** `AdminCompaniesPage.tsx` (dòng 4–12) hiện đang gọi `companyMock` thay vì API thật `/api/admin/companies` đã cài đặt ở `AdminCompanyController.java`.
