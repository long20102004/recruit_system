-- Thành phố nhà tuyển dụng chọn khi đăng tin. Trước đây bị bỏ khi có địa chỉ riêng.
-- NULL với tin cũ: API vẫn suy ra từ work_location như trước.
ALTER TABLE jobs ADD COLUMN city VARCHAR(120) NULL AFTER work_location;

-- Container Java từng chạy giờ UTC nên hạn nộp nhập "23:59:59" bị lưu lệch 7 giờ thành 06:59:59 hôm sau.
-- Form chỉ tạo hạn nộp lúc 23:59:59, nên 06:59:59 chắc chắn là giá trị bị lệch.
UPDATE jobs SET deadline = deadline - INTERVAL 7 HOUR WHERE TIME(deadline) = '06:59:59';
