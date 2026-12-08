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
