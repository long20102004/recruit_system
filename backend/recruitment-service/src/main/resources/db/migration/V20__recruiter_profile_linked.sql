-- specs/012: thành viên công ty chuyển sang users.company_id (identity). Dòng đã chép thì linked = 1.
ALTER TABLE recruiter_profiles ADD COLUMN linked TINYINT(1) NOT NULL DEFAULT 0;
-- Một người một công ty: chỉ dòng tạo sớm nhất được chép.
UPDATE recruiter_profiles rp
JOIN recruiter_profiles first ON first.user_id = rp.user_id
    AND (first.created_at < rp.created_at OR (first.created_at = rp.created_at AND first.id < rp.id))
SET rp.linked = 1;
CREATE INDEX idx_recruiter_profiles_linked ON recruiter_profiles (linked);
