# B1-CVMATCH — Thiết kế CSDL cvmatch (PostgreSQL + pgvector)

## Các bước suy ra biểu đồ

- **Bước 1. Xác định các bảng thuộc CSDL `cvmatch`:** Áp dụng tuần tự toàn bộ 9 file migration SQL trong `ai-service/matching/service/migrations/` (`001_kb_snapshot.sql` → `009_cv_recommendable.sql`, kiểm chứng đối chiếu với `tests/integration/test_migrations.py`), thu được 31 bảng chia thành 5 nhóm:
  - Nhóm KB snapshot (`001`): `kb_version`, `skill_ontology`, `role_title_map`, `role_distance`, `major_group`, `ambiguous_aliases`.
  - Nhóm CV (`002`, `007`, `008`, `009`): `cv`, `cv_meta`, `cv_experience`, `cv_education`, `cv_bullet`, `cv_bullet_vector`, `cv_skill`, `cv_summary_sentence`, `cv_vector`, `cv_bm25_doc`.
  - Nhóm JD (`003`, `008`): `jd`, `jd_meta`, `jd_skill`, `jd_responsibility`, `jd_requirement_item`, `jd_vector`.
  - Nhóm dùng chung (`004`): `unknown_skill`, `ingest_log`.
  - Nhóm Retrieve & Rerank (`005`, `006`): `match_run`, `match_result`, `rerank_run`, `rerank_feature`, `rerank_result`, `bertscore_token_cache`, `bertscore_pair_cache`.
  - Bảng `schema_migrations` do `core/db.py` tự tạo để theo dõi migration nên không đưa vào ERD nghiệp vụ.
- **Bước 2. Xác định các cột và kiểu dữ liệu thật:** Lấy đúng tên cột và kiểu PostgreSQL + pgvector trong DDL (`UUID`, `TEXT`, `INT`, `SMALLINT`, `BIGINT`, `REAL`, `BOOLEAN`, `JSONB`, `BYTEA`, `TIMESTAMPTZ`, `NUMERIC(4,1)`). Theo quy ước hiển thị, các cột `halfvec(1024)` (`cv_vector.dense`, `cv_bullet_vector.dense`, `jd_responsibility.dense`, `jd_vector.dense`) được ghi kiểu `vector(1024)`; kiểu mảng `text[]` ghi là `TEXT ARRAY`.
- **Bước 3. Xác định quan hệ số lượng giữa các bảng:**
  - `kb_version` `1` – `n` với 5 bảng snapshot KB (`skill_ontology`, `role_title_map`, `role_distance`, `major_group`, `ambiguous_aliases`).
  - `cv` `1` – `1` với `cv_meta`, `cv_vector`, `cv_bm25_doc`; `cv` `1` – `n` với `cv_experience`, `cv_education`, `cv_bullet`, `cv_skill`, `cv_summary_sentence`; `cv_bullet` `1` – `1` với `cv_bullet_vector` và `1` – `n` với `cv_skill` (qua `bullet_id` nullable).
  - `jd` `1` – `1` với `jd_meta`, `jd_vector`; `jd` `1` – `n` với `jd_skill`, `jd_responsibility`, `jd_requirement_item` (qua cặp khóa `(jd_id, version)`).
  - `match_run` `1` – `n` `match_result` và `1` – `n` `rerank_run`; `rerank_run` `1` – `n` `rerank_feature` và `1` – `n` `rerank_result`.
- **Bước 4. Xác định khóa chính, khóa ngoại và tham chiếu chéo service:**
  - Giữ toàn bộ 24 khóa ngoại vật lý `REFERENCES` trong DDL (`logical: false`).
  - Bổ sung 2 quan hệ logic (`logical: true`): `cv_skill.skill_id → skill_ontology.skill_id` và `jd_skill.skill_id → skill_ontology.skill_id` (do `skill_ontology` có PK ghép `(ontology_version, skill_id)` nên DDL không đặt FK trực tiếp).
  - Tham chiếu liên service (`match_cv_link.cv_id`, `match_jd_link.jd_id` ở `recruitment-service`) chỉ đồng bộ qua HTTP, không vẽ trên sơ đồ.
