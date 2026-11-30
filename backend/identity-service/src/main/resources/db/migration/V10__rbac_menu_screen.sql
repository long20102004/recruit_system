-- specs/012: phân quyền theo màn hình × hành động, nhiều vai trò cho một người, vai trò hệ thống và vai trò công ty.
-- ADMIN (quản trị nền tảng) thành SUPER_ADMIN, RECRUITER thành ADMIN của công ty; users.role thành loại tài khoản.

-- Ma trận cũ (specs/004) giữ lại để đối chiếu, không còn dùng.
ALTER TABLE users DROP FOREIGN KEY fk_users_role;
RENAME TABLE role_permissions TO legacy_role_permissions, roles TO legacy_roles, permissions TO legacy_permissions;

ALTER TABLE users DROP CHECK chk_users_role, CHANGE COLUMN role account_type VARCHAR(32) NOT NULL DEFAULT 'CANDIDATE';
UPDATE users SET account_type = 'SYSTEM' WHERE account_type = 'ADMIN';
UPDATE users SET account_type = 'COMPANY' WHERE account_type = 'RECRUITER';
ALTER TABLE users
    ADD CONSTRAINT chk_users_account_type CHECK (account_type IN ('CANDIDATE', 'COMPANY', 'SYSTEM')),
    ADD COLUMN company_id INT NULL COMMENT 'id công ty ở recruitment-service (không có FK)';

