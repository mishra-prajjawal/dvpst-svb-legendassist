\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'credevia_api') THEN
    CREATE ROLE credevia_api NOLOGIN;
  END IF;
END
$$;
GRANT credevia_read TO credevia_api;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version = 2) AS migration_done \gset
\if :migration_done
\else
CREATE TABLE auth_control (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
  epoch bigint NOT NULL DEFAULT 1
);
INSERT INTO auth_control DEFAULT VALUES;
CREATE TABLE demo_sessions (
  session_id uuid PRIMARY KEY, token_digest bytea UNIQUE NOT NULL CHECK (octet_length(token_digest) = 32),
  auth_epoch bigint NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  last_seen_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  expires_at timestamptz NOT NULL DEFAULT (clock_timestamp() + interval '24 hours'),
  revoked_at timestamptz
);
CREATE INDEX demo_sessions_expiry ON demo_sessions (expires_at);
CREATE TABLE admission (
  bucket text NOT NULL, window_start timestamptz NOT NULL, count integer NOT NULL CHECK(count > 0),
  PRIMARY KEY (bucket, window_start)
);
CREATE INDEX admission_expiry ON admission (window_start);
CREATE TABLE resolution_jobs (
  id uuid PRIMARY KEY, owner_id uuid NOT NULL REFERENCES demo_sessions ON DELETE CASCADE,
  idempotency_digest bytea NOT NULL, request_digest bytea NOT NULL, request jsonb NOT NULL,
  state text NOT NULL DEFAULT 'QUEUED'
    CHECK (state IN ('QUEUED','RUNNING','COMPLETED','FAILED','CANCELED','EXPIRED')),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  deadline timestamptz NOT NULL DEFAULT (clock_timestamp() + interval '45 seconds'),
  expires_at timestamptz NOT NULL,
  lease_until timestamptz, fence bigint NOT NULL DEFAULT 0,
  attempts integer NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 2),
  UNIQUE (owner_id,idempotency_digest), UNIQUE (owner_id,id)
);
CREATE INDEX resolution_claim ON resolution_jobs (created_at) WHERE state IN ('QUEUED','RUNNING');
CREATE INDEX resolution_expiry ON resolution_jobs (expires_at);
CREATE TABLE job_events (
  job_id uuid NOT NULL REFERENCES resolution_jobs ON DELETE CASCADE,
  seq integer NOT NULL, kind text NOT NULL CHECK (kind IN ('accepted','completed','failed','canceled','expired')),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY(job_id,seq)
);
CREATE TABLE plans (
  job_id uuid PRIMARY KEY REFERENCES resolution_jobs ON DELETE CASCADE,
  payload jsonb NOT NULL CHECK (octet_length(payload::text) <= 262144)
);
ALTER TABLE resolution_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE resolution_jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY own_jobs ON resolution_jobs TO credevia_api
  USING (owner_id::text = current_setting('app.owner_id',true))
  WITH CHECK (owner_id::text = current_setting('app.owner_id',true));
CREATE POLICY manage_jobs ON resolution_jobs TO credevia_migrate USING (true) WITH CHECK (true);
ALTER TABLE job_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_events FORCE ROW LEVEL SECURITY;
CREATE POLICY own_events ON job_events FOR INSERT TO credevia_api
  WITH CHECK (EXISTS (SELECT FROM resolution_jobs WHERE id = job_id));
CREATE POLICY manage_events ON job_events TO credevia_migrate USING (true) WITH CHECK (true);
ALTER TABLE plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE plans FORCE ROW LEVEL SECURITY;
CREATE POLICY own_plans ON plans FOR SELECT TO credevia_api
  USING (EXISTS (SELECT FROM resolution_jobs WHERE id = job_id));
CREATE POLICY manage_plans ON plans TO credevia_migrate USING (true) WITH CHECK (true);