- **Bước 5. Lược bớt cột phụ:** Để 31 bảng đọc được gọn trên khổ A4, giữ nguyên toàn bộ cột trên 25 bảng có ≤ 10 cột, và lược bớt một số cột phụ (JSON thô, log chi tiết, điểm đã chuẩn hóa) trên 6 bảng nhiều cột (`cv`, `cv_experience`, `jd`, `ingest_log`, `match_run`, `match_result`) nhưng vẫn giữ đủ PK, FK, cột vector và cột nghiệp vụ chính:
  - `cv`: lược `raw_json`, `anon_json`, `doc_text`, `flags`, `created_at`, `updated_at`.
  - `cv_experience`: lược `role_group_conf`, `role_group_src`, `dates_quality`.
  - `jd`: lược `norm_json`, `query_text`, `warnings`, `created_at`.
  - `ingest_log`: lược `errors`, `flags`, `detail`.
  - `match_run`: lược `config_json`, `config_hash`, `warnings`, `created_at`.
  - `match_result`: lược `n_dense`, `n_bm25`, `n_skill`, `n_resp`.

Ta được biểu đồ thiết kế CSDL cvmatch (PostgreSQL + pgvector):

## Bảng truy vết phần tử

| Phần tử | Loại | Nguồn truy vết |
|---|---|---|
| `kb_version`, `skill_ontology`, `role_title_map`, `role_distance`, `major_group`, `ambiguous_aliases` | Bảng KB (6 bảng) | `ai-service/matching/service/migrations/001_kb_snapshot.sql:5-61` |
| `cv`, `cv_meta`, `cv_experience`, `cv_education`, `cv_bullet`, `cv_skill`, `cv_vector`, `cv_bullet_vector`, `cv_bm25_doc` | Bảng CV (9 bảng) | `ai-service/matching/service/migrations/002_cv.sql:4-118`; `008_parallel_versions.sql:3-6`; `009_cv_recommendable.sql:3-4` |
| `cv_summary_sentence` | Bảng CV (1 bảng) | `ai-service/matching/service/migrations/007_summary_sentence.sql:3-11` |
| `jd`, `jd_meta`, `jd_skill`, `jd_responsibility`, `jd_requirement_item`, `jd_vector` | Bảng JD (6 bảng) | `ai-service/matching/service/migrations/003_jd.sql:4-89`; `008_parallel_versions.sql:7` |
| `unknown_skill`, `ingest_log` | Bảng dùng chung (2 bảng) | `ai-service/matching/service/migrations/004_common.sql:3-25` |
| `match_run`, `match_result` | Bảng Retrieve (2 bảng) | `ai-service/matching/service/migrations/005_retrieve.sql:3-36` |
| `rerank_run`, `rerank_feature`, `rerank_result`, `bertscore_token_cache`, `bertscore_pair_cache` | Bảng Rerank & Cache (5 bảng) | `ai-service/matching/service/migrations/006_rerank.sql:3-62` |
| 5 FK bảng KB → `kb_version` | FK vật lý | `001_kb_snapshot.sql:15,28,39,49,57` |
| 10 FK nhóm CV (`cv_meta`..`cv_bm25_doc`, `cv_summary_sentence`) | FK vật lý | `002_cv.sql:28,41,58,72,87,92,100,108,114`; `007_summary_sentence.sql:4` |
| 5 FK nhóm JD (`jd_meta`..`jd_vector`) | FK vật lý | `003_jd.sql:35,49,64,76,88` |
| 4 FK Retrieve & Rerank (`match_result`, `rerank_*`) | FK vật lý | `005_retrieve.sql:21`; `006_rerank.sql:5,17,28` |
| `cv_skill.skill_id`, `jd_skill.skill_id` → `skill_ontology.skill_id` | Quan hệ logic | `002_cv.sql:88`; `003_jd.sql:42` |

## Mâu thuẫn / khác biệt tài liệu và source

1. **Số bảng so với báo cáo:** `docs/reports/report_src/content_ch2.py:863-864` chỉ liệt kê 15 bảng chính và `content_missing.py:92-95` viết tắt `cv_bm` cho `cv_bm25_doc`, bỏ sót một số bảng phụ; DDL thực tế qua 9 file migration có đủ 31 bảng (không tính `schema_migrations`).
2. **Kiểu vector trong DDL vs ERD:** DDL dùng `halfvec(1024)` (float16 của pgvector) để tiết kiệm RAM/dung lượng, còn trên ERD chuẩn hóa hiển thị thành `vector(1024)` theo quy ước.

## Open questions

- Không có.
