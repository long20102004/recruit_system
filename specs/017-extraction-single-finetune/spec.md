# Feature Specification: Dịch vụ trích xuất CV chỉ dùng một mô hình finetune

**Branch**: không tạo; làm trên `dev_hocnv` | **Created**: 2026-12-08 | **Status**: Draft

**Input**: "giờ chỉ sử dụng duy nhất 1 bản v8 gọi là finetune, không gắn version nữa, loại bỏ và xoá các version thừa".

Người dùng đã chốt bốn điểm:

- **Phạm vi**: chỉ phần chạy dịch vụ (`app/`, `main.py`), compose và infra. Giữ `training/` và `eval/` để tái lập số liệu Chương 3; chỉ sửa import khi cần.
- **Engine**: chỉ llama.cpp GGUF. Bỏ engine transformers và `checkpoint-v4`.
- **File mô hình**: xóa bản cũ ở máy local (v4, v7aug, v7aug2, `checkpoint-v4`), giữ trên Hugging Face. Mô hình base luôn được giữ.
- **Tên file**: `model-finetune-q4_k_m.gguf`. Nội dung giống hệt v8, sha256 `ab3cea6a…`.

## User Scenarios & Testing

### US1 - Dịch vụ không còn khái niệm phiên bản (P1)

Người vận hành khởi động `cv-extraction-ai` mà không cần chọn phiên bản. Dịch vụ nạp `model-finetune-q4_k_m.gguf` bằng prompt duy nhất. Nếu thiếu file, dịch vụ tự tải từ Hugging Face và kiểm sha256.

**Acceptance**:

1. Không đặt biến nào về phiên bản thì `/health` báo `engine: llama_cpp` và `model: …/model-finetune-q4_k_m.gguf`.
2. Biến `PROMPT_VERSION`, `MODEL_ENGINE`, `CV_MODEL_VERSION` không còn tác dụng; còn đặt thì dịch vụ bỏ qua, không lỗi.
3. `POST /api/v1/extract-cv` trả về cấu trúc JSON như trước.

### US2 - Compose và GPU dùng đúng một mô hình (P1)

`docker compose up -d --build` và `infra/gpu-remote/setup.sh` dùng `model-finetune-q4_k_m.gguf` mà không cần `CV_MODEL_VERSION`.

### US3 - Train và đánh giá vẫn chạy được (P2)

Script trong `training/` và `eval/` vẫn import được. `eval/run_models*.py --prompt-version v4|v7` vẫn chọn được prompt cũ để so sánh với base.

## Requirements

- **FR-001**: Dịch vụ chỉ có một prompt, `app/services/prompt.py` (nội dung prompt v7). Xóa `app/services/prompt_v3.py` và `prompt_v7.py` khỏi `app/`. Prompt v3 chuyển sang `training/legacy_prompt_v3.py`, chỉ cho train và đánh giá.
- **FR-002**: Xóa `PROMPT_VERSION`, `DEFAULT_GGUF`, `DEFAULT_LORA`, `LORA_PATH`, `MODEL_ENGINE`, `BASE_MODEL_NAME` (nếu chỉ engine transformers dùng), `resolve_versioned_gguf_path` và engine transformers khỏi phần chạy dịch vụ. `GGUF_MODEL_PATH` mặc định `./merged_model/model-finetune-q4_k_m.gguf`.
- **FR-003**: `model_fetch.KNOWN_SHA256` chỉ còn `model-finetune-q4_k_m.gguf` và `model-base-q4_k_m.gguf`.
- **FR-004**: `/health` bỏ trường `prompt_version`. Đây là thay đổi hợp đồng nhỏ; backend và frontend không đọc trường này. Ghi lại trong README.
- **FR-005**: compose, `Dockerfile`, `Dockerfile.gpu`, `setup.sh`, `hf-model.sh`, `NATIVE-GPU-SETUP.md` bỏ `CV_MODEL_VERSION`, `PROMPT_VERSION`, `MODEL_ENGINE` và dùng tên file mới.
- **FR-006**: `serve_on_colab_gpu.ipynb` phụ thuộc engine transformers và phiên bản, nên xóa.
- **FR-007**: Test của phần chạy dịch vụ được cập nhật hoặc xóa theo. Toàn bộ test còn lại phải qua.

## Success Criteria

- **SC-001**: `grep -rE "PROMPT_VERSION|MODEL_ENGINE|prompt_v3|prompt_v7|v7aug|checkpoint-v4|model-v[0-9]" app main.py Dockerfile* ../../docker-compose.yml` không còn kết quả.
- **SC-002**: `pytest tests` qua 100%.
- **SC-003**: Dịch vụ chạy thật trả `/health` đúng và trích xuất được một CV hư cấu.

## Assumptions

- Backend chỉ đọc trường `data` của `/api/v1/extract-cv`; không có client nào đọc `prompt_version`.
- Hugging Face được upload thêm `model-finetune-q4_k_m.gguf` (cùng sha256 với v8). Các file cũ trên Hugging Face giữ lại.
