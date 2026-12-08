\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=5) AS already_applied \gset
\if :already_applied
\else
ALTER TABLE resolution_jobs ADD COLUMN parent_job_id uuid;
ALTER TABLE resolution_jobs ADD FOREIGN KEY (owner_id,parent_job_id)
  REFERENCES resolution_jobs(owner_id,id) ON DELETE CASCADE;
CREATE UNIQUE INDEX one_job_continuation ON resolution_jobs(parent_job_id) WHERE parent_job_id IS NOT NULL;
GRANT INSERT(parent_job_id) ON resolution_jobs TO credevia_api;

CREATE TABLE policy_reviews (
  id uuid PRIMARY KEY,
  institution_id uuid NOT NULL,
  role text NOT NULL,
  stage text NOT NULL,
  canonical_url text NOT NULL,
  scope text NOT NULL CHECK (scope IN ('GENERAL','INTERNATIONAL_BACHELOR')),
  anchor text NOT NULL CHECK (length(anchor) BETWEEN 12 AND 1200),
  passage text NOT NULL CHECK (length(passage) BETWEEN 12 AND 1200),
  predicates jsonb NOT NULL CHECK (jsonb_typeof(predicates)='object' AND octet_length(predicates::text)<=4096),
  active boolean NOT NULL DEFAULT true,
  FOREIGN KEY (institution_id,role,stage) REFERENCES policy_targets ON DELETE CASCADE
);
CREATE INDEX policy_reviews_scope ON policy_reviews(institution_id,role,stage) WHERE active;
CREATE FUNCTION preserve_policy_review()
RETURNS trigger LANGUAGE plpgsql SET search_path=credevia,pg_catalog,pg_temp AS $$
BEGIN
  IF to_jsonb(NEW)-'active' IS DISTINCT FROM to_jsonb(OLD)-'active' THEN
    RAISE EXCEPTION 'Create a new approval for a revised policy';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER policy_review_is_immutable BEFORE UPDATE ON policy_reviews
  FOR EACH ROW EXECUTE FUNCTION preserve_policy_review();
CREATE TABLE policy_verifications (
  rule_id uuid PRIMARY KEY REFERENCES policy_rules ON DELETE CASCADE,
  checked_at timestamptz NOT NULL
);
CREATE TABLE policy_refreshes (
  institution_id uuid NOT NULL,
  role text NOT NULL,
  stage text NOT NULL,
  token uuid NOT NULL UNIQUE,
  job_id uuid NOT NULL REFERENCES resolution_jobs ON DELETE CASCADE,
  fence bigint NOT NULL,
  retry_at timestamptz NOT NULL,
  PRIMARY KEY(institution_id,role,stage),
  FOREIGN KEY (institution_id,role,stage) REFERENCES policy_targets ON DELETE CASCADE
);
GRANT SELECT ON policy_reviews,policy_verifications TO credevia_read;

ALTER TABLE provider_budget ADD COLUMN halted boolean NOT NULL DEFAULT false;
ALTER TABLE provider_reservations ADD COLUMN request_kind text
  CHECK (request_kind IN ('exa_search','exa_contents','openai'));
ALTER TABLE provider_reservations ADD COLUMN input_tokens integer CHECK (input_tokens>=0);
ALTER TABLE provider_reservations ADD COLUMN output_tokens integer CHECK (output_tokens>=0);
ALTER TABLE provider_reservations ADD COLUMN reserved_tokens integer CHECK (reserved_tokens BETWEEN 0 AND 12000);
ALTER TABLE provider_reservations ADD COLUMN service_tier text CHECK (service_tier IN ('fast','default','priority'));
ALTER TABLE provider_reservations ADD COLUMN dispatched_at timestamptz;
CREATE INDEX provider_dispatch_time ON provider_reservations(request_kind,dispatched_at)
  WHERE request_kind IS NOT NULL;

CREATE FUNCTION live_job(job uuid, lease bigint, extend_lease boolean)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE owner uuid;
BEGIN
  SELECT owner_id INTO owner FROM resolution_jobs WHERE id=job;
  PERFORM 1 FROM auth_control FOR SHARE;
  PERFORM 1 FROM demo_sessions s WHERE session_id=owner AND s.revoked_at IS NULL
    AND s.expires_at>clock_timestamp() AND s.last_seen_at>clock_timestamp()-interval '60 minutes'
    AND s.auth_epoch=(SELECT epoch FROM auth_control) FOR SHARE;
  IF NOT FOUND THEN RETURN false; END IF;
  PERFORM 1 FROM resolution_jobs WHERE id=job AND fence=lease AND state='RUNNING'
    AND lease_until>clock_timestamp() AND deadline>clock_timestamp() AND expires_at>clock_timestamp() FOR UPDATE;
  IF NOT FOUND THEN RETURN false; END IF;
  IF extend_lease THEN
    UPDATE resolution_jobs SET lease_until=least(deadline,clock_timestamp()+interval '15 seconds') WHERE id=job;
  END IF;
  RETURN true;
