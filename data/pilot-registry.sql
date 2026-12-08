-- ROR CC0 v2.16, Zenodo record 24378467.
-- ZIP SHA-256 40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b
BEGIN;
SET LOCAL ROLE credevia_migrate;
SET LOCAL search_path = credevia, pg_catalog;

INSERT INTO institutions(id,ror_id,display_name,country,city,registry_version) VALUES
  ('00000000-0000-0000-0001-000000000001','https://ror.org/052gg0110','University of Oxford','GB','Oxford',216),
  ('00000000-0000-0000-0001-000000000002','https://ror.org/006hf6230','University of Twente','NL','Enschede',216),
  ('00000000-0000-0000-0001-000000000003','https://ror.org/013meh722','University of Cambridge','GB','Cambridge',216),
  ('00000000-0000-0000-0001-000000000004','https://ror.org/05a28rw58','ETH Zurich','CH','Zurich',216)
ON CONFLICT (id) DO UPDATE SET ror_id=excluded.ror_id,display_name=excluded.display_name,
  country=excluded.country,city=excluded.city,registry_version=excluded.registry_version
WHERE institutions.registry_version<excluded.registry_version;

INSERT INTO institution_aliases(institution_id,display_name)
SELECT id, unnest(aliases) FROM institutions JOIN (VALUES
  ('https://ror.org/052gg0110', ARRAY['Oxford University','Prifysgol Rhydychen']),
  ('https://ror.org/006hf6230', ARRAY['Universiteit Twente']),
  ('https://ror.org/013meh722', ARRAY['Cambridge University','Prifysgol Caergrawnt',
    'The Chancellor, Masters, and Scholars of the University of Cambridge']),
  ('https://ror.org/05a28rw58', ARRAY['ETH','ETHZ','ETH Zürich','ETH-Zürich','ETH Zuerich','ETH Zentrum','ETH Hönggerberg',
    'ETH di Zurigo','Eidgenoessische Technische Hochschule Zuerich','Eidgenössische Technische Hochschule Zürich',
    'Politecnico Federale di Zurigo','Swiss Federal Institute of Technology Zurich',
    'Swiss Federal Institute of Technology in Zurich','École Polytechnique Fédérale de Zurich'])
) AS registry(ror,aliases) ON ror_id=ror
ON CONFLICT DO NOTHING;

-- Policy ownership is reviewed separately from institutional identity.
INSERT INTO policy_targets(institution_id,role,stage,canonical_url)
SELECT id,role,stage,url FROM institutions JOIN (VALUES
  ('https://ror.org/052gg0110','issuer','APPLICATION','https://www.ox.ac.uk/students/graduation/certificates'),
  ('https://ror.org/052gg0110','issuer','FINAL_DOCUMENTS','https://www.ox.ac.uk/students/graduation/certificates'),
  ('https://ror.org/006hf6230','recipient','FINAL_DOCUMENTS',
    'https://www.utwente.nl/en/education/student-services/upcoming-students/enrolment/admission-enrolment-documents/'),
  ('https://ror.org/013meh722','issuer','APPLICATION',
    'https://student-registry-help.admin.cam.ac.uk/hc/en-gb/articles/18970420434962-I-have-just-completed-my-studies-can-I-get-a-provisional-degree-certificate'),
  ('https://ror.org/05a28rw58','recipient','APPLICATION',
    'https://ethz.ch/en/studies/master/application/international-bachelor/application-documents/general-documents.html')
) AS reviewed(ror,role,stage,url) ON ror_id=ror
ON CONFLICT DO NOTHING;
COMMIT;
