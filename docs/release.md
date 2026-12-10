# Release the approved candidate

The example and the invited test-user checker have separate workflows.
Each requires the exact `main` SHA and owner review on the GitHub
`production` environment.
[Candidate and gate status](release-readiness.md)

## Shared GitHub and Vercel setup

1. In GitHub repository settings, create the `production` environment.
   Choose **Selected branches and tags**, add the `main` branch, and
   require the owner as a reviewer. Use the repository owner account to
   configure protection rules.
2. Set `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID`, and `PRODUCTION_WEB_ORIGIN`
   as environment variables. Add `VERCEL_TOKEN` and
   `VERCEL_AUTOMATION_BYPASS_SECRET` as environment secrets. Enable Vercel
   Standard Protection and Protection Bypass for Automation.

## Example release

Use [Release approved example](example-release.md). The independent
workflow can publish the fictional example while live gates are being closed.

## Live checker

Complete local provider staging, the [25-institution discovery pilot](corpus-pilot.md), the
[50-case evaluation](policy-evaluation.md), and the master release gates before approving a SHA.
Record performance, billing, provider regions, processor review, migration
and restore evidence, previous deployment IDs, and Render fallback.

For the sustained API workload, use a Docker runner with at least three
schedulable CPUs. Assign separate CPUs to PostgreSQL and the load generator.
Match the API limit of one CPU and 500 MB and measure Lighthouse separately.
The example below assumes CPUs 0–2 are available.

```sh
VERIFY_QUALIFY=1 VERIFY_QUALIFY_SUSTAINED=1 VERIFY_API_TIMING=1 \
VERIFY_API_CPUS=1 VERIFY_API_NANOCPUS=1000000000 VERIFY_API_CPUSET=0 \
VERIFY_DB_CPUS=1 VERIFY_DB_NANOCPUS=1000000000 VERIFY_DB_CPUSET=1 \
taskset -c 2 make verify-backend
```

The two paced normal mixes run for a combined 15 minutes, followed by a
batched overload phase. Record both normal p99s against 13 ms, error counts,
rejections, and the observed peak in-flight count. The 1,000 seeded sessions
describe the workload population. Report simultaneous requests separately.

| Service | Required settings and verification |
| --- | --- |
| Aiven PostgreSQL | Separate migration, API, and ingestion logins. Verify the project CA, hostname, database roles, restores, and region. Keep `MIGRATION_DATABASE_URL` with the one-off operator. |
| Railway | `CREDEVIA_MODE=hosted`, `DATABASE_URL` with `sslmode=verify-full`, `DATABASE_CA_PEM`, exact `ALLOWED_ORIGINS`, and `DEMO_PASSWORD_HASH`. Configure `/health/ready`, region, and trial runway. |
| Exa and OpenAI | Production `EXA_API_KEY`, `OPENAI_API_KEY`, `OPENAI_MODEL=gpt-6-luna`, and the hosting project's measured `OPENAI_STAGE_RPM` and `OPENAI_STAGE_TPM`. Keep `PROVIDER_LIVE_ENABLED=0` through setup. Before activation, configure the reviewed `PROVIDER_PRICE_VERSION` and `PROVIDER_SPEND_LIMIT_MICROUSD` plus provider-side limits. |
| Vercel | `NEXT_PUBLIC_API_BASE_URL` points to Railway. The release command supplies it at build time. |
| Render recovery | Verify the same container can connect over TLS to Aiven. Exercise the basic recovery flow without enabling paid provider calls on a second worker. |

Keep Sentry, PostHog, Valkey, Kafka, Backblaze B2, and MCP out of the live
release until their approvals and checks are complete.

1. In GitHub, set `RAILWAY_PROJECT_ID`, `RAILWAY_SERVICE`, and `API_ORIGIN`
   in the `production` environment. Add its scoped `RAILWAY_TOKEN` as an
   environment secret. Enter the reviewed full SHA in `APPROVED_RELEASE_SHA`
   once the gates pass. The example approval applies only to the example.
2. Apply reviewed forward SQL through the restricted Aiven migration role
   with verified TLS. Verify versions 1–8 and the previous API’s ability to
   read that schema. Load the approved registry and policy reviews. Set
   backend runtime credentials in Railway. Enable live providers and
   telemetry independently after their release checks.
3. Dispatch **Release approved live checker** on `main` with the full SHA.
   GitHub reruns credential-free verification before production approval.
   The release confirms that Railway serves the new API, builds a protected
   Vercel candidate against it, and promotes that candidate after its smoke.
4. Verify authentication, a real policy decision, SSE reconnect, export,
   deletion, and serving deployment IDs before distributing the passphrase.
   For rollback, restore the recorded Railway and Vercel deployments. Keep
   additive migrations in place. Use isolated restore and private-data purge
   if the database needs recovery.

Staging is local. Railway and Vercel use CLI credentials in the release
workflow and can stay independent of their Git integrations. The CI/CD
allowance is $4. Stage credentials stay in ignored `stage.env`. Put
production backend credentials in Railway and the public frontend settings
in Vercel. Any local copies under `.env_prod/` are ignored by Git.
[GitHub deployment environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) · [Railway CLI](https://docs.railway.com/cli) · [Vercel CLI deployment](https://vercel.com/docs/cli/deploying-from-cli)
