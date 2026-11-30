# 013 · Đăng ký nhà tuyển dụng

Ngày 2026-11-30. Tham khảo form đăng ký doanh nghiệp của X-Interview Business. Trước đây nhà tuyển dụng đăng ký chung form với ứng
viên, chọn loại tài khoản, rồi hệ thống tự tạo công ty "Tên #id" ở trạng thái ACTIVE, bỏ qua bước duyệt.

## Quyết định (người dùng chốt)

| Chủ đề | Quyết định |
|---|---|
| Trạng thái công ty mới | `DRAFT`: vào dùng ngay, chỉ soạn tin nháp; nộp mã số thuế, giấy phép ở màn Đăng ký công ty → `PENDING` → duyệt → `ACTIVE` mới đăng tin |
| Trường nhập | Như mẫu, trừ logo (tải ở Hồ sơ công ty); website không bắt buộc |

## Luồng

1. `/register/recruiter`: họ tên, SĐT, email, mật khẩu; tên công ty, mô hình (`IN_HOUSE`/`AGENCY`), quy mô, ngành nghề, website, giới thiệu, đồng ý điều khoản.
2. Tạo tài khoản `COMPANY` chưa xác thực, vai trò `ADMIN`; lưu `company_registrations`; gửi email xác thực.
3. Bấm link → đăng nhập → request đầu tiên tới recruitment tạo công ty `DRAFT` từ thông tin đã khai.
4. Trang tổng quan nhắc hoàn tất hồ sơ để đăng tin.

Đăng ký chung hoặc Google rồi chọn "Tôi tuyển dụng": phải nhập cùng phần thông tin công ty.

## Yêu cầu

- FR-001 Công ty chỉ được tạo sau khi xác thực email, để không giữ chỗ tên bằng email giả.
- FR-002 Tên công ty đã có (không phân biệt hoa thường, khoảng trắng thừa) → 409, hướng dẫn nhờ công ty mời.
- FR-003 Hai người cùng chờ xác thực một tên: người xác thực sau có tên thêm `#id`.
- FR-004 Chưa đồng ý điều khoản → 400; lưu thời điểm đồng ý.
- FR-005 Công ty `DRAFT` không hiện công khai. Công ty có trước giữ nguyên trạng thái.

## Ngoài phạm vi

Trang nội dung điều khoản, chính sách; logo lúc đăng ký; tính năng riêng cho mô hình headhunt (mới chỉ lưu và hiện cho quản trị viên khi duyệt).
