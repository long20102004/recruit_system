# Dựng 3 service AI trên máy GPU thuê theo giờ (ckey.vn, không có Docker)

Tài liệu này ghi lại các bước đã chạy thành công ngày 2026-12-05 trên hai máy:
- RTX 3090: compute capability 8.6.
- RTX 5060 Ti 16 GB: Blackwell, compute capability 12.0, ổ 20 GB.

Máy thuê là một **container**: không có Docker, không có systemd, tiến trình do s6 quản lý (chạy sshd và ttyd). Vì vậy cả 3 service chạy trực tiếp bằng venv (uv + Python 3.11). Caddy đứng trước, kiểm tra token rồi mới chuyển tiếp request.

Mọi script cần dùng đều chép nguyên văn ở cuối file (Phụ lục A–C), nên máy bị xoá cũng không mất gì.

```
Laptop (FE + BE chạy local, cvmatch-db :5433)
   │  HTTP  http://<IP>:<TTYD_PORT>/{interview,extraction,cvmatch}/...  + X-Service-Token
   ▼
Máy GPU: Caddy :7681 (cổng ttyd được public)
   ├─ /interview/*  → 127.0.0.1:8000  interview-ai   (BERTScore, torch cuda)
   ├─ /extraction/* → 127.0.0.1:8001  cv-extraction  (llama.cpp GGUF v7aug2)
   └─ /cvmatch/*    → 127.0.0.1:8003  cvmatch-ai     (BGE-M3, torch cuda)
                         └─ Postgres qua ssh -R 127.0.0.1:15433 → laptop 127.0.0.1:5433
```

---

## 0. Thông tin cần ghi lại khi thuê

| Mục | Ví dụ (máy 5060 Ti) | Ghi chú |
|---|---|---|
| SSH | `ssh root@171.235.163.188 -p 10907` | |
| Cổng TTYD public | `10912` | Cổng này map vào cổng **7681** của container. Caddy sẽ chiếm cổng 7681. |
| GPU | RTX 5060 Ti, 15.9 GB | |
| Ổ đĩa | 20 GB | Đủ dùng, sau khi dựng xong còn khoảng 4.7 GB trống |

Trong các lệnh dưới đây, đặt biến trên laptop:

```bash
H=root@171.235.163.188; P=10907; TTYD=10912
cd ~/Documents/Projects/PTIT\ Projects/recruit_system
```

**Cấu hình nên thuê:** 1 GPU ≥ 12 GB VRAM (cả 3 service dùng khoảng 5–6 GB) và ổ ≥ 20 GB. Băng thông bộ nhớ của GPU quyết định tốc độ sinh token: RTX 3090/4090 nhanh hơn 5060 Ti.

## 1. SSH key (chỉ dùng mật khẩu lần đầu)

```bash
ssh-copy-id -i ~/.ssh/id_ed25519.pub -p $P $H
ssh -p $P $H 'nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader; nvidia-smi | grep -o "CUDA Version: [0-9.]*"; df -h / | tail -1; ls /usr/local | grep cuda'
```

Từ `compute_cap` suy ra hai giá trị dùng ở bước 2 và 6:

| compute_cap | GPU | `CUDA_ARCH` | Gói CUDA toolkit |
|---|---|---|---|
| 8.6 | RTX 3090 / A-series Ampere | `86` | 12-4 hoặc 12-8 |
| 8.9 | RTX 4090 / L4 | `89` | 12-4 hoặc 12-8 |
| 12.0 | RTX 50xx (Blackwell) | `120` | **bắt buộc 12-8** (bản 12.4 không biên dịch được sm_120) |

Driver phải hỗ trợ CUDA ≥ 12.8: `nvidia-smi` cần báo `CUDA Version` từ 12.8 trở lên.

## 2. Gói hệ thống

