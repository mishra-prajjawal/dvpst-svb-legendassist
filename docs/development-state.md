# Development state

## 2026-12-08 · First-leg foundation

Base commit `13d769a`. The local migration establishes the public registry and evidence relations and a small test-usage ledger. The test harness validates synthetic decision fixtures and CSS tokens and exercises PostgreSQL, Valkey and Kafka in an isolated Compose project. The GitHub workflow runs verification and gates staging and production deployments on explicit environment setup.

- Specifications: v4 master PRD sections 4 and 12, Data PRD sections 2, 4 and 6, Deployment Security sections 2 and 7, and the v4.1 authentication amendment.
- Research: N10–N11 for PostgreSQL transaction and role boundaries, N13–N16 for Valkey and Kafka, and N24 for Compose.
- The budget ledger is test-only. Account-level spending cannot be inferred from a disposable PostgreSQL instance. Hosted usage reconciliation and the continuing production budget belong to their respective release gates.
- Deployable FastAPI and Next.js targets, hosted workflow execution, Railway-to-Aiven connectivity, live providers, browser E2E, and performance release benchmarks are pending. These require later application milestones or operator-configured environments. No hosted spending was incurred.

### Verification evidence

- Workspace Docker run passed migration replay, least-privilege grants, concurrent test-budget admission and settlement, five decision fixtures, token contrast, Valkey expiry, Kafka topic/round trip, service limits and PostgreSQL persistence after restart with the optional services stopped.
- Docker 29.9.2-2, Compose 5.6.1, Linux amd64 and cgroup v2. Workspace cgroup memory peaks were 124,088,320 bytes for PostgreSQL, 16,158,720 for Valkey and 589,586,432 for Kafka. The Kafka smoke took 55.0 s under the test caps. These are local test measurements.
- Deployment command stubs, Compose configuration validation, Bash syntax, Python compilation, and actionlint 1.7.7 passed. The credential-pattern check used selected patterns and excluded the existing environment files and external handoff assets.
- Valkey reported the host's memory-overcommit configuration during startup. The exercised configuration keeps persistence and replication off. Review the warning before enabling either on a hosted service.
- Isolated candidate checkout with no workspace `.env` passed `make verify-config verify-deploy verify`. The runner's effective 0.15-vCPU and 512-MiB cgroup limits also passed. Memory peaks for the candidate were 171,876,352 bytes (PostgreSQL), 12,144,640 (Valkey), 693,121,024 (Kafka), and 29,642,752 (core test process container). The Kafka smoke took 56.6 s. The verification image shares its PostgreSQL base and measured 694,242,518 bytes locally, including 645,702,340 bytes of shared base. Runtime image and frontend build measurements require deployable application targets.

## 2026-12-08 · Leg 2 backend

Added a non-root FastAPI image, the forward-only resolution migration, an evidence-based deterministic resolver, and the versioned OpenAPI and TypeScript contracts. The API uses session-scoped ownership and durable PostgreSQL job transitions. The provider reservation functions are exercised with synthetic charges. The runtime has no provider call path in this leg. The stages and auth rules follow the master PRD sections 6–7, the backend and data specs, and the v4.1 auth amendment. Research references include A01–A04 and N10–N11, N15 and N17.

### Verification and operating limits

- `make verify-backend` passed locally. It verified fresh and Leg 1 upgrade migrations, replay, five decision cases and stale evidence, authenticated HTTP job completion, concurrent HTTP idempotency, session isolation, stale epochs, expiry, logout, fence rejection after simulated lease loss, and concurrent provider admissions. The Compose API limit was 500,000,000 bytes and the workspace run observed a 97,714,176-byte cgroup peak. The local amd64 API image measured 227,357,184 bytes.
- The client-contract drift check, deployment script stubs, and actionlint passed. Default Compose verification does not load workspace `.env` or `stage.env`.
- The hosted proxy trust configuration, production role provisioning and rotation workflow, real process crash drills, browser and SSE, full outbound provider adapters, and the release performance workload remain pending. The local API uses a conservative shared rate limit in the absence of a proven ingress chain. The migration is additive. Verify backup and restore with an isolated hosted candidate before applying the migration to production.
- No hosted commands, provider requests, deployment, or billing activity were performed.
- An isolated candidate checkout without `.env` or `stage.env` passed the backend and client contract checks. Its API peak was 100,134,912 bytes. Python compilation and strict domain/worker type checking passed.
- The final package and pool typing recheck passed across all five API modules, and the repeat backend run passed with a 98,652,160-byte API memory peak.

## 2026-12-08 · Leg 3 browser and privacy

