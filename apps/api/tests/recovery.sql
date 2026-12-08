\set ON_ERROR_STOP on
INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch)
SELECT '00000000-0000-0000-0000-000000000091',sha256('synthetic recovery'::bytea),epoch FROM credevia.auth_control;
INSERT INTO credevia.resolution_jobs(id,owner_id,idempotency_digest,request_digest,request,expires_at,created_at)
VALUES('00000000-0000-0000-0000-000000000092','00000000-0000-0000-0000-000000000091','\x01','\x01',
       '{"schema_version":1,"stage":"APPLICATION","academic_status":"COMPLETION_CONFIRMED","source_institution_id":"00000000-0000-0000-0000-000000000001","destination_institution_id":"00000000-0000-0000-0000-000000000002"}',
       clock_timestamp()+interval '1 hour',clock_timestamp()-interval '1 day');
INSERT INTO credevia.job_events(job_id,seq,kind) VALUES('00000000-0000-0000-0000-000000000092',1,'accepted');