END $$;

CREATE FUNCTION claim_policy_refresh(job uuid, lease bigint, identity uuid, policy_role text,
                                     policy_stage text, claim uuid)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
BEGIN
  IF NOT live_job(job,lease,false) OR NOT EXISTS (
    SELECT FROM resolution_jobs j WHERE j.id=job AND j.request->>'stage'=policy_stage AND
      (CASE policy_role WHEN 'issuer' THEN j.request->>'source_institution_id'
                        WHEN 'recipient' THEN j.request->>'destination_institution_id' END)=identity::text
  ) THEN RETURN false; END IF;
  INSERT INTO policy_refreshes(institution_id,role,stage,token,job_id,fence,retry_at)
    VALUES(identity,policy_role,policy_stage,claim,job,lease,clock_timestamp()+interval '1 minute')
  ON CONFLICT(institution_id,role,stage) DO UPDATE SET token=excluded.token,
    job_id=excluded.job_id,fence=excluded.fence,retry_at=excluded.retry_at
    WHERE policy_refreshes.retry_at<=clock_timestamp();
  RETURN FOUND;
END $$;

CREATE FUNCTION reserve_live_provider(job uuid, lease bigint, claim uuid, attempt_id uuid,
                                      kind text, estimate integer, pricing text, stage_cap integer,
                                      openai_rpm integer, openai_tpm integer, tokens integer)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE stop_calls boolean;
BEGIN
  IF NOT live_job(job,lease,false) OR NOT EXISTS (SELECT FROM policy_refreshes
    WHERE token=claim AND job_id=job AND fence=lease AND retry_at>clock_timestamp())
  THEN RETURN false; END IF;
  SELECT halted INTO stop_calls FROM provider_budget FOR UPDATE;
  IF stop_calls IS DISTINCT FROM false OR stage_cap NOT BETWEEN 1 AND 8000000 OR estimate<=0
    OR kind NOT IN ('exa_search','exa_contents','openai') OR kind IS NULL
    OR (SELECT coalesce(sum(coalesce(confirmed_microusd,reserved_microusd)),0)
        FROM provider_reservations WHERE request_kind IS NOT NULL)+estimate>stage_cap
  THEN RETURN false; END IF;
  IF kind='openai' THEN
    IF openai_rpm NOT BETWEEN 1 AND 1000000 OR openai_tpm NOT BETWEEN 1 AND 100000000
      OR openai_rpm IS NULL OR openai_tpm IS NULL OR tokens NOT BETWEEN 1 AND 12000 OR tokens IS NULL
    THEN RETURN false; END IF;
    IF EXISTS (SELECT FROM provider_reservations WHERE request_kind=kind
      AND dispatched_at>clock_timestamp()-interval '1 minute'
      HAVING count(*)>=openai_rpm OR
        coalesce(sum(coalesce(input_tokens+output_tokens,reserved_tokens)),0)+tokens>openai_tpm)
    THEN RETURN false; END IF;
  ELSIF (SELECT count(*) FROM provider_reservations WHERE request_kind=kind
    AND dispatched_at>clock_timestamp()-interval '1 second') >= (CASE kind WHEN 'exa_search' THEN 10 ELSE 100 END)
  THEN RETURN false; END IF;
  IF NOT reserve_provider(attempt_id,estimate,pricing) THEN RETURN false; END IF;
  UPDATE provider_reservations SET request_kind=kind,dispatched_at=clock_timestamp(),reserved_tokens=tokens
    WHERE attempt=attempt_id;
  RETURN true;
END $$;

CREATE FUNCTION record_live_provider(attempt_id uuid, actual integer, tokens_in integer,
                                     tokens_out integer, tier text)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE estimate integer;
BEGIN
  PERFORM 1 FROM provider_budget FOR UPDATE;
  SELECT reserved_microusd INTO estimate FROM provider_reservations
    WHERE attempt=attempt_id AND request_kind IS NOT NULL;
  IF NOT FOUND THEN RETURN; END IF;
  IF actual IS NOT NULL AND settle_provider(attempt_id,actual) AND actual>estimate THEN
    UPDATE provider_budget SET halted=true;
  END IF;
  UPDATE provider_reservations SET input_tokens=coalesce(input_tokens,tokens_in),
    output_tokens=coalesce(output_tokens,tokens_out),service_tier=coalesce(service_tier,tier)
    WHERE attempt=attempt_id;
