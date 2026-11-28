BEGIN IMMEDIATE;
CREATE TABLE collection (
    singleton INTEGER PRIMARY KEY CHECK (singleton=1),
    mode TEXT NOT NULL CHECK (mode IN ('demo','observed'))
);
-- Each record is a versioned editorial document. Replacing the current revision
-- leaves the prior decision available to the editor, outside the public export.
CREATE TABLE editorial_record (
    kind TEXT NOT NULL, id TEXT NOT NULL, revision INTEGER NOT NULL CHECK (revision>0),
    document TEXT NOT NULL CHECK (json_valid(document)), digest TEXT NOT NULL,
    PRIMARY KEY(kind, id, revision)
);
CREATE VIEW current_record AS SELECT e.* FROM editorial_record e WHERE revision=(
    SELECT max(revision) FROM editorial_record n WHERE e.kind=n.kind AND e.id=n.id
);
CREATE TABLE correction_decision (
    submission_id TEXT PRIMARY KEY, target TEXT NOT NULL, revision INTEGER NOT NULL,
    decision TEXT NOT NULL CHECK(decision IN ('accepted','rejected')),
    reason TEXT NOT NULL, decided_at TEXT NOT NULL
);
PRAGMA user_version=2;
COMMIT;
