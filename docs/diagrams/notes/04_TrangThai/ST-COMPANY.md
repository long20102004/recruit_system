# ST-COMPANY — Biểu đồ trạng thái Công ty

**Bước 1.** Căn cứ enum `CompanyStatus` và lớp `CompanyServiceImpl` trong `recruitment-service`, xác định các trạng thái của thực thể `Company`:
- `DRAFT` (Nháp): hồ sơ công ty đang lưu nháp, chưa đủ điều kiện hoặc chưa gửi duyệt.
- `PENDING` (Chờ duyệt): hồ sơ đã gửi để quản trị viên kiểm duyệt.
- `ACTIVE` (Hoạt động): công ty đã được duyệt, được phép đăng tin tuyển dụng và hiển thị công khai.
- `REJECTED` (Bị từ chối): hồ sơ bị quản trị viên từ chối kèm lý do (`rejectReason`).
- `LOCKED` (Bị khoá): công ty đang hoạt động bị quản trị viên khoá, chặn chỉnh sửa hồ sơ.

**Bước 2.** Xác định các chuyển trạng thái theo các phương thức trong `CompanyServiceImpl`:
- Nhà tuyển dụng lưu nháp qua `saveDraft()` khi chưa có mã số thuế sẽ đưa công ty về `DRAFT` (kể cả khi đang `ACTIVE` mà xoá trắng mã số thuế).
- Khi điền đủ thông tin bắt buộc, giấy phép kinh doanh và xác nhận đại diện, nhà tuyển dụng gọi `submitRegistration()` (từ khởi tạo, `DRAFT` hoặc `REJECTED`) để chuyển sang `PENDING`, đặt `submittedAt` và xoá `rejectReason`.
- Tại `PENDING`, quản trị viên gọi `approve()` để chuyển sang `ACTIVE` (đặt `approvedAt`, ghi audit, gửi thông báo), hoặc gọi `reject(reason)` (bắt buộc lý do) để chuyển sang `REJECTED` (lưu `rejectReason`, ghi audit, gửi thông báo).
- Tại `ACTIVE`, quản trị viên có thể gọi `lock(reason)` để chuyển sang `LOCKED`; tại `LOCKED`, gọi `unlock()` để khôi phục về `ACTIVE`.
- Tại `ACTIVE`, nếu nhà tuyển dụng gọi `updateProfile()` và thay đổi mã số thuế (`taxChanged == true`), hệ thống tự động chuyển công ty về `PENDING` để kiểm duyệt lại.

Ta được biểu đồ trạng thái Công ty:

| Phần tử | Mã nguồn (`file:dòng`) |
|---|---|
| Enum `CompanyStatus` (`DRAFT`, `PENDING`, `ACTIVE`, `REJECTED`, `LOCKED`) | `backend/recruitment-service/src/main/java/recruit/demo/enums/CompanyStatus.java:3-8` |
| `saveDraft()` (-> `DRAFT`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:119-130` |
| `submitRegistration()` (-> `PENDING`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:134-163` |
| `updateProfile()` (`ACTIVE` + đổi MST -> `PENDING`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:167-208` |
| `approve()` (`PENDING` -> `ACTIVE`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:279-291` |
| `reject()` (`PENDING` -> `REJECTED`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:295-310` |
| `lock()` (`ACTIVE` -> `LOCKED`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:331-341` |
| `unlock()` (`LOCKED` -> `ACTIVE`) | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CompanyServiceImpl.java:345-355` |
