# First-leg data inventory

The verification stack processes synthetic evidence and test metadata. It starts an isolated PostgreSQL database, Valkey cache and Kafka broker. The database test volume and transient credentials are removed when verification exits. Run output contains case names, timings and resource statistics. Hosted run log retention is governed by repository settings.

| Data | Processing | Retention |
|---|---|---|
| Synthetic institutions and passages | Versioned public-policy fixture schema and static fixture validation | Fixtures remain in source control. Temporary database state lasts through verification. |
| Run metadata and estimated or confirmed amounts | PostgreSQL test ledger and sanitized console output | Database records last through verification. Retain sanitized run reports as engineering evidence. |
| Synthetic Valkey key and Kafka record | Isolated cache and broker smoke checks | Two-second cache TTL and three-day broker retention, both bounded by stack teardown. |

Release review must establish actual processor contracts, regions, retention, operational contacts and enabled flags before live test access. The existing deployment and auth specifications govern future session metadata, runtime credentials, inference and telemetry.

## Leg 2 test access

The API processes a demo passphrase transiently for Argon2id verification. The
database holds token digests, session timestamps, structured document choices,
job outcomes and scoped admission counters. Active session access ends at 24
hours, after 60 minutes of inactivity, or on revocation. Expiry cleanup runs in
bounded PostgreSQL batches. Local verification uses generated credentials and
synthetic evidence. Hosted provider and telemetry integrations remain disabled.

## Leg 3 browser and sharing

The local browser keeps its scoped session and resumable private job ID in tab
session storage. SSE events contain job progress and sequence metadata, with
the plan fetched separately over the authenticated API. Share viewing and
management tokens are generated independently and persisted server-side as
digests. The management key never appears in the public URL. A deliberate share
expires in 30 days, survives session logout, and is revoked by clearing the
private job or supplying its independent management key. Academic status is
omitted unless the user selects it in preview. Deletion replaces shared
payloads with revocation state and removes the private job and its events.
The local test profile uses synthetic evidence and sends no website analytics.

## Leg 4 error reporting

Sentry reporting is disabled by default. The optional Railway adapter builds
fixed operational events containing an error code, component, severity,
release, environment, timestamp and SDK-generated event identifier.
The local test inspects the serialized envelope with a synthetic canary.
Stage project region, retention, quota and processor review remain launch
gates. The adapter has no access to case details, request or response
objects, session identifiers or user metadata.

## Leg 6 Modal test edge

The Modal preview uses synthetic test data, short paraphrases of official
university policies, and a short-lived Connect Token. The
[public policy pilot](public-policy-pilot.md) lists the sources. The gateway
considers only a cumulative request count for idle expiry. It does not
persist that count.
The gateway strips the Modal access cookie and forwards only the independent
Credevia bearer used by the preview build. It disables request access logs.
Local operator credential files are mode 600. The operator removes these
files when finished with the preview. This integration is limited to
disposable testing.

## Provider discovery and clarification

Exa receives public institution names, fixed policy queries, and reviewed
official URLs. OpenAI receives bounded public source text and the generic
policy role and stage. Academic status, qualification answers, sessions,
network identifiers, and job IDs stay inside Credevia. Provider text is
transient. PostgreSQL retains approved excerpts, rules, and verification dates.

The job can retain one qualification-level answer for its normal session
lifetime. Deleting either job in a continuation revokes links and clears
the lineage. Refresh claims are removed with their jobs. The provider
ledger keeps opaque attempt IDs, rate and cost metadata, token totals,
and service tier. Processor regions, billing and actual retention require
account verification before release.
