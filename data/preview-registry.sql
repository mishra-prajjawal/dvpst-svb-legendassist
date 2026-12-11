-- Additional public identity for the live preview. ROR 00f54p054, verified 2026-12-11.
BEGIN;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;

INSERT INTO institutions(id,ror_id,display_name,country,city,registry_version)
VALUES ('66f7aabb-3b0c-5ddd-a13d-1d51b45daefe','https://ror.org/00f54p054',
        'Stanford University','US','Stanford',216)
ON CONFLICT (ror_id) DO NOTHING;

-- Approved search hosts only. Each check discovers its own stage-specific page.
INSERT INTO policy_targets(institution_id,role,stage,canonical_url,discover_by_host)
SELECT i.id,h.role,s.stage,h.url,true
FROM (VALUES ('https://ror.org/02qyf5152','issuer','https://acad.iitb.ac.in/'),
             ('https://ror.org/00f54p054','recipient','https://gradadmissions.stanford.edu/')) h(ror,role,url)
JOIN institutions i ON i.ror_id=h.ror
CROSS JOIN (VALUES ('APPLICATION'),('FINAL_DOCUMENTS')) s(stage)
ON CONFLICT (institution_id,role,stage) DO NOTHING;

COMMIT;
