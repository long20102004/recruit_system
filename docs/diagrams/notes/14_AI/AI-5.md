# AI-5: Quy trình chấm một câu trả lời phỏng vấn

## Các bước suy ra biểu đồ

- **Bước 1:** Chia 4 làn (partition) theo kiến trúc gọi dịch vụ: `AiScoringClient` (kiểm tra đầu vào và gọi HTTP), `interview-ai (api.py)` (điểm vào `POST /v1/interview/evaluate`), `scoring.py & features.py` (tính BERTScore/lexical và hiệu chỉnh Ridge) và `rubric.py & coverage.py` (đánh giá độ phủ barem và kiểm tra ngộ nhận).
- **Bước 2:** Biểu diễn nhánh chọn chế độ chấm: `mode == "bertscore"` (`bertscore_prf` với `bert-base-multilingual-cased`) hoặc `mode == "fast"` (`lexical_prf` theo token overlap), sau đó tạo vector đặc trưng qua `build_feature_row()`.
- **Bước 3:** Biểu diễn kiểm tra barem qua `evaluate_rubric()` (`has_conflict()` phát hiện ngộ nhận, `keyword_only()` chặn nhồi từ khoá), hiệu chỉnh điểm bằng `predict_score()` (Ridge regression), trộn điểm `combine_model_and_rubric()` và tổng hợp `predicted_score`, `covered_points`, `missing_points`, `comment`.

Ta được biểu đồ hoạt động quy trình chấm một câu trả lời phỏng vấn:

## Bảng truy vết phần tử

| Phần tử / Luồng | Nguồn |
|---|---|
| `AiScoringClient.evaluate()` | `backend/interview-service/src/main/java/recruit/demo/service/AiScoringClient.java:38-118` |
| `api.evaluate()` (`POST /v1/interview/evaluate`) | `ai-service/interview/service/src/api.py:206-250` |
| `evaluate_question()` & `load_calibration()` | `ai-service/interview/service/src/scoring.py:62-97` |
| `lexical_prf()`, `bertscore_prf()`, `build_feature_row()` | `ai-service/interview/service/src/features.py:17-62` |
| `evaluate_rubric()` & `has_conflict()` / `keyword_only()` | `ai-service/interview/service/src/rubric.py:28-74`, `ai-service/interview/service/src/coverage.py:14-37` |
| `predict_score()`, `combine_model_and_rubric()`, `build_comment()` | `ai-service/interview/service/src/scoring.py:30-59` |
