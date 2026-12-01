-- specs/013: thông tin công ty khai lúc đăng ký; công ty chỉ được tạo ở recruitment sau khi xác thực email và đăng nhập.
CREATE TABLE company_registrations (
    user_id INT PRIMARY KEY,
    company_name VARCHAR(255) NOT NULL,
    business_model VARCHAR(16) NOT NULL,
    company_size VARCHAR(80) NULL,
    industry VARCHAR(120) NULL,
    website VARCHAR(255) NULL,
    description TEXT NULL,
    terms_accepted_at DATETIME NOT NULL,
    CONSTRAINT fk_company_registration_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT chk_company_registration_model CHECK (business_model IN ('IN_HOUSE', 'AGENCY'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
