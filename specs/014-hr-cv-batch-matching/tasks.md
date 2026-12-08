# Tasks: 014-hr-cv-batch-matching

Nguồn: [spec.md](spec.md), [plan.md](plan.md). Q1–Q5 theo đề xuất. Bỏ phase T0 (đo hiệu năng): mọi ngưỡng nằm trong cấu hình
`app.cv-import.*`, có mặc định, chỉnh sau khi đo.

## Quy ước chung

- Gói backend mới: `backend/recruitment-service/src/main/java/recruit/demo/cvimport/` (entity, repository, dto, controller,
  service, worker đều nằm trong gói này). Id kiểu `Integer`, theo style entity/Lombok sẵn có.
- Mọi truy vấn theo id phải kèm `company_id = companyScope.require().getId()`; không thấy → 404 (`ApiException`) (FR-013, AC6).
- Log không chứa nội dung CV, tên, email, điện thoại; chỉ id, mã lỗi, số đếm (FR-017).
- Test chỉ dùng dữ liệu tổng hợp. recruitment-service chỉ có unit test Mockito (mẫu: `src/test/java/recruit/demo/service/impl/CompanyServiceImplTest.java`).

## Cấu hình (`backend/recruitment-service/src/main/resources/application.yml`)

```yaml
app:
  cv-import:
    max-items-per-batch: 50
    max-pages: 10
    retention-days: 90
    extract:
      poll-ms: 3000
      max-attempts: 3
      backoff-base-seconds: 30     # lần n chờ base * 2^(n-1)
      stale-lock-minutes: 10
      candidate-wait-max-seconds: 120
    match:
      chunk-size: 25
    cleanup:
      interval-ms: 3600000
```

## Hợp đồng API (`/api/cv-imports`, backend và frontend dùng chung)

Bọc trong `BaseResponse<T>` như các API khác. Danh sách phân trang theo kiểu phân trang đang dùng ở recruitment-service.

```ts
type CvImportItemStatus = "QUEUED" | "EXTRACTING" | "READY" | "FAILED" | "DELETING";
type CvImportErrorCode = "NOT_PDF" | "TOO_LARGE" | "TOO_MANY_PAGES" | "NO_TEXT" | "TOO_LONG"
                       | "AI_BUSY" | "AI_ERROR" | "STORAGE_ERROR";
type CvImportRunStatus = "RUNNING" | "DONE" | "PARTIAL" | "FAILED";

CvImportRunDto   = { id, status, totalJobs, doneJobs, skippedItems, startedAt, finishedAt | null }
CvImportBatchDto = { id, name, createdById, createdByName | null, createdAt, itemCount, readyCount, failedCount, processingCount,
                     unmatchedReadyCount, latestRun: CvImportRunDto | null }
CvImportItemDto  = { id, batchId, fileName, fileSize, status, errorCode | null, attempts,
                     fullName | null, email | null, phone | null, createdAt, expiresAt,
                     inLatestRun: boolean,                 // matched_run_id == latestRun.id
                     duplicateOfBatchId | null, duplicateOfBatchName | null }   // chỉ có khi trả 200 vì trùng
CvImportBatchDetailDto = CvImportBatchDto & { items: CvImportItemDto[] }
CvImportMatchDto = { id, itemId, fileName, fullName | null, jobId, jobTitle, score /*0–100*/, band: MatchBand /*"high"|"mid"|"low", type sẵn có trong client.ts*/,
                     capApplied, met: string[], partial: string[], missing: string[], stale: boolean }
```

