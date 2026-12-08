\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='credevia_ingest') THEN
    CREATE ROLE credevia_ingest NOLOGIN;
  END IF;
END $$;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;
SELECT EXISTS (SELECT FROM schema_versions WHERE version=7) AS already_applied \gset
\if :already_applied
\else
ALTER TABLE provider_reservations ADD COLUMN channel text NOT NULL DEFAULT 'live'
  CHECK (channel IN ('live','ingestion'));

CREATE TABLE corpus_discovery (
  id uuid PRIMARY KEY,
  institution_id uuid NOT NULL REFERENCES institutions,
  role text NOT NULL CHECK (role IN ('issuer','recipient')),
  language text NOT NULL CHECK (language ~ '^[a-z]{2,3}$'),
  query text NOT NULL CHECK (length(query) BETWEEN 1 AND 300),
  domain_hints text[] NOT NULL CHECK (cardinality(domain_hints) BETWEEN 1 AND 5),
  status text NOT NULL DEFAULT 'planned' CHECK (status IN ('planned','reserved','complete','uncertain')),
  candidates text[] CHECK (cardinality(candidates)<=5),
  checked_at timestamptz,
  UNIQUE (institution_id,role,language)
);
GRANT USAGE ON SCHEMA credevia TO credevia_ingest;
GRANT SELECT ON corpus_discovery TO credevia_ingest;

CREATE OR REPLACE FUNCTION reserve_live_provider(job uuid, lease bigint, claim uuid, attempt_id uuid,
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
        FROM provider_reservations WHERE request_kind IS NOT NULL AND channel='live')+estimate>stage_cap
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

CREATE FUNCTION reserve_corpus_search(task_id uuid, cap integer, pricing text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE stop_calls boolean;
BEGIN
  IF cap IS NULL OR cap NOT BETWEEN 1 AND 500000 OR pricing IS DISTINCT FROM '2026-12-08' THEN
    RETURN false;
  END IF;
  PERFORM 1 FROM corpus_discovery d JOIN institutions i ON i.id=d.institution_id
    WHERE d.id=task_id AND d.status='planned' AND i.active FOR UPDATE OF d;
  IF NOT FOUND THEN RETURN false; END IF;
  SELECT halted INTO stop_calls FROM provider_budget FOR UPDATE;
  IF stop_calls IS DISTINCT FROM false
    OR (SELECT coalesce(sum(coalesce(confirmed_microusd,reserved_microusd)),0)
        FROM provider_reservations WHERE channel='ingestion')+4000>cap
    OR (SELECT count(*) FROM provider_reservations WHERE request_kind='exa_search'
        AND dispatched_at>clock_timestamp()-interval '1 second')>=10
  THEN RETURN false; END IF;
  IF NOT reserve_provider(task_id,4000,pricing) THEN RETURN false; END IF;
  UPDATE provider_reservations SET channel='ingestion',request_kind='exa_search',dispatched_at=clock_timestamp()
    WHERE attempt=task_id;
  UPDATE corpus_discovery SET status='reserved' WHERE id=task_id;
  RETURN true;
END $$;

CREATE FUNCTION finish_corpus_search(task_id uuid, urls text[], actual integer)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=credevia,pg_catalog,pg_temp AS $$
DECLARE allowed text[];
BEGIN
  SELECT domain_hints INTO allowed FROM corpus_discovery WHERE id=task_id AND status='reserved' FOR UPDATE;
  IF NOT FOUND OR cardinality(urls)>5 OR EXISTS (SELECT FROM unnest(urls) AS candidate(url)
    WHERE url IS NULL OR length(url)>1000 OR url !~ '^https://[a-z0-9.-]+/'
      OR NOT substring(url FROM '^https://([a-z0-9.-]+)/')=ANY(allowed))
  THEN RETURN false; END IF;
  PERFORM record_live_provider(task_id,actual,NULL,NULL,NULL);
  UPDATE corpus_discovery SET status=CASE WHEN urls IS NULL THEN 'uncertain' ELSE 'complete' END,
    candidates=urls,checked_at=clock_timestamp() WHERE id=task_id;
  RETURN true;
END $$;

REVOKE ALL ON FUNCTION reserve_corpus_search(uuid,integer,text),finish_corpus_search(uuid,text[],integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION reserve_corpus_search(uuid,integer,text),finish_corpus_search(uuid,text[],integer) TO credevia_ingest;
INSERT INTO schema_versions VALUES (7);
\endif
COMMIT;
