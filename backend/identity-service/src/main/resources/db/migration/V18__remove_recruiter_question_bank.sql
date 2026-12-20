-- Ngân hàng câu hỏi chỉ còn ở khu quản trị (SYS_QUESTIONS, mặc định chỉ SUPER_ADMIN).
DELETE FROM menus WHERE code = 'COM_M_QUESTIONS';
-- Hành động, route và quyền đã gán cho vai trò công ty xoá theo (ON DELETE CASCADE).
DELETE FROM screens WHERE code = 'COM_QUESTIONS';
