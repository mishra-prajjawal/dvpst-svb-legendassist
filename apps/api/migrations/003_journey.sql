\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=3) AS already_applied \gset
\if :already_applied
\else
CREATE POLICY read_own_events ON job_events FOR SELECT TO credevia_api
  USING (EXISTS (SELECT FROM resolution_jobs WHERE id=job_id));
GRANT SELECT ON job_events TO credevia_api;
GRANT DELETE ON resolution_jobs TO credevia_api;

CREATE TABLE plan_shares (
  view_digest bytea PRIMARY KEY CHECK (octet_length(view_digest)=32),
  management_digest bytea NOT NULL UNIQUE CHECK (octet_length(management_digest)=32),
  owner_id uuid NOT NULL, job_id uuid NOT NULL, retry_digest bytea NOT NULL,
  include_status boolean NOT NULL, payload jsonb,
  expires_at timestamptz NOT NULL DEFAULT (clock_timestamp()+interval '30 days'),
  UNIQUE(owner_id,job_id,retry_digest)
);
CREATE INDEX plan_shares_expiry ON plan_shares(expires_at);
CREATE INDEX plan_shares_job ON plan_shares(owner_id,job_id);
ALTER TABLE plan_shares ENABLE ROW LEVEL SECURITY;
ALTER TABLE plan_shares FORCE ROW LEVEL SECURITY;
CREATE POLICY own_shares ON plan_shares TO credevia_api
  USING (owner_id::text=current_setting('app.owner_id',true))
  WITH CHECK (owner_id::text=current_setting('app.owner_id',true));
CREATE POLICY manage_shares ON plan_shares TO credevia_migrate USING (true) WITH CHECK (true);
GRANT SELECT,INSERT,UPDATE(payload) ON plan_shares TO credevia_api;

CREATE TABLE cleared_jobs (
  job_id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES demo_sessions ON DELETE CASCADE,
  cleared_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
ALTER TABLE cleared_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE cleared_jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY own_clears ON cleared_jobs TO credevia_api
  USING (owner_id::text=current_setting('app.owner_id',true))
  WITH CHECK (owner_id::text=current_setting('app.owner_id',true));
GRANT SELECT,INSERT ON cleared_jobs TO credevia_api;

CREATE FUNCTION read_share(view_key bytea)
RETURNS jsonb LANGUAGE sql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
  SELECT payload FROM plan_shares
  WHERE view_digest=view_key AND expires_at>clock_timestamp()
    AND current_setting('transaction_read_only')='off'
$$;
CREATE FUNCTION revoke_share(view_key bytea, management_key bytea)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
BEGIN
  UPDATE plan_shares SET payload=NULL
    WHERE view_digest=view_key AND management_digest=management_key AND expires_at>clock_timestamp();
  RETURN FOUND;
END
$$;
CREATE FUNCTION expire_shares()
RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
  DELETE FROM plan_shares WHERE view_digest IN (
    SELECT view_digest FROM plan_shares WHERE expires_at<=clock_timestamp() ORDER BY expires_at LIMIT 64
  )
$$;
REVOKE ALL ON FUNCTION read_share(bytea),revoke_share(bytea,bytea),expire_shares() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION read_share(bytea),revoke_share(bytea,bytea),expire_shares() TO credevia_api;
INSERT INTO schema_versions VALUES (3);
\endif
COMMIT;
