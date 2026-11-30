-- specs/012: thành viên công ty, lời mời, thông báo qua outbox, route màn Vai trò của công ty.
CREATE INDEX idx_users_company ON users (company_id);

CREATE TABLE company_invitations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    company_id INT NOT NULL,
    company_name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL,
    token_hash CHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    invited_by INT NOT NULL,
    created_at DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    responded_at DATETIME NULL,
    -- Mỗi email chỉ có một lời mời đang chờ ở mỗi công ty.
    pending_email VARCHAR(255) GENERATED ALWAYS AS (IF(status = 'PENDING', email, NULL)) STORED,
    UNIQUE KEY uq_invitation_token (token_hash),
    UNIQUE KEY uq_invitation_pending (company_id, pending_email),
    KEY idx_invitation_email (email, status),
    CONSTRAINT fk_invitation_inviter FOREIGN KEY (invited_by) REFERENCES users (id) ON DELETE CASCADE,
    CONSTRAINT chk_invitation_status CHECK (status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'REVOKED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE company_invitation_roles (
    invitation_id INT NOT NULL,
    role_id INT NOT NULL,
    PRIMARY KEY (invitation_id, role_id),
    CONSTRAINT fk_invitation_roles_invitation FOREIGN KEY (invitation_id) REFERENCES company_invitations (id) ON DELETE CASCADE,
    CONSTRAINT fk_invitation_roles_role FOREIGN KEY (role_id) REFERENCES roles (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE outbox_events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    event_id VARCHAR(36) NOT NULL UNIQUE,
    routing_key VARCHAR(100) NOT NULL,
    payload JSON NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP NULL DEFAULT NULL,
    attempts INT NOT NULL DEFAULT 0,
    last_error TEXT NULL,
    KEY idx_outbox_pending (published_at, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT IGNORE INTO screen_routes (screen_id, path, action_code)
SELECT id, '/recruiter/roles/new', 'EDIT' FROM screens WHERE code = 'COM_ROLES';
INSERT IGNORE INTO screen_routes (screen_id, path, action_code)
SELECT id, '/recruiter/roles/:id', 'VIEW' FROM screens WHERE code = 'COM_ROLES';
