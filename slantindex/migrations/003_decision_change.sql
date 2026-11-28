BEGIN IMMEDIATE;
ALTER TABLE correction_decision ADD COLUMN change_digest TEXT;
PRAGMA user_version=3;
COMMIT;
