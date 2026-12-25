-- NULL means no location restriction, including existing accounts.
ALTER TABLE candidate_profiles ADD COLUMN preferred_work_locations VARCHAR(100) NULL;
