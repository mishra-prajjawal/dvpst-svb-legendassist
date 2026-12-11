# DISC-001 · High · Live evidence verification blocked

Recorded 2026-12-08 against the Leg 6 preview follow-up. The resolution
worker reads reviewed PostgreSQL rules for the selected pair and stage.
With no applicable receiver rule, the job resolves to `ASK_ADMISSIONS`,
even when official guidance may be available. Reproduce with the
[public policy pilot](../docs/public-policy-pilot.md) at application stage.

The worker now uses bounded discovery and reserves spend before runtime
provider calls. The local fake-backed pilot verifies cold discovery and
warm reuse, controlled scope, ownership, deletion, and restricted provider
payloads. Approved evidence can be refreshed only when it still matches
the official source. The stage project credentials and real-provider smoke
remain necessary to verify the production-shaped integration. Reproduce
with the [provider staging procedure](../docs/provider-staging.md).

## 2026-12-10 live result

The first stage run returned two HTTP 200 responses each for Exa Search,
Exa Contents, and OpenAI Responses. The model used the Fast tier. The cold
Oxford–ETH Zurich application returned `ASK_ADMISSIONS` without the expected
qualification question, so the smoke stopped at that case. Both endpoints
were reachable. The run did not identify which reviewed rule failed to
publish. The ledger recorded $0.010 confirmed Exa spend and held $0.020 in
OpenAI reservations for dashboard reconciliation.

The follow-up scopes extraction to the public review anchors and still
requires exact quotations, typed rule agreement, and a complete verified
set before publishing. The stage summary now records how many anchors
verify per institution, role, and stage. This change needs a live rerun
after reconciling the first attempt. The bulk corpus run remains gated.

The separate 2026-12-11 Modal preview checked Oxford–Twente final enrolment.
Both Exa operations and OpenAI completed for each institution. Neither
reviewed rule was verified, and the checker returned `ASK_ADMISSIONS`
with no citations. The spend switch stopped further calls after the case.
[Modal run evidence](../docs/development-state.md#2026-12-11--modal-preview-with-live-sources-and-registry-correction)

## DISC-002 · High · Application stage verified in the protected Modal preview

Selecting IIT Bombay and Stanford in either stage returned an empty fallback.
The lookup registry contained both institutions, but the resolver only
dispatched providers for a preapproved page with reviewed excerpts.
Migration 009 and the source discovery test cover a path for trusted official
hosts. It caches verbatim, stage-specific excerpts independently of reviewed
acceptance decisions. Run `VERIFY_PROVIDER_CASES=1 make verify-backend` to
exercise both paths with simulated provider responses.

The test-evidence preview had providers disabled and returned the empty
fallback for the actual pair. After enabling the stage credentials, the
first live attempt produced Stanford’s transcript instructions. The generic
IIT Bombay result produced an empty extraction. Migration 010 supports a
verified starting page on the configured official host. A subsequent live
job reused Stanford’s cached instructions and obtained IIT Bombay’s request
procedure through Exa and GPT-6 Luna. The chat now returns a cited action
for broad next-step questions, and **Research again** creates a new job
instead of replaying a completed idempotency key. Real final-document
coverage for this pair remains unverified.
