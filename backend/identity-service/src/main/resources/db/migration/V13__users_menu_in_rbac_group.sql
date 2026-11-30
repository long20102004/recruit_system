-- specs/012: mục Người dùng nằm trong nhóm Phân quyền.
UPDATE menus m JOIN menus g ON g.code = 'SYS_G_RBAC'
SET m.parent_id = g.id, m.sort_order = 75
WHERE m.code = 'SYS_M_USERS' AND m.parent_id IS NULL;
