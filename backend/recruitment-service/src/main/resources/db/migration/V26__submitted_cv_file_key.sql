-- Tệp CV đúng như lúc nộp đơn. Nội dung đã chụp nằm ở submitted_cv (V19).
-- Đơn nộp trước migration này để NULL: không biết CV lúc nộp nên vẫn đọc CV hiện tại của ứng viên.
ALTER TABLE job_applications
    ADD COLUMN submitted_cv_file_key VARCHAR(512) NULL,
    ADD INDEX idx_job_applications_submitted_cv_file_key (submitted_cv_file_key);
