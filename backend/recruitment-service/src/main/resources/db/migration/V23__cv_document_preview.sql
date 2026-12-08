ALTER TABLE cv_documents
    ADD COLUMN preview_key VARCHAR(512) NULL,
    ADD COLUMN preview_source_key VARCHAR(512) NULL,
    ADD COLUMN preview_page_count INT NULL;
