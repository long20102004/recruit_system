# Plan · 013

| Phần | Thay đổi |
|---|---|
| identity | `V15` bảng `company_registrations`; `POST /api/auth/register-recruiter`; `POST /api/auth/role` **bắt buộc** `company` khi chọn `COMPANY`; `GET /internal/users/{id}/company-registration` |
| recruitment | `V21` cột `companies.business_model`; `GET /internal/companies/name-taken`; `ProfileProvisioningServiceImpl` tạo công ty `DRAFT` từ thông tin đã khai; `CompanyDto.businessModel`; hồ sơ công ty không còn điền sẵn ngành nghề, quy mô, loại giả |
| frontend | `RegisterRecruiterPage`, `CompanyInfoFields`; bước công ty ở `ChooseRolePage`; trạng thái `DRAFT`/`LOCKED` ở màn Đăng ký và Hồ sơ công ty; nhắc ở Tổng quan; liên kết từ trang chủ, header, trang đăng ký |

identity và recruitment phải triển khai cùng lúc. Kiểm chứng: test backend, kịch bản API và trình duyệt trên bản sao database.