```bash
ssh -p $P $H 'export DEBIAN_FRONTEND=noninteractive; apt-get update -qq && apt-get install -y -qq --no-install-recommends \
  rsync build-essential cmake iproute2 postgresql-client \
  cuda-nvcc-12-8 libcublas-dev-12-8 cuda-cudart-dev-12-8 cuda-nvml-dev-12-8 >/root/apt.log 2>&1; echo APT=$?; apt-get clean; \
  /usr/local/cuda-12.8/bin/nvcc --version | tail -1; df -h / | tail -1'
```

- Image của ckey đã có sẵn repo apt của NVIDIA.
- `cuda-nvml-dev` là bắt buộc; thiếu gói này thì build llama.cpp lỗi `nvml.h: No such file`.
- Phải chạy xong bước này rồi mới rsync. Nếu chạy song song, apt đang giữ lock nên `rsync` chưa được cài.

## 3. uv và Python 3.11

Bộ lọc an toàn chặn `curl | sh`, nên tải bản release của uv về rồi giải nén:

```bash
ssh -p $P $H 'mkdir -p /root/.local/bin && cd /tmp && curl -fsSL -o uv.tgz https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz \
 && tar xzf uv.tgz && cp uv-x86_64-unknown-linux-gnu/uv uv-x86_64-unknown-linux-gnu/uvx /root/.local/bin/ && rm -rf uv.tgz uv-x86_64-unknown-linux-gnu \
 && /root/.local/bin/uv --version && /root/.local/bin/uv python install 3.11 2>&1 | tail -1'
```

## 4. Đẩy code (chỉ thư mục `ai-service/`, không đẩy dữ liệu train)

```bash
ssh -p $P $H 'mkdir -p /root/recruit_system/ai-service/models/cv-extraction'
rsync -az --delete -e "ssh -p $P" --exclude .venv --exclude __pycache__ --exclude .pytest_cache --exclude 'checkpoint-*' \
  --exclude extraction/data --exclude extraction/training --exclude extraction/merged_model --exclude '*.docx' \
  --exclude notebooks --exclude models/cv-extraction \
  ai-service/ $H:/root/recruit_system/ai-service/ && echo CODE_OK
```

Lệnh này đẩy theo cả model BERT fine-tune của interview (`ai-service/interview/service/output/bert_finetuned_self/model`) và KB snapshot của cvmatch (`ai-service/matching/kb-builder/out/snapshot`).

## 5. Model GGUF tải từ Hugging Face (nhanh hơn đẩy từ laptop)

Token đọc HF nằm ở `~/.config/hirelens/hf-read.env`. Token chỉ đi qua stdin của SSH, không ghi xuống đĩa máy GPU. File được kiểm tra SHA trước khi đổi tên.

```bash
T=$(sed -n 's/^HF_READ_TOKEN=//p' ~/.config/hirelens/hf-read.env | tail -1)
D=/root/recruit_system/ai-service/models/cv-extraction; N=model-v7aug2-q4_k_m.gguf
SHA=3b1de06e868fd8a22f54d99ac6b70c46ef0a9f29341a07407ecf9c5233b19ca3
printf 'Authorization: Bearer %s\n' "$T" | ssh -p $P $H "cd $D && curl -fL --retry 3 -sS -H @- -o $N.part \
  https://huggingface.co/hocnguyen1102/hirelens-cv-extraction/resolve/main/$N \
  && echo '$SHA  $N.part' | sha256sum -c --status && chmod 644 $N.part && mv -f $N.part $N && echo SHA_OK && ls -la $D"
```

Nếu HF lỗi, đẩy từ laptop thay thế:

```bash
rsync -az --partial --chmod=F644 -e "ssh -p $P" ai-service/extraction/merged_model/model-v7aug2-q4_k_m.gguf $H:$D/
```

Bảng SHA của các model khác nằm trong [hf-model.sh](hf-model.sh).

## 6. Build 3 venv (chạy nền, khoảng 10–20 phút)

Chép nội dung Phụ lục A vào `/tmp/build-venvs.sh` trên laptop. Sửa `CUDA_ARCH` theo bảng ở bước 1, rồi chạy:

```bash
scp -q -P $P /tmp/build-venvs.sh $H:/root/build-venvs.sh
ssh -p $P $H 'chmod +x /root/build-venvs.sh; nohup /root/build-venvs.sh >/dev/null 2>&1 & echo started'
# theo dõi:
ssh -p $P $H 'tail -1 /root/build-extraction.log /root/build-torch.log'
# xong khi thấy EXTRACTION_OK, MATCHING_OK, INTERVIEW_OK. Dọn cache để lấy lại dung lượng:
ssh -p $P $H '/root/.local/bin/uv cache clean >/dev/null 2>&1; rm -rf /root/.cache/pip; df -h / | tail -1'
```

## 7. `.env` trên máy GPU (chỉ những biến cần thiết)

```bash
{ grep -E '^(SERVICE_TOKEN|CVMATCH_HMAC_KEY|CVMATCH_DB_PASSWORD|INTERVIEW_[A-Z_]+)=' .env; echo CV_MODEL_VERSION=v7aug2; } \
  | ssh -p $P $H 'cat > /root/recruit_system/.env && chmod 600 /root/recruit_system/.env && wc -l < /root/recruit_system/.env'
```

## 8. Caddy, ai-services.sh, Caddyfile

Chép Phụ lục B vào `/tmp/ai-services.sh` và Phụ lục C vào `/tmp/Caddyfile` trên laptop, rồi chạy:

```bash
scp -q -P $P /tmp/ai-services.sh /tmp/Caddyfile $H:/root/
ssh -p $P $H 'chmod +x /root/ai-services.sh; cd /tmp && curl -fsSL -o caddy.tgz https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz \
  && tar xzf caddy.tgz caddy && mv caddy /usr/local/bin/ && rm caddy.tgz && caddy version | cut -c1-8'
```

## 9. Tunnel DB cho cvmatch (giữ chạy trên laptop suốt phiên)

cvmatch-ai dùng Postgres `cvmatch-db` đang chạy trên laptop (cổng 5433). Mở reverse tunnel trong một terminal riêng, hoặc dùng [db-tunnel.sh](db-tunnel.sh):

```bash
docker ps --format '{{.Names}} {{.Status}}' | grep cvmatch-db     # phải đang chạy
ssh -N -p $P -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -o ExitOnForwardFailure=yes \
    -R 127.0.0.1:15433:127.0.0.1:5433 $H
```

Tunnel bị rớt thì cvmatch báo lỗi DB. Khi đó mở lại tunnel, không cần khởi động lại service.

## 10. Khởi động

```bash
# kiểm tra DB đi qua tunnel được, rồi bật interview và matching
ssh -p $P $H 'for i in $(seq 1 10); do PGPASSWORD=$(sed -n "s/^CVMATCH_DB_PASSWORD=//p" /root/recruit_system/.env) \
  psql -h 127.0.0.1 -p 15433 -U cvmatch -d cvmatch -tAc "select 1" 2>/dev/null && break; sleep 2; done; \
  /root/ai-services.sh start-one interview; /root/ai-services.sh start-one matching; /root/ai-services.sh start-one extraction'

# tắt ttyd để nhường cổng 7681 cho Caddy, rồi chạy Caddy
ssh -p $P $H 'PATH=/command:$PATH; s6-svc -d /run/service/ttyd; sleep 2; set -a; . /root/recruit_system/.env; set +a; \
  caddy validate --config /root/Caddyfile --adapter caddyfile 2>&1 | tail -1; \
  nohup caddy run --config /root/Caddyfile --adapter caddyfile > /root/logs/caddy.log 2>&1 & echo $! > /root/logs/caddy.pid'
```

Sau khi tắt ttyd, terminal web của ckey không dùng được nữa; vẫn vào máy bằng SSH. Muốn bật lại ttyd: `kill $(cat /root/logs/caddy.pid); s6-svc -u /run/service/ttyd`.

Model tải lần đầu mất 1–3 phút. Riêng interview và cvmatch tải BERT và BGE-M3 từ HF ở lần chạy đầu.