CREATE TABLE action_types (
    code       VARCHAR(16) NOT NULL PRIMARY KEY,
    name       VARCHAR(50) NOT NULL,
    sort_order INT         NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE screens (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    code        VARCHAR(64)  NOT NULL COMMENT 'dùng trong @PreAuthorize, không đổi được',
    name        VARCHAR(150) NOT NULL,
    portal      VARCHAR(32)  NOT NULL,
    built_in    TINYINT(1)   NOT NULL DEFAULT 0 COMMENT '1: code đang dùng, không xoá được',
    active      TINYINT(1)   NOT NULL DEFAULT 1,
    sort_order  INT          NOT NULL DEFAULT 0,
    CONSTRAINT uq_screens_code UNIQUE (code),
    CONSTRAINT chk_screens_portal CHECK (portal IN ('CANDIDATE', 'COMPANY', 'SYSTEM'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Hành động màn hình hỗ trợ.
CREATE TABLE screen_actions (
    screen_id   INT         NOT NULL,
    action_code VARCHAR(16) NOT NULL,
    PRIMARY KEY (screen_id, action_code),
    CONSTRAINT fk_screen_actions_screen FOREIGN KEY (screen_id) REFERENCES screens (id) ON DELETE CASCADE,
    CONSTRAINT fk_screen_actions_action FOREIGN KEY (action_code) REFERENCES action_types (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Route FE thuộc màn hình và hành động cần có để mở.
CREATE TABLE screen_routes (
    screen_id   INT          NOT NULL,
    path        VARCHAR(190) NOT NULL,
    action_code VARCHAR(16)  NOT NULL,
    PRIMARY KEY (screen_id, path),
    CONSTRAINT fk_screen_routes_action FOREIGN KEY (screen_id, action_code)
        REFERENCES screen_actions (screen_id, action_code) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE menus (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    code       VARCHAR(64)  NOT NULL,
    name       VARCHAR(150) NOT NULL,
    parent_id  INT          NULL,
    portal     VARCHAR(32)  NOT NULL,
    position   VARCHAR(16)  NOT NULL,
    icon       VARCHAR(50)  NULL,
    sort_order INT          NOT NULL DEFAULT 0,
    visible    TINYINT(1)   NOT NULL DEFAULT 1,
    screen_id  INT          NULL COMMENT 'NULL: nhóm, hoặc liên kết tới trang không phân quyền',
    link_path  VARCHAR(190) NULL,
    CONSTRAINT uq_menus_code UNIQUE (code),
    CONSTRAINT fk_menus_parent FOREIGN KEY (parent_id) REFERENCES menus (id),
    CONSTRAINT fk_menus_screen FOREIGN KEY (screen_id) REFERENCES screens (id),
    CONSTRAINT chk_menus_portal CHECK (portal IN ('CANDIDATE', 'COMPANY', 'SYSTEM')),
    CONSTRAINT chk_menus_position CHECK (position IN ('HEADER', 'SIDEBAR'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE roles (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    code        VARCHAR(64)  NOT NULL,
    name        VARCHAR(100) NOT NULL,
    description VARCHAR(255) NULL,
    scope       VARCHAR(16)  NOT NULL COMMENT 'FIXED: đủ mọi ô của khu, không sửa; SYSTEM: SUPER_ADMIN tạo cho mọi công ty; COMPANY: của một công ty',
    portal      VARCHAR(32)  NOT NULL,
    company_id  INT          NULL,
    company_key INT AS (COALESCE(company_id, 0)) STORED,
    status      VARCHAR(16)  NOT NULL DEFAULT 'ACTIVE',
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_roles_company_code UNIQUE (company_key, code),
    CONSTRAINT chk_roles_scope CHECK ((scope = 'COMPANY' AND company_id IS NOT NULL AND portal = 'COMPANY')
        OR (scope = 'SYSTEM' AND company_id IS NULL AND portal = 'COMPANY')
        OR (scope = 'FIXED' AND company_id IS NULL)),
    CONSTRAINT chk_roles_portal CHECK (portal IN ('CANDIDATE', 'COMPANY', 'SYSTEM')),
    CONSTRAINT chk_roles_status CHECK (status IN ('ACTIVE', 'HIDDEN'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE role_screen_actions (
    role_id     INT         NOT NULL,
    screen_id   INT         NOT NULL,
    action_code VARCHAR(16) NOT NULL,
    PRIMARY KEY (role_id, screen_id, action_code),
    CONSTRAINT fk_rsa_role FOREIGN KEY (role_id) REFERENCES roles (id) ON DELETE CASCADE,
    CONSTRAINT fk_rsa_screen_action FOREIGN KEY (screen_id, action_code)
        REFERENCES screen_actions (screen_id, action_code) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE user_roles (
    user_id INT NOT NULL,
    role_id INT NOT NULL,
    PRIMARY KEY (user_id, role_id),
    CONSTRAINT fk_user_roles_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT fk_user_roles_role FOREIGN KEY (role_id) REFERENCES roles (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO action_types (code, name, sort_order) VALUES
('VIEW', 'Xem', 10), ('EDIT', 'Thêm / sửa', 20), ('DELETE', 'Xoá', 30);

INSERT INTO roles (code, name, description, scope, portal) VALUES
('SUPER_ADMIN', 'Quản trị nền tảng', 'Đủ quyền khu hệ thống', 'FIXED', 'SYSTEM'),
('ADMIN', 'Quản trị công ty', 'Đủ quyền trong công ty của mình', 'FIXED', 'COMPANY'),
('CANDIDATE', 'Ứng viên', 'Tìm việc, quản lý CV, ứng tuyển, luyện phỏng vấn', 'FIXED', 'CANDIDATE');

INSERT INTO user_roles (user_id, role_id)
SELECT u.id, r.id FROM users u JOIN roles r ON r.scope = 'FIXED' AND r.portal = u.account_type
WHERE u.role_chosen = 1 OR u.account_type <> 'CANDIDATE';

INSERT INTO screens (code, name, portal, built_in, sort_order) VALUES
('CAN_HOME', 'Tổng quan', 'CANDIDATE', 1, 10),
('CAN_SAVED_JOBS', 'Việc đã lưu', 'CANDIDATE', 1, 20),
('CAN_MATCHING', 'Việc phù hợp', 'CANDIDATE', 1, 30),
('CAN_CV', 'CV của tôi', 'CANDIDATE', 1, 40),
('CAN_APPLICATIONS', 'Đơn ứng tuyển', 'CANDIDATE', 1, 50),
('CAN_INTERVIEW', 'Phỏng vấn', 'CANDIDATE', 1, 60),
('COM_HOME', 'Tổng quan tuyển dụng', 'COMPANY', 1, 70),
('COM_JOBS', 'Tin tuyển dụng', 'COMPANY', 1, 80),
('COM_APPLICATIONS', 'Đơn ứng tuyển', 'COMPANY', 1, 90),
('COM_MATCHING', 'Xếp hạng matching', 'COMPANY', 1, 100),
('COM_INTERVIEW_RESULTS', 'Kết quả phỏng vấn', 'COMPANY', 1, 110),
('COM_QUESTIONS', 'Ngân hàng câu hỏi', 'COMPANY', 1, 120),
('COM_CV_SEARCH', 'Tìm & lưu CV', 'COMPANY', 1, 130),
('COM_COMPANY', 'Hồ sơ công ty', 'COMPANY', 1, 140),
('COM_MEMBERS', 'Thành viên', 'COMPANY', 1, 150),
('COM_ROLES', 'Vai trò & phân quyền công ty', 'COMPANY', 1, 160),
('SYS_HOME', 'Tổng quan quản trị', 'SYSTEM', 1, 170),
('SYS_COMPANIES', 'Duyệt công ty', 'SYSTEM', 1, 180),
('SYS_JOBS', 'Tin tuyển dụng', 'SYSTEM', 1, 190),
('SYS_USERS', 'Người dùng', 'SYSTEM', 1, 200),
('SYS_QUESTIONS', 'Ngân hàng câu hỏi', 'SYSTEM', 1, 210),
('SYS_CV_TEMPLATES', 'Mẫu CV', 'SYSTEM', 1, 220),
('SYS_ROLES', 'Vai trò hệ thống & ma trận', 'SYSTEM', 1, 230),
('SYS_MENUS', 'Menu', 'SYSTEM', 1, 240),
('SYS_SCREENS', 'Màn hình', 'SYSTEM', 1, 250),
('SYS_ACTIONS', 'Hành động', 'SYSTEM', 1, 260),
('SYS_DATA_ACCESS', 'Truy cập dữ liệu toàn hệ thống (không có trang)', 'SYSTEM', 1, 270);

INSERT INTO screen_actions (screen_id, action_code)
SELECT s.id, v.a FROM screens s JOIN (
    SELECT 'CAN_HOME' AS c, 'VIEW' AS a
    UNION ALL SELECT 'CAN_SAVED_JOBS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'CAN_SAVED_JOBS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'CAN_SAVED_JOBS' AS c, 'DELETE' AS a
    UNION ALL SELECT 'CAN_MATCHING' AS c, 'VIEW' AS a
    UNION ALL SELECT 'CAN_MATCHING' AS c, 'EDIT' AS a
    UNION ALL SELECT 'CAN_CV' AS c, 'VIEW' AS a
    UNION ALL SELECT 'CAN_CV' AS c, 'EDIT' AS a
    UNION ALL SELECT 'CAN_CV' AS c, 'DELETE' AS a
    UNION ALL SELECT 'CAN_APPLICATIONS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'CAN_APPLICATIONS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'CAN_APPLICATIONS' AS c, 'DELETE' AS a
    UNION ALL SELECT 'CAN_INTERVIEW' AS c, 'VIEW' AS a
    UNION ALL SELECT 'CAN_INTERVIEW' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_HOME' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_JOBS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_JOBS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_JOBS' AS c, 'DELETE' AS a
    UNION ALL SELECT 'COM_APPLICATIONS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_APPLICATIONS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_MATCHING' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_MATCHING' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_INTERVIEW_RESULTS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_QUESTIONS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_CV_SEARCH' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_COMPANY' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_COMPANY' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_MEMBERS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_MEMBERS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_MEMBERS' AS c, 'DELETE' AS a
    UNION ALL SELECT 'COM_ROLES' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_ROLES' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_ROLES' AS c, 'DELETE' AS a
    UNION ALL SELECT 'SYS_HOME' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_COMPANIES' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_COMPANIES' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_JOBS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_JOBS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_USERS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_USERS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_QUESTIONS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_QUESTIONS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_QUESTIONS' AS c, 'DELETE' AS a
    UNION ALL SELECT 'SYS_CV_TEMPLATES' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_CV_TEMPLATES' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_CV_TEMPLATES' AS c, 'DELETE' AS a
    UNION ALL SELECT 'SYS_ROLES' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_ROLES' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_ROLES' AS c, 'DELETE' AS a
    UNION ALL SELECT 'SYS_MENUS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_MENUS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_MENUS' AS c, 'DELETE' AS a
    UNION ALL SELECT 'SYS_SCREENS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_SCREENS' AS c, 'EDIT' AS a
    UNION ALL SELECT 'SYS_SCREENS' AS c, 'DELETE' AS a
    UNION ALL SELECT 'SYS_ACTIONS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_DATA_ACCESS' AS c, 'VIEW' AS a
    UNION ALL SELECT 'SYS_DATA_ACCESS' AS c, 'EDIT' AS a
) v ON v.c = s.code;

INSERT INTO screen_routes (screen_id, path, action_code)
SELECT s.id, v.p, v.a FROM screens s JOIN (
    SELECT 'CAN_HOME' AS c, '/candidate' AS p, 'VIEW' AS a
    UNION ALL SELECT 'CAN_HOME' AS c, '/candidate/alerts' AS p, 'VIEW' AS a
    UNION ALL SELECT 'CAN_SAVED_JOBS' AS c, '/candidate/saved' AS p, 'VIEW' AS a
    UNION ALL SELECT 'CAN_MATCHING' AS c, '/candidate/matching' AS p, 'VIEW' AS a
    UNION ALL SELECT 'CAN_MATCHING' AS c, '/candidate/jobs/:jobId' AS p, 'VIEW' AS a
    UNION ALL SELECT 'CAN_CV' AS c, '/candidate/cvs' AS p, 'VIEW' AS a
    UNION ALL SELECT 'CAN_CV' AS c, '/candidate/cv' AS p, 'EDIT' AS a
    UNION ALL SELECT 'CAN_CV' AS c, '/candidate/cv/edit' AS p, 'EDIT' AS a
    UNION ALL SELECT 'CAN_APPLICATIONS' AS c, '/candidate/applications' AS p, 'VIEW' AS a
    UNION ALL SELECT 'CAN_INTERVIEW' AS c, '/candidate/interview' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_HOME' AS c, '/recruiter' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_JOBS' AS c, '/recruiter/jobs' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_JOBS' AS c, '/recruiter/jobs/new' AS p, 'EDIT' AS a
    UNION ALL SELECT 'COM_JOBS' AS c, '/recruiter/jobs/:id/edit' AS p, 'EDIT' AS a
    UNION ALL SELECT 'COM_APPLICATIONS' AS c, '/recruiter/candidates' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_APPLICATIONS' AS c, '/recruiter/candidates/:id' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_MATCHING' AS c, '/recruiter/matching' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_INTERVIEW_RESULTS' AS c, '/recruiter/interview-results' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_QUESTIONS' AS c, '/recruiter/interviews' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_CV_SEARCH' AS c, '/recruiter/cv-search' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_COMPANY' AS c, '/recruiter/company' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_COMPANY' AS c, '/recruiter/company/register' AS p, 'EDIT' AS a
    UNION ALL SELECT 'COM_MEMBERS' AS c, '/recruiter/team' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_ROLES' AS c, '/recruiter/roles' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_HOME' AS c, '/admin' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_COMPANIES' AS c, '/admin/companies' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_JOBS' AS c, '/admin/jobs' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_USERS' AS c, '/admin/users' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_QUESTIONS' AS c, '/admin/questions' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_CV_TEMPLATES' AS c, '/admin/cv-templates' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_ROLES' AS c, '/admin/roles' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_MENUS' AS c, '/admin/rbac/menus' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_SCREENS' AS c, '/admin/rbac/screens' AS p, 'VIEW' AS a
    UNION ALL SELECT 'SYS_ACTIONS' AS c, '/admin/rbac/actions' AS p, 'VIEW' AS a
) v ON v.c = s.code;

INSERT INTO menus (code, name, parent_id, portal, position, icon, sort_order, screen_id, link_path)
SELECT v.code, v.name, p.id, v.portal, v.position, v.icon, v.ord, s.id, v.link FROM (
    SELECT 'CAN_M_HOME' AS code, 'Tổng quan' AS name, NULL AS parent, 'CANDIDATE' AS portal, 'HEADER' AS position, 'home' AS icon, 10 AS ord, 'CAN_HOME' AS screen, NULL AS link
    UNION ALL SELECT 'CAN_M_MATCHING' AS code, 'Việc phù hợp' AS name, NULL AS parent, 'CANDIDATE' AS portal, 'HEADER' AS position, 'matching' AS icon, 20 AS ord, 'CAN_MATCHING' AS screen, NULL AS link
    UNION ALL SELECT 'CAN_M_CV' AS code, 'CV của tôi' AS name, NULL AS parent, 'CANDIDATE' AS portal, 'HEADER' AS position, 'cv' AS icon, 30 AS ord, 'CAN_CV' AS screen, NULL AS link
    UNION ALL SELECT 'CAN_M_APPLICATIONS' AS code, 'Đơn ứng tuyển' AS name, NULL AS parent, 'CANDIDATE' AS portal, 'HEADER' AS position, 'applications' AS icon, 40 AS ord, 'CAN_APPLICATIONS' AS screen, NULL AS link
    UNION ALL SELECT 'CAN_M_INTERVIEW' AS code, 'Phỏng vấn' AS name, NULL AS parent, 'CANDIDATE' AS portal, 'HEADER' AS position, 'interview' AS icon, 50 AS ord, 'CAN_INTERVIEW' AS screen, NULL AS link
    UNION ALL SELECT 'CAN_M_COMPANIES' AS code, 'Công ty' AS name, NULL AS parent, 'CANDIDATE' AS portal, 'HEADER' AS position, 'companies' AS icon, 60 AS ord, NULL AS screen, '/companies' AS link
    UNION ALL SELECT 'COM_M_HOME' AS code, 'Tổng quan' AS name, NULL AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'home' AS icon, 10 AS ord, 'COM_HOME' AS screen, NULL AS link
    UNION ALL SELECT 'COM_G_RECRUIT' AS code, 'Tuyển dụng' AS name, NULL AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, NULL AS icon, 20 AS ord, NULL AS screen, NULL AS link
    UNION ALL SELECT 'COM_G_COMPANY' AS code, 'Công ty' AS name, NULL AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, NULL AS icon, 90 AS ord, NULL AS screen, NULL AS link
    UNION ALL SELECT 'COM_G_OTHER' AS code, 'Khác' AS name, NULL AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, NULL AS icon, 130 AS ord, NULL AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_HOME' AS code, 'Tổng quan' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'adminHome' AS icon, 10 AS ord, 'SYS_HOME' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_COMPANIES' AS code, 'Duyệt công ty' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'companies' AS icon, 20 AS ord, 'SYS_COMPANIES' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_JOBS' AS code, 'Tin tuyển dụng' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'adminJobs' AS icon, 30 AS ord, 'SYS_JOBS' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_USERS' AS code, 'Người dùng' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'users' AS icon, 40 AS ord, 'SYS_USERS' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_QUESTIONS' AS code, 'Ngân hàng câu hỏi' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'questions' AS icon, 50 AS ord, 'SYS_QUESTIONS' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_CV_TEMPLATES' AS code, 'Mẫu CV' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'templates' AS icon, 60 AS ord, 'SYS_CV_TEMPLATES' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_G_RBAC' AS code, 'Phân quyền' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, NULL AS icon, 70 AS ord, NULL AS screen, NULL AS link
    UNION ALL SELECT 'SYS_G_OTHER' AS code, 'Khác' AS name, NULL AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, NULL AS icon, 120 AS ord, NULL AS screen, NULL AS link
) v LEFT JOIN screens s ON s.code = v.screen LEFT JOIN menus p ON p.code = v.parent;

INSERT INTO menus (code, name, parent_id, portal, position, icon, sort_order, screen_id, link_path)
SELECT v.code, v.name, p.id, v.portal, v.position, v.icon, v.ord, s.id, v.link FROM (
    SELECT 'COM_M_JOBS' AS code, 'Tin tuyển dụng' AS name, 'COM_G_RECRUIT' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'jobs' AS icon, 30 AS ord, 'COM_JOBS' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_APPLICATIONS' AS code, 'Đơn ứng tuyển' AS name, 'COM_G_RECRUIT' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'candidates' AS icon, 40 AS ord, 'COM_APPLICATIONS' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_MATCHING' AS code, 'Xếp hạng matching' AS name, 'COM_G_RECRUIT' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'matching' AS icon, 50 AS ord, 'COM_MATCHING' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_INTERVIEW_RESULTS' AS code, 'Kết quả phỏng vấn' AS name, 'COM_G_RECRUIT' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'interviewResults' AS icon, 60 AS ord, 'COM_INTERVIEW_RESULTS' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_QUESTIONS' AS code, 'Ngân hàng câu hỏi' AS name, 'COM_G_RECRUIT' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'interviews' AS icon, 70 AS ord, 'COM_QUESTIONS' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_CV_SEARCH' AS code, 'Tìm & lưu CV' AS name, 'COM_G_RECRUIT' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'cvSearch' AS icon, 80 AS ord, 'COM_CV_SEARCH' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_COMPANY' AS code, 'Hồ sơ công ty' AS name, 'COM_G_COMPANY' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'company' AS icon, 100 AS ord, 'COM_COMPANY' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_MEMBERS' AS code, 'Thành viên' AS name, 'COM_G_COMPANY' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'team' AS icon, 110 AS ord, 'COM_MEMBERS' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_ROLES' AS code, 'Vai trò & phân quyền' AS name, 'COM_G_COMPANY' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'roles' AS icon, 120 AS ord, 'COM_ROLES' AS screen, NULL AS link
    UNION ALL SELECT 'COM_M_NOTIFICATIONS' AS code, 'Thông báo' AS name, 'COM_G_OTHER' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'notifications' AS icon, 140 AS ord, NULL AS screen, '/notifications' AS link
    UNION ALL SELECT 'COM_M_PUBLIC_JOBS' AS code, 'Việc làm công khai' AS name, 'COM_G_OTHER' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'publicJobs' AS icon, 150 AS ord, NULL AS screen, '/jobs' AS link
    UNION ALL SELECT 'SYS_M_ROLES' AS code, 'Vai trò & ma trận' AS name, 'SYS_G_RBAC' AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'roles' AS icon, 80 AS ord, 'SYS_ROLES' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_MENUS' AS code, 'Menu' AS name, 'SYS_G_RBAC' AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'menus' AS icon, 90 AS ord, 'SYS_MENUS' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_SCREENS' AS code, 'Màn hình' AS name, 'SYS_G_RBAC' AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'screens' AS icon, 100 AS ord, 'SYS_SCREENS' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_ACTIONS' AS code, 'Hành động' AS name, 'SYS_G_RBAC' AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'actions' AS icon, 110 AS ord, 'SYS_ACTIONS' AS screen, NULL AS link
    UNION ALL SELECT 'SYS_M_NOTIFICATIONS' AS code, 'Thông báo' AS name, 'SYS_G_OTHER' AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'notifications' AS icon, 130 AS ord, NULL AS screen, '/notifications' AS link
    UNION ALL SELECT 'SYS_M_PUBLIC_JOBS' AS code, 'Việc làm công khai' AS name, 'SYS_G_OTHER' AS parent, 'SYSTEM' AS portal, 'SIDEBAR' AS position, 'publicJobs' AS icon, 140 AS ord, NULL AS screen, '/jobs' AS link
) v LEFT JOIN screens s ON s.code = v.screen LEFT JOIN menus p ON p.code = v.parent;
