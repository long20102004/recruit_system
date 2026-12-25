-- Công nghệ khai trong danh sách riêng của từng công việc / dự án (technologies / tech_stack), để tính thời gian dùng
-- kỹ năng cả khi câu mô tả không nhắc tên. Dòng cũ để rỗng cho tới khi `cvmatch reprocess cv`.
ALTER TABLE cv_experience ADD COLUMN tech_concepts text[] NOT NULL DEFAULT '{}';
