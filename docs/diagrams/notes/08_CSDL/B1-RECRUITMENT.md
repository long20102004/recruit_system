# B1-RECRUITMENT — Thiết kế CSDL recruitment-service

- **Biểu đồ:** Entity Relationship Diagram (ERD), phạm vi CSDL `hirelens_recruitment` của `recruitment-service`.
- **Nguồn đối chiếu:** Flyway migrations tại `backend/recruitment-service/src/main/resources/db/migration/` (áp dụng tuần tự V1 → V13+) đối chiếu cùng các JPA `@Entity` tại `backend/recruitment-service/src/main/java/recruit/demo/entity/` và `cvtemplate/CvTemplate.java`, `common/.../messaging/OutboxEvent.java`.

---

## Các bước suy ra biểu đồ

### Bước 1. Xác định danh sách bảng từ chuỗi migration Flyway và thực thể hiện hành

Áp dụng tuần tự các file migration đã kiểm tra:
- `V1__schema.sql`: khởi tạo 14 bảng ban đầu (`candidate_profiles`, `cv_documents`, `cv_educations`, `cv_experiences`, `cv_projects`, `skills`, `cv_skills`, `cv_certificates`, `companies`, `recruiter_profiles`, `jobs`, `job_skills`, `job_applications`, `matching_results`).
- `V2__seed.sql`, `V3__clear_seed_cv_matches.sql`: chèn/xóa dữ liệu mẫu (không đổi cấu trúc).
- `V4__cv_data.sql`: tạo `setting` và `cv_data`; **DROP toàn bộ 6 bảng CV cũ** (`cv_certificates`, `cv_skills`, `cv_projects`, `cv_experiences`, `cv_educations`, `cv_documents`); **DROP toàn bộ 10 FOREIGN KEY vật lý** trong CSDL.
- `V5__implied_skills_field.sql`: cập nhật giá trị `CV_FIELD` trong `setting` (DML).
- `V6__cvmatch_links.sql`: tạo `match_cv_link` và `match_jd_link` (không tạo FK vật lý).
- `V7__matching_results_cvmatch.sql`: mở rộng `matching_results` cho động cơ `cvmatch` (`engine`, `direction`, `band`, `cap_applied`, `flags`, `rank_position`, `run_id`, `cvmatch_cv_id`, `explanation_json`).
- `V9__common_features.sql`: mở rộng `companies`, mở rộng `jobs` (thêm `level`, `headcount`, `benefits`, `hot`, `default_interview_questions`, `lock_*`, trạng thái `EXPIRED`, `LOCKED`), mở rộng CHECK `job_applications.status` (`WITHDRAWN`), và tạo 4 bảng mới có FK vật lý: `company_followers`, `application_status_history`, `application_notes`, `saved_jobs`.
- `V10__multi_cv.sql`: **tạo lại bảng `cv_documents`** (nhiều CV mỗi ứng viên, tối đa 5) và thêm cột `cv_id` vào `cv_data` (không tạo FK vật lý).
- `V11__r2_storage.sql`: thêm `logo_key`, `cover_key` vào `companies`.
- `V12__outbox_events.sql`: tạo bảng `outbox_events` phục vụ mẫu Transactional Outbox tới RabbitMQ.
- `V13__cv_templates.sql`: tạo bảng `cv_templates`, thêm `template_id` (FK vật lý tới `cv_templates.id`), `generated_pdf_key`, `generated_at` vào `cv_documents`.
- Các cột bổ sung hiện diện trên JPA entity (`CandidateProfile.is_open_for_job`, các cột `interview_*`/`submitted_cv`/`review_*` trên `JobApplication`, và `suggestion_cv_hash`/`suggestion_catalog_hash` trên `MatchCvLink`) được đưa vào bảng tương ứng và ghi nhận ở mục Open Questions vì chưa đọc trực tiếp file migration trung gian/sau V13.

Tổng cộng lược đồ cuối có **19 bảng**: `companies`, `recruiter_profiles`, `company_followers`, `candidate_profiles`, `cv_documents`, `cv_data`, `cv_templates`, `skills`, `jobs`, `job_skills`, `job_applications`, `application_status_history`, `application_notes`, `saved_jobs`, `matching_results`, `match_cv_link`, `match_jd_link`, `outbox_events`, `setting`. Các bảng đã DROP ở V4 (`cv_educations`, `cv_experiences`, `cv_projects`, `cv_skills`, `cv_certificates`) không vẽ.

### Bước 2. Xác định cột và kiểu SQL cho từng bảng

Mỗi bảng giữ nguyên tên cột và kiểu SQL chuẩn MySQL 8.4 theo DDL Flyway (`INT`, `BIGINT`, `VARCHAR(...)`, `TEXT`, `LONGTEXT`, `DECIMAL(...)`, `TINYINT(1)`, `BOOLEAN`, `DATE`, `DATETIME`, `TIMESTAMP`, `JSON`), kèm `nullable` và giá trị `default`.

### Bước 3. Xác định quan hệ giữa các bảng (bội số `1` hoặc `n`)

