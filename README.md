# HireLens

Hệ thống hỗ trợ tuyển dụng cho ngành CNTT, kết hợp 3 module AI:

- **Module 1 · Trích xuất CV:** ứng viên tải CV (PDF/DOCX), mô hình Qwen3-1.7B đã fine-tune trích xuất hồ sơ có cấu trúc (thông tin liên hệ, học vấn, kinh nghiệm, kỹ năng…), sau đó Knowledge Base/Knowledge Graph chuẩn hoá và suy ra kỹ năng liên quan.
- **Module 2 · Matching CV ↔ JD:** xếp hạng ứng viên theo tin tuyển dụng và gợi ý việc làm phù hợp cho ứng viên (bge-m3 + pgvector + KB kỹ năng).
- **Module 3 · Luyện phỏng vấn:** ứng viên trả lời câu hỏi, hệ thống chấm điểm theo barem (BERTScore + hiệu chỉnh) và chỉ ra ý đạt, ý thiếu.

Hệ thống có 3 vai trò: **ứng viên**, **nhà tuyển dụng** và **quản trị viên**.

---

## Mục lục

1. [Ảnh demo](#1-ảnh-demo)
2. [Kiến trúc](#2-kiến-trúc)
3. [Cấu trúc thư mục](#3-cấu-trúc-thư-mục)
4. [Yêu cầu](#4-yêu-cầu)
5. [Chạy nhanh bằng Docker (một lệnh)](#5-chạy-nhanh-bằng-docker-một-lệnh)
6. [Chạy AI trên Google Colab GPU](#6-chạy-ai-trên-google-colab-gpu)
7. [Chạy khi phát triển (backend, frontend trên máy)](#7-chạy-khi-phát-triển-backend-frontend-trên-máy)
8. [Kiểm tra hệ thống](#8-kiểm-tra-hệ-thống)
9. [Sự cố thường gặp](#9-sự-cố-thường-gặp)
10. [Tài liệu chi tiết](#10-tài-liệu-chi-tiết)

---

## 1. Ảnh demo

Ảnh chụp từ ứng dụng đang chạy với dữ liệu mẫu (không có dữ liệu cá nhân thật).

### Ứng viên

| | |
|---|---|
| ![Trang chủ ứng viên](docs/reports/figures/M-UI-01.png) **Trang chủ ứng viên** | ![Chi tiết việc làm và ứng tuyển](docs/reports/figures/M-UI-02.png) **Chi tiết việc làm và ứng tuyển** |
| ![Quản lý CV](docs/reports/figures/M-UI-03.png) **Quản lý CV** (tối đa 5 CV, chọn CV chính) | ![Tải CV và kiểm tra kết quả AI](docs/reports/figures/M-UI-04.png) **Tải CV, kiểm tra thông tin AI trích xuất** (Module 1) |
| ![Tạo, sửa CV theo mẫu](docs/reports/figures/M-UI-05.png) **Tạo, sửa CV theo mẫu** | ![Việc làm phù hợp với CV](docs/reports/figures/M-UI-06.png) **Việc làm phù hợp với CV** (Module 2) |
| ![Luyện phỏng vấn](docs/reports/figures/M-UI-07.png) **Luyện phỏng vấn và kết quả chấm** (Module 3) | ![Trung tâm thông báo](docs/reports/figures/M-UI-08.png) **Trung tâm thông báo** |

### Nhà tuyển dụng

| | |
|---|---|
| ![Quản lý đơn ứng tuyển](docs/reports/figures/M-UI-09.png) **Quản lý đơn ứng tuyển** | ![Xếp hạng ứng viên theo JD](docs/reports/figures/M-UI-10.png) **Xếp hạng ứng viên theo JD** (Module 2) |
| ![Quản lý tin tuyển dụng](docs/reports/figures/M-UI-11.png) **Quản lý tin tuyển dụng** | |

### Quản trị viên và giao diện điện thoại

| | | |
|---|---|---|
| ![Duyệt công ty](docs/reports/figures/M-UI-12.png) **Duyệt công ty** | ![Quản lý mẫu CV](docs/reports/figures/M-UI-13.png) **Quản lý mẫu CV** | ![Phân quyền](docs/reports/figures/M-UI-14.png) **Phân quyền** |

<p align="center"><img src="docs/reports/figures/M-UI-15.png" width="260" alt="Giao diện trên điện thoại"><br><b>Giao diện trên điện thoại</b></p>

---

## 2. Kiến trúc

```mermaid
flowchart LR
    FE["Frontend React<br/>(nginx) :5173"] -->|/api| GW["API Gateway :8080"]
    GW --> ID["Identity :8081<br/>tài khoản, JWT, phân quyền"]
    GW --> RC["Recruitment :8082<br/>CV, việc làm, ứng tuyển"]
    GW --> IV["Interview :8083<br/>phiên phỏng vấn"]
    GW --> NT["Notification :8084<br/>thông báo, email"]
    ID --> IDDB[(MySQL :3307)]
    RC --> RCDB[(MySQL :3308)]
    IV --> IVDB[(MySQL :3309)]
    NT --> NTDB[(MySQL :3310)]
    RC -->|text CV| M1["M1 · Trích xuất CV :8001<br/>Qwen3-1.7B finetune, llama.cpp"]
    RC -->|CV / JD| M2["M2 · Matching :8003<br/>bge-m3"]
    M2 --> M2DB[(Postgres pgvector :5433)]
    IV -->|câu trả lời| M3["M3 · Chấm phỏng vấn :8000"]
    RC -->|file CV, ảnh| R2[(Cloudflare R2)]
    RC -->|mẫu Word → PDF| GT[Gotenberg :3100]
    ID & RC & IV -->|sự kiện| MQ[RabbitMQ :5672] --> NT
    NT -->|SMTP| MP[Mailpit :8025]
    ID & RC & IV --> RD[(Redis :6380)]
```

| Thành phần | Thư mục | Cổng | Vai trò |
|---|---|---|---|
| Frontend (React, Vite, nginx) | `frontend/` | 5173 | Giao diện 3 vai trò; `/api` chuyển tới gateway |
| API Gateway (Spring Cloud Gateway) | `backend/api-gateway/` | 8080 | Định tuyến `/api/*` tới các service |
| Identity Service | `backend/identity-service/` | 8081 | Tài khoản, JWT, đăng nhập Google, RBAC |
| Recruitment Service | `backend/recruitment-service/` | 8082 | CV, việc làm, công ty, ứng tuyển; gọi M1, M2 |
| Interview Service | `backend/interview-service/` | 8083 | Phiên phỏng vấn; gọi M3 |
| Notification Service | `backend/notification-service/` | 8084 | Thông báo realtime và email (qua RabbitMQ) |
| **M1 · Trích xuất CV** | `ai-service/extraction/` | 8001 | Model `model-finetune` (GGUF Q4_K_M, ~1,1 GB), tự tải từ Hugging Face |
| **M2 · Matching CV ↔ JD** | `ai-service/matching/service/` | 8003 | bge-m3 + Postgres pgvector (5433) |
| **M3 · Chấm phỏng vấn** | `ai-service/interview/service/` | 8000 | BERTScore + hiệu chỉnh |
| Hạ tầng | – | 3307–3310, 6380, 5672/15672, 8025/1025, 3100 | 4 MySQL, Redis, RabbitMQ, Mailpit, Gotenberg |

Mọi cổng chỉ mở trên `127.0.0.1`. File CV và ảnh lưu trên **Cloudflare R2** (bucket private dùng link ký tạm).

---

## 3. Cấu trúc thư mục

```
recruit_system/
├── frontend/                 React + TypeScript + Vite (Dockerfile build ra nginx)
├── backend/                  Maven multi-module (Java 17, Spring Boot)
│   ├── common/               DTO, lỗi, bảo mật dùng chung
│   ├── api-gateway/  identity-service/  recruitment-service/
│   ├── interview-service/  notification-service/
│   └── scripts/              smoke test toàn hệ thống
├── ai-service/
│   ├── extraction/           M1: pipeline trích xuất, KB/KG, train và đánh giá
│   ├── matching/             M2: service matching, KB kỹ năng
│   └── interview/            M3: service chấm phỏng vấn
├── infra/colab/              Notebook chạy M1 + M3 trên Colab GPU
├── specs/                    Đặc tả từng tính năng (Spec Kit)
├── docs/                     Tài liệu, sơ đồ, báo cáo
├── docker-compose.yml        Toàn bộ hệ thống
└── docker-compose.gpu.yml    Bản GPU cho M1, M2 (tuỳ chọn)
```

---

## 4. Yêu cầu

| Công cụ | Phiên bản | Dùng cho |
|---|---|---|
| Docker Engine + Docker Compose v2 | mới | chạy toàn bộ hệ thống |
| Node.js + npm | 20+ | chỉ khi chạy frontend ngoài Docker |
| JDK | 17 trở lên | chỉ khi chạy backend ngoài Docker (JDK 25: thêm `-Dmaven.compiler.proc=full` khi build) |
| Python | 3.11+ | chỉ khi chạy AI ngoài Docker |

Cần thêm:

- **Tài khoản Cloudflare R2** (bắt buộc: Recruitment Service không khởi động nếu thiếu), xem [docs/R2_STORAGE.md](docs/R2_STORAGE.md).
- **Token đọc Hugging Face** của repo model M1 (`HF_READ_TOKEN`).
- Dung lượng trống **≥ 15 GB** (image Docker, model M1 ~1,1 GB, bge-m3 ~2,3 GB, model BERT của M3).

---

## 5. Chạy nhanh bằng Docker (một lệnh)

### 5.1. Tạo file `.env`

```bash
cp .env.microservices.example .env
```

Điền các giá trị bắt buộc trong `.env`:

| Biến | Ý nghĩa |
|---|---|
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_PRIVATE_BUCKET`, `R2_PUBLIC_BUCKET`, `R2_PUBLIC_BASE_URL` | Kho file Cloudflare R2 |
| `HF_READ_TOKEN` | Để M1 tự tải `model-finetune-q4_k_m.gguf` từ Hugging Face ở lần chạy đầu |
| `CVMATCH_HMAC_KEY` | Khoá HMAC của M2, tạo bằng `openssl rand -hex 32` |

Các biến còn lại (`DB_PASSWORD`, `JWT_SECRET`, `SERVICE_TOKEN`…) để mặc định khi chạy local; đổi trước khi triển khai thật. Không commit `.env`.

### 5.2. Chạy

```bash
docker compose up -d --build
docker compose ps        # chờ các service chuyển sang healthy
```

Lần đầu mất khoảng 10–20 phút: build image, M1 tải model (~1,1 GB), M2 tải bge-m3 (~2,3 GB), M3 tải BERT. Dữ liệu lưu trong Docker named volume nên vẫn còn sau `docker compose down`.

Có NVIDIA GPU: thêm `-f docker-compose.yml -f docker-compose.gpu.yml` (M1 build cho sm_75, GPU khác đặt `CV_CUDA_ARCH`; thiếu VRAM thì giảm `CV_N_GPU_LAYERS`). Không có GPU: M1 chạy CPU mất khoảng 30–60 giây mỗi CV, nên dùng Colab (mục 6).

### 5.3. Đăng nhập

Mở **http://localhost:5173**. Tài khoản có sẵn, mật khẩu `demo1234`:

| Vai trò | Email |
|---|---|
| Ứng viên | `candidate@hirelens.local` |
| Nhà tuyển dụng | `recruiter@hirelens.local` |
| Quản trị viên | `admin@hirelens.local` |

- Tài khoản mới phải xác thực email: mở hộp thư dev **http://localhost:8025** (Mailpit) và bấm link. Mail quên mật khẩu cũng vào đây.
- Đăng nhập Google: đặt `GOOGLE_CLIENT_ID` và `VITE_GOOGLE_CLIENT_ID`, xem [docs/GOOGLE_LOGIN.md](docs/GOOGLE_LOGIN.md).
- Giao diện RabbitMQ: http://localhost:15672 (`guest` / `guest`).

**Lần đầu chạy M2** (hoặc sau khi đổi `CVMATCH_HMAC_KEY`, đổi KB, mất volume): nạp CV/JD đang có sang M2:

```bash
source .env
curl -X POST -H "X-Service-Token: $SERVICE_TOKEN" "http://127.0.0.1:8082/internal/cvmatch/backfill?scope=all"
```

### 5.4. Dừng

```bash
docker compose down        # giữ dữ liệu
```

Không dùng `docker compose down -v` nếu không muốn xoá database.

---

## 6. Chạy AI trên Google Colab GPU

M1 (trích xuất CV) và M3 (chấm phỏng vấn) chạy trên GPU T4 miễn phí của Colab, nhanh hơn CPU khoảng 10 lần. M2 vẫn chạy trên máy.

1. Mở [infra/colab/hirelens_ai_colab.ipynb](infra/colab/hirelens_ai_colab.ipynb) trên Colab, chọn Runtime → **T4 GPU**.
2. Thêm 2 Colab Secret: `SERVICE_TOKEN` (giống `.env`) và `HF_READ_TOKEN`.
3. **Run all**. Ô cuối in ra 2 dòng `AI_URL=…/interview` và `CV_EXTRACTION_URL=…/extraction` (Cloudflare Quick Tunnel, URL đổi mỗi phiên).
4. Chép 2 dòng đó vào `.env` trên máy rồi chạy hệ thống mà không bật 2 container AI tương ứng:

   ```bash
   docker compose up -d --build --scale interview-ai=0 --scale cv-extraction-ai=0
   ```

Chi tiết và giới hạn của Colab: [infra/colab/README.md](infra/colab/README.md).

---

## 7. Chạy khi phát triển (backend, frontend trên máy)

### 7.1. Hạ tầng trong Docker

Chạy database, Redis, RabbitMQ, Mailpit, Gotenberg và M2 trong Docker:

```bash
docker compose up -d identity-db recruitment-db interview-db notification-db cvmatch-db redis rabbitmq mailpit gotenberg cvmatch-ai
```

Nếu cả hệ thống đang chạy trong Docker, dừng bản Docker của backend và frontend trước để trả lại cổng:

```bash
docker compose stop api-gateway identity-service recruitment-service interview-service notification-service frontend
```

M1 và M3: chạy trên Colab (mục 6, đặt `AI_URL` và `CV_EXTRACTION_URL` trong `.env`), thêm `interview-ai cv-extraction-ai` vào lệnh trên để chạy trong Docker, hoặc chạy trên máy (mục 7.4).

### 7.2. Backend Java

```bash
cd backend
./mvnw -q -DskipTests package          # JDK 25: thêm -Dmaven.compiler.proc=full
cd ..
# Chạy từ gốc repo để service đọc được file .env. Mỗi lệnh một terminal:
java -jar backend/identity-service/target/identity-service-0.0.1-SNAPSHOT.jar          # :8081
java -jar backend/recruitment-service/target/recruitment-service-0.0.1-SNAPSHOT.jar    # :8082
java -jar backend/interview-service/target/interview-service-0.0.1-SNAPSHOT.jar        # :8083
java -jar backend/notification-service/target/notification-service-0.0.1-SNAPSHOT.jar  # :8084
java -jar backend/api-gateway/target/api-gateway-0.0.1-SNAPSHOT.jar                    # :8080
```

- Cấu hình mặc định trỏ tới các cổng hạ tầng ở mục 7.1 (MySQL 3307–3310, Redis 6380, RabbitMQ 5672, Mailpit 1025, Gotenberg 3100, M2 `localhost:8003`), nên không cần đặt thêm biến.
- Các service đọc `.env` ở gốc repo qua `spring.config.import`; biến môi trường thật được ưu tiên hơn.
- Gateway chuyển tới `localhost:8081–8084`. Bảng định tuyến nằm trong `backend/api-gateway/src/main/resources/application.yml`; API có tiền tố mới phải thêm route ở đây.
- Test: `cd backend && ./mvnw test`.

### 7.3. Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxy /api -> http://localhost:8080
npm run build      # kiểm tra build (gồm tsc)
npm run lint
```

### 7.4. Các module AI trên máy

```bash
# M1 · Trích xuất CV (thiếu file GGUF thì tự tải từ Hugging Face nếu có HF_READ_TOKEN)
cd ai-service/extraction
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
GGUF_MODEL_PATH=../models/cv-extraction/model-finetune-q4_k_m.gguf \
  .venv/bin/python -m uvicorn main:app --port 8001
```

M2 và M3: xem [ai-service/matching/service/README.md](ai-service/matching/service/README.md) và [ai-service/interview/service/README.md](ai-service/interview/service/README.md).

---

## 8. Kiểm tra hệ thống

```bash
curl -s http://127.0.0.1:8081/health      # identity
curl -s http://127.0.0.1:8082/health      # recruitment
curl -s http://127.0.0.1:8083/health      # interview
curl -s http://127.0.0.1:8084/health      # notification
curl -s http://127.0.0.1:8001/health      # M1: "model": ".../model-finetune-q4_k_m.gguf"
curl -s http://127.0.0.1:8003/health      # M2
curl -s http://127.0.0.1:8000/health      # M3
```

Kiểm tra đầu cuối qua gateway (đăng nhập, tải CV, xác nhận hồ sơ, matching, xếp hạng):

```bash
python3 backend/scripts/smoke-stack.py                         # dùng CV có sẵn của ứng viên demo
python3 backend/scripts/smoke-stack.py --cv /abs/path/CV.pdf   # chạy cả M1 với một CV cụ thể
python3 backend/scripts/smoke-stack.py --no-matching           # khi chưa chạy M2
```

Gọi trực tiếp M1 với text CV:

```bash
curl -s -X POST http://127.0.0.1:8001/api/v1/extract-cv \
  -H 'Content-Type: application/json' \
  -d '{"cv_text":"NGUYEN VAN A\na@example.com\nSKILLS\nJava, Spring Boot"}'
```

---

## 9. Sự cố thường gặp

| Triệu chứng | Nguyên nhân / cách xử lý |
|---|---|
| `recruitment-service` không khởi động, log báo thiếu cấu hình R2 | Điền đủ các biến `R2_*` trong `.env` |
| `cv-extraction-ai` không healthy, log báo lỗi tải model | Thiếu hoặc sai `HF_READ_TOKEN` |
| Tải CV báo "AI chưa sẵn sàng" | M1 chưa nạp xong model (xem `/health` của :8001), hoặc URL Colab trong `.env` đã hết hạn |
| Mỗi CV mất hơn 1 phút | M1 đang chạy CPU: dùng `docker-compose.gpu.yml` hoặc Colab (mục 6) |
| M1 bản GPU lỗi `out of memory` | Đặt `CV_N_GPU_LAYERS` nhỏ hơn (ví dụ 20) rồi tạo lại container |
| `cvmatch-ai` dừng ngay khi khởi động | `CVMATCH_HMAC_KEY` trống |
| `cvmatch-ai` lâu chưa healthy | Lần đầu đang tải bge-m3 (~2,3 GB), chờ tối đa ~10 phút |
| Matching không thấy CV/JD cũ | Chạy lệnh backfill ở mục 5.3 |
| Gọi Colab bị 401 | `SERVICE_TOKEN` trong `.env` khác với Colab Secret |
| Cổng 8080, 3307… đã bị dùng | Dừng tiến trình đang giữ cổng (`ss -ltnp`), hoặc dừng bản Docker trùng (mục 7.1) |
| Build backend lỗi `cannot find symbol` (Lombok) | JDK 25: build kèm `-Dmaven.compiler.proc=full` |
| Mọi container lỗi `mount dev/mqueue` | Docker CLI đang trỏ sang engine khác: `docker context use default` |

---

## 10. Tài liệu chi tiết

| Chủ đề | Tài liệu |
|---|---|
| Backend: kiến trúc, API, xác thực giữa service | [backend/README.md](backend/README.md) |
| Phân quyền | [docs/RBAC.md](docs/RBAC.md) |
| Lưu trữ R2 | [docs/R2_STORAGE.md](docs/R2_STORAGE.md) |
| Kịch bản chạy thử toàn bộ luồng | [docs/KICH_BAN_CHAY_FULL_LUONG.md](docs/KICH_BAN_CHAY_FULL_LUONG.md) |
| Tổng quan các module AI | [ai-service/README.md](ai-service/README.md) |
| M1: pipeline trích xuất, KB/KG, đánh giá, train lại | [ai-service/extraction/README.md](ai-service/extraction/README.md) |
| M2: matching, KB kỹ năng | [ai-service/matching/service/README.md](ai-service/matching/service/README.md), [ai-service/matching/kb-builder/README.md](ai-service/matching/kb-builder/README.md) |
| M3: luồng phỏng vấn | [docs/Module3_Interview_Flow.md](docs/Module3_Interview_Flow.md) |
| Chạy AI trên Colab | [infra/colab/README.md](infra/colab/README.md) |
