# Release the approved candidate

Use **example** to publish the static fallback or **live** to release the
invited test-user checker. Both scopes require the exact `main` SHA and an
owner review on the GitHub `production` environment.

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

1. Set `STATIC_PRIVACY_OPERATOR`, `STATIC_PRIVACY_CONTACT`, and
   `STATIC_PRIVACY_LOG_RETENTION` to the reviewed public operator name,
   monitored email, and statement about connection-log retention. The
   example notice identifies Vercel as the host and displays these values.
2. Record the current Vercel deployment ID if a release is already serving
   the domain. Set `APPROVED_EXAMPLE_SHA` to the exact reviewed `main` SHA.
   Dispatch **Release approved candidate** with `scope=example` and review
   the GitHub job. It builds `example` and `privacy` as static pages, checks
   protected access and script restrictions, and confirms the plan and API
   paths return 404 before promotion. It repeats the check on the serving
   domain after promotion. This scope needs only the Vercel credentials.
3. Verify the domain is serving the recorded candidate. To roll back,
   restore the previous Vercel deployment. If this is the first release,
   remove the public domain assignment or pause public traffic in Vercel.

## Live checker

Complete local provider staging, the [25-institution discovery pilot](corpus-pilot.md), the
[50-case evaluation](policy-evaluation.md), and the master release gates before approving a SHA.
Record performance, billing, provider regions, processor review, migration
and restore evidence, previous deployment IDs, and Render fallback.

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
3. Dispatch **Release approved candidate** on `main` with `scope=live` and the full SHA.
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
