-- Matching v2 (plan M01): bang chi muc cho retrieval ba nhanh, ma tran token BERTScore luu san, tieu chi JD,
-- ket qua retrieval / rerank theo tieu chi. Chi THEM bang / cot; bang v1 bi xoa o migration rieng khi chuyen han (M10).

-- ---------------------------------------------------------------------------------------- CV: span va the
-- Moi gach kinh nghiem / du an la mot span (thiet ke rerank muc 5). span_id on dinh theo phien ban CV:
-- E{item_idx}-b{pos} (kinh nghiem), P{item_idx}-b{pos} (du an).
ALTER TABLE cv_bullet ADD COLUMN span_id   text;
ALTER TABLE cv_bullet ADD COLUMN action    text CHECK (action IN ('LEAD', 'DESIGN', 'BUILD', 'OPERATE', 'TEST',
                                                                  'ANALYZE', 'SUPPORT', 'none'));
ALTER TABLE cv_bullet ADD COLUMN ownership text CHECK (ownership IN ('lead', 'own', 'contribute', 'assist'));
ALTER TABLE cv_bullet ADD COLUMN concepts  text[];
CREATE UNIQUE INDEX cv_bullet_span_uq ON cv_bullet (cv_id, span_id) WHERE span_id IS NOT NULL;

-- The boi canh / mien nghiep vu cua kinh nghiem (G1-G3).
ALTER TABLE cv_experience ADD COLUMN env_tags text[];
ALTER TABLE cv_experience ADD COLUMN domain   text;

-- Tong kinh nghiem di lam da khu chong lan (C1, loc cung min_years): total_exp_dated = moi muc co du ngay.
ALTER TABLE cv_meta ADD COLUMN total_exp_months int;
ALTER TABLE cv_meta ADD COLUMN total_exp_dated  boolean;

-- ---------------------------------------------------------------------------------------- CV: chi muc retrieval
-- Nhanh Role: thoi luong lien quan da khu chong lan theo tung nhom dich (thiet ke retrieval muc 6.1).
CREATE TABLE cv_role_fit (
    target_group     text NOT NULL,
    cv_id            uuid NOT NULL REFERENCES cv ON DELETE CASCADE,
    relevant_months  real NOT NULL CHECK (relevant_months > 0),
    last_relevant_ym text CHECK (last_relevant_ym ~ '^\d{4}-\d{2}$'),
    has_undated      boolean NOT NULL DEFAULT false,
    PRIMARY KEY (target_group, cv_id)
);
CREATE INDEX cv_role_fit_rank_idx ON cv_role_fit (target_group, relevant_months DESC);
CREATE INDEX cv_role_fit_cv_idx ON cv_role_fit (cv_id);

-- Nhanh Skill + A1-A4: muc bang chung 1,0 (dung trong kinh nghiem / du an) | 0,6 (chi liet ke).
-- Muc 0,8 (concept con) tinh luc truy van, khong luu. Span phu dinh khong tao dong.
CREATE TABLE cv_skill_evidence (
    concept_id text NOT NULL,
    cv_id      uuid NOT NULL REFERENCES cv ON DELETE CASCADE,
    level      real NOT NULL CHECK (level IN (1.0, 0.6)),
    section    text NOT NULL CHECK (section IN ('experience', 'project', 'skills', 'summary')),
    span_id    text,
    last_ym    text CHECK (last_ym ~ '^\d{4}-\d{2}$'),
    PRIMARY KEY (concept_id, cv_id)
);
CREATE INDEX cv_skill_evidence_cv_idx ON cv_skill_evidence (cv_id);

-- Ky nang ngoai KB: full-text sau khi doi ky hieu (patterns/tech_symbols.yaml).
CREATE TABLE cv_text_search (
    cv_id      uuid PRIMARY KEY REFERENCES cv ON DELETE CASCADE,
    tsv_work   tsvector NOT NULL,
    tsv_skills tsvector NOT NULL
);
CREATE INDEX cv_text_search_work_idx   ON cv_text_search USING gin (tsv_work);
CREATE INDEX cv_text_search_skills_idx ON cv_text_search USING gin (tsv_skills);

-- Nhanh Semantic: HNSW tren vector tai lieu CV (bge-m3 goc).
CREATE INDEX cv_vector_dense_hnsw ON cv_vector USING hnsw (dense halfvec_cosine_ops) WITH (m = 16, ef_construction = 200);