| API | Quyền | Body / tham số | Trả về |
|---|---|---|---|
| `POST /api/cv-imports` | `COM_CV_IMPORT:EDIT` | `{ name, consent: true }`; `consent` khác true → 400 | 201 `CvImportBatchDto` |
| `GET /api/cv-imports` | `VIEW` | `page,size` | trang `CvImportBatchDto`, mới nhất trước |
| `GET /api/cv-imports/{id}` | `VIEW` | | `CvImportBatchDetailDto` |
| `POST /api/cv-imports/{id}/files` | `EDIT` | multipart `file` | 201 `CvImportItemDto` (kể cả file lỗi `NOT_PDF`/`TOO_MANY_PAGES`); 200 nếu trùng; 422 "Đợt đã đủ 50 CV, hãy tạo đợt mới" |
| `POST /api/cv-imports/{id}/items/{itemId}/retry` | `EDIT` | | `CvImportItemDto`; item không `FAILED` hoặc không có file → 409 |
| `POST /api/cv-imports/{id}/match` | `EDIT` | | 202 `CvImportRunDto`; đang chạy → 409; không có tin mở hoặc CV `READY` → 422 (message nói rõ lý do) |
| `GET /api/cv-imports/{id}/matches` | `VIEW` | `jobId?, itemId?, band?` (lặp được), `page,size` | trang `CvImportMatchDto`, sắp xếp `score desc` |
| `GET /api/cv-imports/matches/{matchId}/explanation` | `VIEW` | | `MatchingDtos.ExplanationResponse` (audience `hr`); frontend dùng `ExplanationDto` sẵn có |
| `GET /api/cv-imports/items/{itemId}/file` | `VIEW` | | `FileLinkDto` (presign, inline) |
| `DELETE /api/cv-imports/{id}` | `DELETE` | | 204 |
| `DELETE /api/cv-imports/{id}/items/{itemId}` | `DELETE` | | 204 |

`TOO_LARGE`: file > 10MB bị multipart chặn (413) trước controller; frontend tự kiểm tra trước khi gửi và hiện lý do, không tạo item.

## Phase 1 · Nền tảng (T1)

- [x] T001 [P] identity-service: migration `V16__cv_import_screen.sql` trong `backend/identity-service/src/main/resources/db/migration/`.
  Chép mẫu `COM_MATCHING` của `V10__rbac_menu_screen.sql` (screens dòng 131, screen_actions 172-173, screen_routes 230,
  menus 276): màn `COM_CV_IMPORT` "Nhập CV hàng loạt" portal `COMPANY`; ô `VIEW`, `EDIT`, `DELETE`; route `/recruiter/cv-imports`
  và `/recruiter/cv-imports/:id` (`VIEW`); menu `COM_M_CV_IMPORT` dưới `COM_G_RECRUIT`, ngay sau matching; cấp cả 3 ô cho role
  `ADMIN` portal `COMPANY` (`INSERT IGNORE INTO role_screen_actions ... JOIN roles`, vì V12 đã chạy). **Không sửa V10.**
  Sửa `backend/identity-service/src/test/java/recruit/demo/RbacCoverageTest.java` để tập ô hợp lệ = seed V10 **cộng** ô thêm
  ở migration sau (đọc thêm `V16__cv_import_screen.sql` hoặc mọi `V*.sql`), cập nhật số đếm 58 → 61.
  Xong khi: `mvn -q -pl identity-service test` xanh.
- [x] T002 [P] Định tuyến và thông báo:
  - `backend/api-gateway/src/main/resources/application.yml`: thêm `/api/cv-imports,/api/cv-imports/**` vào predicates route `recruitment`.
  - `backend/common/.../messaging/NotificationConstants.java`: `RK_CV_IMPORT_MATCHED = "cv.import-matched"` (khớp binding `cv.*` sẵn có, không sửa topology).
  - `backend/common/.../enums/NotificationType.java`: `CV_IMPORT_MATCHED(true, false, "company")`.
  - Nếu frontend có bảng nhãn/loại thông báo (grep `CV_PROCESSED` trong `frontend/src`), thêm nhãn "Kết quả ghép CV nhập".
  Xong khi: `mvn -q -pl common,notification-service,api-gateway -am test` xanh; `npm run build` trong `frontend` nếu có sửa.
