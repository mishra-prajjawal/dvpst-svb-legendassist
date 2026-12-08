\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=8) AS already_applied \gset
\if :already_applied
\else
CREATE FUNCTION read_demo_session(token_hash bytea, touch boolean)
RETURNS TABLE(read_only text,session_id uuid,expires_at timestamptz)
LANGUAGE plpgsql SECURITY INVOKER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE active demo_sessions%ROWTYPE;
BEGIN
  read_only := current_setting('transaction_read_only');
  IF read_only='on' THEN RETURN NEXT; RETURN; END IF;
  SELECT s.* INTO active FROM demo_sessions s
  WHERE s.token_digest=token_hash AND s.revoked_at IS NULL AND s.expires_at>clock_timestamp()
    AND s.last_seen_at>clock_timestamp()-interval '60 minutes'
    AND s.auth_epoch=(SELECT epoch FROM auth_control);
  IF NOT FOUND THEN RETURN NEXT; RETURN; END IF;
  PERFORM set_config('app.owner_id',active.session_id::text,true);
  IF touch AND active.last_seen_at<=clock_timestamp()-interval '5 minutes' THEN
    UPDATE demo_sessions s SET last_seen_at=clock_timestamp()
    WHERE s.session_id=active.session_id AND s.revoked_at IS NULL
      AND s.last_seen_at<=clock_timestamp()-interval '5 minutes';
  END IF;
  session_id := active.session_id;
  expires_at := active.expires_at;
  RETURN NEXT;
END $$;

CREATE FUNCTION read_demo_job(token_hash bytea, requested_job uuid)
RETURNS TABLE(read_only text,authenticated boolean,job_id uuid,state text,expires_at timestamptz,
              plan jsonb,last_event_seq int)
LANGUAGE plpgsql SECURITY INVOKER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE owner uuid;
BEGIN
  SELECT s.read_only,s.session_id INTO read_only,owner FROM read_demo_session(token_hash,true) s;
  authenticated := owner IS NOT NULL;
  IF authenticated THEN
    SELECT j.id,j.state,j.expires_at,p.payload,CASE WHEN j.state IN ('QUEUED','RUNNING') THEN 1 ELSE 2 END
    INTO job_id,state,expires_at,plan,last_event_seq
    FROM resolution_jobs j LEFT JOIN plans p ON p.job_id=j.id
    WHERE j.id=requested_job AND j.owner_id=owner AND j.expires_at>clock_timestamp();
  END IF;
  RETURN NEXT;
END $$;

REVOKE ALL ON FUNCTION read_demo_session(bytea,boolean),read_demo_job(bytea,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION read_demo_session(bytea,boolean),read_demo_job(bytea,uuid) TO credevia_api;
INSERT INTO schema_versions VALUES (8);
\endif
COMMIT;
