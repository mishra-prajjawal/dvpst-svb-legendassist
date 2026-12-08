DO $$
DECLARE attempt uuid := gen_random_uuid();
BEGIN
  IF NOT credevia.reserve_provider(attempt,2000000,'synthetic')
    OR credevia.reserve_provider(gen_random_uuid(),1,'synthetic')
    OR credevia.reserve_provider(attempt,1,'synthetic')
    OR NOT credevia.settle_provider(attempt,1999999)
    OR NOT credevia.reserve_provider(gen_random_uuid(),1,'synthetic')
    OR credevia.settle_provider(attempt,0)
  THEN RAISE EXCEPTION 'Provider budget reservation invariant failed'; END IF;
END
$$;

INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch,last_seen_at)
SELECT id,sha256(id::text::bytea),epoch,clock_timestamp()-interval '6 minutes'
FROM credevia.auth_control CROSS JOIN (VALUES
  ('00000000-0000-0000-0000-000000000081'::uuid),('00000000-0000-0000-0000-000000000082'::uuid)
) AS fixture(id);
INSERT INTO credevia.resolution_jobs(id,owner_id,idempotency_digest,request_digest,request,expires_at)
VALUES('00000000-0000-0000-0000-000000000083','00000000-0000-0000-0000-000000000081',
       '\x00','\x00','{}',clock_timestamp()+interval '1 hour');

BEGIN;
SET LOCAL ROLE credevia_api;
DO $$
DECLARE job CONSTANT uuid := '00000000-0000-0000-0000-000000000083';
BEGIN
  IF NOT EXISTS (SELECT FROM credevia.read_demo_job(sha256('00000000-0000-0000-0000-000000000081'::bytea),job)
                WHERE read_only='off' AND authenticated AND job_id=job)
  THEN RAISE EXCEPTION 'The owner could not read the private job'; END IF;
  IF NOT EXISTS (SELECT FROM credevia.demo_sessions WHERE session_id='00000000-0000-0000-0000-000000000081'
                 AND last_seen_at>clock_timestamp()-interval '1 minute')
    OR NOT EXISTS (SELECT FROM credevia.read_demo_job(sha256('00000000-0000-0000-0000-000000000082'::bytea),job)
                   WHERE authenticated AND job_id IS NULL)
    OR NOT EXISTS (SELECT FROM credevia.read_demo_job(sha256('invalid fixture'::bytea),job)
                   WHERE NOT authenticated AND job_id IS NULL)
  THEN RAISE EXCEPTION 'Authenticated job read leaked ownership or lost activity'; END IF;
END $$;
COMMIT;

BEGIN READ ONLY;
SET LOCAL ROLE credevia_api;
DO $$
BEGIN
  IF EXISTS (SELECT FROM credevia.resolution_jobs)
    OR NOT EXISTS (SELECT FROM credevia.read_demo_job(sha256('00000000-0000-0000-0000-000000000081'::bytea),
                      '00000000-0000-0000-0000-000000000083')
                   WHERE read_only='on' AND NOT authenticated AND job_id IS NULL)
  THEN RAISE EXCEPTION 'Read-only or reused connection exposed private jobs'; END IF;
END $$;
ROLLBACK;

DELETE FROM credevia.demo_sessions WHERE session_id IN ('00000000-0000-0000-0000-000000000081',
                                                       '00000000-0000-0000-0000-000000000082');

DO $$
DECLARE owner uuid:=gen_random_uuid(); job uuid:=gen_random_uuid(); old_fence bigint; new_fence bigint;
BEGIN
  INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch)
    SELECT owner,sha256(convert_to(owner::text,'UTF8')),epoch FROM credevia.auth_control;
  INSERT INTO credevia.resolution_jobs(id,owner_id,idempotency_digest,request_digest,request,expires_at,created_at)
    VALUES(job,owner,'\x00','\x00','{}',clock_timestamp()+interval '1 hour',clock_timestamp()-interval '1 day');
  SELECT fence INTO old_fence FROM credevia.claim_job() WHERE id=job;
  UPDATE credevia.resolution_jobs SET lease_until=clock_timestamp()-interval '1 second' WHERE id=job;
  SELECT fence INTO new_fence FROM credevia.claim_job() WHERE id=job;
  IF old_fence IS NULL OR new_fence IS NULL OR new_fence<=old_fence OR credevia.finish_job(job,old_fence,'{}')
  THEN RAISE EXCEPTION 'Lease fencing failed'; END IF;
  UPDATE credevia.resolution_jobs SET state='CANCELED',fence=fence+1 WHERE id=job;
  IF credevia.finish_job(job,new_fence,'{}') THEN RAISE EXCEPTION 'Canceled result was published'; END IF;
END
$$;

BEGIN;
INSERT INTO credevia.provider_reservations(attempt,price_version,day,reserved_microusd)
SELECT gen_random_uuid(),'synthetic',CURRENT_DATE-i,2000000 FROM generate_series(1,9) AS i;
DO $$
BEGIN
  IF credevia.reserve_provider(gen_random_uuid(),1,'synthetic')
  THEN RAISE EXCEPTION 'Lifetime spent balance did not survive the day boundary'; END IF;
END
$$;
ROLLBACK;

DO $$
DECLARE owner uuid:=gen_random_uuid(); job uuid:=gen_random_uuid(); lease bigint;
BEGIN
  INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch)
    SELECT owner,sha256(convert_to(owner::text,'UTF8')),epoch FROM credevia.auth_control;
  INSERT INTO credevia.resolution_jobs(id,owner_id,idempotency_digest,request_digest,request,expires_at,created_at)
    VALUES(job,owner,'\x00','\x00','{}',clock_timestamp()+interval '1 hour',clock_timestamp()-interval '1 day');
  SELECT fence INTO lease FROM credevia.claim_job() WHERE id=job;
  DELETE FROM credevia.resolution_jobs WHERE id=job;
  IF lease IS NULL OR credevia.finish_job(job,lease,'{}') OR EXISTS (SELECT FROM credevia.plans WHERE job_id=job)
  THEN RAISE EXCEPTION 'Cleared job was resurrected'; END IF;
  INSERT INTO credevia.plan_shares(view_digest,management_digest,owner_id,job_id,retry_digest,
                                   include_status,payload,expires_at)
    VALUES(sha256('old view'::bytea),sha256('old management'::bytea),owner,job,'\x00',
           false,'{}',clock_timestamp()-interval '1 second');
  IF credevia.read_share(sha256('old view'::bytea)) IS NOT NULL
  THEN RAISE EXCEPTION 'An expired share remained publicly available'; END IF;
END
$$;
