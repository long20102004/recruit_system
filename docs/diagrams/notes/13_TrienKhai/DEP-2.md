# DEP-2 — Triển khai dịch vụ AI trên máy GPU thuê theo giờ

**Bước 1.** Xác định hai nút triển khai chính từ `infra/gpu-remote/setup.sh`, `db-tunnel.sh` và `docs/GPU_REMOTE_HOSTING.md`: **Máy local** (điều phối triển khai, giữ `cvmatch-db` và chạy backend Java) và **Máy GPU thuê** (Ubuntu 24.04 + Docker + NVIDIA RTX 3090).

**Bước 2.** Chi tiết hóa các thành phần trên Máy local: `setup.sh` (đồng bộ `ai-service`, mô hình `model-v4-q4_k_m.gguf`, KB snapshot và dựng container qua SSH/rsync), `db-tunnel.sh` (duy trì reverse SSH tunnel), `cvmatch-db` (PostgreSQL 16 + pgvector tại `127.0.0.1:5433`) và các dịch vụ Java gọi API AI.

**Bước 3.** Chi tiết hóa các thành phần và volume trên Máy GPU thuê theo `infra/gpu-remote/docker-compose.remote.yml` và `docker-compose.gpu.yml`: 3 container AI (`interview-ai` cổng `42000`, `cv-extraction-ai` cổng `42001` với GGUF + FlashAttention + prompt-lookup, `cvmatch-ai` cổng `42003` với BGE-M3 + BERTScore), các volume cache HuggingFace/output/model/KB và điểm cuối `docker0:15433` của đường hầm SSH ngược.

Ta được sơ đồ triển khai dịch vụ AI trên máy GPU thuê theo giờ:

## Ghi chú sai lệch tài liệu – mã nguồn

- Trong `docs/reports/report_src/content_missing.py:104` ghi cổng public của 3 dịch vụ AI là `46000/46001/46003`, khác với giá trị mặc định trong `infra/gpu-remote/docker-compose.remote.yml:12,19,29` và `infra/gpu-remote/setup.sh:11` (`42000/42001/42003`). Spec dùng cổng theo mã nguồn.

## Bảng truy vết phần tử

| Khóa (Key) | Loại | Tên phần tử | Nguồn truy vết |
|---|---|---|---|
| `LocalMachine` | `node` | Máy local (Điều phối & Lưu trữ DB) | `docs/GPU_REMOTE_HOSTING.md:4` |
| `SetupScript` | `component` | setup.sh | `infra/gpu-remote/setup.sh:1` |
| `DbTunnelScript` | `component` | db-tunnel.sh | `infra/gpu-remote/db-tunnel.sh:33` |
| `LocalCvmatchDb` | `database` | cvmatch-db (PostgreSQL 16 + pgvector) | `docker-compose.yml:412` |
| `LocalJavaBackends` | `component` | recruitment-service & interview-service | `docs/GPU_REMOTE_HOSTING.md:78` |
| `GpuMachine` | `node` | Máy GPU thuê (Ubuntu 24.04 + Docker + RTX 3090) | `docs/GPU_REMOTE_HOSTING.md:34` |
| `InterviewAiGpu` | `component` | interview-ai | `infra/gpu-remote/docker-compose.remote.yml:5` |
| `CvExtractionAiGpu` | `component` | cv-extraction-ai | `infra/gpu-remote/docker-compose.remote.yml:13` |
| `CvMatchAiGpu` | `component` | cvmatch-ai | `infra/gpu-remote/docker-compose.remote.yml:20` |
| `Docker0Tunnel` | `component` | Reverse SSH Tunnel (docker0:15433) | `infra/gpu-remote/docker-compose.remote.yml:27` |
| `GgufModelVol` | `node` | Volume: models/cv-extraction | `docker-compose.yml:398` |
| `KbSnapshotVol` | `node` | Volume: kb-builder/out/snapshot | `docker-compose.yml:441` |
| `HfCacheInterviewVol` | `node` | Volume: /root/data/interview-huggingface & output | `infra/gpu-remote/setup.sh:165` |
| `HfCacheCvmatchVol` | `node` | Volume: /root/data/cvmatch-huggingface | `infra/gpu-remote/setup.sh:165` |