- [x] T003 recruitment-service dữ liệu:
  - `src/main/resources/db/migration/V24__cv_imports.sql`: 4 bảng đúng mục "Dữ liệu" của plan (InnoDB, utf8mb4, FK tới batch/item/job,
    `cv_import_items.status` thêm `DELETING`; `UNIQUE(company_id, file_sha256)`; các index như plan).
  - Entity + repository trong `cvimport/`: `CvImportBatch`, `CvImportItem`, `CvImportRun`, `CvImportMatch` và enum trạng thái/mã lỗi.
    Repository cần: tìm theo `id + companyId`; đếm item theo batch; `findByIdForUpdate` batch (`@Lock(PESSIMISTIC_WRITE)`);
    claim item: `@Modifying UPDATE ... SET status='EXTRACTING', lockedAt=:now WHERE id=:id AND status='QUEUED'` trả số dòng;
    trả item giữ khoá quá hạn về `QUEUED`; tìm item hết hạn.
  - `JobRepository`: thêm `List<Job> openJobsOfCompany(companyId)` cùng điều kiện với `companyJobs` (PUBLISHED, `lockedAt IS NULL`, chưa hết hạn).
  - `storage/ObjectKeys.java`: `CV_IMPORT_PREFIX = "cv-imports/"`, `cvImportPdf(companyId, batchId)` → `cv-imports/{c}/{b}/{uuid}.pdf`, thêm vào `isObjectKey`.
  - `application.yml`: khối `app.cv-import` ở trên + class `@ConfigurationProperties` `CvImportProperties`.
  Xong khi: `mvn -q -pl recruitment-service -am compile` và test hiện có xanh.
- [x] T004 Tách lỗi AI và nhường ứng viên (D6, hợp đồng):
  - `client/AiJsonClient.java`: HTTP 503 từ AI → `ApiException(SERVICE_UNAVAILABLE, "AI service busy")`; giữ 413; các lỗi ≥ 400 khác vẫn 502.
  - `service/cv/CvExtractionModule.java`: đếm số lần trích xuất của ứng viên đang chạy (`AtomicInteger`, tăng/giảm trong
    `extract(...)` bằng try/finally). Thêm `extractBackground(byte[] pdf)`: chờ (ngủ 1s/lần) khi bộ đếm > 0, tối đa
    `candidate-wait-max-seconds`, rồi gọi luồng PDF như cũ nhưng **không** tăng bộ đếm. `CvServiceImpl` không đổi.
  - Test: `AiJsonClient` 503/502/413; `extractBackground` chờ khi bộ đếm > 0 và không tăng bộ đếm.
  Xong khi: test mới và test cũ của `CvServiceImplTest` xanh.
- [x] T005 Đợt và tải file (FR-001–004, FR-013, FR-018, D7, D8), file `cvimport/CvImportService.java` (+ impl nếu style repo dùng interface), `cvimport/CvImportController.java`, `cvimport/dto/*`:
  - Tạo đợt (bắt buộc `consent=true`, ghi `consent_at`), danh sách, chi tiết, link file (`presignGet` inline), retry (FAILED có `file_key` → QUEUED, `attempts=0`, xoá lỗi).
  - Tải file, theo thứ tự: tính SHA-256 → trùng trong công ty (item khác `DELETING`) thì trả 200 item cũ + `duplicateOfBatch*`;
    khoá batch `FOR UPDATE`, đếm item của batch (trừ `DELETING`) ≥ `max-items-per-batch` → 422;
    kiểm tra đuôi `.pdf` + 5 byte đầu `%PDF-` và đếm trang bằng PDFBox (`Loader.loadPDF`), sai → item `FAILED` `NOT_PDF`
    hoặc `TOO_MANY_PAGES`, không lưu R2; hợp lệ → `putPrivate(ObjectKeys.cvImportPdf(...))`, item `QUEUED`,
    `expires_at = now + retention-days`. Lỗi R2 → 503, không tạo item.
  - DTO đếm `unmatchedReadyCount` = item `READY` có `matched_run_id` khác lượt mới nhất (hoặc null).
  - `@PreAuthorize("hasAuthority('COM_CV_IMPORT:...')")` cho từng endpoint theo bảng hợp đồng.
  - Test: consent; trùng trả 200 và không tính chỗ; đợt 50 → 422; xoá 1 item trả chỗ; NOT_PDF; TOO_MANY_PAGES; company khác → 404.
  Xong khi: test xanh. AC6, AC11 (phần đơn vị).

