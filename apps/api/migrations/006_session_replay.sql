\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=6) AS already_applied \gset
\if :already_applied
\else
CREATE FUNCTION lock_demo_session(token_hash bytea, touch boolean)
RETURNS TABLE(read_only text,session_id uuid,expires_at timestamptz)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE current_epoch bigint;
DECLARE active demo_sessions%ROWTYPE;
BEGIN
  read_only := current_setting('transaction_read_only');
  IF read_only='on' THEN RETURN NEXT; RETURN; END IF;
  SELECT a.epoch INTO current_epoch FROM auth_control a FOR SHARE;
  SELECT s.* INTO active FROM demo_sessions s
    WHERE s.token_digest=token_hash AND s.revoked_at IS NULL AND s.auth_epoch=current_epoch
      AND s.expires_at>clock_timestamp() AND s.last_seen_at>clock_timestamp()-interval '60 minutes'
    FOR UPDATE;
  IF NOT FOUND THEN RETURN NEXT; RETURN; END IF;
  IF touch AND active.last_seen_at<=clock_timestamp()-interval '5 minutes' THEN
    UPDATE demo_sessions s SET last_seen_at=clock_timestamp() WHERE s.session_id=active.session_id;
  END IF;
  PERFORM set_config('app.owner_id',active.session_id::text,true);
  session_id := active.session_id;
  expires_at := active.expires_at;
  RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lock_demo_session(bytea,boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lock_demo_session(bytea,boolean) TO credevia_api;
INSERT INTO schema_versions VALUES (6);
\endif
COMMIT;