CREATE FUNCTION claim_job()
RETURNS TABLE (id uuid, fence bigint, request jsonb)
LANGUAGE sql SECURITY DEFINER SET search_path = credevia, pg_catalog, pg_temp AS $$
  WITH candidate AS (
    SELECT j.id FROM resolution_jobs j JOIN demo_sessions s ON s.session_id=j.owner_id
    WHERE (j.state='QUEUED' OR (j.state='RUNNING' AND j.lease_until <= clock_timestamp()))
       AND j.attempts < 2 AND j.deadline > clock_timestamp() AND j.expires_at > clock_timestamp()
       AND s.revoked_at IS NULL AND s.expires_at > clock_timestamp()
       AND s.last_seen_at > clock_timestamp()-interval '60 minutes'
       AND s.auth_epoch=(SELECT epoch FROM auth_control)
    ORDER BY j.created_at,j.id FOR UPDATE OF j SKIP LOCKED LIMIT 1
  )
  UPDATE resolution_jobs j SET state='RUNNING', fence=j.fence+1, attempts=j.attempts+1,
      lease_until=least(j.deadline, clock_timestamp()+interval '15 seconds')
  FROM candidate c WHERE j.id=c.id RETURNING j.id,j.fence,j.request
$$;

CREATE FUNCTION finish_job(job uuid, lease bigint, result jsonb)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
SET search_path = credevia, pg_catalog, pg_temp AS $$
DECLARE owner uuid;
BEGIN
  SELECT owner_id INTO owner FROM resolution_jobs WHERE id=job;
  PERFORM 1 FROM auth_control FOR SHARE;
  PERFORM 1 FROM demo_sessions s WHERE session_id=owner
    AND s.revoked_at IS NULL AND s.expires_at > clock_timestamp()
    AND s.last_seen_at > clock_timestamp()-interval '60 minutes'
    AND s.auth_epoch=(SELECT epoch FROM auth_control) FOR SHARE;
  IF NOT FOUND THEN RETURN false; END IF;
  UPDATE resolution_jobs SET state=CASE WHEN result IS NULL THEN 'FAILED' ELSE 'COMPLETED' END, lease_until=NULL
  WHERE id=job AND fence=lease AND state='RUNNING' AND lease_until > clock_timestamp()
    AND deadline > clock_timestamp() AND expires_at > clock_timestamp();
  IF NOT FOUND THEN RETURN false; END IF;
  IF result IS NOT NULL THEN INSERT INTO plans VALUES (job,result); END IF;
  INSERT INTO job_events (job_id,seq,kind) VALUES (job,2,CASE WHEN result IS NULL THEN 'failed' ELSE 'completed' END);
  RETURN true;
END
$$;

CREATE FUNCTION maintain_jobs()
RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = credevia, pg_catalog, pg_temp AS $$
  WITH candidates AS (
    SELECT j.id, j.deadline <= clock_timestamp() AS expired
    FROM resolution_jobs j JOIN demo_sessions s ON s.session_id=j.owner_id
    WHERE j.state IN ('QUEUED','RUNNING') AND (
        j.deadline <= clock_timestamp() OR
        (j.attempts=2 AND j.lease_until <= clock_timestamp()) OR
        s.revoked_at IS NOT NULL OR s.expires_at <= clock_timestamp() OR
        s.auth_epoch <> (SELECT epoch FROM auth_control))
    ORDER BY j.created_at FOR UPDATE OF j SKIP LOCKED LIMIT 64
  ), closed AS (
    UPDATE resolution_jobs j SET state=CASE WHEN c.expired THEN 'EXPIRED' ELSE 'FAILED' END,
        fence=j.fence+1, lease_until=NULL FROM candidates c WHERE j.id=c.id
    RETURNING j.id,j.state
  )
  INSERT INTO job_events(job_id,seq,kind) SELECT id,2,lower(state) FROM closed;
  DELETE FROM demo_sessions WHERE session_id IN (
    SELECT session_id FROM demo_sessions WHERE expires_at <= clock_timestamp() ORDER BY expires_at LIMIT 64
  );
  DELETE FROM admission WHERE (bucket,window_start) IN (
    SELECT bucket,window_start FROM admission WHERE window_start <= clock_timestamp()-interval '24 hours'
    ORDER BY window_start LIMIT 64
  );
$$;

