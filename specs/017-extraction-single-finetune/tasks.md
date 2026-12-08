# Tasks: 017-extraction-single-finetune

Mọi đường dẫn tính từ `ai-service/extraction/`, trừ khi ghi khác.

- [x] T001 Tạo `app/services/prompt.py` từ `prompt_v7.py`. Chuyển `prompt_v3.py` sang `training/legacy_prompt_v3.py`. Xóa cả hai file prompt cũ khỏi `app/`. Sửa import trong `training/` và `eval/` (`label_check`, `augment_v7*`, `train_v7`, `build_dataset_v3/v4/v5/v7` và các file khác dùng tới).
- [x] T002 `config.py`: bỏ `PROMPT_VERSION`, `DEFAULT_GGUF`, `DEFAULT_LORA`, `LORA_PATH`, `MODEL_ENGINE` và biến chỉ engine transformers dùng. `GGUF_MODEL_PATH` mặc định `./merged_model/model-finetune-q4_k_m.gguf`.
- [x] T003 `generator.py`: một prompt; bỏ nhánh transformers. `model_loader.py`: chỉ nạp GGUF, bỏ `resolve_versioned_gguf_path` và `_load_transformers`, giữ `ensure_gguf`.
- [x] T004 `model_fetch.py`: `KNOWN_SHA256` chỉ còn `finetune` và `base`. `routes.py` `/health`: bỏ `prompt_version` và nhánh transformers.
- [x] T005 `eval/run_models.py` và `eval/run_models_server.py`: `--prompt-version v4|v7` thay `generator.build_prompt` bằng `legacy_prompt_v3` hoặc `prompt` khi chạy. Không dùng biến môi trường `PROMPT_VERSION` nữa.
- [x] T006 `Dockerfile`, `Dockerfile.gpu`: bỏ `MODEL_ENGINE`. Xóa `serve_on_colab_gpu.ipynb`. README: mô tả một mô hình `finetune` và ghi thay đổi ở `/health`.
- [x] T007 Repo gốc:
  - `docker-compose.yml`: bỏ `PROMPT_VERSION` và `CV_MODEL_VERSION`; `GGUF_MODEL_PATH=/app/merged_model/model-finetune-q4_k_m.gguf`.
  - `infra/gpu-remote/setup.sh`, `hf-model.sh`, `NATIVE-GPU-SETUP.md`: dùng tên file mới; `hf-model.sh` thêm sha của `model-finetune`.
- [x] T008 Test: cập nhật hoặc xóa test về phiên bản và engine (`test_prompt_version`, `test_model_engine_env`, `test_model_fetch` và các test khác). Thêm test: dịch vụ bỏ qua biến phiên bản cũ; `/health` không còn `prompt_version`. Chạy `pytest tests`.
- [x] T009 (Claude làm) Đổi tên file local thành `model-finetune`. Xóa GGUF v4, v7aug, v7aug2 và `checkpoint-v4` ở máy local. Upload `model-finetune` lên Hugging Face. Sửa `.env` local. Chạy thử dịch vụ.
