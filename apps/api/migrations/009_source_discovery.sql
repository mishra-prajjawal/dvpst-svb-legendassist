\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=9) AS already_applied \gset
\if :already_applied
\else
ALTER TABLE policy_targets ADD COLUMN discover_by_host boolean NOT NULL DEFAULT false;
ALTER TABLE policy_targets ADD CHECK (NOT discover_by_host OR canonical_url ~ '^https://[a-z0-9.-]+/$');

CREATE TABLE policy_discoveries (
  institution_id uuid NOT NULL,
  role text NOT NULL,
  stage text NOT NULL,
  version_id uuid NOT NULL REFERENCES source_versions,
  checked_at timestamptz NOT NULL,
  PRIMARY KEY(institution_id,role,stage),
  FOREIGN KEY(institution_id,role,stage) REFERENCES policy_targets ON DELETE CASCADE
);
GRANT SELECT ON policy_discoveries TO credevia_read;

CREATE FUNCTION publish_policy_discovery(job uuid, lease bigint, claim uuid, location text,
                                         passage text, observed timestamptz)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE target policy_targets%ROWTYPE;
DECLARE snapshot_source uuid;
DECLARE snapshot_version uuid;
DECLARE source_scope text;
DECLARE passage_hash bytea;
BEGIN
  IF NOT live_job(job,lease,false) OR observed IS NULL OR observed>clock_timestamp()
     OR observed<clock_timestamp()-interval '5 minutes' OR location IS NULL OR passage IS NULL
     OR length(location)>1000 OR octet_length(passage) NOT BETWEEN 12 AND 4096
  THEN RETURN false; END IF;
  SELECT t.* INTO target FROM policy_targets t JOIN policy_refreshes r USING(institution_id,role,stage)
    WHERE r.token=claim AND r.job_id=job AND r.fence=lease AND r.retry_at>clock_timestamp()
      AND t.discover_by_host FOR UPDATE OF r, t;
  IF NOT FOUND OR left(location,length(target.canonical_url))<>target.canonical_url
     OR location=target.canonical_url THEN RETURN false; END IF;
  source_scope := 'DISCOVERY_' || target.role || '_' || target.stage;
  INSERT INTO sources(id,institution_id,canonical_url,role,scope)
    VALUES(gen_random_uuid(),target.institution_id,location,target.role,source_scope)
  ON CONFLICT (canonical_url,scope) DO NOTHING;
  SELECT id INTO snapshot_source FROM sources WHERE canonical_url=location AND scope=source_scope
    AND institution_id=target.institution_id AND role=target.role;
  IF NOT FOUND THEN RETURN false; END IF;
  passage_hash := sha256(convert_to(passage,'UTF8'));
  INSERT INTO source_versions(id,source_id,content_sha256,fetched_at,excerpt,schema_version)
    VALUES(gen_random_uuid(),snapshot_source,passage_hash,observed,passage,1)
  ON CONFLICT(source_id,content_sha256) DO NOTHING;
  SELECT id INTO snapshot_version FROM source_versions WHERE source_id=snapshot_source AND content_sha256=passage_hash;
  INSERT INTO policy_discoveries(institution_id,role,stage,version_id,checked_at)
    VALUES(target.institution_id,target.role,target.stage,snapshot_version,observed)
  ON CONFLICT (institution_id,role,stage) DO UPDATE SET version_id=excluded.version_id, checked_at=excluded.checked_at
    WHERE policy_discoveries.checked_at<=excluded.checked_at;
  RETURN FOUND;
END $$;
REVOKE ALL ON FUNCTION publish_policy_discovery(uuid,bigint,uuid,text,text,timestamptz) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION publish_policy_discovery(uuid,bigint,uuid,text,text,timestamptz) TO credevia_api;
INSERT INTO schema_versions VALUES (9);
\endif
COMMIT;
