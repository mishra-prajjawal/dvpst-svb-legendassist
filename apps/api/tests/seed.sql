INSERT INTO credevia.sources(id,institution_id,canonical_url,role,scope) VALUES
('00000000-0000-0000-0000-000000000011','00000000-0000-0000-0000-000000000001','https://issuer.invalid/document','issuer','GENERAL'),
('00000000-0000-0000-0000-000000000012','00000000-0000-0000-0000-000000000002','https://destination.invalid/policy','recipient','GENERAL');
INSERT INTO credevia.source_versions(id,source_id,content_sha256,fetched_at,excerpt,schema_version)
SELECT gen_random_uuid(), id, sha256(convert_to(role,'UTF8')), clock_timestamp(),
  CASE role WHEN 'issuer' THEN 'The registrar issues a completion letter.'
       ELSE 'The completion letter can be used for this application.' END,1
FROM credevia.sources;
UPDATE credevia.sources s SET current_version_id=v.id FROM credevia.source_versions v WHERE v.source_id=s.id;
INSERT INTO credevia.policy_rules(id,source_version_id,stage,document_type,predicates,extraction_version,review_status)
SELECT gen_random_uuid(), current_version_id,'APPLICATION','COMPLETION',
  jsonb_build_object('kind',CASE role WHEN 'issuer' THEN 'issue' ELSE 'accept' END,
    'meaning','COMPLETION','name','Completion letter','statuses',jsonb_build_array('COMPLETION_CONFIRMED')),
  'synthetic-1','reviewed' FROM credevia.sources;
INSERT INTO credevia.demo_sessions(session_id,token_digest,auth_epoch,last_seen_at,expires_at)
SELECT gen_random_uuid(),sha256(convert_to(repeat(s.marker,43),'UTF8')),
       a.epoch-s.old_epoch,clock_timestamp()-s.idle,clock_timestamp()+s.remaining
FROM credevia.auth_control a,
 (VALUES ('x',0,interval '61 minutes',interval '1 hour'),
         ('y',0,interval '0 minutes',interval '-1 second'),
         ('z',1,interval '0 minutes',interval '1 hour')) AS s(marker,old_epoch,idle,remaining);