## Phase 2 · Trích xuất nền (T2)

- [x] T006 `cvimport/CvImportExtractionWorker.java` (D5, FR-005, AC1, AC5, AC8):
  - Executor riêng 1 luồng (bean riêng, không dùng scheduler pool). `@Scheduled(fixedDelayString = poll-ms)` chỉ đẩy việc khi executor rảnh.
  - Mỗi vòng: trả item `EXTRACTING` có `locked_at` quá `stale-lock-minutes` về `QUEUED`; lấy item `QUEUED` có
    `next_attempt_at` null hoặc ≤ now, nhỏ id nhất; claim bằng UPDATE (0 dòng → bỏ qua).
  - `getPrivate` → `CvExtractionModule.extractBackground`. Thành công: lưu `profile_json`, `full_name/email/phone` từ
    `personal_info`, `READY`, `sync_status = PENDING`.
  - Phân loại `ApiException`: 422 → `NO_TEXT`, 413 → `TOO_LONG`, 400 → `NOT_PDF` (vĩnh viễn, `FAILED`); 502 → `AI_ERROR` (vĩnh viễn);
    503 → `AI_BUSY` và lỗi đọc R2 → `STORAGE_ERROR` (tạm thời: `attempts++`, `next_attempt_at = now + base * 2^(attempts-1)`,
    về `QUEUED`; đạt `max-attempts` → `FAILED`). Lỗi khác → `AI_ERROR`.
  - Test: claim 0 dòng; trả khoá quá hạn; từng nhánh phân loại; backoff; hết lượt thử → FAILED; log không chứa email (kiểm tra message).

## Phase 3 · Matching (T3)

- [x] T007 Bắt đầu lượt và worker ghép (FR-007–009, FR-019, D2, D3, D8), `cvimport/CvImportMatchService.java`, `cvimport/CvImportMatchWorker.java`:
  - `POST /{id}/match` (trong transaction, khoá batch): có run `RUNNING` → 409; `openJobsOfCompany` rỗng → 422 "Công ty chưa có tin đang mở";
    không có item `READY` → 422; tạo run `RUNNING` (`total_jobs`), gán `matched_run_id = run.id` cho mọi item `READY` (chụp danh sách);
    sau commit (`TransactionSynchronization.afterCommit`) đẩy run vào executor ghép riêng 1 luồng. Trả 202.
  - Worker: (1) nạp CV vào cvmatch cho item của run có `sync_status != SYNCED`: payload
    `CvMatchPayloads.cvPayload(profile, Map.of(), "import-{itemId}@cv-import.local", null)`, **không bao giờ gửi email/điện thoại thật**;
    `postCv` ok/duplicate → `cvmatch_cv_id`, `SYNCED`; khác → `FAILED`, `skipped_items++`, bỏ item khỏi lượt.
    (2) Mỗi tin: `CvMatchMatching.requireJd(job)` (đổi sang `public`); lỗi → bỏ tin, đánh dấu lượt `PARTIAL`.
    Chia `cvmatch_cv_id` theo `chunk-size`, gọi `api.matchJd(jdId, {N: chunk.size(), include_cv_ids: chunk})`; mỗi item trả về
    upsert `cv_import_matches` theo `(item_id, job_id)`: `score` = `it.score` (0–100), `band`, `cap_applied`, `met/partial/missing`
    từ `it.skills`, `jd_hash` = `match_jd_link.content_hash`, `cvmatch_run_id` = `out.run_id`, `run_id`, xoá `explanation_json`. `done_jobs++` mỗi tin.
    (3) Kết thúc: xoá `cv_import_matches` của batch có `run_id` khác run này; trạng thái `DONE`/`PARTIAL`/`FAILED` (không tin nào thành công);
    `finished_at`; gửi `NotificationOutbox.publish(..., RK_CV_IMPORT_MATCHED, CV_IMPORT_MATCHED, List.of(run.createdBy),
    "Đã ghép xong CV nhập", "<tên đợt>: N CV × M tin", "/recruiter/cv-imports/{batchId}", Map.of("batchId", id))`.
  - Khởi động service: run `RUNNING` còn sót → `FAILED` (`ApplicationReadyEvent`) để không khoá 409 mãi.
  - Test: 409/422; chụp danh sách (item READY sau khi bắt đầu không vào lượt); payload chứa email giả, không chứa email thật (AC3 phần đơn vị);
    chia lô 25; tin lỗi → PARTIAL; xoá kết quả lượt cũ chỉ khi xong; thông báo gửi cho người chạy.