Theo quy tắc `0.2b`, mọi quan hệ dùng bội số `1` hoặc `n`:
- **6 quan hệ có FK vật lý (`logical: false`):**
  1. `company_followers` (n) → `companies` (1) qua `company_id → id` (`fk_company_followers_company`).
  2. `cv_documents` (n) → `cv_templates` (1) qua `template_id → id` (`fk_cv_documents_template`).
  3. `application_status_history` (n) → `job_applications` (1) qua `application_id → id` (`fk_app_hist_app`).
  4. `application_notes` (1) → `job_applications` (1) qua `application_id → id` (`fk_app_notes_app`, kèm UNIQUE).
  5. `saved_jobs` (n) → `candidate_profiles` (1) qua `candidate_id → id` (`fk_saved_jobs_candidate`).
  6. `saved_jobs` (n) → `jobs` (1) qua `job_id → id` (`fk_saved_jobs_job`).
- **14 quan hệ logic trong cùng CSDL (`logical: true`):**
  7. `recruiter_profiles` (n) → `companies` (1) qua `company_id → id`.
  8. `cv_documents` (n) → `candidate_profiles` (1) qua `candidate_id → id`.
  9. `cv_data` (n) → `candidate_profiles` (1) qua `candidate_id → id`.
  10. `cv_data` (n) → `cv_documents` (1) qua `cv_id → id`.
  11. `jobs` (n) → `companies` (1) qua `company_id → id`.
  12. `job_skills` (n) → `jobs` (1) qua `job_id → id`.
  13. `job_skills` (n) → `skills` (1) qua `skill_id → id`.
  14. `job_applications` (n) → `candidate_profiles` (1) qua `candidate_id → id`.
  15. `job_applications` (n) → `jobs` (1) qua `job_id → id`.
  16. `job_applications` (n) → `cv_documents` (1) qua `cv_id → id` (dùng lại từ `V10__multi_cv.sql` và `ApplicationServiceImpl`).
  17. `matching_results` (n) → `candidate_profiles` (1) qua `candidate_id → id`.
  18. `matching_results` (n) → `jobs` (1) qua `job_id → id`.
  19. `match_cv_link` (1) → `candidate_profiles` (1) qua `candidate_id → id` (`candidate_id` vừa là PK vừa tham chiếu 1-1).
  20. `match_jd_link` (1) → `jobs` (1) qua `job_id → id` (`job_id` vừa là PK vừa tham chiếu 1-1).
- **Tham chiếu chéo service (logical, chỉ ghi chú, không vẽ đường nối):**
  - Tới `hirelens_identity.users.id`: `candidate_profiles.user_id`, `recruiter_profiles.user_id`, `company_followers.user_id`, `companies.submitted_by_user_id`, `cv_templates.created_by`, `jobs.created_by`, `jobs.locked_by`, `application_status_history.actor_user_id`, `application_notes.updated_by`.
  - Tới `hirelens_interview.interview_sessions.id`: `job_applications.interview_session_id`.

### Bước 4. Xác định khóa chính, khóa ngoại và ràng buộc duy nhất

- Mọi bảng trừ `match_cv_link` (PK `candidate_id`) và `match_jd_link` (PK `job_id`) đều dùng khóa chính tự tăng `id`.
- Ràng buộc `UNIQUE`: `companies.name` (`uq_companies_name`), `company_followers(company_id, user_id)` (`uq_company_followers`), `candidate_profiles.user_id` (`uq_candidate_profiles_user`), `recruiter_profiles(user_id, company_id)` (`uq_recruiter_user_company`), `cv_templates.name` (`uk_cv_templates_name`), `skills.name` (`uq_skills_name`), `job_skills(job_id, skill_id)` (`uq_job_skills`), `job_applications(candidate_id, job_id)` (`uq_job_applications`), `application_notes.application_id` (`uq_app_notes_app`), `saved_jobs(candidate_id, job_id)` (`uq_saved_jobs`), `match_jd_link.jd_id` (`uq_match_jd_link_jd`), `outbox_events.event_id`.

### Bước 5. Loại bỏ dư thừa và ghi nhận điểm lệch tài liệu

- So với `docs/schema.dbml` (vẫn dừng ở ~V7): DBML thiếu `cv_documents` (bản tạo lại V10), `cv_templates`, `company_followers`, `application_status_history`, `application_notes`, `saved_jobs`, `outbox_events`, các cột mở rộng của `companies`/`jobs`/`job_applications`, và `candidate_profiles.is_open_for_job`; đồng thời gộp `users` (thuộc `hirelens_identity`) chung nhóm với `recruitment`. Biểu đồ vẽ chuẩn theo mã nguồn và Flyway hiện tại của `recruitment-service`.
- Cột `matching_results.cv_id` là cột số lưu vết từ V1, không còn dùng cho `cvmatch` (dùng `cvmatch_cv_id` + `candidate_id`) nên không vẽ quan hệ tới `cv_documents`.

Ta được biểu đồ thiết kế cơ sở dữ liệu recruitment-service (B1-RECRUITMENT):

---