Added the local Next.js journey, versioned browser/API contract, PostgreSQL
event replay, export, clear, and revocable plan shares. The production
frontend has a nonce-based script policy on interactive pages and a bundled
script-free example. Base UI's picker code loads on field interaction.
PostgreSQL remains authoritative for private reads and shares. The worker
uses commit-driven wakeups plus a bounded recovery timer, and public
autocomplete uses a bounded process-local rate bucket without a durable
write per keystroke.

### Local verification and release gates

- The separate browser network publishes API and web ports only to loopback.
  PostgreSQL remains on the internal network. Local browser containers have
  caps of 0.30 vCPU (database), 0.55 vCPU (API), and 0.15 vCPU (web).
- Reference contracts: master PRD sections 3, 7 and 9, Frontend PRD sections
  2–6, Backend PRD section 4, Data PRD section 2, and the v4.1 session amendment.
  Research references include A02–A04, D01–D05, N10–N11, N15 and N19–N20.
- Pending release checks include hosted proxy behavior, backup restore after
  deletion, independent cross-browser and screen-reader testing, and the
  production baseline at the stated 1,000-user workload. A private backup
  must stay isolated until the restore procedure can verify deletions or purge
  restored private and shared plans. The migration is additive and was
  written to preserve prior tables.
- No provider or telemetry credentials are required for the local run.
  The staging runbook leaves deploy flags off. Future PostHog website counts
  belong in a reviewed Vercel server-only integration.
- The isolated source snapshot based on `13d769a` passed
  `VERIFY_LOAD=1 make verify-web verify-client-contract`. Four Chromium tests
  covered the script-free example, keyboard journey, export, revocation,
  responsive layout and hostile evidence. The initial route transferred
  144,962 bytes of compressed JavaScript before the plan renderer split.
  PostgreSQL passed upgrade, replay, lease, expiry and budget checks.
- After the Lighthouse changes, a fresh Docker rebuild from the same
  isolated source snapshot passed `make verify-web verify-client-contract`
  and the four Chromium tests. The initial JavaScript transfer was
  144,403 bytes. The browser suite enforces the 170 KiB budget.
- The capped smoke peaked at 139,317,248 bytes for the API and 100,868,096
  bytes for the web. The prefix query used the registry index and took
  0.222 ms on 1,000 synthetic rows. API p99 ranged from 58.57 to 86.52 ms for
  accepted reads and 101.92 to 184.49 ms for accepted writes across short
  30–60 request runs with four or 12 workers. The heavier runs returned
  five and 14 rate-limited writes. The API cgroup throttled during 147 of
  315 periods across startup and verification. These runs exceeded the
  13 ms application target and do not qualify the 1,000-user release workload.

### Lighthouse lab gate

