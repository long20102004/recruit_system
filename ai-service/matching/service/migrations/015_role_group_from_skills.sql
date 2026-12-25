-- Xếp nhóm nghề mới (role_classifier): bỏ đếm từ khoá trong câu mô tả; thêm nguồn 'skills' (kỹ năng trong chính
-- mục đó bỏ phiếu, cho chức danh chung chung như "Developer"). Giữ 'keyword' để dòng cũ vẫn hợp lệ.
ALTER TABLE cv_experience DROP CONSTRAINT cv_experience_role_group_src_check;
ALTER TABLE cv_experience ADD CONSTRAINT cv_experience_role_group_src_check
    CHECK (role_group_src IN ('rule', 'keyword', 'embed', 'skills'));
