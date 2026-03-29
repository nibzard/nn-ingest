CREATE TABLE IF NOT EXISTS issues (
  part TEXT NOT NULL,
  year INTEGER NOT NULL,
  issue_number INTEGER NOT NULL,
  act_numbers_json TEXT NOT NULL,
  act_count INTEGER NOT NULL,
  status TEXT NOT NULL,
  issue_path TEXT,
  issue_r2_key TEXT,
  created_at TEXT,
  updated_at TEXT,
  PRIMARY KEY (part, year, issue_number)
);

CREATE TABLE IF NOT EXISTS acts (
  part TEXT NOT NULL,
  year INTEGER NOT NULL,
  issue_number INTEGER NOT NULL,
  act_number TEXT NOT NULL,
  position INTEGER NOT NULL,
  eli TEXT NOT NULL,
  title TEXT NOT NULL,
  document_type_iri TEXT,
  passed_by_iri TEXT,
  publication_date TEXT,
  document_date TEXT,
  pdf_url TEXT,
  canonical_url TEXT,
  amendment_kind TEXT,
  target_title_guess TEXT,
  resolved_target_eli TEXT,
  resolved_target_title TEXT,
  resolution_confidence TEXT,
  resolution_method TEXT,
  source_layer TEXT NOT NULL,
  raw_r2_key TEXT,
  embodiments_json TEXT NOT NULL,
  has_pdf INTEGER NOT NULL DEFAULT 0,
  created_at TEXT,
  updated_at TEXT,
  PRIMARY KEY (part, year, issue_number, act_number),
  UNIQUE (eli)
);

CREATE TABLE IF NOT EXISTS act_links (
  source_part TEXT NOT NULL,
  source_year INTEGER NOT NULL,
  source_issue_number INTEGER NOT NULL,
  source_act_number TEXT NOT NULL,
  source_eli TEXT NOT NULL,
  relation_type TEXT NOT NULL,
  target_eli TEXT NOT NULL,
  target_title TEXT,
  target_part TEXT,
  target_year INTEGER,
  target_issue_number INTEGER,
  target_act_number TEXT,
  target_local INTEGER NOT NULL DEFAULT 0,
  created_at TEXT,
  updated_at TEXT,
  PRIMARY KEY (
    source_part,
    source_year,
    source_issue_number,
    source_act_number,
    relation_type,
    target_eli
  )
);

CREATE TABLE IF NOT EXISTS year_indexes (
  year INTEGER NOT NULL,
  file_format TEXT NOT NULL,
  path TEXT NOT NULL,
  r2_key TEXT,
  fetched_at TEXT,
  PRIMARY KEY (year, file_format)
);

CREATE TABLE IF NOT EXISTS issuers (
  issuer_iri TEXT PRIMARY KEY,
  label TEXT,
  slug TEXT
);

CREATE TABLE IF NOT EXISTS document_types (
  document_type_iri TEXT PRIMARY KEY,
  label TEXT,
  slug TEXT
);

CREATE TABLE IF NOT EXISTS subjects (
  subject_iri TEXT PRIMARY KEY,
  scheme TEXT,
  label TEXT,
  slug TEXT
);

CREATE TABLE IF NOT EXISTS act_subjects (
  part TEXT NOT NULL,
  year INTEGER NOT NULL,
  issue_number INTEGER NOT NULL,
  act_number TEXT NOT NULL,
  subject_iri TEXT NOT NULL,
  PRIMARY KEY (part, year, issue_number, act_number, subject_iri)
);

CREATE TABLE IF NOT EXISTS publish_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  published_at TEXT NOT NULL,
  source_db_hash TEXT,
  issues_count INTEGER NOT NULL,
  acts_count INTEGER NOT NULL,
  links_count INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_acts_publication
  ON acts (publication_date, year, issue_number, position, act_number);

CREATE INDEX IF NOT EXISTS idx_acts_title
  ON acts (title);

CREATE INDEX IF NOT EXISTS idx_acts_document_type
  ON acts (document_type_iri);

CREATE INDEX IF NOT EXISTS idx_acts_issuer
  ON acts (passed_by_iri);

CREATE INDEX IF NOT EXISTS idx_acts_amendment_kind
  ON acts (amendment_kind);

CREATE INDEX IF NOT EXISTS idx_act_links_target_eli
  ON act_links (target_eli);

CREATE INDEX IF NOT EXISTS idx_act_links_relation_source_year
  ON act_links (relation_type, source_year);

CREATE INDEX IF NOT EXISTS idx_act_subjects_subject
  ON act_subjects (subject_iri, year);
