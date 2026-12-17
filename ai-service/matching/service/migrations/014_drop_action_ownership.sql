-- rr-4.0: rerank khong con dung dong tu / muc so huu cua gach CV va hanh dong cua tieu chi JD
-- (phu thuoc cach viet, bo phan loai sai nhieu). Xoa cot de chi con mot cach doc du lieu.
ALTER TABLE cv_bullet DROP COLUMN IF EXISTS action;
ALTER TABLE cv_bullet DROP COLUMN IF EXISTS ownership;
ALTER TABLE jd_criterion DROP COLUMN IF EXISTS action;
