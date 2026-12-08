-- Load fixtures only into disposable qualification databases.
WITH users AS (
    SELECT i, md5('benchmark owner ' || i)::uuid AS owner
    FROM generate_series(1,1000) AS i
), sessions AS (
    INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch)
    SELECT owner,sha256(convert_to(lpad(i::text,43,'b'),'UTF8')),epoch
    FROM users CROSS JOIN credevia.auth_control RETURNING session_id,expires_at
), jobs AS (
    INSERT INTO credevia.resolution_jobs(id,owner_id,idempotency_digest,request_digest,request,state,expires_at)
    SELECT md5('benchmark job ' || i)::uuid,owner,sha256(convert_to('benchmark-replay-' || i,'UTF8')),
           sha256('{"academic_status":"COMPLETION_CONFIRMED","destination_institution_id":"00000000-0000-0000-0000-000000000002","schema_version":1,"source_institution_id":"00000000-0000-0000-0000-000000000001","stage":"APPLICATION"}'::bytea),
           '{"schema_version":1,"stage":"APPLICATION","academic_status":"COMPLETION_CONFIRMED","source_institution_id":"00000000-0000-0000-0000-000000000001","destination_institution_id":"00000000-0000-0000-0000-000000000002"}',
           'COMPLETED',expires_at
    FROM users JOIN sessions ON session_id=owner RETURNING id
)
INSERT INTO credevia.plans(job_id,payload)
SELECT jobs.id,sample.payload FROM jobs CROSS JOIN LATERAL (SELECT payload FROM credevia.plans LIMIT 1) sample;
