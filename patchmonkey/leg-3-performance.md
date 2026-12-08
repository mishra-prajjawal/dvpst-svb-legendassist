# Leg 3 performance findings

Evidence date 2026-12-08. Source snapshot based on `13d769a`.

## PERF-001 · High · Open release gate

Lighthouse mobile Performance on `/` remained below 99 after moving the
picker and plan renderer off the initial route. Reproduce with
`make verify-lighthouse` against the production Docker build using the
profiles described in the [README](../README.md#lighthouse-verification).

The three mobile onboarding runs scored 95, 96, and 95. Total Blocking
Time was 267, 231, and 258 ms. The traces point to initialization of the
Next.js client runtime as the principal script task on the entry route.
Lighthouse also attributed 0.019 CLS to loading the Inter Latin web font.
Profile startup on a repeatable browser host and evaluate the client runtime
and font fallback separately. Retest with the original Lighthouse presets
and the keyboard journey before accepting a change.

### Leg 4 follow-up

The Inter fallback reduced onboarding CLS from 0.019 to 0.000 across the
three mobile runs. Initial compressed JavaScript measured 143,584 bytes.
Mobile onboarding scored 92, 91 and 92 with TBT of 334, 367 and 344 ms.
The dominant long tasks still came from the framework startup bundles.
The score did not improve, and the finding stays open.

## PERF-002 · High · Open release gate

The authenticated API smoke exceeded the 13 ms p99 target with the API
capped at 0.55 vCPU. Reproduce with `VERIFY_LOAD=1 make verify-web`. See the
[development record](../docs/development-state.md#local-verification-and-release-gates)
for database execution time, rejection counts, and application latency.
The combined cgroup recorded substantial CPU throttling. The short bursts
do not isolate the cost of application execution from database/HTTP work
and scheduler delay. Repeat using the specified 1-vCPU application budget,
representative sessions, separate load generation, and timed request-path
spans before changing the implementation or its limits.

### Leg 4 follow-up

Paced normal phases at 10 RPS with 1,000 synthetic sessions returned
aggregate p99 of 46.42 ms and 40.80 ms at 1 API vCPU with a separate
0.30-vCPU PostgreSQL cap. All 2,400 normal requests completed. The new
local timing profile separates pool, authorization, query and response
costs for the next constrained run. The finding stays open.
