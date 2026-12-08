\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=4) AS already_applied \gset
\if :already_applied
\else
CREATE TABLE institution_aliases (
  institution_id uuid NOT NULL REFERENCES institutions ON DELETE CASCADE,
  display_name text NOT NULL CHECK (length(display_name) BETWEEN 1 AND 200),
  normalized text GENERATED ALWAYS AS (lower(display_name)) STORED,
  PRIMARY KEY (institution_id,normalized)
);
CREATE INDEX institution_alias_prefix ON institution_aliases (normalized text_pattern_ops,institution_id);

CREATE TABLE policy_targets (
  institution_id uuid NOT NULL REFERENCES institutions,
  role text NOT NULL CHECK (role IN ('issuer','recipient')),
  stage text NOT NULL CHECK (stage IN ('APPLICATION','FINAL_DOCUMENTS')),
  canonical_url text NOT NULL CHECK (canonical_url LIKE 'https://%' AND length(canonical_url)<=1000),
  language text NOT NULL DEFAULT 'en' CHECK (language ~ '^[a-z]{2,3}$'),
  PRIMARY KEY (institution_id,role,stage)
);

GRANT SELECT ON institution_aliases,policy_targets TO credevia_read;
INSERT INTO schema_versions VALUES (4);
\endif
COMMIT;
