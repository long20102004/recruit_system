-- /api/applications/mine/notifications cần thời điểm đọc; các dòng có sẵn coi như đã đọc.
ALTER TABLE application_status_history ADD COLUMN read_at DATETIME(6) NULL;
UPDATE application_status_history SET read_at = created_at;