The requested baseline is Performance ≥99 on every mobile and desktop
navigation. The local gate also checks Best Practices at 100 and reports
Accessibility. The CLI uses the default mobile and desktop presets with
simulated throttling and fresh Chrome state. The routes are onboarding,
the example, privacy choices, and the signed-out plan entry. The authenticated
journey is exercised separately by Playwright. Field
Core Web Vitals and hosted latency remain release checks.
[Chrome Lighthouse performance scoring](https://developer.chrome.com/docs/lighthouse/performance/performance-scoring)

Lighthouse 13.7.0 and Chrome for Testing 159.0.8154.6 ran 24 cold
navigations against the isolated production build based on `13d769a`.
Docker capped Next.js at 0.15 vCPU and 384 MiB. Chrome ran on the two-vCPU
host outside that container. Each cell lists three samples in run order.
All 24 scored 100 for Best Practices and Accessibility.

| Route | Mobile Performance | Desktop Performance | Mobile LCP (ms) | Mobile TBT (ms) |
|---|---|---|---|---|
| Onboarding | 95, 96, 95 | 100, 99, 100 | 940, 836, 805 | 267, 231, 258 |
| Example | 100, 100, 100 | 100, 100, 100 | 758, 757, 758 | 0, 0, 77 |
| Privacy | 94, 95, 85 | 100, 100, 100 | 826, 795, 787 | 280, 268, 594 |
| Signed-out plan | 93, 93, 89 | 100, 100, 100 | 791, 832, 782 | 321, 324, 441 |

The gate returned a failure for mobile. The longest script tasks in the
interactive route traces were attributed to framework chunks, and onboarding
and the plan route showed 0.019 CLS from the Inter font swap. No hosted
browser runs or provider requests were part of the audit. See
[PERF-001 and PERF-002](../patchmonkey/leg-3-performance.md).

## 2026-12-08 · Leg 4 reliability and performance

Source snapshot based on `13d769a`. Added a local-only timing profile for
pool acquisition, authorization, query round trip, Pydantic validation,
transaction release, response handling and sampled event-loop lag. The
lock-free session lookup now sets transaction-local ownership in the same
query. Mutation locks and PostgreSQL row policies still govern writes.
Browser job and stream code loads on demand. The layout preloads a local
Inter Latin face with a metric-adjusted fallback. The optional Sentry
adapter emits fixed error codes through a bounded queue.

### Verification and rollout

- All four Chromium tests passed against the Docker production build.
  The measured initial route transferred 143,584 bytes of compressed
  JavaScript. Before the timing profile was added, the local offline Sentry
  check passed against the serialized SDK envelope.
- The Modal launcher has a dry-run estimate and requires a recorded
  reservation and committed source. No sandbox, live telemetry, provider
  calls or deployments were started. No hosted charges were incurred.
- Stage-only Sentry configuration is documented in `user_chat/api-keys.md`.
  Optional integrations remain disabled until their processor and release
  gates pass. A private restore must purge private state before service
  access when prior deletions cannot be reconciled.

[SDK configuration](https://docs.sentry.io/platforms/python/configuration/options/) ·
[Modal VM runtime](https://modal.com/docs/guide/runtime-and-platform)

### Paced API workload

The two-vCPU workspace ran the API at 1 vCPU and 500,000,000 bytes with
PostgreSQL at 0.30 vCPU and 1 GiB. The load process ran outside the API
container on the same host. Each normal phase exercised 1,000 distinct
synthetic sessions at 10 offered requests/s for 120 seconds. The write
mix includes idempotent replays and three fresh admissions per phase.

| Phase | Accepted | Rejected | P50 (ms) | P95 (ms) | P99 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Normal 90/10 | 1,200 | 0 | 8.86 | 38.03 | 46.42 | 75.91 |
| Normal 70/30 | 1,200 | 0 | 8.04 | 26.47 | 40.80 | 117.33 |
| 40 RPS overload | 298 | 102 (429) | 7.08 | 46.89 | 121.02 | 223.53 |

Peak in-flight counts were one, two, and six respectively. The API cgroup
peaked at 153,141,248 bytes and throttled during 32 of 3,104 periods over the
run. Both normal mixes exceeded 13 ms p99. This workspace run did not
validate the larger Modal topology. The worker crash drill subsequently
recovered one terminal event, and the isolated restore purge removed
restored private and shared state while retaining reviewed policy.

### Lighthouse rerun

Lighthouse 13.7.0 and Chrome for Testing 159.0.8154.6 completed 24 cold
navigations against the production build. The Next.js container had 0.15
vCPU and 384 MiB. Best Practices and Accessibility scored 100 on every run.

| Route | Mobile Performance | Desktop Performance | Mobile TBT (ms) |
|---|---|---|---|
| Onboarding | 92, 91, 92 | 100, 100, 100 | 334, 367, 344 |
| Example | 100, 100, 100 | 100, 100, 100 | 0, 2, 0 |
| Privacy | 93, 95, 96 | 100, 100, 100 | 305, 251, 215 |
| Signed-out plan | 95, 95, 95 | 100, 100, 100 | 261, 248, 268 |

Measured CLS was 0.000 across these 24 samples. Onboarding scored lower
than the Leg 3 run despite the reduction in initial JavaScript and layout
shift. The largest attributed long tasks were in the existing Next.js
runtime chunks. The mobile Performance gate remains open.

The final isolated source snapshot passed
`VERIFY_API_TIMING=1 VERIFY_RECOVERY=1 make verify-web verify-client-contract`.
The run repeated the four browser tests, checked SSE disconnect and replay,
inspected the Sentry envelope, recovered the crashed worker's job, purged
the isolated backup, and served the static example with API and PostgreSQL
stopped. The Docker API and web memory peaks were 160,227,328 and
235,044,864 bytes. The single opt-in timing sample measured 0.022 ms of pool
wait, 1.163 ms of authorization, 0.599 ms of query round trip, 0.013 ms of
validation, 1.574 ms of transaction release, and 0.301 ms of response
handling. This sample verifies the instrument and is independent of the
earlier sustained p99 measurement.

## 2026-12-08 · Leg 5 staging candidate

The staging workflow is manual on main and requires the staging environment,
an explicit enable flag, and an approved CI/CD ledger case. The API readiness
probe verifies the newly created Railway deployment rather than accepting an
older healthy instance. The Vercel preview and alias must both be protected,
and the alias must resolve to the candidate. Automation authentication stays
scoped to that origin. GitHub's production deployment path is disabled.

The local deployment stubs passed stale readiness, stale alias, preview
protection, and production refusal cases. The PostgreSQL harness replayed the
migration and synthetic fixture scripts under a non-superuser migration login.
The existing HTTP and Playwright journeys use the same tests for local and
hosted rehearsal settings. Configuration validation and actionlint passed.

No GitHub staging environment was present during preflight. No Railway,
Vercel, Aiven, or Modal resources were modified and no hosted charges were
incurred. The stage role and access setup, hosted recovery, and both open
performance gates remain pending. See the
[operator runbook](staging-rehearsal.md).

## 2026-12-08 · Leg 6 Modal preview and qualification

Local Compose supersedes the hosted staging plan from Leg 5. GitHub Actions
runs verification only. The Modal preview build uses a same-origin API
prefix and a dedicated gateway. The application's demo bearer is separate
from Modal's access cookie. The qualification VM uses the committed archive,
pinned browser tooling and separate browser and API timings. The legacy short
workload now reads its three-field result tuples correctly. Hosted test usage
is reserved separately for preview and qualification.

- Local Compose passed migration replay, the four Playwright tests, the
  short-load runner, worker recovery, isolated restore purge and API
  contract checks. The same four Playwright tests passed through the local
  preview gateway with a production build.
- Modal preview commit `4fe1889` served the full browser journey through the
  protected gateway. Unauthenticated requests were rejected, and the URL
  bootstrap returned the app. The Codespaces browser opener timed out, so
  the link and temporary passphrase were handed off in private local files.
- Modal's initial image builder selection was retired. After selecting the
  supported builder, the qualification VM exposed three schedulable CPUs.
  The launcher now reserves one CPU for the runner and measures optional
  brokers in separate phases. The preview and qualification snapshots have
  identical application code, and the qualification snapshot `8f517a2`
  adds the runner fixes.

### Modal browser baseline

The qualification VM ran Lighthouse 13.7.0 with the Chromium browser from
the pinned Playwright image. Each mobile route was measured three times.
Onboarding scored 99/100/100, the example 100/100/100, privacy 100/100/100,
and the signed-out plan 99/100/99. Mobile TBT peaked at 100 ms and
measured CLS was 0.000. The longest mobile onboarding tasks measured
138–150 ms in Next.js runtime chunks. Results apply to the synthetic
qualification profile and are distinct from field measurements.
All twelve desktop navigations scored 100 for Performance. Best Practices
and Accessibility scored 100 across all 24 mobile and desktop samples.

The VM passed the Valkey expiration and Kafka round-trip checks in separate
phases, with memory peaks of 8,249,344 and 446,459,904 bytes respectively.
Worker crash, backup purge, and static example availability also passed.
The first VM run's broker durations came from the Alpine system clock's
unsupported fractional format. The harness now uses Python monotonic
milliseconds. Local serial checks passed with durations of 3,636 ms for
Valkey expiry and 56,097 ms for the Kafka round trip, including CLI startup.

### Modal API baseline

The committed `8f517a2` candidate ran with a 1-vCPU, 500-MB API, a separate
1-vCPU PostgreSQL container, a 1 GiB PostgreSQL filesystem, and a load
generator on the third guest CPU. The runner seeded 1,000 synthetic sessions
and used the real authorization path. Both normal phases lasted 120 seconds
at 10 offered requests per second. Each had one peak in-flight request.

| Phase | Accepted / offered | P50 | P95 | P99 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| Warm-up, 5 req/s | 100 / 100 | 3.92 ms | 6.81 ms | 8.16 ms | 18.73 ms |
| 90% reads, 10% writes | 1,200 / 1,200 | 3.47 ms | 6.17 ms | 7.76 ms | 11.10 ms |
| 70% reads, 30% writes | 1,200 / 1,200 | 4.56 ms | 6.81 ms | 10.38 ms | 13.17 ms |
| Overload, 40 req/s | 297 / 400 | 3.54 ms | 6.12 ms | 7.69 ms | 10.92 ms |

All operation p99s in the two normal phases were within 13 ms. The highest
was 12.10 ms for replay in the 70/30 mix. That phase recorded 3.29 ms p99
for authorization, 1.44 ms for the query span, and 0.047 ms for pool wait.
The API cgroup peaked at 85,786,624 bytes and recorded zero CPU throttling
periods. Twenty-five terminal jobs had 12.80 ms p99 queue-to-completion time.
All 103 overload rejections were HTTP 429. Lease fencing and concurrent
provider budget checks passed after the load test. The VM was terminated and
its Docker projects were removed.

### Reconciliation and remaining validation

Modal reported $0.14589201 in tagged compute across the qualification and
two preflight attempts. The live preview had accrued $0.06806946 at 11:33
UTC. Each mode had a $1 reservation against the $12 testing allowance.
These totals describe tagged VM compute. The preview total continues to
accrue until shutdown.

The Lighthouse and API thresholds passed for these measured profiles.
Sustained and overlapping load, remote database latency, live provider
calls, and hosted production release checks remain unverified. The browser
and service tests used disposable synthetic data. The local engineering
record contains the per-run Lighthouse and API output. See the
[performance findings](../patchmonkey/leg-3-performance.md).

### Preview follow-up

The [public policy pilot](public-policy-pilot.md) adds two manually reviewed
rules, from Oxford and Twente, to the disposable preview database. Local
HTTP checks confirmed the application-stage fallback and the final-document
requirement. A local Chromium journey exercised the picker, authenticated
plan, official source link, and deletion. The fixture was also loaded into
the already-running protected Modal preview without creating another VM.

Future preview launches stop after 15 minutes without gateway requests,
subject to the existing 30-minute maximum. A real local NGINX test using
short windows verified that browser traffic resets the window and the
private status probe does not. The new VM shutdown wiring has not been run
on a fresh Modal sandbox. The earlier preview retained its scheduled expiry.

The worker reads reviewed PostgreSQL policy versions. It has no Exa or
OpenAI adapter and cannot refresh missing or stale policy evidence. The
remaining product slice is the bounded public-source discovery and
validation flow described in PRD sections 6.2–6.3. See
[DISC-001](../patchmonkey/provider-discovery.md).

## 2026-12-08 · Provider implementation and release preparation

The Leg 6 follow-up is recorded in `c8b8031`. The next implementation adds
the ROR v2.16 four-institution cut, reviewed source scopes, an Exa search and
fresh-content adapter, and GPT-6 Luna structured extraction. PostgreSQL
serializes per-attempt spend and refresh claims and checks the worker fence
before publication. One material qualification-level clarification can
continue a private job through the existing SSE flow. Clearing the job
revokes both versions and their shares.

The six fake-backed cases passed through the normal job API, including six
calls on the cold Oxford–ETH request and zero for the separate warm request.
The browser continuation showed the Oxford and ETH evidence and cleared the
result. The clean Compose run for `14d29c3` passed all five browser checks,
restricted migration replay, API and provider simulations, lease fencing and
spend limits, worker crash recovery, backup purge, and OpenAPI/TypeScript
agreement. Release command stubs and actionlint passed.

The live provider run requires `stage.env` and the approved stage project
limits. No paid provider request, new Modal sandbox, or production deployment
was started. The 25-institution pilot, 50-case release evaluation, and
hosted readiness checks remain open. See the [provider staging procedure](provider-staging.md)
and [release setup](release.md).

### Local performance follow-up

The provider candidate working tree was measured on the shared workspace
with a 1-vCPU, 500-MB API and 0.30-vCPU PostgreSQL. The runner seeded
1,000 sessions and offered 10 requests per second for 120 seconds per
normal phase. Both phases completed 1,200 requests. The workspace run
missed the latency threshold even though the earlier Leg 6 Modal profile
passed. The approval controls and timed authorization spans stayed enabled.

| Phase | Accepted / offered | P50 | P95 | P99 | Maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| 90/10 normal | 1,200 / 1,200 | 5.88 ms | 39.98 ms | 75.69 ms | 116.43 ms |
| 70/30 normal | 1,200 / 1,200 | 7.44 ms | 53.42 ms | 82.64 ms | 342.26 ms |
| 40 req/s overload | 294 / 400 | 5.68 ms | 56.19 ms | 117.00 ms | 232.64 ms |

Peak in-flight was two and four for the normal phases. Authorization
p99 reached 64.05 ms and 55.70 ms. The API reported 49 throttling periods
and 940,712 µs throttled. Queue-to-completion p99 was 203.40 ms for 22
terminal jobs. A harness edit during the run interrupted its final memory
snapshot. Use an isolated host with separate runner and database CPU
allocations for the next release measurement.

The concurrent workspace Lighthouse run was stopped after six samples.
Onboarding scored 91, 71, and 73 on mobile, and the script-free example
scored 78, 99, and 98. These measurements overlap other workspace activity.
An isolated mobile spot check scored 94 on onboarding at 293 ms TBT and
100 on the example at 0 ms TBT. Both scored 100 for Best Practices and
Accessibility. The initial compressed script transfer was 143,769 bytes.
Both performance gates remain open for the new candidate.

Disk cleanup removed 47 unused verification image tags and reclaimed 1.623
GB of unused build cache. Available workspace space moved from 3.3 GB to
5.2 GB. Disposable Compose verification now removes its local images.

## 2026-12-08 · Corpus and policy evaluation

The pinned ROR v2.16 archive verified all 25 institution identities used
by `c9d4fb0`. The corpus runner enumerated 66 Search requests for six
regions and estimated $0.264 for the full Search-only pass. The disposable
Compose database verified budget limits, role isolation, interrupted tasks,
and resumption with test doubles. No live search ran. Reviewed candidate
coverage still depends on the metered pilot and human approval of evidence.

The six policy cases in `aa34681` returned six correct next actions, 10
of 10 expected material evidence checks, and zero false unconditional
approvals with fake Exa and OpenAI responses. They contribute zero cases
to the separate independently reviewed release set. The live smoke entered
its preflight and exited before any network request because `stage.env`
was absent. Sentry envelope minimization passed against an offline
transport. PostHog remains disabled. No hosted service or vendor usage
was charged. See [corpus discovery](corpus-pilot.md),
[policy evaluation](policy-evaluation.md), and [provider staging](provider-staging.md).

The follow-up provider smoke in `c3d6dce` recorded five simulated HTTP 200
responses for each of Exa Search, Exa Contents, and OpenAI Responses. The
summary emits operation names, HTTP codes, and counts for live triage.
The local infrastructure suite passed PostgreSQL restart persistence,
Valkey expiration, and Kafka round-trip delivery under the configured
limits. Peak memory was 135,749,632 bytes for PostgreSQL, 43,167,744 bytes
for Valkey, and 822,714,368 bytes for Kafka. Each verification ledger entry
recorded zero charge. Deployment command stubs and actionlint also passed.

### Local isolation and static privacy route

The workspace runs pinned the API to CPU 0 and PostgreSQL to CPU 1. The
load generator shared CPU 1. The API cap was one vCPU and 500 MB. Each
normal phase seeded 1,000 sessions and paced 1,200 requests at 10 req/s.
This measures the local HTTP path and PostgreSQL. It leaves sustained
overlap and external network latency unmeasured.

| API candidate | Traffic mix | P50 | P95 | P99 | Maximum |
| --- | --- | ---: | ---: | ---: | ---: |
| Pinned baseline | 90/10 | 6.08 ms | 19.45 ms | 32.19 ms | 263.20 ms |
| Pinned baseline | 70/30 | 6.07 ms | 15.89 ms | 26.06 ms | 56.23 ms |
| Locked admission in `4107fc5` | 90/10 | 5.19 ms | 14.07 ms | 24.05 ms | 75.23 ms |
| Locked admission in `4107fc5` | 70/30 | 5.71 ms | 14.59 ms | 27.63 ms | 50.03 ms |
| Authenticated read in `ba8e6a6` | 90/10 | 5.05 ms | 13.22 ms | 21.52 ms | 34.42 ms |
| Authenticated read in `ba8e6a6` | 70/30 | 5.61 ms | 14.88 ms | 23.45 ms | 42.78 ms |

All normal requests returned successfully. Peak in-flight was two for
the first baseline mix and one for each other row. Peak API memory was
113,438,720 bytes for the baseline and 115,380,224 bytes after the locked
admission change. The second run reported one throttling period at 319 µs.
Its overload phase accepted 298 of 400 requests and rate limited 102.
The ensuing provider smoke hit the same synthetic rate window. The harness
now clears that synthetic window between independent phases.

A clean detached checkout of `ba8e6a6` verified the combined authenticated
read, connection-local row security, read-only refusal, and activity refresh.
It peaked at 104,480,768 bytes with no CPU throttling. Read p99 was 18.83 ms
and 16.60 ms. The combined database span reached 6.45 ms and 6.51 ms p99.
Queue-to-completion p99 was 45.86 ms across 22 completed jobs. Overload
accepted 294 of 400 requests and rate limited 106. The six provider cases
and corpus smoke passed after overload using the cleared test windows. The
qualification returned a failure for both normal p99 results above 13 ms.

The production build in `27dc156` served privacy as static HTML with a
no-script policy. Three isolated mobile audits scored 100 for Performance,
Best Practices, and Accessibility. TBT was 0 ms and LCP was 759, 760, and
763 ms. The onboarding spot check scored 92 with 364 ms TBT and 896 ms
LCP. Its 99 threshold still needs a repeatable pass for this candidate.

## 2026-12-10 · Release preparation and first live provider smoke

The example release in `2acc02a` uses its own approved SHA and a Vercel-only
job. The build contains the fictional example, a scoped privacy notice, and
two assets. The command verifies protection on the generated URL and checks
that private and API routes are absent before promoting the deployment.
Local deployment stubs passed approval separation, protection, route, and
header checks. Local Chromium and axe passed the built example and privacy
pages at 320 and 1,440 pixels with only same-origin asset requests.
At the owner's request, `196862d` removes the example's contact settings.
Its notice identifies Vercel and links to the provider's privacy notice.
Three Lighthouse 13.7.0 mobile runs on the example and three on its privacy
page each scored 100 for Performance, Best Practices, and Accessibility.
These audits served the locally built Vercel artifacts. The live checker
still needs a reviewed notice for its actual data handling.

The held-out runner in `aa62984` uses the production evidence loader and
decision logic against a read-only connection to a disposable database.
It correctly scored one stale public-policy smoke case and refused to pass
the release gate with zero independent reviews. All six simulated provider
cases, all five browser checks, the 25-institution corpus simulation,
restricted migration replay, recovery, and contract checks passed.

The live local smoke used the existing stage credentials, with application
ceilings of five model requests and 60,000 tokens per rolling minute.
Exa Search, Exa Contents, and OpenAI Responses each returned two HTTP 200s.
OpenAI reported Fast and 727 input and 196 output tokens. The cold Oxford–ETH
case produced `ASK_ADMISSIONS` without the qualification question and stopped
the six-case run. Exa confirmed $0.010. The ledger held $0.020 of OpenAI
reservations for reconciliation. The 25-institution live run has not started.
The anchor-scoped prompt and verification summary in `db0f9a5` passed all
six simulated provider cases and five browser checks after the change.
No paid retry ran. The next live test needs the first run reconciled.
See [DISC-001](../patchmonkey/provider-discovery.md).

GitHub's workspace credential could read repository settings and received
HTTP 403 when creating the `production` environment. The active Railway
and Vercel scopes returned zero projects. The owner still needs to configure
the deployment environment and confirm the Vercel project. No public
candidate was deployed. The prior API and onboarding performance misses,
the held-out set, and hosted recovery remain live gates.

### Standalone example PR and remaining gates

The example candidate `a2e0b1b` is based on the remote initial commit.
[PR #1](https://github.com/mishra-prajjawal/dvpst-svb-legendassist/pull/1)
passed its GitHub Actions verification. The separate publication job was
skipped on the PR. The candidate also passed a read-only, network-disabled
Docker build and local deployment-stub checks. The static workflow checks
protection on all three pages and public serving identity after promotion.

The live track at `436154c` passed `verify-web` with API timing, six provider
simulations, five browser checks, restricted staging SQL, worker recovery,
and the 25-institution corpus simulation. The client contract, deployment
stubs, and workflow lint passed. The 15-minute workload schedule passed
virtual-clock checks. Isolated qualification still needs a runner with three
separate CPU allocations. The 50 draft inputs include 42 planned held-out
profiles and eight development profiles. They have zero independent labels.
The scorer correctly refused a synthetic release set with 29 held-out cases
and accepted the same otherwise passing set at 30.

No second paid smoke, hosted publication, or participant pilot was run.
The [release readiness checklist](release-readiness.md) tracks the owner
setup, reconciliation, and validation that remain.

## 2026-12-11 · Modal preview with live sources and registry correction

`2cef676` built the frontend, API, and PostgreSQL in one protected Modal
VM. The unauthenticated frontend returned 401 and the authenticated
frontend returned 200. The launcher dispatched the browser opener.
The VM expires after 15 idle minutes or 30 minutes total.

The Oxford–Twente final-enrolment case ran through the ordinary job API
with two Exa Search calls, two Exa Contents calls, and two GPT-6 Luna Fast
calls. The ledger confirmed $0.010 for Exa, held $0.020 for OpenAI, and
recorded 765 input and 57 output tokens. Neither reviewed rule was verified.
The job returned `ASK_ADMISSIONS` without citations. The ledger halted
further paid calls before handoff. This does not qualify the provider gate.

The initial registry exposed only four institutions and `Stan` returned
no results. The running disposable database was expanded to 26 identities
with the pinned pilot and Stanford’s verified ROR record. The same
protected gateway lookup now returns Stanford University for `Stan`.
Commit `f1ea25e` applies this seed to future live previews. No new provider
calls were made for the registry change. [Stanford ROR record](https://ror.org/00f54p054)

## 2026-12-11 · Red Tape Replay and live source discovery

Candidate `988cbe5` was applied to the existing protected Modal preview.
The Delhi replay exposes the fictional blocked step, the user’s preset
choices, and item 5 of the official migration certificate instructions.
The revised step shows all three document choices and confirms the
final-year marks statement for this step. The replay uses static HTML and
CSS in the existing frontend. The browser check exercised both variants
at 320 px with JavaScript disabled. The volunteer pilot remains pending.
[Replay and pilot details](red-tape-replay.md)

Migration 009 adds the verified-host discovery path for cases without
preapproved policy pages. An isolated PostgreSQL database in Modal passed
all migrations, migration 009 replay, the five decision fixtures, OpenAPI
comparison, six reviewed-policy cases, and the new source discovery check.
The discovery check exercised both stages with simulated providers, four
cached public excerpts, twelve simulated dispatch reservations, off-host
result filtering, warm reuse, and no promoted policy rules. The frontend
built from the candidate in Docker. Preview authentication, both stage
requests with providers halted, and the offline Vercel deployment check
also passed. No public release was performed.

The protected preview still has the previous six metered reservations
and no discovery snapshots. The spend switch remains halted. The real
IIT Bombay–Stanford source discovery result needs a new provider run.
The full Lighthouse release suite, app load envelope, and live provider
qualification were outside this check.

Lighthouse 13.7.0 against the protected replay scored 90 / 100 / 100 on
the initial mobile runs and 100 / 100 / 100 on desktop. The 90 run had
393 ms total blocking time. Three additional isolated mobile runs scored
100 with no JavaScript requests and 0 ms total blocking time. All nine
runs scored 100 in Best Practices and Accessibility. The initial outlier
means the 99 minimum across runs remains unverified.

## 2026-12-11 · Full-height chat intake

Candidate `0e1098f` adds problem-first intake and a follow-up composer to
the existing check and plan routes. It uses shadcn’s MIT-licensed message
scroller with Credevia’s CSS. Intake interprets common institution phrases,
stage and explicit academic status in the browser. The job request and
provider data boundaries are unchanged. [Chat scope and data handling](chat-intake.md)

Fresh Next route generation and TypeScript passed in an isolated scratch
directory. The protected Modal VM built the committed candidate, ran its
existing database and HTTP checks, and passed the Chromium journey. The
browser covered keyboard registry selection, a natural-language stage
change, an unresolved document follow-up, resume, export, share isolation,
deletion and revocation, and a raw-message privacy canary. The pilot test
requiring live-policy fixtures was skipped in this provider-free preview.
A separate 390 px browser check confirmed that the IIT Bombay prompt
found both official institution names and suggested the application and
still-studying choices. The automatic browser opener timed out twice. The
launcher saved a private access file and the VM stayed available.

The initial 1440 px load transferred 153,229 encoded JavaScript bytes.
Lighthouse 13.7.0 against the protected homepage scored 95 / 95 / 96 on
mobile and 100 / 100 / 100 on desktop. Mobile total blocking time was
250 / 267 / 209 ms and mobile cumulative layout shift was zero. All six
runs scored 100 in Best Practices and Accessibility. The mobile runs
missed the 99 Performance gate. App load benchmarks were outside this
check.

The Modal preview reserved $1 against the testing allowance. The launcher
estimated $0.12 at the full 30-minute VM limit. Actual compute usage
requires dashboard reconciliation. The preview used synthetic test evidence
and made no paid provider requests. Live program-level research and the
volunteer usability pilot remain pending.

## 2026-12-11 · Actual IIT Bombay–Stanford application in the chat preview

The previous protected chat preview ran with providers disabled. Its
IIT Bombay–Stanford application returned no official guidance, and broad
follow-ups repeated generic help. Restricted Exa and OpenAI stage keys
were enabled in the existing Modal VM within a $0.06 provider cap from the
testing allowance. No new sandbox or public deployment was required.

The first live job completed in 5.67 seconds. Both institutions reached
Exa Search, Exa Contents, and GPT-6 Luna Fast. Stanford’s unofficial
transcript policy was retrieved. The general IIT Bombay page yielded no
usable procedure. Candidate `862de64` and migration 010 introduced an
official starting page for issuer retrieval. The second live job reused
Stanford’s public evidence and retrieved the IIT Bombay transcript form.
It completed in 5.52 seconds with both paths and their exact citations.
[Stanford transcripts](https://gradadmissions.stanford.edu/apply/transcripts) · [IIT Bombay transcript form](https://acad.iitb.ac.in/sites/default/files/transcript.pdf)

Chromium against the same Modal URL verified the application plan, a
repeat check, both broad follow-ups from the report, and a question about
getting a transcript. A fresh PostgreSQL database in the VM passed the
migrations, migration 010 replay, the five decision fixtures, OpenAPI
comparison, six reviewed-policy cases, and the simulated discovery tests.
The frontend rebuilt from the candidate. The repeat browser jobs reused
the evidence with zero additional dispatches.

The provider ledger contains three Search calls, three Contents calls,
and three GPT-6 Luna Fast calls. Exa confirmed $0.015. OpenAI reported
2,402 input tokens and 262 output tokens. Its $0.030 reservation remains
held pending provider reconciliation. Live final-document coverage and a
new full performance run were outside this verification.
