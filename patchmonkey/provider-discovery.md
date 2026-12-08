# DISC-001 · High · Implemented, live verification pending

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
