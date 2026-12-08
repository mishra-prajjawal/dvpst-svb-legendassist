DO $$
BEGIN
  IF (SELECT count(*) FROM credevia.schema_versions) <> 2
    OR (SELECT count(*) FROM credevia.institutions) <> 2
    OR (SELECT count(*) FROM credevia.test_allowances) <> 2
  THEN RAISE EXCEPTION 'Leg 1 objects or data changed'; END IF;
END
$$;
