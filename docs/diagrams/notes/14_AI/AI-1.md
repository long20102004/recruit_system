# AI-1: Tổng quan ba mô-đun AI và cách tích hợp với backend

## Các bước suy ra biểu đồ

- **Bước 1:** Xác định các dịch vụ backend đóng vai trò điều phối gọi AI từ `docker-compose.yml` và mã nguồn Java: `recruitment-service` (chứa `CvExtractionModule`, `CvMatchSync`, `CvMatchMatching`) và `interview-service` (chứa `AiScoringClient`).
- **Bước 2:** Xác định ba dịch vụ AI FastAPI độc lập cùng mô hình lõi của từng dịch vụ: `cv-extraction-ai` (`Qwen3-1.7B` GGUF Q4_K_M qua `llama.cpp` + KG), `cvmatch-ai` (`BAAI/bge-m3` + BM25 + Template Explain) và `interview-ai` (`bert-base-multilingual-cased` + Ridge calibration).
- **Bước 3:** Xác định thành phần lưu trữ chuyên biệt `cvmatch-db` (PostgreSQL 16 + pgvector) phục vụ `cvmatch-ai` và các giao diện HTTP JSON kết nối giữa backend với từng dịch vụ AI.

Ta được biểu đồ tổng quan ba mô-đun AI và cách tích hợp với backend:

## Bảng truy vết phần tử

| Phần tử / Quan hệ | Nguồn |
|---|---|
| `recruitment-service` | `docker-compose.yml:176` |
| `interview-service` | `docker-compose.yml:235` |
| `cv-extraction-ai` | `ai-service/extraction/app/main.py:9` |
| `cvmatch-ai` | `ai-service/matching/service/src/cvmatch/api/app.py:100` |
| `interview-ai` | `ai-service/interview/service/src/api.py:35` |
| `cvmatch-db` | `docker-compose.yml:404` |
| `recruitment-service` → `cv-extraction-ai` | `backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java:55` |
| `recruitment-service` → `cvmatch-ai` | `backend/recruitment-service/src/main/java/recruit/demo/client/CvMatchApi.java:13` |
| `cvmatch-ai` → `cvmatch-db` | `docker-compose.yml:429` |
| `interview-service` → `interview-ai` | `backend/interview-service/src/main/java/recruit/demo/service/AiScoringClient.java:86` |
