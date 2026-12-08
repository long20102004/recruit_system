-- specs/014: màn hình Nhập CV hàng loạt (COM_CV_IMPORT), quyền VIEW/EDIT/DELETE, route và menu sidebar công ty.

INSERT INTO screens (code, name, portal, built_in, sort_order) VALUES
('COM_CV_IMPORT', 'Nhập CV hàng loạt', 'COMPANY', 1, 105);

INSERT INTO screen_actions (screen_id, action_code)
SELECT s.id, v.a FROM (
    SELECT 'COM_CV_IMPORT' AS c, 'VIEW' AS a
    UNION ALL SELECT 'COM_CV_IMPORT' AS c, 'EDIT' AS a
    UNION ALL SELECT 'COM_CV_IMPORT' AS c, 'DELETE' AS a
) v JOIN screens s ON s.code = v.c;

INSERT INTO screen_routes (screen_id, path, action_code)
SELECT s.id, v.p, v.a FROM (
    SELECT 'COM_CV_IMPORT' AS c, '/recruiter/cv-imports' AS p, 'VIEW' AS a
    UNION ALL SELECT 'COM_CV_IMPORT' AS c, '/recruiter/cv-imports/:id' AS p, 'VIEW' AS a
) v JOIN screens s ON s.code = v.c;

INSERT INTO menus (code, name, parent_id, portal, position, icon, sort_order, screen_id, link_path)
SELECT v.code, v.name, p.id, v.portal, v.position, v.icon, v.ord, s.id, v.link FROM (
    SELECT 'COM_M_CV_IMPORT' AS code, 'Nhập CV hàng loạt' AS name, 'COM_G_RECRUIT' AS parent, 'COMPANY' AS portal, 'SIDEBAR' AS position, 'cvImport' AS icon, 55 AS ord, 'COM_CV_IMPORT' AS screen, NULL AS link
) v LEFT JOIN screens s ON s.code = v.screen LEFT JOIN menus p ON p.code = v.parent;

INSERT IGNORE INTO role_screen_actions (role_id, screen_id, action_code)
SELECT r.id, sa.screen_id, sa.action_code
FROM roles r
JOIN screens s ON s.code = 'COM_CV_IMPORT'
JOIN screen_actions sa ON sa.screen_id = s.id
WHERE r.code = 'ADMIN' AND r.portal = 'COMPANY' AND r.scope = 'DEFAULT';