- [x] T008 Kết quả, giải thích và loại CV nhập khỏi kho (FR-010, FR-012, D4, AC7):
  - `GET /{id}/matches`: chỉ tin còn `isOpenForApplications()` (FR-012), lọc `jobId/itemId/band`, `stale = jd_hash != match_jd_link.content_hash hiện tại`.
  - `GET /matches/{matchId}/explanation`: có `explanation_json` thì trả; không thì `api.explainForHr(cvmatch_run_id, cvmatch_cv_id)`,
    lưu lại, trả `MatchingDtos.ExplanationResponse` cùng cách `CvMatchMatching.explanationOf` dựng (audience `hr`).
  - `service/cvmatch/CvMatchMatching.refreshForJob(job, pool=true)`: thêm `exclude_cv_ids` = mọi `cvmatch_cv_id` khác null của `cv_import_items`.
  - Test: lọc tin đóng; stale; cache giải thích; `exclude_cv_ids` có mặt khi pool, không có khi `pool=false`.
- [x] T009 Xoá và hết hạn (FR-016, AC9, AC13), `cvimport/CvImportCleanup.java` + dùng trong service:
  - Xoá item: `status = DELETING` (commit) → `api.deleteCv(cvmatch_cv_id)` nếu có (2xx/404 = xong) → `deletePrivateQuietly(file_key)` →
    xoá matches → xoá dòng. cvmatch lỗi: giữ `DELETING`, lần dọn sau thử lại. Xoá đợt: xoá từng item như trên rồi xoá run và batch
    (nếu còn item `DELETING` thì để job dọn xoá batch sau). Item `DELETING` ẩn khỏi API.
  - `@Scheduled(cleanup.interval-ms)`: xoá item `expires_at < now` và item kẹt `DELETING`; batch không còn item nào **sau khi dọn** → xoá batch.
  - Test: thứ tự xoá; cvmatch lỗi giữ DELETING; hết hạn theo từng file (A ngày 1, B ngày 80 → ngày 91 chỉ xoá A); batch rỗng bị xoá.

## Phase 4 · Giao diện (T4), làm song song với Phase 2–3 sau khi T005 xong hợp đồng

- [x] T010 [P] `frontend/src/types/index.ts` + `frontend/src/api/client.ts`: kiểu theo mục Hợp đồng, `cvImportsApi` (create, list, detail,
  upload(id, file) dùng `FormData` như `cvsApi.upload`, retry, match, matches, explanation, fileLink, remove, removeItem).
  `components/common/MatchExplain.tsx`: thêm prop tuỳ chọn `load?: (matchId: number) => Promise<ExplanationResponse>`; không truyền thì hành vi cũ.
