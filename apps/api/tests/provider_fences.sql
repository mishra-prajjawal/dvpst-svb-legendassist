BEGIN;
DO $$
DECLARE
  issuer uuid := '00000000-0000-0000-0001-000000000001';
  owner uuid := gen_random_uuid();
  job uuid := gen_random_uuid();
  duplicate uuid := gen_random_uuid();
  claim uuid := gen_random_uuid();
  attempt uuid := gen_random_uuid();
  approved uuid[] := ARRAY['00000000-0000-0000-0002-000000000001'::uuid];
  body jsonb := jsonb_build_object('source_institution_id',issuer,'stage','APPLICATION');
BEGIN
  INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch)
    SELECT owner,sha256(convert_to(owner::text,'UTF8')),epoch FROM credevia.auth_control;
  INSERT INTO credevia.resolution_jobs (id,owner_id,idempotency_digest,request_digest,request,state,fence,lease_until,expires_at)
    SELECT id,owner,sha256(convert_to(id::text,'UTF8')),'\x01',body,'RUNNING',1,
      clock_timestamp()+interval '15 seconds',clock_timestamp()+interval '1 hour'
    FROM unnest(ARRAY[job,duplicate]) id;
  SET LOCAL ROLE credevia_api;
  IF NOT credevia.claim_policy_refresh(job,1,issuer,'issuer','APPLICATION',claim)
    OR credevia.claim_policy_refresh(duplicate,1,issuer,'issuer','APPLICATION',gen_random_uuid())
    OR credevia.claim_policy_refresh(job,1,issuer,'issuer','FINAL_DOCUMENTS',gen_random_uuid())
    OR NOT credevia.reserve_live_provider(job,1,claim,attempt,'exa_search',4000,'test',4000,20,120000,0)
    OR credevia.reserve_live_provider(job,1,claim,attempt,'exa_search',4000,'test',8000,20,120000,0)
    OR credevia.reserve_live_provider(job,1,claim,gen_random_uuid(),'exa_contents',1,'test',4000,20,120000,0)
    OR credevia.reserve_live_provider(job,1,claim,gen_random_uuid(),'openai',1,'test',8000,20,2000,2001)
    OR NOT credevia.reserve_live_provider(job,1,claim,gen_random_uuid(),'openai',1,'test',8000,20,2000,1000)
    OR credevia.reserve_live_provider(job,1,claim,gen_random_uuid(),'openai',1,'test',8000,20,2000,1001)
    OR credevia.publish_policy_refresh(job,1,claim,ARRAY[gen_random_uuid()],clock_timestamp())
  THEN RAISE EXCEPTION 'Provider claim, cap, retry or approval invariant failed'; END IF;
  PERFORM credevia.record_live_provider(attempt,5000,NULL,NULL,NULL);
  IF credevia.reserve_live_provider(job,1,claim,gen_random_uuid(),'exa_search',1,'test',8000,20,120000,0)
  THEN RAISE EXCEPTION 'Provider overage did not halt dispatch'; END IF;
  SET LOCAL ROLE postgres;
  UPDATE credevia.resolution_jobs SET fence=2 WHERE id=job;
  SET LOCAL ROLE credevia_api;
  IF credevia.live_job(job,1,true) OR credevia.publish_policy_refresh(job,1,claim,approved,clock_timestamp())
  THEN RAISE EXCEPTION 'Stale provider job renewed or published'; END IF;
END $$;
ROLLBACK;
