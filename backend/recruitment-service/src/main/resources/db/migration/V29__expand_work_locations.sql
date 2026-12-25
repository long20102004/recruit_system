-- Existing codes remain valid. Allow storing every selection in the expanded catalogue.
ALTER TABLE candidate_profiles MODIFY COLUMN preferred_work_locations VARCHAR(1024) NULL;
