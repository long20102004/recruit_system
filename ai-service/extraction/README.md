# AI Service — CV Extraction

Dịch vụ trích xuất CV dùng duy nhất mô hình **finetune Qwen3-1.7B**, lượng tử hóa
**GGUF Q4_K_M**, chạy bằng **llama.cpp**. Prompt duy nhất nằm tại
`app/services/prompt.py`. Serving không còn chọn phiên bản hay engine transformers.

## Cấu trúc

- `main.py`: entry point `uvicorn main:app`.
- `app/`: FastAPI, cấu hình, nạp GGUF, sinh JSON, continuation, hậu kiểm và KB/KG.
- `merged_model/model-finetune-q4_k_m.gguf`: mô hình mặc định (không kèm trong image).
- `training/`: công cụ tái lập huấn luyện, gồm `legacy_prompt_v3.py`.
- `eval/`: công cụ đánh giá ngoại tuyến và ablation.
- `kb/`: seed và công cụ xây dựng/nạp Knowledge Base.
- `Dockerfile`: serving CPU; `Dockerfile.gpu`: llama.cpp CUDA, build từ source.

## Chạy local

Python 3.10+ (image CPU dùng 3.11):

```bash
cd ai-service/extraction
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

Service tự nạp `.env` trong `ai-service/extraction/`, không phụ thuộc thư mục
chạy lệnh. Biến môi trường hệ điều hành ưu tiên hơn `.env`; khởi động lại sau
khi đổi cấu hình. Đường dẫn tương đối tính từ `ai-service/extraction/`.

Các biến cũ `PROMPT_VERSION`, `MODEL_ENGINE`, `CV_MODEL_VERSION`, `LORA_PATH`
được **bỏ qua**, kể cả giá trị không hợp lệ. Không dùng các biến này để chọn model.
Nếu `.env` cũ đặt `GGUF_MODEL_PATH`, phải cập nhật đường dẫn đó hoặc bỏ để dùng mặc định.

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `GGUF_MODEL_PATH` | `./merged_model/model-finetune-q4_k_m.gguf` | Đúng file GGUF cần nạp |
| `CONTEXT_TOKENS` | `12288` | Context; fallback sang `MAX_INPUT_TOKENS` nếu chưa đặt |
| `MAX_INPUT_TOKENS` | `12288` | Giá trị context dự phòng |
| `MAX_NEW_TOKENS` | `4096` | Ngân sách output |
| `N_GPU_LAYERS` | `99` | Offload toàn bộ lên GPU nếu binding hỗ trợ; `0` để CPU |
| `LLAMA_FLASH_ATTN` | `0` | Bật flash attention |
| `PROMPT_LOOKUP_TOKENS` | `0` | Prompt lookup decoding; dùng thêm bộ nhớ |
| `LOOP_MAX_STRING_CHARS` | `2000` | Chặn chuỗi output quá dài |
| `LOOP_MAX_REPEATS` | `3` | Chặn chuỗi lặp |
| `CONTINUATION_ENABLED` | `true` | Sinh nối tiếp khi thiếu phần cuối JSON |
| `QUEUE_WAIT_SECONDS` | `30` | Chờ lock trước khi báo bận |
| `POSTPROCESS_ENABLED` | `true` | Hậu kiểm grounding |
| `KG_ENABLED` | `true` | Bật tầng làm giàu KB/KG |
| `KB_SEED_DIR` | `./kb/seed` | Seed CSV offline |
| `KB_DSN` | unset | PostgreSQL KB |
| `NEO4J_URI` | unset | Neo4j; ưu tiên trước PostgreSQL/CSV |
| `NEO4J_USER` | `neo4j` | Tài khoản Neo4j |
| `NEO4J_PASSWORD` | unset | Mật khẩu Neo4j |
| `LOG_CV_CONTENT` | tắt | Chỉ bật để debug có kiểm soát; không dùng production |

### Tự tải mô hình

Nếu thiếu file, service tải **đúng tên** từ Hugging Face, không tự chọn GGUF khác
trong cùng thư mục và không fallback sang LoRA.

| Biến | Mặc định |
|---|---|
| `MODEL_AUTO_DOWNLOAD` | `true` (`0` để tắt) |
| `HF_MODEL_REPO` | `hocnguyen1102/hirelens-cv-extraction` |
| `HF_BASE_URL` | `https://huggingface.co` |
| `HF_READ_TOKEN` | rỗng; dùng token chỉ đọc nếu repo private |
| `GGUF_SHA256` | checksum ghim theo tên file; có thể ghi đè bằng giá trị tin cậy |