## 11. Kiểm tra

```bash
TOK=$(sed -n 's/^SERVICE_TOKEN=//p' .env | tail -1); B=http://${H#root@}:$TTYD
for s in interview extraction cvmatch; do echo "$s: $(curl -s -m 15 -H "X-Service-Token: $TOK" $B/$s/health | cut -c1-120)"; done
curl -s -o /dev/null -w 'không token: %{http_code}\n' $B/extraction/health     # phải là 401
ssh -p $P $H '/root/ai-services.sh status; nvidia-smi --query-gpu=memory.used --format=csv,noheader; grep -m1 -iE "offloaded" /root/logs/extraction.log'
```

- Kết quả đúng: cả 3 endpoint trả `ok`, không có token thì nhận 401.
- Log extraction phải có dòng `offloaded 29/29 layers to GPU`.

Log nằm ở `/root/logs/{interview,extraction,matching,caddy}.log`. Phân tích thời gian xử lý extraction bằng lệnh sau (cần `exlog.py`, nếu còn trong scratchpad):

```bash
ssh -p $P $H 'cat /root/logs/extraction.log' | python3 -I exlog.py
```

## 12. Trỏ backend local sang GPU

Trong `.env` (hoặc biến môi trường khi chạy BE local), đặt:

```
AI_URL=http://<IP>:<TTYD>/interview
CV_EXTRACTION_URL=http://<IP>:<TTYD>/extraction
CVMATCH_URL=http://<IP>:<TTYD>/cvmatch
SERVICE_TOKEN=<giống trên máy GPU>
```

- Backend tự gửi header `X-Service-Token` khi `app.ai.service-token` có giá trị: xem `AiJsonClient` và `AiScoringClient`.
- Mỗi lần thuê máy mới, IP và cổng TTYD thay đổi, nên phải sửa lại 3 URL rồi khởi động lại BE.

## 13. Hiệu năng đã đo (RTX 5060 Ti, v7aug2 Q4_K_M)

| CV (ký tự) | prompt-lookup=4 (mặc định) | tắt prompt-lookup |
|---|---|---|
| 2.294 | 1,98 s | 3,28 s |
| 3.296 | 3,67 s | 5,13 s |
| 5.190 | 4,64 s | 7,00 s |

- Khoảng 250 token/giây. GPU mới bận 43–64%, công suất điện khoảng 50/180 W.
- Điểm nghẽn là vòng lặp Python của llama-cpp-python, không phải GPU.
- Muốn A/B test thì chạy `PLT=0 /root/ai-services.sh start-one extraction` sau khi đã kill PID cũ.
- Mỗi lần service chỉ xử lý 1 CV, các request khác phải xếp hàng.

## 14. Trước khi trả máy (BẮT BUỘC: máy có secret và có thể có CV thật)

```bash
ssh -p $P $H '/root/ai-services.sh stop; kill $(cat /root/logs/caddy.pid) 2>/dev/null; \
  rm -rf /root/recruit_system /root/data /root/logs /root/bench /root/.cache/huggingface /root/*.sh /root/Caddyfile /root/*.log; df -h / | tail -1'
```

Sau đó đóng tunnel DB trên laptop và xoá dòng của host khỏi `~/.ssh/known_hosts`: `ssh-keygen -R "[IP]:PORT"`. Nếu đã gõ mật khẩu root vào chat hoặc tài liệu, coi như mật khẩu đó đã lộ.

