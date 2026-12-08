\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'credevia_migrate') THEN
    CREATE ROLE credevia_migrate NOLOGIN;
    CREATE ROLE credevia_read NOLOGIN;
  END IF;
END
$$;
CREATE SCHEMA IF NOT EXISTS credevia AUTHORIZATION credevia_migrate;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;
CREATE TABLE IF NOT EXISTS schema_versions (version integer PRIMARY KEY);
SELECT EXISTS (SELECT FROM schema_versions WHERE version = 1) AS migration_done \gset
\if :migration_done
\else
CREATE TABLE institutions (
  id uuid PRIMARY KEY, ror_id text UNIQUE, display_name text NOT NULL,
  country text NOT NULL, city text NOT NULL, active boolean NOT NULL DEFAULT true,
  registry_version integer NOT NULL CHECK (registry_version > 0)
);
CREATE TABLE sources (
  id uuid PRIMARY KEY, institution_id uuid NOT NULL REFERENCES institutions,
  canonical_url text NOT NULL CHECK (canonical_url LIKE 'https://%'),
  role text NOT NULL CHECK (role IN ('issuer', 'recipient')), scope text NOT NULL,
  UNIQUE (canonical_url, scope)
);
CREATE TABLE source_versions (
  id uuid PRIMARY KEY, source_id uuid NOT NULL REFERENCES sources,
  content_sha256 bytea NOT NULL CHECK (octet_length(content_sha256) = 32),
  fetched_at timestamptz NOT NULL, effective_at timestamptz,
  excerpt text NOT NULL CHECK (octet_length(excerpt) BETWEEN 1 AND 4096),
  schema_version integer NOT NULL CHECK (schema_version > 0),
  UNIQUE (source_id, content_sha256), UNIQUE (source_id, id)
);
ALTER TABLE sources ADD COLUMN current_version_id uuid,
  ADD FOREIGN KEY (id, current_version_id) REFERENCES source_versions (source_id, id);
CREATE TABLE policy_rules (
  id uuid PRIMARY KEY, source_version_id uuid NOT NULL REFERENCES source_versions,
  stage text NOT NULL CHECK (stage IN ('APPLICATION', 'FINAL_DOCUMENTS')),
  document_type text NOT NULL, predicates jsonb NOT NULL
    CHECK (jsonb_typeof(predicates) = 'object' AND octet_length(predicates::text) <= 4096),
  extraction_version text NOT NULL, review_status text NOT NULL
    CHECK (review_status IN ('unreviewed', 'reviewed', 'rejected'))
);
CREATE INDEX ON sources (institution_id, role, scope);
CREATE INDEX ON source_versions (source_id, fetched_at DESC, id);
CREATE INDEX ON policy_rules (source_version_id, stage, document_type);
CREATE TABLE test_allowances (
  bucket text PRIMARY KEY,
  limit_microusd bigint NOT NULL CHECK (limit_microusd > 0)
);
INSERT INTO test_allowances VALUES ('testing', 12000000), ('ci_cd', 4000000);
CREATE TABLE test_usage (
  run_id text NOT NULL, case_id text NOT NULL, commit_id text NOT NULL,
  bucket text NOT NULL REFERENCES test_allowances,
  duration_ms bigint CHECK (duration_ms >= 0), usage_units bigint CHECK (usage_units >= 0),
  usage_kind text, estimate_microusd bigint NOT NULL CHECK (estimate_microusd >= 0),
  confirmed_microusd bigint CHECK (confirmed_microusd >= 0),
  status text NOT NULL CHECK (status IN ('reserved', 'passed', 'failed')),
  PRIMARY KEY (run_id, case_id)
);
CREATE INDEX ON test_usage (bucket);
GRANT USAGE ON SCHEMA credevia TO credevia_read;
GRANT SELECT ON institutions, sources, source_versions, policy_rules TO credevia_read;
INSERT INTO schema_versions VALUES (1);
\endif
COMMIT;
