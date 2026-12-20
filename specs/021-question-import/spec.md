# Spec 021: Menu nhà tuyển dụng và import câu hỏi bằng Excel

Trạng thái: hoàn thành 2026-12-20.

## Quyết định

1. Nhà tuyển dụng không còn menu, trang, quyền **Tìm & lưu CV** và **Ngân hàng câu hỏi** (migration identity V17, V18).
2. Ngân hàng câu hỏi chỉ ở khu quản trị (`SYS_QUESTIONS`, mặc định chỉ SUPER_ADMIN), có import từ Excel `.xlsx`.
3. Luồng phỏng vấn AI theo PR #52: phiên theo lời mời chia sẻ kết quả với nhà tuyển dụng khi hoàn thành, phiên tự luyện riêng tư. Phương án "phỏng vấn AI chỉ là luyện tập" đã cân nhắc và **không dùng**.
4. Số câu của phiên: ứng viên chọn, không chọn thì theo cài đặt của tin, không có tin thì 6.

## Hợp đồng

| API (quyền `SYS_QUESTIONS:EDIT`) | Ý nghĩa |
|---|---|
| `GET /api/interviews/admin/questions/import/template` | Tải file mẫu |
| `POST /api/interviews/admin/questions/import?dryRun=&approve=` (field `file`) | Kiểm tra hoặc lưu. Trả `{total, imported, errors: [{sheet, row, column, message}]}` |

## File Excel

- `.xlsx`, tối đa 2 MB, 500 câu hỏi. Dòng 1 là tiêu đề:
  - `CauHoi`: Mã câu | Câu hỏi | Chủ đề | Cấp độ | Loại | Đáp án mẫu
  - `TieuChi`: Mã câu | Tên tiêu chí | Trọng số | Ý cần có | Từ khoá | Hiểu sai thường gặp
  - `HuongDan`: giải thích, không đọc khi import.
- Mã câu chỉ để nối hai sheet, không lưu. Giới hạn từng trường như nhập tay; tổng trọng số mỗi câu bằng 100, tối đa 20 tiêu chí.
- Có bất kỳ lỗi nào thì không lưu gì. Lỗi gom đủ trong một lần, tối đa 200. Trùng câu trong file hoặc với câu chưa xoá trong ngân hàng là lỗi. Không nhận công thức.
- Mặc định câu vào trạng thái chờ duyệt; `approve=true` thì duyệt và bật luôn.
