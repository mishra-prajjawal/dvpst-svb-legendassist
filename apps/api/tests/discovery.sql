SET ROLE credevia_migrate;
SET search_path=credevia,pg_catalog;
INSERT INTO institutions(id,display_name,country,city,registry_version) VALUES
  ('00000000-0000-0000-0009-000000000901','Discovery Issuer','IN','Synthetic',1),
  ('00000000-0000-0000-0009-000000000902','Discovery Recipient','US','Synthetic',1);
INSERT INTO policy_targets(institution_id,role,stage,canonical_url,discover_by_host)
SELECT i.id,t.role,s.stage,t.host,true
FROM (VALUES ('Discovery Issuer','issuer','https://issuer.example/'),
             ('Discovery Recipient','recipient','https://recipient.example/')) t(name,role,host)
JOIN institutions i ON i.display_name=t.name
CROSS JOIN (VALUES ('APPLICATION'),('FINAL_DOCUMENTS')) s(stage);
UPDATE policy_targets SET preferred_url='https://issuer.example/application'
WHERE institution_id='00000000-0000-0000-0009-000000000901' AND stage='APPLICATION';
