# Plan · 014 HR tải CV hàng loạt và ghép với tin đang mở

Spec: [spec.md](spec.md). Các đề xuất Q1–Q5 được dùng làm giả định.

## Hiện trạng và khoảng trống

| Cần | Đã có | Thiếu |
|---|---|---|
| Đọc PDF, trích xuất | `CvExtractionModule.extract(bytes, PDF)`, không phụ thuộc ứng viên | Chạy nền, thử lại. `CvServiceImpl.store` chạy đồng bộ trong transaction và gắn với ứng viên nên không dùng lại được |
| Lưu file | `StorageService.putPrivate`, `presignGet` | Khoá object cho CV nhập |
| Ghép CV ↔ tin | cvmatch `POST /match/jd/{id}` với `include_cv_ids`; giải thích cho HR có điểm | Gọi cho CV không có tài khoản |
| Lưu kết quả | `matching_results` | `candidate_id` bắt buộc, khoá theo ứng viên: không dùng được |
| Đồng bộ CV | `match_cv_link` | Khoá chính là `candidate_id`: không dùng được |
| Tin đang mở | `Job.isOpenForApplications()` | Truy vấn lấy đủ tin mở của công ty |
| Phân quyền | Màn hình × hành động (012), `CompanyScope` | Màn `COM_CV_IMPORT` |

## Quyết định thiết kế

**D1. Bảng riêng, không tạo ứng viên giả.** Tạo `CandidateProfile` giả cần `userId` ở identity và sẽ lọt vào tìm CV, gợi ý,
thống kê (trái FR-014).

**D2. Nạp vào cvmatch với định danh giả.** cvmatch nhận diện người bằng `candidate_key` = HMAC(email, không có thì số điện thoại).
CV mới cùng khoá thành phiên bản mới và đặt `is_latest = false` cho bản cũ (`ingest/cv/write.py`), nghĩa là **gửi email thật sẽ
gạt CV của ứng viên thật khỏi chỉ mục**. Bỏ trống cả hai cũng sai: khi đó chỉ chống trùng theo nội dung, hai công ty nhận chung
một `cv_id`, một bên xoá thì bên kia mất. Vì vậy gửi `email = import-{itemId}@cv-import.local`, `phone = null`; email thật chỉ ở MySQL.
Địa chỉ giả làm nội dung mỗi dòng khác nhau, nên không bị gộp với CV khác.

**D3. Ghép theo chiều tin → CV.** Mỗi tin mở gọi một lần `matchJd(jdId, include_cv_ids)`:
- cùng chiều với màn Xếp hạng matching, và `explainForHr` có điểm; chiều ngược lại chỉ có giải thích cho ứng viên, không điểm;
- không phải sửa cvmatch. Giới hạn `pool_rerank_all_max = 300`: danh sách ≤ 300 CV được chấm **đủ**;
- tài liệu cvmatch (rr-1.2) ghi điểm một cặp không phụ thuộc tập CV, nên chia lô 25 CV để không vượt timeout 120 giây. Có test hợp đồng xác nhận.

Không chọn `POST /match/cv:preview`: giữ khoá ghi của cvmatch suốt lần chạy (chặn mọi request khác), không lọc được theo tin,
xoá lượt chạy nên không lấy giải thích sau được.

**D4. Loại CV nhập khỏi kho.** `refreshForJob(scope=pool)` không giới hạn CV nên CV nhập sẽ chiếm chỗ trong top 50 rồi bị bỏ lặng lẽ.
Thêm `exclude_cv_ids` = mọi `cvmatch_cv_id` của CV nhập. Khi số lượng lớn, chuyển sang cờ nguồn ở cvmatch (cần phối hợp chủ module).

**D5. Hàng đợi trong MySQL, một luồng.** Model trích xuất có một khoá, chờ quá `QUEUE_WAIT_SECONDS` (30 giây) trả 503, nên chạy song song
không nhanh hơn. Không thêm RabbitMQ consumer vì trạng thái từng file đã phải nằm trong DB.
Dùng executor riêng, không chiếm scheduler pool. Nhận việc bằng `UPDATE ... WHERE status = 'QUEUED'`; việc giữ quá 10 phút được trả về hàng.