- [x] T011 `frontend/src/pages/recruiter/RecruiterCvImportPage.tsx` + route trong `App.tsx` (`RequireAuth perm="COM_CV_IMPORT:VIEW"`,
  cả `/recruiter/cv-imports` và `/recruiter/cv-imports/:id`) + icon menu trong `RecruiterLayout.tsx` nếu cần ánh xạ icon:
  bảng đợt (tên, người tạo, ngày, sẵn sàng/lỗi, lần ghép gần nhất), modal tạo đợt có ô xác nhận đồng ý bắt buộc.
- [x] T012 `frontend/src/pages/recruiter/RecruiterCvImportDetailPage.tsx` phần tải lên:
  - vùng kéo thả luôn hiện + `x/50 CV`; kiểm tra trước khi gửi (đuôi .pdf, ≤ 10MB, số chỗ còn lại; thừa thì hiện lý do, không gửi);
  - hàng đợi gửi tối đa 3 file song song, trạng thái từng file (chờ/đang gửi/xong/lỗi), nút thử lại khi lỗi mạng;
  - bảng item: tên file, ứng viên, trạng thái, lý do (nhãn tiếng Việt cho từng `errorCode`), hạn lưu, thử lại, xoá, mở file;
  - poll `GET /{id}` mỗi 3 giây khi còn item `QUEUED/EXTRACTING` hoặc run `RUNNING`; dừng khi rời trang.
- [x] T013 Cùng file với T012 (làm sau T012), phần matching: nút **Chạy matching** kèm số CV và số tin; thông báo 409/422; thanh báo
  `N CV chưa được ghép` khi `unmatchedReadyCount > 0` và đã có lượt; tiến độ `doneJobs/totalJobs`; hai tab *Theo CV* / *Theo tin*,
  mặc định ẩn band `low` có nút "Hiện tất cả", `BandBadge`, `Chip` cho met/partial/missing, nhãn "Kết quả cũ" khi `stale`,
  `MatchExplain` với `load={cvImportsApi.explanation}`.
  Xong khi (T010–T013): `npm run lint` và `npm run build` trong `frontend` xanh.

## Phase 5 · Dọn và tài liệu (T5)

- [x] T014 [P] `docs/RBAC.md`: thêm màn `COM_CV_IMPORT` (ô, route, menu, vai trò mặc định). Ghi chú thay đổi hợp đồng: tải CV ứng viên
  trả 503 thay vì 502 khi model bận.
- [x] T015 Hoãn, cần cvmatch chạy thật: test hợp đồng AC3 (CV ứng viên thật không đổi khi nhập CV trùng email), AC4 (hai công ty cùng
  file), AC7 (pool không có CV nhập), chia lô cho cùng điểm. Ghi lại cách chạy tay trong `specs/014-hr-cv-batch-matching/quickstart.md`.

## Phụ thuộc

- T001, T002, T003, T004 độc lập nhau (khác file) → chạy song song. T005 cần T003. T006 cần T003, T004. T007 cần T003, T005.
  T008 cần T007 (cùng service). T009 cần T005, T007.
- Frontend: T010 chỉ cần mục Hợp đồng → chạy song song với backend; T011 cần T010; T012 cần T010; T013 cần T012.
- T014 bất kỳ lúc nào; T015 sau cùng.

## Lệnh kiểm tra

Máy dùng JDK 25: mọi lệnh `mvn` phải thêm `-Dmaven.compiler.proc=full` (JDK ≥ 23 tắt annotation processing ngầm định nên Lombok không chạy). Đổi `common` thì `mvn -q -pl common install -DskipTests -Dmaven.compiler.proc=full` trước.

- `cd backend && mvn -Dmaven.compiler.proc=full -q -pl identity-service test`
- `cd backend && mvn -Dmaven.compiler.proc=full -q -pl recruitment-service -am test`
- `cd backend && mvn -Dmaven.compiler.proc=full -q -pl common,notification-service,api-gateway -am test`
- `cd frontend && npm run lint && npm run build`