CREATE INDEX institution_prefix ON institutions (lower(display_name) text_pattern_ops) WHERE active;
CREATE FUNCTION lock_auth_epoch()
RETURNS bigint LANGUAGE sql SECURITY DEFINER SET search_path = credevia, pg_catalog, pg_temp AS $$
  SELECT epoch FROM auth_control FOR SHARE
$$;
CREATE FUNCTION queue_has_capacity()
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = credevia, pg_catalog, pg_temp AS $$
BEGIN
  PERFORM pg_advisory_xact_lock(72810402);
  RETURN (SELECT count(*) FROM (
    SELECT 1 FROM resolution_jobs WHERE state='QUEUED' AND deadline>clock_timestamp() LIMIT 64
  ) AS queued) < 64;
END
$$;
CREATE TABLE provider_budget (
  singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton)
);
INSERT INTO provider_budget DEFAULT VALUES;
CREATE TABLE provider_reservations (
  attempt uuid PRIMARY KEY, price_version text NOT NULL CHECK (length(price_version) BETWEEN 1 AND 64),
  day date NOT NULL DEFAULT ((clock_timestamp() AT TIME ZONE 'UTC')::date),
  reserved_microusd integer NOT NULL CHECK (reserved_microusd > 0),
  confirmed_microusd integer CHECK (confirmed_microusd >= 0)
);
CREATE INDEX provider_reservation_day ON provider_reservations (day);
CREATE FUNCTION reserve_provider(attempt_id uuid, estimate integer, pricing text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = credevia, pg_catalog, pg_temp AS $$
DECLARE bill_day date;
BEGIN
  PERFORM 1 FROM provider_budget FOR UPDATE;
  bill_day := (clock_timestamp() AT TIME ZONE 'UTC')::date;
  IF estimate <= 0 OR EXISTS (SELECT FROM provider_reservations WHERE attempt=attempt_id) OR EXISTS (
    SELECT FROM (
      SELECT coalesce(sum(coalesce(confirmed_microusd,reserved_microusd)),0) AS total,
      coalesce(sum(coalesce(confirmed_microusd,reserved_microusd))
        FILTER (WHERE day=bill_day),0) AS today
      FROM provider_reservations
    ) b WHERE b.total+estimate>20000000 OR b.today+estimate>2000000
  ) THEN RETURN false; END IF;
  INSERT INTO provider_reservations(attempt,price_version,day,reserved_microusd)
    VALUES(attempt_id,pricing,bill_day,estimate);
  RETURN true;
END
$$;
CREATE FUNCTION settle_provider(attempt_id uuid, actual integer)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = credevia, pg_catalog, pg_temp AS $$
BEGIN
  IF actual IS NULL OR actual < 0 THEN RETURN false; END IF;
  PERFORM 1 FROM provider_budget FOR UPDATE;
  UPDATE provider_reservations SET confirmed_microusd=actual
    WHERE attempt=attempt_id AND confirmed_microusd IS NULL;
  RETURN FOUND;
END
$$;
REVOKE ALL ON FUNCTION lock_auth_epoch(),queue_has_capacity(),claim_job(),finish_job(uuid,bigint,jsonb),maintain_jobs(),
  reserve_provider(uuid,integer,text),settle_provider(uuid,integer) FROM PUBLIC;
GRANT SELECT ON auth_control,schema_versions TO credevia_api;
GRANT SELECT,INSERT,UPDATE(last_seen_at,revoked_at) ON demo_sessions TO credevia_api;
GRANT SELECT,INSERT,UPDATE ON admission TO credevia_api;
GRANT SELECT,INSERT,UPDATE(state,fence,lease_until) ON resolution_jobs TO credevia_api;
GRANT INSERT ON job_events TO credevia_api;
GRANT SELECT ON plans TO credevia_api;
GRANT EXECUTE ON FUNCTION lock_auth_epoch(),queue_has_capacity(),claim_job(),finish_job(uuid,bigint,jsonb),maintain_jobs() TO credevia_api;
INSERT INTO schema_versions VALUES (2);
\endif
COMMIT;
