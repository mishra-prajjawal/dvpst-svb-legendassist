\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=10) AS already_applied \gset
\if :already_applied
\else
ALTER TABLE policy_targets ADD COLUMN preferred_url text;
ALTER TABLE policy_targets ADD CHECK (
  preferred_url IS NULL OR (discover_by_host AND preferred_url<>canonical_url
    AND length(preferred_url)<=1000 AND left(preferred_url,length(canonical_url))=canonical_url)
);
INSERT INTO schema_versions VALUES (10);
\endif
COMMIT;
