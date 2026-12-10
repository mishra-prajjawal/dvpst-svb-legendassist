# Deployment readiness

Status recorded 2026-12-10. The example candidate is `a2e0b1b` on
`codex/example-release`. The last live application checks are recorded
against `0c99538` and the component commits identified in the development
record. Recheck the full serving SHA before either approval.

| Leg | Status | Evidence and next dependency |
| --- | --- | --- |
| 1. Public example | Verified locally and in CI. Publication blocked. | The ten-file [example PR](https://github.com/mishra-prajjawal/dvpst-svb-legendassist/pull/1) passed its test job. The committed build passed in network-disabled Docker. Vercel lists zero projects in the connected scope. GitHub does not have a `production` environment and the workspace token received 403 when creating it. Use the [example release runbook](example-release.md) after the owner configures both. |
| 2. Live providers | Failed. Retry blocked. | Both providers replied successfully. The first real case missed its qualification question. The follow-up passed with test doubles. Reconcile the $0.020 outstanding OpenAI reservation in the stage dashboard, then run one live retry under the $0.50 cap. [Provider finding](../patchmonkey/provider-discovery.md#2026-12-10-live-result) |
| 3. Corpus and held-out cases | Draft inputs prepared. Live run blocked. | The draft has 50 distinct profiles across all 25 registry institutions and six regions. Eight previously exercised pair profiles are marked for development. Start the $0.30 discovery pilot after Leg 2. Independently label the 50 cases with approved versioned evidence and run the [release evaluation](policy-evaluation.md). |
| 4. Performance | Gate missed on previous local candidate. Isolated run pending. | Local normal p99 was 21.52 and 23.45 ms against 13 ms. Mobile onboarding scored 92 against 99. The workspace has two schedulable CPUs. The sustained workload is available for a runner with separate API, PostgreSQL and load-generator CPUs. [Performance record](../patchmonkey/leg-3-performance.md#authenticated-polling-follow-up) |
| 5. Live hosting, privacy and recovery | Blocked on project setup and owner review. | Restricted migration and recovery passed in disposable Compose. Connected Railway scope lists zero projects. Aiven runtime and migration access, Railway egress and billing, Render recovery, privacy and operational reviews remain pending. [Live release runbook](release.md#live-checker) |
| 6. Tester pilot | Session guide ready. Observation pending. | Recruit 6–8 consenting adult testers and use fictional scenarios. Record the observed usability issue, correction and retest. [Pilot moderator guide](tester-pilot.md) |
| 7. Live cutover and submission | Blocked by the live gates and approval. | Record the last known good deployment or static fallback. Promote the reviewed live SHA and check authenticated desktop and mobile journeys before sharing the passphrase. Record real data coverage, measured latency and spend in the submission. [Live release runbook](release.md#live-checker) |
