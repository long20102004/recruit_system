# AI-6: Luồng xử lý đối sánh một CV với các JD đang mở

## Kịch bản tuần tự (V3)

1. Ứng viên mở **Việc phù hợp** hoặc bấm **Cập nhật theo CV**; `MatchingController` nhận `refreshMine()` và chuyển tiếp qua `MatchingServiceImpl` tới `CvMatchMatching.refreshForCandidate(candidate)`.
2. `CvMatchMatching.requireCv()` lấy `cv_id` của CV chính trong cvmatch từ `match_cv_link`; nếu chưa đồng bộ thì gọi `CvMatchSync.syncCandidate()` (`POST /cv`) trước. CV bị cvmatch từ chối → HTTP 422; chưa đồng bộ xong → HTTP 503.
3. `CvMatchMatching` gọi `POST /match/cv/{cv_id}` (N = 20) sang `cvmatch.api`.
4. `cvmatch.api` gọi `retrieve_for_cv()`: chỉ xét JD đang mở, chấm 4 góc nhìn (`dense`, `bm25`, `skill`, `resp`), hợp nhất min-max (RRF khi dưới 10 JD), lấy K = min(50, số JD đang mở), ghi `match_run` và `match_result` vào `cvmatch-db`.
5. `cvmatch.api` gọi `rerank(conn, req)`: đọc/ghi `bertscore_token_cache`, tính `BertScorer` (BGE-M3 L24), các feature `A1`, `B4`, `B1`, `B2`, `C2`, `C3`, `C4` (C2–C4 chỉ khi JD có yêu cầu tương ứng) và cổng must-have, ghi `rerank_run` và `rerank_result`.
6. `cvmatch.api` trả `MatchCvOut` (`run_id`, `items`); `CvMatchMatching.saveItems()` lưu vào `matching_results` (MySQL, `direction = cv_to_jd`), xoá kết quả của lần chạy trước và trả `List<MatchResponse>`.
7. Khi ứng viên mở giải thích (`explanation(matchId)`), `CvMatchMatching` gọi `GET /match/{run_id}/jd/{jd_id}/explain` → `ExplainService.explain()` đọc `FinalItem` từ `cvmatch-db`, sinh giải thích theo mẫu hướng ứng viên (không hiện điểm số), lưu `explanation_json` và trả về.

Ta được biểu đồ tuần tự đối sánh một CV với các JD đang mở:

## Bảng truy vết phần tử

| Phần tử / Thông điệp | Nguồn |
|---|---|
| `MatchingController.refreshMine()` | `backend/recruitment-service/src/main/java/recruit/demo/controller/MatchingController.java:30` |
| `MatchingServiceImpl.refreshMine()` | `backend/recruitment-service/src/main/java/recruit/demo/service/impl/MatchingServiceImpl.java:45` |
| `CvMatchMatching.refreshForCandidate()`, `requireCv()` | `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchMatching.java:84, 203` |
| `HttpCvMatchClient.matchCv()` (`POST /match/cv/{cv_id}`) | `backend/recruitment-service/src/main/java/recruit/demo/client/HttpCvMatchClient.java:53` |
| `cvmatch.api` (`match_cv`, `get_explain_candidate`) | `ai-service/matching/service/src/cvmatch/api/app.py:217, 235` |
| `retrieve_for_cv()` & `INSERT match_run/match_result` | `ai-service/matching/service/src/cvmatch/retrieve/cv_to_jds.py:146, 219` |
| `Reranker.rerank()` & `bertscore_token_cache` | `ai-service/matching/service/src/cvmatch/rerank/run.py:453, 275` |
| `CvMatchMatching.saveItems()` (`matching_results`) | `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchMatching.java:248` |
| `ExplainService.explain()` | `ai-service/matching/service/src/cvmatch/explain/service.py:88` |
