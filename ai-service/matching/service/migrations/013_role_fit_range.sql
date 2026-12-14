-- M12 D-2 (retrieve-2.1): nhanh Role cham rel x fit(thang lien quan, khoang muc tieu cua JD) va pha hoa theo ti le
-- thang lien quan / tong thang di lam trong cua so. Dong cu (prep-2.0) de NULL: truy van coi raw_months = relevant_months.
ALTER TABLE cv_role_fit ADD COLUMN raw_months  real CHECK (raw_months > 0);
ALTER TABLE cv_role_fit ADD COLUMN work_months real CHECK (work_months > 0);

-- M12 D-2 buoc 5: nhom nghe du phong bang cosine bge-m3 voi tam nhom (chuc danh va tu khoa deu truot).
ALTER TABLE cv_experience DROP CONSTRAINT cv_experience_role_group_src_check;
ALTER TABLE cv_experience ADD CONSTRAINT cv_experience_role_group_src_check
    CHECK (role_group_src IN ('rule', 'keyword', 'embed'));