-- ---------------------------------------------------------------------------------------- CV: ma tran token BERTScore
-- Du lieu chinh (khong phai cache): ghi cung transaction nap CV, xoa theo CV.
-- span_key: span_id cua gach, hoac 'title:<item_idx>' cho chuc danh. part: phan thu may khi span > max_tokens.
CREATE TABLE cv_span_tokens (
    cv_id       uuid NOT NULL REFERENCES cv ON DELETE CASCADE,
    span_key    text NOT NULL,
    part        smallint NOT NULL DEFAULT 0,
    model_rev   text NOT NULL,                     -- BertScoreConfig.key()
    n_tokens    int NOT NULL,
    tokens_json jsonb NOT NULL,                    -- [[token, start, end], ...] offset ky tu tren van ban da chuan bi
    emb         bytea NOT NULL,                    -- zstd(float16, n_tokens x 1024, chuan hoa L2)
    PRIMARY KEY (cv_id, span_key, part, model_rev)
);

-- ---------------------------------------------------------------------------------------- JD: tieu chi
CREATE TABLE jd_query (
    jd_id         text NOT NULL,
    version       int NOT NULL,
    target_groups jsonb NOT NULL DEFAULT '[]'::jsonb,   -- [{group, conf}], toi da 2
    query_text    text,
    PRIMARY KEY (jd_id, version),
    FOREIGN KEY (jd_id, version) REFERENCES jd ON DELETE CASCADE
);

-- Thiet ke rerank muc 4. type: responsibility | title_level | skill_group | experience_total | experience_relevant |
-- skill_duration | context_duration | domain | education | certification | language.
CREATE TABLE jd_criterion (
    jd_id           text NOT NULL,
    version         int NOT NULL,
    criterion_id    text NOT NULL,
    type            text NOT NULL CHECK (type IN ('responsibility', 'title_level', 'skill_group', 'experience_total',
                                                  'experience_relevant', 'skill_duration', 'context_duration',
                                                  'domain', 'education', 'certification', 'language')),
    required        boolean NOT NULL,
    critical        boolean NOT NULL DEFAULT false,
    group_no        int,                            -- nhom OR (skill_group)
    text_raw        text NOT NULL,
    action          text CHECK (action IN ('LEAD', 'DESIGN', 'BUILD', 'OPERATE', 'TEST', 'ANALYZE', 'SUPPORT')),
    object_concepts text[],
    fields          jsonb NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (jd_id, version, criterion_id),
    FOREIGN KEY (jd_id, version) REFERENCES jd ON DELETE CASCADE
);

-- Posting nhanh Skill chieu CV -> JD: concept -> nhom bat buoc cua JD.
CREATE TABLE jd_skill_requirement (
    concept_id text NOT NULL,
    jd_id      text NOT NULL,
    version    int NOT NULL,
    group_no   int NOT NULL,
    required   boolean NOT NULL,
    PRIMARY KEY (concept_id, jd_id, version, group_no),
    FOREIGN KEY (jd_id, version) REFERENCES jd ON DELETE CASCADE
);

CREATE TABLE jd_criterion_tokens (
    jd_id        text NOT NULL,
    version      int NOT NULL,
    criterion_id text NOT NULL,                    -- hoac 'title'
    part         smallint NOT NULL DEFAULT 0,
    model_rev    text NOT NULL,
    n_tokens     int NOT NULL,
    tokens_json  jsonb NOT NULL,
    emb          bytea NOT NULL,
    PRIMARY KEY (jd_id, version, criterion_id, part, model_rev),
    FOREIGN KEY (jd_id, version) REFERENCES jd ON DELETE CASCADE
);

-- ---------------------------------------------------------------------------------------- ket qua
CREATE TABLE retrieval_candidate (
    run_id      uuid NOT NULL REFERENCES match_run ON DELETE CASCADE,
    item_id     text NOT NULL,
    final_rank  int NOT NULL,
    rrf         real,                              -- NULL khi bo qua retrieval (applicant <= bypass_max)
    rank_role   int,
    rank_skill  int,
    rank_sem    int,
    score_role  real,
    score_skill real,
    score_sem   real,
    PRIMARY KEY (run_id, item_id),
    UNIQUE (run_id, final_rank)
);

ALTER TABLE rerank_run ADD COLUMN model_rev text;
ALTER TABLE rerank_run ADD COLUMN degraded  text;
ALTER TABLE rerank_result ADD COLUMN band  text CHECK (band IN ('high', 'mid', 'low'));
ALTER TABLE rerank_result ADD COLUMN gated boolean NOT NULL DEFAULT false;
ALTER TABLE rerank_result ADD COLUMN model text CHECK (model IN ('F', 'L'));

CREATE TABLE rerank_criterion (
    run_id       uuid NOT NULL REFERENCES rerank_run ON DELETE CASCADE,
    item_id      text NOT NULL,
    criterion_id text NOT NULL,
    status       text NOT NULL CHECK (status IN ('met', 'partial', 'not_met', 'unknown')),
    value        jsonb NOT NULL DEFAULT '{}'::jsonb,
    evidence     jsonb NOT NULL DEFAULT '[]'::jsonb,
    PRIMARY KEY (run_id, item_id, criterion_id)
);