## Chưa xác minh được trong đợt này

- Giới hạn 50 khi 3 request đồng thời (plan yêu cầu test MySQL thật): repo không có Testcontainers; dựa vào khoá `FOR UPDATE`, kiểm tra tay.
- AC3, AC4, AC7 với cvmatch thật (T015).

## Phase 6 · Bổ sung sau nghiệm thu (2026-12-08)

- [x] T016 Thử lại khi xoá file R2 lỗi (FR-016): `storage/StorageService.java` thêm `void deletePrivate(String key)` ném lỗi khi R2
  lỗi (key không tồn tại coi là thành công, đúng ngữ nghĩa S3), cài trong `storage/R2StorageService.java`; giữ nguyên
  `deletePrivateQuietly` cho các chỗ dùng cũ. `cvimport/CvImportCleanup.java` dùng `deletePrivate`: R2 lỗi → item giữ `DELETING`,
  job dọn thử lại (như khi cvmatch lỗi). Test: R2 lỗi giữ DELETING; lần sau thành công thì xoá dòng.
- [x] T017 Tên người tạo đợt: thêm `createdByName: string | null` vào `CvImportBatchDto` (hợp đồng API). Backend lấy tên qua client
  identity sẵn có (vd danh sách thành viên công ty mà `CompanyScope` đang dùng), gom một lần cho cả trang (không gọi N lần);
  identity lỗi → `null`, không làm hỏng API. Frontend `types/index.ts` thêm field; `RecruiterCvImportPage.tsx` hiện tên, `null`
  thì hiện `Người dùng #id`. Test backend: có tên; identity lỗi → null.

## Phase 7 · Giao diện theo canvas (2026-12-08)

