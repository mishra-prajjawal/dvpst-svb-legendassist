# Leg 3 performance findings

Evidence date 2026-12-08. Source snapshot based on `13d769a`.

## PERF-001 · High · Passed in the Leg 6 qualification profile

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

### Leg 6 Modal qualification

The pinned Chromium/Lighthouse run from `8f517a2` met the mobile threshold
on all four routes. Onboarding scored 99/100/100 with TBT of 100/91/88 ms.
Best Practices and Accessibility were 100 across all 24 device/route runs.
The prior two-vCPU workspace findings remain valid for that environment.

## PERF-002 · High · Passed in the Leg 6 normal workload profile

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

### Leg 6 Modal qualification

Candidate `8f517a2` passed the 13 ms p99 gate at 1 API vCPU and 500 MB.
PostgreSQL and the load runner each had a separate CPU. The two 120-second
normal phases measured 7.76 ms and 10.38 ms p99, with 2,400 requests
completed across 1,000 seeded sessions and no CPU throttling. Peak
in-flight was one. The historical workspace result records a different
resource profile. Sustained and overlapping concurrency and
external RTT still need release evidence. Reproduce the measured profile
with [Modal qualification](../docs/staging-rehearsal.md#modal-qualification).

### Provider candidate workspace check

The shared workspace missed both thresholds during the provider candidate
checks. The two normal API p99s were 75.69 ms and 82.64 ms with all requests
accepted. Authorization accounted for the largest measured request-path
span at p99. The isolated workspace spot check produced 94 on mobile
onboarding and 100 on the script-free example. The earlier Modal result remains
the Leg 6 baseline. The [local performance follow-up](../docs/development-state.md#local-performance-follow-up)
records the conditions and the changes required for a repeatable retest.
