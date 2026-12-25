-- Mọi nhóm nghề nêu trong chức danh ghép ("System Engineer and Business Analyst" -> DevOps, Business). Chức danh một
-- nghề để rỗng. Dòng cũ để rỗng cho tới khi `cvmatch reprocess cv`.
ALTER TABLE cv_experience ADD COLUMN title_role_groups text[] NOT NULL DEFAULT '{}';