## 15. Lỗi đã gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `rsync: command not found` | Rsync chạy trong lúc apt còn giữ lock | Chờ bước 2 xong rồi chạy lại |
| Build llama-cpp-python lỗi `nvml.h` | Thiếu header NVML | Cài `cuda-nvml-dev-12-8` |
| Build cho sm_120 thất bại hoặc model không chạy trên GPU | nvcc 12.4 không hỗ trợ Blackwell | Dùng CUDA 12.8 và `CMAKE_CUDA_ARCHITECTURES=120` |
| Extraction không tìm thấy `libcublas` lúc chạy | Thiếu đường dẫn thư viện CUDA | `LD_LIBRARY_PATH=/usr/local/cuda-12.8/lib64` (đã có trong ai-services.sh) |
| Gọi không có token vẫn nhận 200 | Caddy tự sắp xếp lại thứ tự directive | Bọc toàn bộ trong `route { }` (đã sửa trong Phụ lục C) |
| Caddy báo `address already in use :7681` | ttyd còn chạy | `s6-svc -d /run/service/ttyd` |
| `PROMPT_VERSION must be ...` | Bản code cũ không nhận `v7aug2` | Dùng code hiện tại (`config.py` đã ánh xạ v7aug/v7aug2 sang v7) |
| Có CV trả 502 với output rỗng | Model sinh ra rỗng (gặp 1/9 lần, CV khoảng 1.700 ký tự) | Thử lại request |
| SSH `No route to host` | Máy đã hết giờ thuê hoặc bị thu hồi | Thuê máy mới và làm lại từ bước 0 |

---

## Phụ lục A: `build-venvs.sh`

```bash
#!/bin/bash
# Venvs cho 3 service AI. torch dùng chung bản (2.14.0 cu130) cho interview và matching: uv hardlink từ một bản trong cache.
CUDA_ARCH=${CUDA_ARCH:-120}          # 86 = RTX 3090, 89 = RTX 4090, 120 = RTX 50xx
export PATH=/root/.local/bin:/usr/local/cuda-12.8/bin:$PATH CUDA_HOME=/usr/local/cuda-12.8
export UV_LINK_MODE=hardlink
A=/root/recruit_system/ai-service
TORCH="torch==2.14.0"
IDX=https://download.pytorch.org/whl/cu130

(
  set -ex
  cd $A/extraction
  uv venv -q -p 3.11 .venv
  CMAKE_ARGS="-DGGML_CUDA=on -DCMAKE_CUDA_ARCHITECTURES=$CUDA_ARCH -DCMAKE_CUDA_COMPILER=/usr/local/cuda-12.8/bin/nvcc" \
    uv pip install -p .venv/bin/python --no-cache llama-cpp-python
  uv pip install -p .venv/bin/python -r requirements.txt
  echo EXTRACTION_OK
) > /root/build-extraction.log 2>&1 &

(
  set -ex
  cd $A/matching/service
  uv venv -q -p 3.11 .venv
  uv pip install -p .venv/bin/python "$TORCH" --index-url $IDX
  uv pip install -p .venv/bin/python -r docker/requirements.lock.txt
  uv pip install -p .venv/bin/python --no-deps -e .
  echo MATCHING_OK
  cd $A/interview/service
  uv venv -q -p 3.11 .venv
  uv pip install -p .venv/bin/python "$TORCH" --index-url $IDX
  uv pip install -p .venv/bin/python -r requirements-interview.txt
  echo INTERVIEW_OK
) > /root/build-torch.log 2>&1 &

wait
df -h / | tail -1 >> /root/build-torch.log
```

## Phụ lục B: `ai-services.sh`