**D6. Không chen ứng viên (FR-006).** Khoá của model không có ưu tiên; nghỉ giữa hai CV chỉ giảm chứ không bảo đảm. Cần: (a) đếm số lần
ứng viên đang trích xuất trong service, worker chờ khi khác 0; (b) ứng viên tới khi một CV của HR đang chạy có thể phải chờ hết CV đó, nên
`QUEUE_WAIT_SECONDS` phải lớn hơn thời gian tệ nhất của một CV. Giá trị chốt sau khi đo ở T0. (a) chỉ đúng với một instance recruitment-service.

**D7. Mỗi request một file.** Giữ nguyên giới hạn multipart 10MB/12MB; frontend gửi song song tối đa 3 file, có tiến độ và thử lại từng file.

## Dữ liệu (recruitment-service, `V23__cv_imports.sql`)

```
cv_import_batches(id, company_id, name, consent_at, created_by, created_at, expires_at)
cv_import_items(id, batch_id, company_id, file_name, file_key, file_size, file_sha256,
                status QUEUED|EXTRACTING|READY|FAILED, error_code, attempts, next_attempt_at, locked_at,
                full_name, email, phone, profile_json JSON,
                cvmatch_cv_id, sync_status, created_at, updated_at,
                UNIQUE(company_id, file_sha256), INDEX(status, next_attempt_at), INDEX(batch_id))
cv_import_runs(id, batch_id, status RUNNING|DONE|PARTIAL|FAILED, total_jobs, done_jobs, skipped_items, created_by,
               started_at, finished_at)
cv_import_matches(id, item_id, job_id, run_id, score, band, cap_applied, met JSON, partial JSON, missing JSON,
                  jd_hash, cvmatch_run_id, explanation_json, UNIQUE(item_id, job_id), INDEX(job_id, score))
```

- `error_code`: `NOT_PDF`, `TOO_LARGE`, `TOO_MANY_PAGES`, `NO_TEXT`, `TOO_LONG`, `AI_BUSY`, `AI_ERROR`, `STORAGE_ERROR`.
- `jd_hash` = `match_jd_link.content_hash` lúc ghép; khác hash hiện tại → kết quả cũ (FR-012).
- File: `cv-imports/{companyId}/{batchId}/{uuid}.pdf`; khai báo tiền tố trong `ObjectKeys` (kể cả `isObjectKey`) cho thống nhất.
- Xoá: ghi trạng thái xoá trước, dọn cvmatch và R2 có thử lại, rồi mới xoá dòng; xoá dòng trước sẽ mất `cv_id` để dọn.

## API (`/api/cv-imports`, thêm route ở gateway)

| API | Quyền `COM_CV_IMPORT` |
|---|---|
| `POST /` tạo đợt; `POST /{id}/files` một file (201, hoặc 200 nếu trùng) | EDIT |
| `GET /` danh sách; `GET /{id}` chi tiết và tiến độ | VIEW |
| `POST /{id}/items/{itemId}/retry` | EDIT |
| `POST /{id}/match` → 202; đang chạy → 409; không có tin mở hoặc CV sẵn sàng → 422 | EDIT |
| `GET /{id}/matches?jobId=&itemId=&band=` phân trang | VIEW |
| `GET /matches/{matchId}/explanation`; `GET /items/{itemId}/file` | VIEW |
| `DELETE /{id}`; `DELETE /{id}/items/{itemId}` | DELETE |

Frontend hỏi `GET /{id}` mỗi 3 giây khi còn việc chạy; chưa cần kênh SSE mới. Khi xong phát một thông báo trong ứng dụng cho người tạo đợt.

## Thay đổi theo module