END $$;

CREATE FUNCTION publish_policy_refresh(job uuid, lease bigint, claim uuid, approved uuid[], observed timestamptz)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE target policy_targets%ROWTYPE;
DECLARE entry policy_reviews%ROWTYPE;
DECLARE snapshot_source uuid;
DECLARE snapshot_version uuid;
DECLARE source_scope text;
DECLARE combined text;
BEGIN
  IF NOT live_job(job,lease,false) OR observed IS NULL OR observed>clock_timestamp()
     OR observed<clock_timestamp()-interval '5 minutes' OR cardinality(approved) NOT BETWEEN 1 AND 8
  THEN RETURN false; END IF;
  SELECT t.* INTO target FROM policy_targets t JOIN policy_refreshes r USING(institution_id,role,stage)
    WHERE r.token=claim AND r.job_id=job AND r.fence=lease AND r.retry_at>clock_timestamp() FOR UPDATE OF r;
  IF NOT FOUND THEN RETURN false; END IF;
  SELECT string_agg(passage,E'\n' ORDER BY id) INTO combined FROM policy_reviews
    WHERE active AND institution_id=target.institution_id AND role=target.role AND stage=target.stage
      AND canonical_url=target.canonical_url
    HAVING count(*)=cardinality(approved) AND bool_and(id=ANY(approved));
  IF combined IS NULL OR octet_length(combined)>4096 THEN RETURN false; END IF;
  source_scope := 'LIVE_' || target.role || '_' || target.stage;
  INSERT INTO sources(id,institution_id,canonical_url,role,scope)
    VALUES(gen_random_uuid(),target.institution_id,target.canonical_url,target.role,source_scope)
  ON CONFLICT (canonical_url,scope) DO NOTHING;
  SELECT id INTO snapshot_source FROM sources WHERE canonical_url=target.canonical_url AND scope=source_scope
    AND institution_id=target.institution_id AND role=target.role FOR UPDATE;
  IF NOT FOUND THEN RETURN false; END IF;
  INSERT INTO source_versions(id,source_id,content_sha256,fetched_at,excerpt,schema_version)
    VALUES(gen_random_uuid(),snapshot_source,sha256(convert_to(combined,'UTF8')),observed,combined,1)
  ON CONFLICT(source_id,content_sha256) DO NOTHING;
  SELECT id INTO snapshot_version FROM source_versions WHERE source_id=snapshot_source
    AND content_sha256=sha256(convert_to(combined,'UTF8'));
  FOR entry IN SELECT * FROM policy_reviews WHERE id=ANY(approved) ORDER BY id LOOP
    INSERT INTO policy_rules(id,source_version_id,stage,document_type,predicates,extraction_version,review_status)
      VALUES(entry.id,snapshot_version,target.stage,entry.predicates->>'meaning',entry.predicates,'reviewed-live-1','reviewed')
    ON CONFLICT(id) DO NOTHING;
    IF NOT EXISTS (SELECT 1 FROM policy_rules WHERE id=entry.id AND extraction_version='reviewed-live-1'
      AND source_version_id=snapshot_version AND predicates=entry.predicates AND review_status='reviewed')
    THEN RAISE EXCEPTION 'Policy review identifier is already in use'; END IF;
    INSERT INTO policy_verifications(rule_id,checked_at) VALUES(entry.id,observed)
      ON CONFLICT(rule_id) DO UPDATE SET checked_at=greatest(policy_verifications.checked_at,excluded.checked_at);
  END LOOP;
  UPDATE sources SET current_version_id=snapshot_version WHERE id=snapshot_source;
  RETURN true;
END $$;

REVOKE ALL ON FUNCTION live_job(uuid,bigint,boolean),claim_policy_refresh(uuid,bigint,uuid,text,text,uuid),
  reserve_live_provider(uuid,bigint,uuid,uuid,text,integer,text,integer,integer,integer,integer),record_live_provider(uuid,integer,integer,integer,text),
  publish_policy_refresh(uuid,bigint,uuid,uuid[],timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION live_job(uuid,bigint,boolean),claim_policy_refresh(uuid,bigint,uuid,text,text,uuid),
  reserve_live_provider(uuid,bigint,uuid,uuid,text,integer,text,integer,integer,integer,integer),record_live_provider(uuid,integer,integer,integer,text),
  publish_policy_refresh(uuid,bigint,uuid,uuid[],timestamptz) TO credevia_api;
INSERT INTO schema_versions VALUES (5);
\endif
COMMIT;
