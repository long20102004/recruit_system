CREATE TABLE cv_import_batches (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    company_id INT NOT NULL,
    name VARCHAR(255) NOT NULL,
    consent_at DATETIME(6) NOT NULL,
    created_by INT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    INDEX idx_cv_import_batches_company (company_id),
    CONSTRAINT fk_cv_import_batch_company FOREIGN KEY (company_id) REFERENCES companies(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE cv_import_runs (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    batch_id INT NOT NULL,
    status VARCHAR(16) NOT NULL,
    total_jobs INT NOT NULL DEFAULT 0,
    done_jobs INT NOT NULL DEFAULT 0,
    skipped_items INT NOT NULL DEFAULT 0,
    created_by INT NOT NULL,
    started_at DATETIME(6) NOT NULL,
    finished_at DATETIME(6) NULL,
    INDEX idx_cv_import_runs_batch (batch_id),
    CONSTRAINT fk_cv_import_run_batch FOREIGN KEY (batch_id) REFERENCES cv_import_batches(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE cv_import_items (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    batch_id INT NOT NULL,
    company_id INT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_key VARCHAR(512) NULL,
    file_size BIGINT NOT NULL,
    file_sha256 CHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL,
    error_code VARCHAR(32) NULL,
    attempts INT NOT NULL DEFAULT 0,
    next_attempt_at DATETIME(6) NULL,
    locked_at DATETIME(6) NULL,
    full_name VARCHAR(255) NULL,
    email VARCHAR(255) NULL,
    phone VARCHAR(50) NULL,
    profile_json JSON NULL,
    cvmatch_cv_id VARCHAR(64) NULL,
    sync_status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    matched_run_id INT NULL,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    expires_at DATETIME(6) NOT NULL,
    UNIQUE KEY uk_cv_import_company_sha (company_id, file_sha256),
    INDEX idx_cv_import_item_queue (status, next_attempt_at),
    INDEX idx_cv_import_item_batch (batch_id),
    INDEX idx_cv_import_item_expiry (expires_at),
    CONSTRAINT fk_cv_import_item_batch FOREIGN KEY (batch_id) REFERENCES cv_import_batches(id),
    CONSTRAINT fk_cv_import_item_company FOREIGN KEY (company_id) REFERENCES companies(id),
    CONSTRAINT fk_cv_import_item_run FOREIGN KEY (matched_run_id) REFERENCES cv_import_runs(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE cv_import_matches (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    item_id INT NOT NULL,
    job_id INT NOT NULL,
    run_id INT NOT NULL,
    score DECIMAL(6,2) NOT NULL,
    band VARCHAR(8) NOT NULL,
    cap_applied TINYINT(1) NOT NULL DEFAULT 0,
    met JSON NULL,
    partial JSON NULL,
    missing JSON NULL,
    jd_hash VARCHAR(64) NOT NULL,
    cvmatch_run_id VARCHAR(64) NOT NULL,
    explanation_json JSON NULL,
    UNIQUE KEY uk_cv_import_match_item_job (item_id, job_id),
    INDEX idx_cv_import_match_job_score (job_id, score),
    CONSTRAINT fk_cv_import_match_item FOREIGN KEY (item_id) REFERENCES cv_import_items(id),
    CONSTRAINT fk_cv_import_match_job FOREIGN KEY (job_id) REFERENCES jobs(id),
    CONSTRAINT fk_cv_import_match_run FOREIGN KEY (run_id) REFERENCES cv_import_runs(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