| Module | Thay đổi |
|---|---|
| identity | `V16`: màn `COM_CV_IMPORT`, route, menu dưới `COM_G_RECRUIT`, cấp cho vai trò `ADMIN` công ty. Vai trò tự tạo phải tự tích quyền |
| recruitment | `V23`; gói `cvimport/` (controller, service interface + impl, worker trích xuất, worker ghép, dọn hết hạn); `exclude_cv_ids` ở `refreshForJob`; mở `requireJd` cho gói mới |
| recruitment (hợp đồng) | `AiJsonClient` đang gộp mọi lỗi ≥ 400 thành 502: tách 503 (bận, thử lại) khỏi lỗi vĩnh viễn. Ảnh hưởng API tải CV của ứng viên: mã 502 → 503 khi model bận |
| gateway | Route `/api/cv-imports/**` |
| frontend | `RecruiterCvImportPage`, `RecruiterCvImportDetailPage`, `cvImportsApi`, menu, route; dùng lại `BandBadge`, `Chip`, `MatchExplain` (cần nhận hàm tải giải thích) |
| cvmatch, extraction | Không sửa code; có thể chỉnh `QUEUE_WAIT_SECONDS` |

## Giao diện

- **Danh sách đợt**: tên, người tạo, ngày, số CV sẵn sàng / lỗi, lần ghép gần nhất.
- **Chi tiết đợt**: vùng kéo thả; bảng file (tên, ứng viên, trạng thái, lý do, thử lại, xoá); nút **Chạy matching** kèm số CV và số tin.
- **Kết quả**, hai tab: *Theo CV* (mỗi CV, các tin hợp nhất) và *Theo tin* (mỗi tin, các CV xếp theo điểm).

## Lộ trình

| Phase | Nội dung | Xong khi |
|---|---|---|
| T0 Đo | 10 CV tổng hợp: giây/CV trích xuất, giây/tin cho 25 CV ghép | Có số để chốt lô, timeout, D6 |
| T1 Nền tảng | Migration, entity, quyền, gateway, tạo đợt, tải file, xoá | AC6, test quyền |
| T2 Trích xuất nền | Worker, thử lại, nhường ứng viên, phân loại lỗi | AC1, AC5, AC8 |
| T3 Matching | Nạp cvmatch, ghép nền, kết quả, giải thích, loại khỏi kho | AC2, AC3, AC4, AC7 |
| T4 Giao diện | Hai trang, tiến độ, hai tab | Chạy tay toàn luồng; lint, build |
| T5 Dọn và tài liệu | Tự xoá hết hạn, thông báo, `docs/RBAC.md`, sơ đồ | AC9 |

T1 → T2 → T3 tuần tự. T4 làm song song từ khi chốt API ở T1.

## Kiểm chứng

- Unit: kiểm tra file, trùng, chuyển trạng thái, nhận việc, payload **không chứa** email/điện thoại thật.
- Hợp đồng với cvmatch chạy thật: AC3, AC4, AC7, chia lô cho cùng điểm. Mock không chứng minh được D2.
- `RbacCoverageTest` và test hai công ty.
- Chỉ dùng CV tổng hợp (constitution IV).

## Rủi ro

| Rủi ro | Mức | Xử lý |
|---|---|---|
| Đè CV ứng viên thật trong cvmatch | Cao | D2 và AC3 bắt buộc trước khi gộp |
| Trích xuất chậm: 50 CV nối tiếp; chưa có số đo trong repo | Cao | T0; hiện ước lượng thời gian; giảm 50 nếu cần; GPU |
| Ứng viên bị chờ hoặc lỗi vì HR | Cao | D6 |
| Dựng lại cvmatch làm mất CV nhập | Vừa | `include_unknown` trong cảnh báo hoặc thiếu kết quả → nạp lại từ `profile_json` một lần; `backfill` gồm cả CV nhập |
| CV không có tài khoản: đồng ý, thời hạn lưu | Vừa | Ô xác nhận, tự xoá, log không chứa nội dung |
| Trích xuất sai làm điểm sai | Vừa | Hiện hồ sơ trích xuất và file gốc cạnh kết quả; điểm chỉ để tham khảo |
