# Release the approved candidate

Complete local provider staging, the [25-institution discovery pilot](corpus-pilot.md), the
[50-case evaluation](policy-evaluation.md), and the master release gates before approving a SHA.
Record performance, billing, provider regions, processor review, migration
and restore evidence, previous deployment IDs, and Render fallback.

1. In GitHub, create the `production` environment, restrict deployments to
   `main`, and require the owner as a reviewer. Enter the reviewed full SHA
   in `APPROVED_RELEASE_SHA`. Set `RAILWAY_PROJECT_ID`, `RAILWAY_SERVICE`,
   `API_ORIGIN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID`, and
   `PRODUCTION_WEB_ORIGIN` as environment variables. Add `RAILWAY_TOKEN`,
   `VERCEL_TOKEN`, and `VERCEL_AUTOMATION_BYPASS_SECRET` as environment
   secrets. Enable Vercel protection for the generated candidate URL.
2. Apply reviewed forward SQL through the restricted Aiven migration role
   with verified TLS. Verify versions 1–8 and the previous API’s ability to
   read that schema. Load the approved registry and policy reviews. Set
   backend runtime credentials in Railway. Enable live providers and
   telemetry independently after their release checks.
3. Dispatch **Release approved candidate** on `main` with the full SHA.
   GitHub reruns credential-free verification before production approval.
   The release confirms that Railway serves the new API, builds a protected
   Vercel candidate against it, and promotes that candidate after its smoke.
4. Verify authentication, SSE, export, deletion, and serving deployment IDs.
   For rollback, restore the recorded Railway and Vercel deployments. Keep
   additive migrations in place. Use isolated restore and private-data purge
   if the database needs recovery.

Staging is local. Railway and Vercel use CLI credentials in the release
workflow and can stay independent of their Git integrations. The CI/CD
allowance is $4. Stage credentials stay in ignored `stage.env`. Put
production backend credentials in Railway and the public frontend settings
in Vercel. Any local copies under `.env_prod/` are ignored by Git.
[GitHub deployment environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) · [Railway CLI](https://docs.railway.com/cli) · [Vercel CLI deployment](https://vercel.com/docs/cli/deploying-from-cli)
