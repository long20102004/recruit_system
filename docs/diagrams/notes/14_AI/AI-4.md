# AI-4: Luồng xử lý đối sánh một tin tuyển dụng với tập CV

## Kịch bản tuần tự (V3)

1. `MatchingController` nhận yêu cầu `refreshForJob(jobId, scope)` và chuyển tiếp qua `MatchingServiceImpl` tới `CvMatchMatching`.
2. `CvMatchMatching.refreshForJob(job, pool)` lấy danh sách `include_cv_ids` (nếu không phải `pool`) rồi gọi `POST /match/jd/{jd_id}` sang `cvmatch.api`.
3. `cvmatch.api` gọi `retrieve_for_jd()` để chấm 4 góc nhìn (`dense`, `bm25`, `skill`, `resp`), chuẩn hoá min-max và hợp nhất, sau đó ghi `match_run` và `match_result` vào `cvmatch-db`.
4. `retrieve` trả `RetrieveResult` (`RerankRequest`) cho `cvmatch.api`; `cvmatch.api` gọi `rerank(conn, req)`.
5. `rerank` đọc/ghi `bertscore_token_cache` trong `cvmatch-db`, tính `BertScorer` (BGE-M3 L24), tính các feature `A1`, `B4`, `B1`, `B2`, `C2`, `C3`, `C4` (C2–C4 chỉ khi JD có yêu cầu tương ứng) và áp dụng cổng must-have, sau đó ghi `rerank_run` và `rerank_result` vào `cvmatch-db`.
6. `cvmatch.api` trả `MatchOut` (`run_id`, `items`) về `CvMatchMatching`; `CvMatchMatching.saveItems()` lưu vào bảng `matching_results` (MySQL) và trả `List<MatchResponse>`.
7. Khi người dùng xem giải thích chi tiết (`explanation(matchId)`), `CvMatchMatching` gọi `GET /match/{run_id}/cv/{cv_id}/explain` → `ExplainService.explain()` đọc `FinalItem` từ `cvmatch-db`, sinh/cache `explanation_json` và trả về.

Ta được biểu đồ tuần tự đối sánh một tin tuyển dụng với tập CV:

## Bảng truy vết phần tử

| Phần tử / Thông điệp | Nguồn |
|---|---|
| `MatchingController.refreshForJob()` | `backend/recruitment-service/src/main/java/recruit/demo/controller/MatchingController.java:48` |
| `CvMatchMatching.refreshForJob()` | `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchMatching.java:121` |
| `cvmatch.api` (`match_jd`, `get_explain`) | `ai-service/matching/service/src/cvmatch/api/app.py:186, 201` |
| `retrieve_for_jd()` & `INSERT match_run/match_result` | `ai-service/matching/service/src/cvmatch/retrieve/jd_to_cvs.py:183, 258` |
| `Reranker.rerank()` & `bertscore_token_cache` | `ai-service/matching/service/src/cvmatch/rerank/run.py:218, 275` |
| `CvMatchMatching.saveItems()` (`matching_results`) | `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchMatching.java:248` |
| `ExplainService.explain()` | `ai-service/matching/service/src/cvmatch/explain/service.py:88` |