File khoảng 1,1 GB, tải vào `.part`, kiểm SHA256 rồi đổi tên atomically. Lỗi mạng
tạm thời được thử lại tối đa 3 lần. File có sẵn được dùng trực tiếp, không băm lại.
Chỉ ghim checksum cho `model-finetune-q4_k_m.gguf` và `model-base-q4_k_m.gguf`;
checksum finetune là `ab3cea6aaabdcf78cd2f9d3dec02f394de31881a88d872c073360a3ae825afb2`.
Tên khác cần `GGUF_SHA256`. Không đưa token vào Git hoặc log.

## Docker và GPU

Từ repo gốc:

```bash
docker compose up -d --build cv-extraction-ai
```

Compose dùng cổng host `127.0.0.1:8001`, mount
`ai-service/models/cv-extraction/` vào `/app/merged_model/`, nạp
`model-finetune-q4_k_m.gguf`. Đặt `HF_READ_TOKEN` trong `.env` gốc nếu cần tải.

`docker-compose.gpu.yml` dùng `Dockerfile.gpu`, build llama-cpp-python với
`GGML_CUDA=on`; chọn `CV_CUDA_ARCH` phù hợp GPU. Cài binding CUDA local:

```bash
CMAKE_ARGS="-DGGML_CUDA=on" .venv/bin/pip install --force-reinstall --no-cache-dir llama-cpp-python
```

Triển khai GPU thuê: `infra/gpu-remote/setup.sh`; máy không Docker:
`infra/gpu-remote/NATIVE-GPU-SETUP.md`.

## API

### `GET /health`

`503` nếu model chưa load. Khi sẵn sàng:

```json
{
  "status": "ok",
  "engine": "llama_cpp",
  "model": "/app/merged_model/model-finetune-q4_k_m.gguf",
  "context_tokens": 12288,
  "kb": null
}
```

**Thay đổi hợp đồng:** bỏ `prompt_version` khỏi `/health`. Không còn các trường
transformers `lora`, `device`. `kb` phản ánh nguồn và số lượng seed khi được nạp.

### `POST /api/v1/extract-cv`

Hợp đồng không đổi: request `{"cv_text":"Synthetic Name\nSkills: Python"}`,
response `{"data":{...}}`. Schema gồm `personal_info`, `objective`, `education`,
`experience`, `personal_projects`, `skills`, `certificates`, `honours`, `languages`.
Mọi response có `X-Request-ID`. `?include=kg` bật các trường làm giàu KG;
`?include=raw` thêm `raw_profile` trước chuẩn hóa KB. Mặc định ẩn các trường KG.

| Status | Khi nào |
|---|---|
| `400` | CV rỗng hoặc tham số `include` không hợp lệ |
| `413` | Prompt và output budget vượt context |
| `422` | Request sai schema |
| `500` | Lỗi nội bộ, không lộ nội dung CV/exception |
| `502` | Model trả JSON rỗng/không hợp lệ |
| `503` | Model chưa load hoặc `ModelBusyError` khi hết thời gian chờ |

Pipeline giữ nguyên: clean text → prompt → llama.cpp (lock, loop guard,
continuation) → parse JSON → postprocess grounding → chuẩn hóa KB → KG tùy chọn.
Log mặc định chỉ chứa số đếm và loại lỗi, không ghi CV.

## Training, eval và KB

Công cụ training/eval được giữ để tái lập thí nghiệm; dependencies riêng nằm trong
`requirements-train.txt`. Hai CLI `eval.run_models` và `eval.run_models_server`
vẫn nhận `--prompt-version v4|v7`: `v4` dùng `training.legacy_prompt_v3`, `v7` dùng
`app.services.prompt`. Việc chọn chỉ áp dụng trong eval, không qua biến môi trường.

KB ưu tiên Neo4j → PostgreSQL → CSV. Công cụ: `python -m kb.fetch_sources`,
`python -m kb.build_external`, `python -m kb.load --dsn "$KB_DSN"`,
`python -m kb.neo4j_load --help`. Nguồn/giấy phép: `kb/seed/SOURCES.md`.
`enrich` không gộp kỹ năng suy diễn vào `skills` gốc.

## Kiểm thử (không cần model thật)

```bash
cd ai-service/extraction
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
```

Tests dùng stub llama.cpp và CV hư cấu. Test tích hợp PostgreSQL chỉ chạy khi đặt
`KB_TEST_DSN` trỏ tới **DB test riêng**; chúng có thể truncate bảng, không dùng DB thật.
