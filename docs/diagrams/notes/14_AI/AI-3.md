# AI-3: Kiến trúc mô-đun đối sánh cvmatch

## Các bước suy ra biểu đồ

- **Bước 1:** Xác định điểm vào `cvmatch.api` (FastAPI + `Services`) điều phối các yêu cầu đồng bộ dữ liệu (Tầng 0) và đối sánh (Tầng 1–3).
- **Bước 2:** Tách Tầng 0 Tiền xử lý thành hai luồng song song: Luồng A (`CvIngestor`, các bước A1–A11) cho CV và Luồng B (`JdIngestor`, các bước B1–B8) cho tin tuyển dụng.
- **Bước 3:** Tách chuỗi xử lý đối sánh gồm Tầng 1 `Retrieve` (4 góc nhìn `dense`, `bm25`, `skill`, `resp` theo `retrieve.yaml` (retrieve-1.1)), Tầng 2 `Rerank` (`BertScorer` BGE-M3 L24 + `TokenCache` + các feature `A1`, `B4`, `B1`, `B2`, `C2`, `C3`, `C4` + cổng must-have theo `rr.yaml` (rr-1.3) và `bertscore.yaml`), Tầng 3 `Explain` (`ExplainService`, `TemplateExplainer`) và cơ sở dữ liệu `cvmatch-db` (PostgreSQL 16 + pgvector).

Ta được biểu đồ kiến trúc mô-đun đối sánh cvmatch:

## Bảng truy vết phần tử

| Phần tử / Quan hệ | Nguồn |
|---|---|
| `cvmatch.api` (`app.py`, `Services`) | `ai-service/matching/service/src/cvmatch/api/app.py:100` |
| `Luồng A: CvIngestor` | `ai-service/matching/service/src/cvmatch/api/services.py:156` |
| `Luồng B: JdIngestor` | `ai-service/matching/service/src/cvmatch/api/services.py:230` |
| `Tầng 1: Retrieve` (`retrieve.yaml` (retrieve-1.1)) | `ai-service/matching/service/src/cvmatch/retrieve/jd_to_cvs.py:183`, `ai-service/matching/service/config/retrieve.yaml:1` |
| `Tầng 2: Rerank` (`rr.yaml` (rr-1.3), `bertscore.yaml`) | `ai-service/matching/service/src/cvmatch/rerank/run.py:218`, `ai-service/matching/service/config/rr.yaml:1`, `ai-service/matching/service/config/bertscore.yaml:1` |
| `Tầng 3: Explain` (`ExplainService`) | `ai-service/matching/service/src/cvmatch/explain/service.py:79` |
| `cvmatch-db` (PostgreSQL + pgvector) | `docker-compose.yml:404` |
