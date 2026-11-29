# DEP-1 — Sơ đồ triển khai hệ thống

**Bước 1.** Xác định các nút triển khai (deployment node) từ `docker-compose.yml`, `infra/gpu-remote/` và `docs/GPU_REMOTE_HOSTING.md`: **Máy người dùng** (trình duyệt web), **Máy chủ ứng dụng** (chạy Docker Compose), **Máy GPU thuê** (Ubuntu 24.04 + Docker + NVIDIA RTX 3090), **Cloudflare R2** và **SMTP Server**.

**Bước 2.** Phân bổ các container vào nút triển khai tương ứng: Máy chủ ứng dụng chứa `Frontend React`, `api-gateway`, 4 dịch vụ Java (`identity-service`, `recruitment-service`, `interview-service`, `notification-service`), 4 CSDL MySQL, `cvmatch-db` (PostgreSQL 16 + pgvector), `redis:7`, `rabbitmq:4-management` và `gotenberg:8`. Máy GPU thuê chỉ chứa 3 dịch vụ AI (`interview-ai`, `cv-extraction-ai`, `cvmatch-ai`).

**Bước 3.** Xác định các kênh kết nối liên nút: trình duyệt kết nối `Frontend React` và `api-gateway` qua HTTPS/SSE; `recruitment-service` và `interview-service` gọi 3 dịch vụ AI qua cổng public (`42000`, `42001`, `42003`); `cvmatch-ai` truy cập `cvmatch-db` qua đường hầm SSH ngược (`db-tunnel.sh`, `docker0:15433 -> 127.0.0.1:5433`); `recruitment-service` kết nối Cloudflare R2 qua S3 API; `identity-service` và `notification-service` gửi email qua SMTP.

Ta được sơ đồ triển khai hệ thống:

## Ghi chú sai lệch tài liệu – mã nguồn

- Trong `docs/reports/report_src/content_missing.py:100` ghi cổng public của dịch vụ AI trên máy GPU là `460xx`, tuy nhiên mã nguồn thực tế (`infra/gpu-remote/docker-compose.remote.yml:12,19,29`, `infra/gpu-remote/setup.sh:11`, `docs/GPU_REMOTE_HOSTING.md:44`) dùng dải cổng mặc định `42000`, `42001`, `42003`. Spec sử dụng đúng cổng theo mã nguồn.

## Bảng truy vết phần tử

| Khóa (Key) | Loại | Tên phần tử | Nguồn truy vết |
|---|---|---|---|
| `UserDevice` | `node` | Máy người dùng | `frontend/src/App.tsx:22` |
| `WebBrowser` | `component` | Trình duyệt web | `frontend/package.json:14` |
| `AppServer` | `node` | Máy chủ ứng dụng (Docker Compose) | `docker-compose.yml:1` |
| `FrontendSpa` | `component` | Frontend React (Vite) | `frontend/vite.config.ts:9` |
| `GatewayContainer` | `component` | api-gateway | `docker-compose.yml:328` |
| `IdentityContainer` | `component` | identity-service | `docker-compose.yml:129` |
| `RecruitmentContainer` | `component` | recruitment-service | `docker-compose.yml:176` |
| `InterviewContainer` | `component` | interview-service | `docker-compose.yml:235` |
| `NotificationContainer` | `component` | notification-service | `docker-compose.yml:276` |
| `IdentityDbContainer` | `database` | identity-db (MySQL 8.4) | `docker-compose.yml:22` |
| `RecruitmentDbContainer` | `database` | recruitment-db (MySQL 8.4) | `docker-compose.yml:40` |
| `InterviewDbContainer` | `database` | interview-db (MySQL 8.4) | `docker-compose.yml:58` |
| `NotificationDbContainer` | `database` | notification-db (MySQL 8.4) | `docker-compose.yml:111` |
| `CvmatchDbContainer` | `database` | cvmatch-db (PostgreSQL 16 + pgvector) | `docker-compose.yml:404` |
| `RedisContainer` | `database` | redis:7 | `docker-compose.yml:77` |
| `RabbitmqContainer` | `component` | rabbitmq:4-management | `docker-compose.yml:95` |
| `GotenbergContainer` | `component` | gotenberg:8 | `docker-compose.yml:457` |
| `GpuServer` | `node` | Máy GPU thuê (Docker + NVIDIA RTX 3090) | `docs/GPU_REMOTE_HOSTING.md:8` |
| `InterviewAiContainer` | `component` | interview-ai | `infra/gpu-remote/docker-compose.remote.yml:5` |
| `CvExtractionAiContainer` | `component` | cv-extraction-ai | `infra/gpu-remote/docker-compose.remote.yml:13` |
| `CvMatchAiContainer` | `component` | cvmatch-ai | `infra/gpu-remote/docker-compose.remote.yml:20` |
| `CloudflareR2Node` | `node` | Cloudflare R2 | `backend/recruitment-service/src/main/resources/application.yml:91` |
| `SmtpNode` | `node` | SMTP Server | `docker-compose.yml:89` |
