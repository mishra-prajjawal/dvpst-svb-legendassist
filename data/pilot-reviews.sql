-- Reviewed public policy anchors for the four-institution pilot.
-- Load after pilot-registry.sql. This file does not publish live policy versions.
BEGIN;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;

INSERT INTO policy_reviews(id,institution_id,role,stage,canonical_url,scope,anchor,passage,predicates)
SELECT review_id::uuid,t.institution_id,t.role,t.stage,t.canonical_url,scope,anchor,passage,predicates::jsonb
FROM (VALUES
  ('00000000-0000-0000-0002-000000000001','052gg0110','issuer','APPLICATION','GENERAL',
    'passed your examinations and have not had your degree conferred',
    'After passing the required examinations, Oxford can issue a digital Degree Confirmation Letter before conferral.',
    '{"kind":"issue","meaning":"COMPLETION","name":"Digital Degree Confirmation Letter","statuses":["COMPLETION_CONFIRMED"]}'),
  ('00000000-0000-0000-0002-000000000002','052gg0110','issuer','FINAL_DOCUMENTS','GENERAL',
    'passed your examinations and have not had your degree conferred',
    'After passing the required examinations, Oxford can issue a digital Degree Confirmation Letter before conferral.',
    '{"kind":"issue","meaning":"COMPLETION","name":"Digital Degree Confirmation Letter","statuses":["COMPLETION_CONFIRMED"]}'),
  ('00000000-0000-0000-0002-000000000003','006hf6230','recipient','FINAL_DOCUMENTS','GENERAL',
    'issued after you have officially graduated',
    'For master’s enrolment Twente accepts a qualifying graduation statement only after official graduation.',
    '{"kind":"award_required","meaning":"AWARD","name":"Graduation statement"}'),
  ('00000000-0000-0000-0002-000000000004','013meh722','issuer','APPLICATION','GENERAL',
    'does not issue provisional degree certificates',
    'Cambridge does not issue provisional degree certificates. Its College Tutorial Office can provide a proof-of-study letter.',
    '{"kind":"exclude","meaning":"AWARD","name":"Provisional degree certificate","statuses":["COMPLETION_CONFIRMED"]}'),
  ('00000000-0000-0000-0002-000000000005','05a28rw58','recipient','APPLICATION','INTERNATIONAL_BACHELOR',
    'please provide a provisional degree certificate or graduation confirmation',
    'For the international bachelor’s route, ETH Zurich requests a provisional degree certificate or graduation confirmation if the degree certificate is pending.',
    '{"kind":"accept","meaning":"COMPLETION","name":"Graduation confirmation","statuses":["COMPLETION_CONFIRMED"]}'),
  ('00000000-0000-0000-0002-000000000006','05a28rw58','recipient','APPLICATION','INTERNATIONAL_BACHELOR',
    'in addition to the official final transcript/academic record',
    'Include the official final transcript or academic record for completed programmes.',
    '{"kind":"requirement","meaning":"COMPLETION","name":"Final transcript or academic record"}'),
  ('00000000-0000-0000-0002-000000000007','05a28rw58','recipient','APPLICATION','INTERNATIONAL_BACHELOR',
    'a scan of the diploma supplement(s)/HEAR report is required',
    'For degrees obtained in the European educational area, include the applicable Diploma Supplement or HEAR report.',
    '{"kind":"requirement","meaning":"COMPLETION","name":"Diploma Supplement or HEAR"}')
) AS r(review_id,ror,role,stage,scope,anchor,passage,predicates)
JOIN institutions i ON i.ror_id='https://ror.org/' || r.ror
JOIN policy_targets t ON t.institution_id=i.id AND t.role=r.role AND t.stage=r.stage
ON CONFLICT (id) DO NOTHING;
COMMIT;
