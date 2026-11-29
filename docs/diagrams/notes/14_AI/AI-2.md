# AI-2: Quy trình trích xuất CV

## Các bước suy ra biểu đồ

- **Bước 1:** Chia 4 làn (partition) theo ranh giới xử lý trong mã nguồn: `CvExtractionModule` (đọc tệp PDF/DOCX và kiểm tra đầu ra), `AiJsonClient` (gửi HTTP JSON), `cv-extraction-ai (API & LLM)` (nhận request, sinh JSON bằng Qwen3 GGUF qua llama.cpp) và `cv-extraction-ai (Postprocess & KG)` (hậu kiểm grounding và làm giàu Knowledge Graph).
- **Bước 2:** Chuỗi hóa luồng chính từ `extractText()` → `callExtractionApi()` → `generate_cv_result()` → `extract_json()` → `postprocess()` → `enrich()` → `normalize_profile_with_kb()` → trả về `CandidateProfile`.
- **Bước 3:** Bổ sung đầy đủ các nhánh lỗi theo mã trạng thái HTTP thật trong code: `400` (tệp hỏng hoặc tham số rỗng), `422` (CV không có chữ đọc được), `502` (JSON lỗi/rỗng hoặc dịch vụ AI trả lỗi >= 400) và `503` (mô hình chưa sẵn sàng/bận hoặc mất kết nối).

Ta được biểu đồ hoạt động quy trình trích xuất CV:

## Bảng truy vết phần tử

| Phần tử / Luồng | Nguồn |
|---|---|
| `CvExtractionModule` | `backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java:13` |
| `AiJsonClient` | `backend/recruitment-service/src/main/java/recruit/demo/client/AiJsonClient.java:11` |
| `extractText()` & lỗi 400/422 | `backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java:29-52` |
| `callExtractionApi()` & lỗi 502 | `backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java:54-60` |
| `AiJsonClient.post()` & lỗi 502/503 | `backend/recruitment-service/src/main/java/recruit/demo/client/AiJsonClient.java:15-28` |
| `extract_cv()` & kiểm tra 400/502/503 | `ai-service/extraction/app/api/routes.py:64-226` |
| `generate_cv_result()` & `LoopGuard` / `salvage` | `ai-service/extraction/app/services/generator.py:38-113` |
| `postprocess()` (`ground_profile`) | `ai-service/extraction/app/postprocess/pipeline.py:48-57` |
| `enrich()` (Knowledge Graph) | `ai-service/extraction/app/kg/enrich.py:94` |
| `normalize_profile_with_kb()` | `ai-service/extraction/app/api/routes.py:160` |
