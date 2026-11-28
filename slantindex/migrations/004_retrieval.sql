BEGIN IMMEDIATE;
CREATE TABLE retrieval (
    station TEXT NOT NULL,
    day TEXT NOT NULL,
    source_url TEXT NOT NULL,
    body_sha256 TEXT NOT NULL,
    parser_version INTEGER NOT NULL,
    http_status INTEGER NOT NULL,
    etag TEXT,
    last_modified TEXT,
    checked_at TEXT NOT NULL,
    PRIMARY KEY (station, day),
    FOREIGN KEY (station, day) REFERENCES schedule_day(station, day)
);
PRAGMA user_version=4;
COMMIT;
