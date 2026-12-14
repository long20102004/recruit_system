# Sandbox: trang web local để chạy thử cvmatch

Dán hoặc chọn mẫu 1 JD và vài CV, bấm **Chạy so sánh** để xem các CV cạnh nhau: điểm, từng feature, từng kỹ năng JD, từng câu trách nhiệm JD khớp với gạch nào của CV, hệ thống hiểu CV ra sao, khác biệt đầu vào giữa các CV.

Dùng khi muốn kiểm logic chấm, ví dụ hai CV chỉ khác một gạch mô tả: nút **Nhân bản** tạo bản sao để sửa, ô vàng là chỗ khác CV đầu tiên.

## Chạy giống thật

Sandbox không có đường code riêng. Nó gọi đúng lớp `Services` mà API dùng: nạp CV (Luồng A), nạp JD (Luồng B), Retrieve, Rerank, Explain. Khác biệt duy nhất:

- Mỗi lần chạy, `jd_id` và email của từng CV được thay bằng giá trị riêng. Email bị ẩn danh khi nạp nên không đổi điểm.
- Match bằng `include_cv_ids` = đúng các CV vừa nạp. Đây cũng là chế độ "HR xem người đã nộp" của API; Matching v2 chấm toàn bộ pool đủ điều kiện khi có tối đa 300 CV.

Sửa code hoặc file `config/` xong phải **khởi động lại** server để nạp lại.

## Không ảnh hưởng production

- `Dockerfile` chỉ copy `pyproject.toml`, `README.md`, `config/`, `migrations/`, `src/`; `.dockerignore` loại thêm `tools/`.
- `pyproject.toml` chỉ đóng gói `src/`.
- Dữ liệu nằm trong database riêng `cvmatch_sandbox` trên cùng Postgres, không ghi vào DB `cvmatch`. Server từ chối nếu `--db-name` trùng DB chính.

## Lệnh

Từ thư mục `ai-service/matching/service`, env conda `cvmatch`, Postgres đang chạy (`docker compose up -d` hoặc `docker start cvmatch-postgres`):

```bash
python tools/sandbox/server.py --fake-encoder   # nhanh, không cần GPU; điểm BERTScore không dùng để đánh giá chất lượng
python tools/sandbox/server.py                  # bge-m3 thật (CVMATCH_DEVICE=cuda | cpu)
```

Mở http://127.0.0.1:8765.

| Tuỳ chọn | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `--fake-encoder` | tắt | Vector giả, dùng để kiểm luồng, kỹ năng, số năm, vai trò |
| `--kb-dir` | theo `ontology_version` của `config/active.yaml` | Thư mục KB snapshot (`../kb-builder/out/snapshot/<version>`) |
| `--db-name` | `cvmatch_sandbox` | Database riêng của sandbox |
| `--fresh` | tắt | Xoá database sandbox và tạo lại |
| `--port` | 8765 | Cổng |

Mẫu trong ô chọn lấy từ `tests/fixtures/` và `data/demo/` (nếu đã chạy `cvmatch demo seed`).

## Các tab kết quả

| Tab | Xem gì |
| --- | --- |
| Tổng quan | Hạng, điểm, band, cổng điều kiện quyết định, 27 feature v2 và đóng góp của ranker |
| Tiêu chí và bằng chứng | Trạng thái từng tiêu chí JD, span bằng chứng và các từ JD chưa được thể hiện |
| Hệ thống hiểu CV | Vai trò, số năm, cấp bậc, từng mục kinh nghiệm, kỹ năng nhận ra: những gì rerank thực sự nhìn thấy |
| Khác biệt đầu vào | Diff JSON của từng CV so với CV đầu tiên |
| Giải thích | Văn bản Explain cho HR |
| JSON thô | Toàn bộ phản hồi của `/api/run` |

## File

- `server.py`: tạo DB sandbox, nạp KB, khởi tạo `Services`, phục vụ trang và API (`/api/info`, `/api/samples`, `/api/sample`, `/api/run`).
- `compare.py`: `run_compare(svc, jd, cvs)`, gọi `Services` rồi hiển thị tiêu chí và bằng chứng từ Explain, cùng dữ liệu đã nạp.
- `static/`: giao diện (HTML, CSS, JS thuần, không cần build).
- Test: `tests/unit/test_sandbox.py` (không cần DB), `tests/integration/test_sandbox_db.py` (Postgres).
