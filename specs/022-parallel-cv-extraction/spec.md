# Spec: Trích xuất nhiều CV song song

**Mã**: 022-parallel-cv-extraction | **Ngày**: 2026-12-23 | **Trạng thái**: Đã đo, không dùng (2026-12-24)

> **Quyết định 2026-12-24**: không đưa vào hệ thống. Trên RTX 5070, N = 4 chỉ tăng khoảng 1,4 lần và N = 2 gần như không lợi (xem "Kết quả T010" trong `tasks.md`). Code nằm ở nhánh local `backup/022-parallel-extraction`; các đường dẫn code trong spec này chỉ có trên nhánh đó.

**Yêu cầu gốc**: "tôi muốn xử lý case nhiều CV nộp và được xử lý song song thay vì chỉ xử lý 1 CV 1 lần"

## Hiện trạng

- `generator.py` giữ một `threading.Lock` quanh mô hình: mỗi lúc một CV. Yêu cầu chờ quá 30 giây nhận 503.
- `CvImportExtractionWorker` chỉ có một luồng, nên đợt nhập hàng loạt cũng chạy từng CV.

## Kịch bản

1. **Nhiều ứng viên tải CV cùng lúc (P1).** Với N chỗ, N CV được sinh đồng thời. CV thứ N+1 chờ như trước, quá 30 giây thì 503.
2. **Nhập hàng loạt (P2).** Worker trích xuất nhiều CV cùng lúc theo cấu hình. Không CV nào bị xử lý hai lần. CV của ứng viên vẫn được ưu tiên.
3. **Không bật (P1).** Không đặt cấu hình mới thì hệ thống chạy y như cũ.

## Yêu cầu

- **FR-1**: Đặt `LLAMA_SERVER_URL` thì dịch vụ gọi llama.cpp server; để trống thì nạp GGUF trong tiến trình như cũ.
- **FR-2**: Số CV song song lấy từ số slot máy chủ báo về, không khai báo hai nơi. Chế độ trong tiến trình luôn là 1.
- **FR-3**: Giữ nguyên lời nhắc, `temperature=0`, chống lặp, viết tiếp phần thiếu, giới hạn độ dài và hợp đồng `POST /api/v1/extract-cv`.
- **FR-4**: Kết quả của các CV chạy cùng lúc không lẫn nhau.
- **FR-5**: Máy chủ mô hình không trả lời hoặc đứt giữa chừng thì trả 503 để luồng nhập hàng loạt thử lại. Không trả kết quả dở.
- **FR-6**: Dừng sớm khi mô hình lặp phải giải phóng slot trên máy chủ.
- **FR-7**: `/health` có thêm `parallel`; trả 503 khi máy chủ mô hình không chạy.
- **FR-8**: Số CV nhập hàng loạt chạy song song là cấu hình, mặc định 1.
- **FR-9**: Không ghi nội dung CV vào log, kể cả log của llama.cpp server.

## Ngoài phạm vi

- Chuyển luồng tải CV của ứng viên sang hàng đợi.
- Đưa lời gọi AI ra khỏi `@Transactional` trong `CvServiceImpl`. Rủi ro có sẵn: mỗi CV đang chờ có thể giữ một kết nối DB.
- vLLM, nhiều GPU, đổi hoặc huấn luyện lại mô hình.

## Tiêu chí thành công

- **SC-1**: Toàn bộ test cũ vẫn đạt khi không bật.
- **SC-2**: Với 2 slot, 2 CV gửi cùng lúc có thời gian sinh chồng nhau và mỗi kết quả đúng CV của nó (chạy thật với v9).
- **SC-3**: Cùng một CV cho cùng hồ sơ ở hai chế độ.
- **SC-4**: Mức tăng thông lượng trên GPU được đo trước khi bật ở production. Chưa đo thì phải ghi là chưa đo.
