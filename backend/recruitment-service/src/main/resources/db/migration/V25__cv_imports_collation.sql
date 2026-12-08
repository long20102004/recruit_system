-- Align CV import tables with the application's collation to avoid collation conflicts in comparisons.
ALTER TABLE cv_import_batches CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
ALTER TABLE cv_import_runs CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
ALTER TABLE cv_import_items CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
ALTER TABLE cv_import_matches CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
