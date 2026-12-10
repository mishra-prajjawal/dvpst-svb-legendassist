# Provider staging and evidence review

Run `VERIFY_PROVIDER_CASES=1 VERIFY_STAGING_SQL=1 make verify-web verify-client-contract`
for local verification of the four institutions and six cases using fake
provider responses. It exercises authenticated admission, the leased
worker, reviewed publication, warm reuse, and the private clarification.
The browser case verifies an Oxford–ETH Zurich plan and its official sources.

## Live smoke in local Compose

Use a restricted stage Exa key and a separate OpenAI project key with model
access, rate limits, and a provider-side spend cap. Reserve up to $0.50 in
the operator ledger. Write literal `KEY=value` lines in ignored `stage.env`
with `EXA_API_KEY`, `OPENAI_API_KEY`, `OPENAI_MODEL=gpt-6-luna`,
`OPENAI_STAGE_RPM`, and `OPENAI_STAGE_TPM`. The runner supplies the versioned
pricing basis and stage cap. Each model call reserves tokens against the
configured project limits using its own bounded payload and output limit.
Confirm Fast tier access before the smoke.

Run `VERIFY_STAGE_PROVIDERS=1 make verify-web`. This uses disposable
PostgreSQL and checks six cases through the application. The cold Oxford–ETH
case must make six provider calls. The separate warm request must leave the
count unchanged. The other cases increase the expected total to fifteen.
The smoke runs the ASGI application with real transport, then verifies the
browser on the resulting database. The web service receives no provider keys.
The `provider_http_status` summary groups HTTP codes and transport failures
by provider operation, including when an assertion ends the smoke early.
The database summary reports approved and verified anchors by public
institution, role, and stage. Use it to distinguish an accessible API from
a policy result that can be published.

PostgreSQL enforces the $2 daily and $20 lifetime ledger limits, with a
$0.50 local stage cap and an $8 hosted live ceiling. Exa uses at most 10
Search and 100 Contents dispatches in a rolling second. An ambiguous charge
keeps its reservation. Exa responses can settle from explicit cost metadata.
OpenAI token totals and observed tier are recorded while its reserved amount
is held for reconciliation. Record dashboard totals before any repeat run.

## Registry and review

The four public identities and aliases are from CC0 ROR v2.16, Zenodo record
`24378467`. The ZIP SHA-256 is
`40bdfe53bcf8c5216ce9f1af35ab07b4851aa6083738654ac6c570834f98136b`.
The review fixture pins exact URLs, roles, stages, scopes, and evidence
anchors. A refresh requires every active approved anchor and typed rule to
agree with the live extraction. A missing, changed, stale, or conflicting
source produces a limited outcome.

When a policy changes, independently verify its ownership, scope,
requirements, and effective dates. Retire the replaced scope approvals and
assign fresh review IDs under the migration role. Run the cases again.
Provider text stays transient and the database retains reviewed excerpts.
[ROR v2.16](https://zenodo.org/records/24378467) · [Exa freshness](https://exa.ai/docs/contents/quickstart#content-freshness) · [OpenAI model](https://developers.openai.com/api/docs/models/gpt-6-luna)
