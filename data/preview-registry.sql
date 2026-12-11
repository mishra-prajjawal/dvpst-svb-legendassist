-- Additional public identity for the live preview. ROR 00f54p054, verified 2026-12-11.
BEGIN;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;

INSERT INTO institutions(id,ror_id,display_name,country,city,registry_version)
VALUES ('66f7aabb-3b0c-5ddd-a13d-1d51b45daefe','https://ror.org/00f54p054',
        'Stanford University','US','Stanford',216)
ON CONFLICT (ror_id) DO NOTHING;

-- Approved search hosts only. Each check discovers its own stage-specific page.
INSERT INTO policy_targets(institution_id,role,stage,canonical_url,discover_by_host,preferred_url)
SELECT i.id,h.role,s.stage,h.url,true,h.preferred
FROM (VALUES ('https://ror.org/02qyf5152','issuer','https://acad.iitb.ac.in/',
              'https://acad.iitb.ac.in/sites/default/files/transcript.pdf'),
             ('https://ror.org/00f54p054','recipient','https://gradadmissions.stanford.edu/',NULL)) h(ror,role,url,preferred)
JOIN institutions i ON i.ror_id=h.ror
CROSS JOIN (VALUES ('APPLICATION'),('FINAL_DOCUMENTS')) s(stage)
ON CONFLICT (institution_id,role,stage) DO UPDATE SET preferred_url=excluded.preferred_url
WHERE policy_targets.discover_by_host AND policy_targets.canonical_url=excluded.canonical_url;

COMMIT;
