-- S09: truong hoc (C2), GPA (C3), ngoai ngu (C4) - prep-1.3, rr-1.3.
-- CV: khong luu ten truong, chi the truong theo config/patterns/schools.yaml (NULL = CV khong ghi truong; {} = truong
-- ngoai danh muc). GPA quy ve [0, 1] (= GPA thang 4 / 4; thang 10 doi theo moc xep loai), gpa_scale la thang goc de
-- hien thi (4, 10, 100; 0 = chi co xep loai "Khá", "Giỏi", ...).
ALTER TABLE cv_education ADD COLUMN school_tags text[];
ALTER TABLE cv_education ADD COLUMN gpa real CHECK (gpa BETWEEN 0 AND 1);
ALTER TABLE cv_education ADD COLUMN gpa_scale real;

-- Moi diem ngoai ngu doc duoc trong CV, quy ve thang CEFR chung (A1 = 1 ... C2 = 6).
CREATE TABLE cv_language (
    cv_id uuid NOT NULL REFERENCES cv ON DELETE CASCADE,
    idx   int NOT NULL,
    lang  text NOT NULL,
    test  text NOT NULL,
    score real NOT NULL,
    cefr  real NOT NULL CHECK (cefr BETWEEN 0 AND 6),
    text  text NOT NULL,
    PRIMARY KEY (cv_id, idx)
);

-- JD: the truong uu tien, GPA toi thieu, yeu cau ngoai ngu [{lang, cefr, text}].
ALTER TABLE jd_meta ADD COLUMN school_tags text[];
ALTER TABLE jd_meta ADD COLUMN gpa_min real CHECK (gpa_min BETWEEN 0 AND 1);
ALTER TABLE jd_meta ADD COLUMN gpa_min_scale real;
ALTER TABLE jd_meta ADD COLUMN lang_req jsonb;
