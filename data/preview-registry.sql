-- Additional public identity for the live preview. ROR 00f54p054, verified 2026-12-11.
BEGIN;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path=credevia,pg_catalog;

INSERT INTO institutions(id,ror_id,display_name,country,city,registry_version)
VALUES ('66f7aabb-3b0c-5ddd-a13d-1d51b45daefe','https://ror.org/00f54p054',
        'Stanford University','US','Stanford',216)
ON CONFLICT (ror_id) DO NOTHING;

COMMIT;
