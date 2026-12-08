# Public policy discovery pilot

The pilot fixture contains 25 distinct active educational institutions in
Africa, Asia, Europe, Latin America, North America, and Oceania. The
[provider stage run](provider-staging.md) still uses the existing four
institutions. The larger fixture is a separate release qualification input.

The fixture is derived from CC0 ROR v2.16 and contains names, aliases,
locations, and website hints. ROR website hints constrain discovery.
Review the actual institution ownership, page scope, and applicability
before adding any candidate URL to the live policy approvals.
[Pinned archive](https://zenodo.org/records/24378467) · [ROR data format and license](https://ror.readme.io/docs/data-dump)

## Reproduce and verify locally

```sh
python3 scripts/corpus-pilot.py verify-dump /path/to/v2.16-2026-11-19-ror-data.zip
python3 scripts/corpus-pilot.py plan
VERIFY_CORPUS_PILOT=1 make verify-backend
```

The planner emits 66 searches, two roles per university with an extra
language variant where configured. The initial Search-only estimate is
264,000 micro-USD at the pinned Lite rate. Planning makes zero provider
calls. The Docker verification imports the fixture twice into an isolated
database, exercises the restricted ingestion role and metered runner with
test doubles, and verifies resumption and uncertain charge handling.
[Exa pricing](https://exa.ai/pricing)

## Metered discovery

Run the bulk pilot after the first live provider-stage check and an owner
reservation against the test allowance. Apply migration 007 after the DBA
has created `credevia_ingest` as a no-login role. Grant that role to a
dedicated ingestion login with no membership in the API or migration
roles. As the migration role, pipe `python3 scripts/corpus-pilot.py sql`
into `psql -X -v ON_ERROR_STOP=1` on the pilot database. The load preserves
completed tasks and reuses the four existing profile IDs.

Supply `CORPUS_DATABASE_URL`, `EXA_INGEST_API_KEY`, and
`CORPUS_PRICE_VERSION=2026-12-08` in the operator process environment.
Use a separate restricted ingestion key. Run from the locked API environment
with `PYTHONPATH=apps/api python -m app.corpus --budget-microusd 300000`.
Set the stated cap to the approved amount, up to $0.50. The CLI requires
verified TLS for remote PostgreSQL and defaults to at most 66 tasks.

Reservations count against the shared daily and lifetime limits, plus
the separate ingestion cap. The runner reports candidate availability by
role and language. A completed or uncertain task is skipped on resumption.
After interruption, a reserved task stays held for reconciliation. Compare
its debit with the Exa dashboard before an operator authorizes a rerun.
Review candidates before measuring discovered or extracted policy coverage.
