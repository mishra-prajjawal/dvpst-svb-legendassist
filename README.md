# Credevia — v4.1 senior implementation handoff

Start with `agentdocs/PRD.md` (consolidated v4). The repository includes the specification pack and a locally verified application stack. The original v2 and v3 documents and source registers are preserved under `agentdocs/archive/` for audit. Current operational limits and implementation contracts are in the detailed v4 specs; archived documents are not authoritative.

1. `agentdocs/specs/FRONTEND_PRD.md` — design, UX, browser state, accessibility and quality.
2. `agentdocs/specs/BACKEND_PRD.md` — typed API, concurrency, job leases/fences, SSE, security, budgets, MCP.
3. `agentdocs/specs/DATA_PRD.md` — PostgreSQL schema/indexes, benchmarking, Valkey, B2, Kafka, data deletion.
4. `agentdocs/specs/DEPLOYMENT_SECURITY.md` — Railway-first, Render fallback, Compose, legal/ops requirements.
5. `agentdocs/PRIVACY_POLICY.md` — consumer-facing publication draft; resolve factual placeholders before publication.
6. `agentdocs/research/INFRASTRUCTURE_AND_PRIVACY.md` — validated additions N01–N24; master preserves existing research.
7. `agentdocs/DATA_INVENTORY_TEMPLATE.md` — operator launch gate (do not invent values).

Read `agentdocs/specs/AUTH_SESSION_SECURITY.md` (v4.1 normative authentication amendment) and `AGENTS.md` before coding. No live API, database, Docker stack, benchmark, account setup or security certification was executed to produce this pack. P0 excludes student file uploads and individual accounts; live test access uses independent per-login sessions; optional infrastructure must be demonstrably safe and beneficial before enabling.

## First-leg verification

Run `make verify` with Docker Compose to check the local foundation against
PostgreSQL, Valkey, and Kafka. `make verify-core` runs the PostgreSQL-only
variant. `make verify-deploy` tests the deployment script with CLI stubs.
Verification generates a disposable password and uses its own Compose project.

The GitHub Actions workflow runs verification for pull requests and pushes.
Staging and production jobs require deployable application targets and
operator-configured environment settings. See the local `user_chat/` setup
guides and the [development record](docs/development-state.md).

`make verify-backend` builds the Leg 2 API image and exercises migrations,
session isolation, the resolver and fenced worker against disposable PostgreSQL.
`make verify-client-contract` compares generated TypeScript types with the
checked-in OpenAPI contract. Provider credentials are unused by these checks.

`cd apps/web && npm ci && npx playwright install --with-deps chromium` installs the local browser test tools.
Run `make verify-web` from the repository root to build and test the Next.js
frontend and FastAPI backend with disposable PostgreSQL. The browser uses
localhost ports 13000 and 18000. Set `VERIFY_LOAD=1` on that command to run
the bounded local workload after the browser tests.

## Lighthouse verification

Serve the production build locally, then run `make verify-lighthouse` with
Node 22.19 or later, Chrome, and Lighthouse 13.7.0 on your PATH. You can set
`LIGHTHOUSE_BIN` to the pinned CLI and `CHROME_PATH` to the Chrome executable.
For example, install the audit tool outside the app with
`npm install --prefix /tmp/credevia-audit lighthouse@13.7.0`. Set
`LIGHTHOUSE_ORIGIN` if the build runs on a different port.

The audit runs three cold navigations per route and device profile and prints
the JSON report directory. Each navigation requires Performance of at least
99 and Best Practices of 100. Accessibility is reported alongside Playwright
and axe coverage. Keep the host idle during measurement. In Chrome DevTools,
select Navigation with Clear storage and Simulated throttling, and run the
mobile and desktop profiles separately. [Chrome DevTools Lighthouse guide](https://developer.chrome.com/docs/devtools/lighthouse)

## Reliability and capacity verification

Run `VERIFY_RECOVERY=1 make verify-web verify-client-contract` for the
offline Sentry envelope, worker crash, database restore and browser checks.
For the focused API workload from another process, run
`VERIFY_API_TIMING=1 VERIFY_QUALIFY=1 VERIFY_API_CPUS=1 VERIFY_API_NANOCPUS=1000000000 make verify-backend`.
The two normal profiles use distinct disposable sessions, existing rate
limits and a 10 RPS schedule. Most write attempts are idempotent
replays, with fresh admissions at most once per 40 seconds. The overload
phase deliberately submits more fresh work. Record the reports for the
CPU and memory profile actually tested.

`python scripts/modal-qualify.py` prints the estimate without contacting Modal.
Once the authorized reservation is recorded, pass the exact candidate
`--commit`, ledger `--run-id`, `--approved-reservation 1` and
`--remaining-testing-budget`. The launcher requires the committed test
files and uploads a synthetic-only source archive. It stops the VM after
verification or on timeout. Reconcile the ledger with Modal before a retry.

## Private staging

The staging workflow verifies a committed candidate before it can run against
Railway, Vercel and the isolated Aiven database. See the
[staging rehearsal and rollback runbook](docs/staging-rehearsal.md).
