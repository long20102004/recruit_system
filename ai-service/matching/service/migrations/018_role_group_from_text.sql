-- Nguồn 'text': nhóm nghề chỉ đoán từ phần mô tả công việc (tách khỏi 'embed' = chức danh gần giống chức danh mẫu).
-- Nhóm đoán kiểu này không được dùng để kết luận "không đạt số năm đúng nghề".
ALTER TABLE cv_experience DROP CONSTRAINT cv_experience_role_group_src_check;
ALTER TABLE cv_experience ADD CONSTRAINT cv_experience_role_group_src_check
    CHECK (role_group_src IN ('rule', 'keyword', 'embed', 'skills', 'text'));
