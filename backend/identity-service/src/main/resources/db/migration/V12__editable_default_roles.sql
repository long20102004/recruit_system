-- specs/012: SUPER_ADMIN, ADMIN, CANDIDATE sửa được (SUPER_ADMIN không xoá được) nên ma trận của chúng thành dữ liệu thật.
INSERT IGNORE INTO role_screen_actions (role_id, screen_id, action_code)
SELECT r.id, sa.screen_id, sa.action_code
FROM roles r JOIN screens s ON s.portal = r.portal JOIN screen_actions sa ON sa.screen_id = s.id
WHERE r.scope = 'FIXED';

-- FIXED → DEFAULT: vai trò mặc định, cấp tự động theo loại tài khoản.
ALTER TABLE roles DROP CHECK chk_roles_scope;
UPDATE roles SET scope = 'DEFAULT' WHERE scope = 'FIXED';
ALTER TABLE roles
    MODIFY scope VARCHAR(16) NOT NULL COMMENT 'DEFAULT: cấp tự động theo loại tài khoản; SYSTEM: SUPER_ADMIN tạo cho mọi công ty; COMPANY: của một công ty',
    ADD CONSTRAINT chk_roles_scope CHECK ((scope = 'COMPANY' AND company_id IS NOT NULL AND portal = 'COMPANY')
        OR (scope = 'SYSTEM' AND company_id IS NULL AND portal = 'COMPANY')
        OR (scope = 'DEFAULT' AND company_id IS NULL));
