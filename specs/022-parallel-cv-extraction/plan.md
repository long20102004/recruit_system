# Plan: Trích xuất nhiều CV song song

## Quyết định

**Dùng llama.cpp server (`llama-server`) với `--parallel N`.**

| Phương án | Lý do chọn / loại |
|---|---|
| llama.cpp server | **Chọn.** Gom lô thật, một bản trọng số, dùng lại tệp GGUF v9 |
| Nhiều đối tượng `Llama` trong một tiến trình | Loại: nhân bản trọng số, không gom lô, tranh GPU |
| vLLM | Loại: đổi định dạng mô hình, phải đo lại F1 |

**Lớp `LlamaServerClient` có cùng giao diện với `llama_cpp.Llama`** (`__call__`, `tokenize`). `generator.py` gần như không đổi: `LoopGuard`, viết tiếp và `salvage` dùng chung cho cả hai chế độ.

**Khoá → `BoundedSemaphore(N)`** đặt trong `ModelState`. Nạp mô hình xong mới biết N.

**N đọc từ `/props.total_slots`**, ngữ cảnh mỗi slot đọc từ `/props.default_generation_settings.n_ctx`.

**Không thêm thư viện**: gọi HTTP bằng `urllib` như `model_fetch.py`.

## Luồng

```
Java (nhiều luồng) → FastAPI → semaphore N chỗ → LlamaServerClient → llama-server (N slot, gom lô)
```

## Bộ nhớ (ước tính)

Trọng số ~1,1 GB + ~1,4 GB KV cho mỗi slot 12.288 token. N=4 cần khoảng 7 GB VRAM. Hai dịch vụ AI khác dùng chung GPU nên phải đo trước khi tăng N.

## Kiểm tra theo constitution

- Phạm vi nhỏ: mặc định tắt, không thêm thư viện.
- Hợp đồng: `extract-cv` giữ nguyên; `/health` chỉ thêm trường.
- Dữ liệu CV: `llama-server` chỉ nghe nội bộ, không bật log chi tiết.

## Rủi ro

- Gom lô có thể làm số thực lệch rất nhỏ; so kết quả hai chế độ (SC-3).
- Prompt lookup không dùng ở chế độ máy chủ.
- Script build `llama-server` cho máy ckey chỉ kiểm chứng được khi thuê GPU.
