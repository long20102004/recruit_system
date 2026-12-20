-- Bỏ chức năng "Tìm & lưu CV" của nhà tuyển dụng. Xoá màn hình thì hành động, route và quyền đã gán
-- cho vai trò xoá theo (ON DELETE CASCADE).
DELETE FROM menus WHERE code = 'COM_M_CV_SEARCH';
DELETE FROM screens WHERE code = 'COM_CV_SEARCH';
