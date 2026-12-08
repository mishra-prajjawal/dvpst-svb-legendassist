-- Disposable preview only. See docs/public-policy-pilot.md for review scope.
BEGIN;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;

INSERT INTO institutions (id, display_name, country, city, registry_version) VALUES
    ('00000000-0000-0000-0001-000000000001', 'University of Oxford', 'GB', 'Oxford', 1),
    ('00000000-0000-0000-0001-000000000002', 'University of Twente', 'NL', 'Enschede', 1)
ON CONFLICT (id) DO NOTHING;

INSERT INTO sources (id, institution_id, canonical_url, role, scope) VALUES
    ('00000000-0000-0000-0001-000000000011', '00000000-0000-0000-0001-000000000001',
     'https://www.ox.ac.uk/students/graduation/certificates', 'issuer', 'GENERAL'),
    ('00000000-0000-0000-0001-000000000012', '00000000-0000-0000-0001-000000000002',
     'https://www.utwente.nl/en/education/student-services/upcoming-students/enrolment/admission-enrolment-documents/',
     'recipient', 'GENERAL')
ON CONFLICT (id) DO NOTHING;

WITH evidence (version_id, source_id, passage) AS (VALUES
    ('00000000-0000-0000-0001-000000000021'::uuid, '00000000-0000-0000-0001-000000000011'::uuid,
     'Oxford can issue a digital Degree Confirmation Letter after successful course completion, including before degree conferral.'),
    ('00000000-0000-0000-0001-000000000022'::uuid, '00000000-0000-0000-0001-000000000012'::uuid,
     'Twente accepts a qualifying graduation statement for master’s enrolment only after official graduation. A statement with a future graduation date is insufficient.')
)
INSERT INTO source_versions (id, source_id, content_sha256, fetched_at, excerpt, schema_version)
SELECT version_id, source_id, sha256(convert_to(passage, 'UTF8')), '2026-12-08 11:38:00+00', passage, 1
FROM evidence
ON CONFLICT (id) DO NOTHING;

UPDATE sources s SET current_version_id = v.id
FROM source_versions v
WHERE s.id = v.source_id AND s.current_version_id IS NULL
    AND v.id IN ('00000000-0000-0000-0001-000000000021', '00000000-0000-0000-0001-000000000022');

INSERT INTO policy_rules (id, source_version_id, stage, document_type, predicates, extraction_version, review_status) VALUES
    ('00000000-0000-0000-0001-000000000031', '00000000-0000-0000-0001-000000000021', 'APPLICATION', 'COMPLETION',
     '{"kind":"issue","meaning":"COMPLETION","name":"Digital Degree Confirmation Letter","statuses":["COMPLETION_CONFIRMED"]}',
     'public-policy-pilot-1', 'reviewed'),
    ('00000000-0000-0000-0001-000000000032', '00000000-0000-0000-0001-000000000022', 'FINAL_DOCUMENTS', 'AWARD',
     '{"kind":"award_required","meaning":"AWARD","name":"Graduation statement"}',
     'public-policy-pilot-1', 'reviewed')
ON CONFLICT (id) DO NOTHING;
COMMIT;
