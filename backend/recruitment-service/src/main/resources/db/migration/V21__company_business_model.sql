-- specs/013: mô hình hoạt động khai lúc đăng ký (IN_HOUSE: tuyển nội bộ, AGENCY: dịch vụ tuyển dụng).
ALTER TABLE companies ADD COLUMN business_model VARCHAR(16) NULL,
    ADD CONSTRAINT chk_companies_business_model CHECK (business_model IN ('IN_HOUSE', 'AGENCY'));
