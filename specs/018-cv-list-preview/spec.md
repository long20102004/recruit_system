# Spec 018: Ảnh xem trước CV trên trang Danh sách CV

Thiết kế đã duyệt: canvas "Preview CV trên trang Danh sách CV" (C02).

## Mục tiêu

Trên `/candidate/cvs`, khối xám ở đầu mỗi thẻ CV được thay bằng ảnh phần đầu trang 1 của CV, để ứng viên nhận ra từng CV mà không phải mở file.

## Hành vi

1. **CV có PDF** (file tải lên là PDF, hoặc CV tạo từ form đã có PDF sinh từ mẫu):
   - thẻ hiện ảnh trang 1, cắt phần đầu trang;
   - góc dưới có nhãn `PDF · N trang`;
   - rê chuột hoặc focus hiện chữ "Xem toàn bộ CV";
   - bấm vào ảnh mở cửa sổ xem toàn bộ PDF, có nút "Tải file", "Mở trong tab mới" và "Đóng".
2. **CV tạo từ form, chưa có PDF:** khung nét đứt ghi "Chưa có bản xem trước" và nút "Tạo PDF từ mẫu". Tạo xong thì thẻ hiện ảnh.
3. **CV tải lên là DOCX:** khung ghi "Word (.docx) · chưa hỗ trợ xem trước". Không có ảnh.
4. **Đang tải ảnh:** khung xám nhấp nháy.
5. **Lỗi tải ảnh:** hiện khung như trường hợp DOCX, ghi "Không tải được bản xem trước". Không hiện toast.

## Ràng buộc

- Ảnh tạo ở backend bằng PDFBox, lưu PNG trong bucket private R2, trả về qua link ký tạm.
- Ảnh được tạo khi xem lần đầu và dùng lại cho các lần sau; khi đổi file hoặc sinh lại PDF thì tạo ảnh mới. Nhờ vậy CV cũ cũng có ảnh.
- Chỉ chủ CV xem được ảnh (quyền `CAN_CV:VIEW`, `requireOwned`).
- Xóa CV thì xóa cả ảnh.
- Không đổi màn hình khác.