Thiết kế: canvas "Nhập CV hàng loạt" (https://claude.ai/artifact/YaUaqkihkuMkqNKb1hSKrk). Bản nguồn các màn để agent đọc:
`/tmp/claude-1000/s/906676117885/scratchpad/canvas/project/{Main,Detail,Results,CreateModal}.dc.html` (HTML tĩnh + dữ liệu mẫu
trong `renderVals()`; chỉ lấy bố cục, chữ và màu, không chép dữ liệu mẫu). Dùng token và class sẵn có trong
`frontend/src/styles/hl.css` (`--brand`, `--paper`, `--line`, `--ok`, `--danger`, `.tbl-box`, `.tbl`, `.btn`…), không hard-code
màu khi đã có biến. Quyết định: kết quả matching là **tab trong trang chi tiết** (`?view=results`), không thêm route (tránh migration
identity mới); thao tác hàng loạt gọi lần lượt API từng CV sẵn có.

- [x] T018 [P] API thống kê theo tin: `GET /api/cv-imports/{id}/matches/summary` (quyền `COM_CV_IMPORT:VIEW`) trả
  `CvImportJobSummaryDto[] = { jobId, jobTitle, high, mid, low, total, stale }` cho các tin còn mở có kết quả trong đợt, sắp theo `high`
  giảm dần. Cùng điều kiện lọc với `GET /{id}/matches` (công ty, tin mở, item không `DELETING`). Một truy vấn GROUP BY, không N+1.
  File: `cvimport/CvImportController.java`, `CvImportResultService.java`, `CvImportMatchRepository.java`, `dto/CvImportDtos.java`,
  test `CvImportResultServiceTest.java`; frontend `types/index.ts` + `cvImportsApi.matchSummary(id)` trong `api/client.ts`.
- [x] T019 [P] Trang danh sách theo artboard 1 + modal theo artboard 4, file `pages/recruiter/RecruiterCvImportPage.tsx`:
  4 ô số liệu (tính từ danh sách đã tải: đợt, CV sẵn sàng, đang xử lý, lỗi); bảng `.tbl-box/.tbl`: tên đợt là link nổi bật + dòng phụ
  "itemCount/50 CV · ngày tạo", người tạo (`createdByName ?? "Người dùng #id"`), thanh 3 màu + "x sẵn sàng · y lỗi · z đang xử lý",
  nhãn lượt ghép (Chưa chạy / Đang ghép d/t tin / Hoàn tất / Hoàn tất một phần / Lỗi) + thời gian, nút "Mở đợt →". Modal: nội dung và
  nút "Tạo và tải CV" như artboard 4.
- [x] T020 Trang chi tiết theo artboard 2, file `pages/recruiter/RecruiterCvImportDetailPage.tsx` (+ CSS dùng chung nếu cần, chỉ thêm
  vào cuối `styles/hl.css` dưới comment `/* cv-import */`): thanh tóm tắt (thanh tiến độ x/50 chia 3 màu, nút **Thêm CV** mở chọn file
  và cả trang nhận kéo thả, tắt khi đủ 50; nút **Chạy matching · n CV × m tin** với m lấy từ T018 nếu có, else bỏ "× m tin"); hàng đợi
  gửi hiện gọn ngay dưới thanh tóm tắt chỉ khi đang/vừa gửi (giữ logic 3 file song song hiện có); bảng CV 1 dòng/CV trong khung cuộn
  `max-height: 560px` header dính; tab Cần xử lý (mặc định) / Sẵn sàng / Lỗi / Tất cả với số đếm; tìm theo tên/file/email (client);
  dòng gom lỗi theo mã + nút "Thử lại n CV thử lại được"; checkbox chọn nhiều + "Xoá đã chọn" (gọi lần lượt, báo số thành công/lỗi);
  phân trang client 20 dòng. Tab trang: **CV trong đợt** | **Kết quả matching** (`?view=results`), tab kết quả render
  `<CvImportResults batch=… canEdit=… reload=… />` từ file `pages/recruiter/CvImportResults.tsx` (T021 tạo; ở T020 tạo file đó với
  component tạm hiện "Đang cập nhật" để build xanh). Giữ nguyên poll 3s và mọi hành vi API hiện có.
- [x] T021 Kết quả matching theo artboard 3, file `pages/recruiter/CvImportResults.tsx` (thay component tạm của T020): trạng thái lượt +
  thanh báo CV chưa ghép + nút chạy lại (chuyển từ trang chi tiết sang đây); **Theo tin** (mặc định): cột trái danh sách tin từ T018
  (bấm chọn), cột phải bảng xếp hạng `matches?jobId=` (#, ứng viên, điểm + thanh + `BandBadge`, kỹ năng thiếu, `MatchExplain`), mặc định
  band high+mid, ô "Hiện cả mức thấp (n)"; **Theo CV**: tải hết các trang `matches` của đợt (size 100, band high+mid), gom theo item,
  mỗi CV một dòng với 3 tin điểm cao nhất dạng chip + "Mở CV ↗" (`fileLink`), ô tìm ứng viên. Nhãn "Kết quả cũ" khi `stale`.

Phụ thuộc: T018, T019, T020 song song (khác file; T018 sửa `client.ts`/`types` — T019/T020 không sửa hai file này). T021 sau T018 và T020.
Kiểm chứng: `cd frontend && npm run lint && npm run build`; T018 thêm `mvn -q -pl recruitment-service test -Dmaven.compiler.proc=full`.

## Sửa lỗi sau thử tay (2026-12-08)

- [x] T022 `GET /{id}/matches/summary` lỗi 500 "Illegal mix of collations": V24 tạo 4 bảng `cv_import_*` không ghi `COLLATE` nên
  dùng `utf8mb4_0900_ai_ci`, các bảng khác `utf8mb4_unicode_ci` (so `jd_hash <> match_jd_link.content_hash`). Thêm
  `V25__cv_imports_collation.sql`: `ALTER TABLE … CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci` cho 4 bảng. Không sửa V24
  (đã áp lên DB dev).