## Bảng truy vết phần tử → file:dòng

| Phần tử | Nguồn (`file:dòng`) | Ghi chú |
|---|---|---|
| `companies` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:103`; `V9__common_features.sql:4-37`; `V11__r2_storage.sql:3-4` | Bảng gốc V1, mở rộng hồ sơ/duyệt V9, thêm R2 keys V11 |
| `recruiter_profiles` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:113-120` | FK `fk_recruiter_profiles_company` bị DROP tại `V4__cv_data.sql:125` |
| `company_followers` | `backend/recruitment-service/src/main/resources/db/migration/V9__common_features.sql:39-47` | FK vật lý `fk_company_followers_company` |
| `candidate_profiles` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:1-13`; `backend/recruitment-service/src/main/java/recruit/demo/entity/CandidateProfile.java:43` | Cột `is_open_for_job` lấy từ entity (`CandidateProfile.java:43`) |
| `cv_documents` | `backend/recruitment-service/src/main/resources/db/migration/V10__multi_cv.sql:4-12`; `V13__cv_templates.sql:18-22` | Bản V1 bị DROP tại `V4__cv_data.sql:123`; tạo lại V10; thêm FK `fk_cv_documents_template` tại V13 |
| `cv_data` | `backend/recruitment-service/src/main/resources/db/migration/V4__cv_data.sql:10-15`; `V10__multi_cv.sql:14,24-27` | EAV nội dung CV; thêm `cv_id` tại V10 |
| `cv_templates` | `backend/recruitment-service/src/main/resources/db/migration/V13__cv_templates.sql:2-16` | Mẫu CV CONFIG/DOCX |
| `skills` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:72-77` | Danh mục kỹ năng |
| `jobs` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:123-147`; `V9__common_features.sql:50-61` | FK `fk_jobs_company` bị DROP tại `V4__cv_data.sql:126` |
| `job_skills` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:149-158` | FKs bị DROP tại `V4__cv_data.sql:127-128` |
| `job_applications` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:160-176`; `V9__common_features.sql:64-66`; `backend/recruitment-service/src/main/java/recruit/demo/entity/JobApplication.java:47-63`; `backend/recruitment-service/src/main/java/recruit/demo/service/impl/ApplicationServiceImpl.java:645` | FKs bị DROP tại `V4__cv_data.sql:115,129-130`; `cv_id` trỏ logic `cv_documents.id` từ V10; cột `interview_*`, `submitted_cv`, `review_*` từ `JobApplication.java` |
| `application_status_history` | `backend/recruitment-service/src/main/resources/db/migration/V9__common_features.sql:68-79` | FK vật lý `fk_app_hist_app` |
| `application_notes` | `backend/recruitment-service/src/main/resources/db/migration/V9__common_features.sql:81-90` | FK vật lý `fk_app_notes_app`, quan hệ 1-1 (`uq_app_notes_app`) |
| `saved_jobs` | `backend/recruitment-service/src/main/resources/db/migration/V9__common_features.sql:93-102` | FK vật lý `fk_saved_jobs_candidate`, `fk_saved_jobs_job` |
| `matching_results` | `backend/recruitment-service/src/main/resources/db/migration/V1__schema.sql:178-199`; `V7__matching_results_cvmatch.sql:4-15` | FKs bị DROP tại `V4__cv_data.sql:116,131-132` |
| `match_cv_link` | `backend/recruitment-service/src/main/resources/db/migration/V6__cvmatch_links.sql:4-17`; `backend/recruitment-service/src/main/java/recruit/demo/entity/MatchCvLink.java:48-52` | Cột `suggestion_cv_hash`, `suggestion_catalog_hash` lấy từ `MatchCvLink.java` |
| `match_jd_link` | `backend/recruitment-service/src/main/resources/db/migration/V6__cvmatch_links.sql:19-32` | Đồng bộ JD sang `cvmatch` |
| `outbox_events` | `backend/recruitment-service/src/main/resources/db/migration/V12__outbox_events.sql:1-11` | Transactional outbox cho RabbitMQ |
| `setting` | `backend/recruitment-service/src/main/resources/db/migration/V4__cv_data.sql:4-8` | Cấu hình `CV_FIELD` |

---

## Open Questions

- `[cần xác nhận]` Chưa đọc trực tiếp được file migration Flyway (dự kiến V8/V14) do môi trường không cho phép liệt kê thư mục migration; cần đối chiếu file SQL cụ thể cho:
  1. `candidate_profiles.is_open_for_job` (kiểu `TINYINT(1) NOT NULL`, chưa rõ `DEFAULT` trong DDL; `src` tạm trỏ `CandidateProfile.java:43`).
  2. `job_applications.interview_score` (precision/scale `DECIMAL` trong DDL), `interview_completed_at`, `interview_session_id`, `submitted_cv`, `review_rating`, `review_note` (`src` tạm trỏ `JobApplication.java:47-63`).
  3. `match_cv_link.suggestion_cv_hash`, `suggestion_catalog_hash` (`src` tạm trỏ `MatchCvLink.java:48-52`).