```bash
#!/bin/bash
# Bật/tắt 3 service AI trực tiếp trên máy GPU (container không có Docker).
#   interview-ai 8000, cv-extraction-ai 8001, cvmatch-ai 8003 (chỉ nghe 127.0.0.1; Caddy public ra ngoài).
#   DB của cvmatch đi qua reverse tunnel ở cổng 15433.
#   ./ai-services.sh start|stop|status|start-one <interview|extraction|matching>
A=/root/recruit_system/ai-service
LOG=/root/logs; mkdir -p $LOG /root/data/interview-output
set -a; . /root/recruit_system/.env; set +a
export PATH=/root/.local/bin:$PATH TOKENIZERS_PARALLELISM=false

start_interview() {
  cd $A/interview/service
  PATH=$PWD/.venv/bin:$PATH \
  HIRELENS_MODE=${INTERVIEW_SCORING_MODE:-bertscore} HIRELENS_DEVICE=cuda HIRELENS_THREADS=8 \
  HIRELENS_BATCH_SIZE=4 HIRELENS_BERT_MODEL=${INTERVIEW_BERT_MODEL:-bert-base-multilingual-cased} \
  HIRELENS_CRITERION_THRESHOLD=${INTERVIEW_CRITERION_THRESHOLD:-0.85} \
  HIRELENS_OUTPUT=/root/data/interview-output \
  HIRELENS_FINETUNE_DIR=$A/interview/service/output/bert_finetuned_self/model OMP_NUM_THREADS=8 \
    nohup python -m src.bootstrap > $LOG/interview.log 2>&1 &
  echo $! > $LOG/interview.pid
}

start_extraction() {
  cd $A/extraction
  V=${CV_MODEL_VERSION:-v7aug2}
  LD_LIBRARY_PATH=/usr/local/cuda-12.8/lib64:${LD_LIBRARY_PATH:-} MODEL_ENGINE=llama_cpp N_GPU_LAYERS=99 PROMPT_VERSION=$V \
  GGUF_MODEL_PATH=$A/models/cv-extraction/model-$V-q4_k_m.gguf KG_ENABLED=true \
  LLAMA_FLASH_ATTN=1 PROMPT_LOOKUP_TOKENS=${PLT:-4} \
    nohup .venv/bin/uvicorn main:app --host 127.0.0.1 --port 8001 > $LOG/extraction.log 2>&1 &
  echo $! > $LOG/extraction.pid
}

start_matching() {
  cd $A/matching/service
  CVMATCH_ENV=prod CVMATCH_DEVICE=cuda CVMATCH_KB_DIR=$A/matching/kb-builder/out/snapshot \
  CVMATCH_HOST=127.0.0.1 CVMATCH_PORT=8003 CVMATCH_SERVICE_TOKEN=$SERVICE_TOKEN \
  CVMATCH_DB_URL=postgresql://cvmatch:${CVMATCH_DB_PASSWORD:-cvmatch-local}@127.0.0.1:15433/cvmatch \
  OMP_NUM_THREADS=4 \
    nohup .venv/bin/cvmatch api prod > $LOG/matching.log 2>&1 &
  echo $! > $LOG/matching.pid
}

case ${1:-status} in
  start-one) start_$2; echo started $2 ;;
  start) start_interview; start_extraction; start_matching; echo started ;;
  stop) for s in interview extraction matching; do
          [ -f $LOG/$s.pid ] && pkill -P "$(cat $LOG/$s.pid)" 2>/dev/null; kill "$(cat $LOG/$s.pid)" 2>/dev/null; rm -f $LOG/$s.pid
        done; echo stopped ;;
  status) for p in 8000 8001 8003; do
            printf '%s ' $p; curl -s -m 5 http://127.0.0.1:$p/health || printf 'down'; echo
          done ;;
esac
```

## Phụ lục C: `Caddyfile`

```
{
	admin off
	auto_https off
}

# Cổng public là cổng 7681 của container (cổng TTYD mà ckey publish ra ngoài).
# Mọi request phải có Authorization: Bearer <SERVICE_TOKEN> hoặc X-Service-Token: <SERVICE_TOKEN>.
# route giữ nguyên thứ tự bên dưới (kiểm tra token trước); nếu không, Caddy tự sắp xếp lại directive.
:7681 {
	route {
		@unauth {
			not header Authorization "Bearer {$SERVICE_TOKEN}"
			not header X-Service-Token "{$SERVICE_TOKEN}"
		}
		respond @unauth "unauthorized" 401

		handle_path /interview/* {
			reverse_proxy 127.0.0.1:8000
		}
		handle_path /extraction/* {
			reverse_proxy 127.0.0.1:8001
		}
		handle_path /cvmatch/* {
			reverse_proxy 127.0.0.1:8003
		}
		respond "not found" 404
	}
}
```
