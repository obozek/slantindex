CREATE TABLE IF NOT EXISTS submission (
  id TEXT PRIMARY KEY,
  target TEXT NOT NULL,
  release TEXT NOT NULL,
  reason TEXT NOT NULL,
  source TEXT,
  created INTEGER NOT NULL,
  state TEXT NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','accepted','rejected')),
  build_revision TEXT,
  closed INTEGER
);
CREATE INDEX IF NOT EXISTS submission_created ON submission(created);
CREATE TABLE IF NOT EXISTS throttle (
  minute INTEGER PRIMARY KEY,
  used INTEGER NOT NULL
);
