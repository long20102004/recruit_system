# Tasks: Trích xuất nhiều CV song song

Đường dẫn Python tính từ `ai-service/extraction/`, Java từ `backend/recruitment-service/`.

- [x] T001 (Claude) Chạy `llama-server` bản CPU với v9, ghi lại API thật: `/health`, `/props`, `/tokenize`, `/v1/completions` dạng stream. Kiểm tra log không có nội dung CV.
- [x] T002 `app/core/config.py`: thêm `LLAMA_SERVER_URL`. `app/core/errors.py`: thêm `ModelUnavailableError` (con của `ModelBusyError`).
- [x] T003 `app/services/llama_server.py`: `LlamaServerClient` cùng giao diện với `llama_cpp.Llama` (`tokenize`, `__call__` dạng stream), lỗi mạng hoặc stream đứt → `ModelUnavailableError`, đóng stream → đóng kết nối.
- [x] T004 `app/services/model_loader.py`: nhánh máy chủ, `state.parallel`, `state.slots`. `app/services/generator.py`: `_lock` → semaphore của `state`.
- [x] T005 `app/api/routes.py`: `/health` thêm `parallel`, 503 khi máy chủ mô hình không chạy.
- [x] T006 Test Python: client với máy chủ HTTP giả, chạy song song đúng N, không lẫn kết quả, 503 khi hết chỗ và khi mất kết nối, dừng sớm thì đóng kết nối. Test cũ vẫn đạt.
- [x] T007 `CvImportProperties`, `CvImportExtractionWorker`, `application.yml`: `app.cv-import.extract.concurrency`, mặc định 1. Test worker chạy song song và không xử lý trùng.
- [x] T008 `docker-compose.parallel.yml` ở gốc repo và `infra/gpu-remote/ckey/ai-services.sh`: cách bật máy chủ mô hình; script build `llama-server`. README phần trích xuất.
- [x] T009 (Claude) Chạy thật 2 slot trên CPU: SC-2, SC-3. Review toàn bộ diff.
- [x] T010 (Claude) Đo thông lượng trên GPU với N = 2, 4 và chế độ cũ. N = 1 qua `llama-server` không đo riêng: dùng N = 2 với 1 yêu cầu mỗi lúc.

## Kết quả kiểm chứng (2026-12-23)

- Chạy thật v9 trên CPU, `llama-server` b13642, 2 slot: 2 CV giả gửi cùng lúc, thời gian sinh chồng nhau, mỗi hồ sơ đúng CV của nó (SC-2).
- Cùng 2 CV đó ở chế độ trong tiến trình: hồ sơ giống hệt (SC-3). Mẫu nhỏ, nên chạy lại với tập đánh giá khi có GPU.
- Dừng sớm: máy chủ huỷ tác vụ và trả slot. Log không có nội dung CV.
- T007: mô phỏng 4 worker trên MySQL 8.4, `releaseStaleLocks` gây 274 deadlock khi ghi kết quả. Đã sửa bằng câu kiểm tra không khoá trước khi UPDATE; đo lại còn 0.
- Test: Python 783 đạt, 2 bỏ qua. Java `CvImport*Test`, `CvExtractionModuleTest` đạt.
- **Chưa kiểm chứng**: `docker-compose.parallel.yml` trên GPU.

## Kết quả T010 (2026-12-24, ckey RTX 5070 12 GB, i5-12400F)

24 CV thật lấy từ test60 của v9, gửi từ laptop qua SSH; phỏng vấn và matching đã nạp nhưng không có tải. Mỗi cấu hình đo một lần.

| Cấu hình | CV/phút | Trung vị mỗi CV | VRAM trích xuất | F1 trung bình | Giống hệt chế độ cũ |
|---|---|---|---|---|---|
| Chế độ cũ (có `PROMPT_LOOKUP_TOKENS=4`) | 19,9 | 2,5 s | 2.914 MiB | 0,723 | mốc (chạy lại: 23/24) |
| N = 2, 1 yêu cầu mỗi lúc | 14,8 | 3,6 s | 3.996 MiB | 0,728 | 15/24 |
| N = 2, 2 yêu cầu cùng lúc | 20,6 | 5,1 s | 3.996 MiB | 0,722 | 15/24 |
| N = 4, 4 yêu cầu cùng lúc | 28,4 | 7,2 s | 6.684 MiB | 0,716 | 17/24 |
| N = 4 + `ngram-simple` (n=3, m=6) | 30,1 | 6,4 s | 6.684 MiB | 0,717 | 15/24 |

- Gửi dồn, thời gian xong cả nhóm (chế độ cũ → N = 4): 5 CV 6,5 → 4,5 s; 10 CV 23,3 → 20,3 s. Không có 503.
- N = 4: tổng VRAM cao nhất 9.928 / 12.227 MiB. Mỗi slot thêm khoảng 1,34 GiB.
- F1 ở đây là trung bình theo CV trên 24 CV, không so được với số trong quyển.
- SC-3 không đạt theo nghĩa giống hệt từng hồ sơ; F1 trung bình lệch không quá 0,007.
- SC-4 đạt: đã đo. N = 2 gần như không lợi, N = 4 tăng khoảng 1,4 lần.
- `build-server.sh` chạy được: 923 s kể cả cài nvcc (271 s), `ARCHS=120-real`, 6 luồng.
- Chưa đo: phỏng vấn và matching có tải cùng lúc với N = 4.
