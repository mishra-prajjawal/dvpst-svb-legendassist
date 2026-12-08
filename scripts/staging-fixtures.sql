-- Run only after migrating a dedicated synthetic staging database.
BEGIN;
SELECT pg_advisory_xact_lock(72810401);
SET LOCAL ROLE credevia_migrate;
DO $$
BEGIN
  IF current_database() <> 'credevia_staging'
    OR NOT EXISTS (
      SELECT FROM pg_roles WHERE rolname='credevia_staging_api' AND rolcanlogin
        AND NOT (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls)
    )
    OR NOT pg_has_role('credevia_staging_api','credevia_api','USAGE')
    OR pg_has_role('credevia_staging_api','credevia_migrate','MEMBER')
    OR has_schema_privilege('credevia_staging_api','credevia','CREATE')
    OR has_database_privilege('credevia_staging_api', current_database(),'CREATE')
    OR EXISTS (SELECT FROM pg_namespace WHERE nspname NOT LIKE 'pg_%'
       AND nspname <> 'information_schema' AND has_schema_privilege('credevia_staging_api',oid,'CREATE'))
    OR EXISTS (SELECT FROM credevia.institutions WHERE id NOT IN
      ('00000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002'))
  THEN RAISE EXCEPTION 'Staging database role or fixture boundary failed'; END IF;
END $$;
INSERT INTO credevia.institutions (id,display_name,country,city,registry_version)
VALUES ('00000000-0000-0000-0000-000000000001','Synthetic Issuer','GB','Test City',1),
       ('00000000-0000-0000-0000-000000000002','Synthetic Destination','CA','Test City',1)
ON CONFLICT (id) DO NOTHING;
INSERT INTO credevia.sources(id,institution_id,canonical_url,role,scope) VALUES
('00000000-0000-0000-0000-000000000011','00000000-0000-0000-0000-000000000001','https://issuer.invalid/document','issuer','GENERAL'),
('00000000-0000-0000-0000-000000000012','00000000-0000-0000-0000-000000000002','https://destination.invalid/policy','recipient','GENERAL')
ON CONFLICT (id) DO NOTHING;
INSERT INTO credevia.source_versions(id,source_id,content_sha256,fetched_at,excerpt,schema_version)
SELECT gen_random_uuid(),id,sha256(convert_to(role,'UTF8')),clock_timestamp(),
       CASE role WHEN 'issuer' THEN 'The registrar issues a completion letter.'
       ELSE 'The completion letter can be used for this application.' END,1
FROM credevia.sources WHERE canonical_url IN ('https://issuer.invalid/document','https://destination.invalid/policy')
ON CONFLICT (source_id,content_sha256) DO NOTHING;
UPDATE credevia.sources s SET current_version_id=v.id
FROM credevia.source_versions v WHERE s.id=v.source_id AND s.current_version_id IS NULL
  AND v.content_sha256=sha256(convert_to(s.role,'UTF8'));
UPDATE credevia.source_versions v SET fetched_at=clock_timestamp()
FROM credevia.sources s WHERE s.current_version_id=v.id
AND s.canonical_url IN ('https://issuer.invalid/document','https://destination.invalid/policy');
INSERT INTO credevia.policy_rules(id,source_version_id,stage,document_type,predicates,extraction_version,review_status)
SELECT gen_random_uuid(),current_version_id,'APPLICATION','COMPLETION',
       jsonb_build_object('kind', CASE role WHEN 'issuer' THEN 'issue' ELSE 'accept' END,
       'meaning','COMPLETION','name','Completion letter','statuses',jsonb_build_array('COMPLETION_CONFIRMED')),
       'synthetic-1','reviewed'
FROM credevia.sources s WHERE s.canonical_url IN ('https://issuer.invalid/document','https://destination.invalid/policy')
AND NOT EXISTS (SELECT FROM credevia.policy_rules p WHERE p.source_version_id=s.current_version_id);
COMMIT;
