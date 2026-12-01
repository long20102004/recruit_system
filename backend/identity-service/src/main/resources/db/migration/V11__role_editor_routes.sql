-- specs/012: màn tạo / sửa vai trò là route của màn Vai trò & ma trận.
INSERT IGNORE INTO screen_routes (screen_id, path, action_code)
SELECT s.id, '/admin/roles/new', 'EDIT' FROM screens s WHERE s.code = 'SYS_ROLES'
UNION ALL SELECT s.id, '/admin/roles/:id', 'VIEW' FROM screens s WHERE s.code = 'SYS_ROLES';
