# FoodConnect on Render

This configuration is for a four-person presentation with disposable data. A single Docker web service runs Node 24, SvelteKit, the API, an in-memory SQLite database and live updates over server-sent events. No extra service, disk, Aiven connection or Valkey instance is needed.

## Before deploying

1. Put the tested source in a repository that Render can read. Keep the root Dockerfile, render.yaml, docs/ and web/ together, including web/.npmrc, web/package-lock.json, web/src and web/static. The branch in the original workspace is codex/foodconnect-sveltekit. Uncommitted changes on a local branch are invisible to Render. A separate private repository containing the release ZIP contents also works.
2. Exclude .env files, local databases, node_modules, build directories and API keys. Use only fictional data. Anyone with the app URL can use a demo administrator and reset the shared demo.
3. In the [Render dashboard](https://dashboard.render.com/), choose **New > Blueprint**, connect the repository, choose the branch containing the tested files and use the root render.yaml. Review the proposed resources. It should create just one free Docker web service. Choose **Deploy Blueprint**. See [Render Blueprints](https://render.com/docs/infrastructure-as-code).
4. Keep the service root at the repository root. Leave Docker build and start commands to the Dockerfile. The health endpoint is /health/ including the trailing slash. Use the provided onrender.com URL. The server listens at 0.0.0.0 on PORT and derives the HTTPS origin from RENDER_EXTERNAL_HOSTNAME. Leave ORIGIN unset for the standard URL. For a custom domain set ORIGIN to that exact HTTPS origin without a trailing slash and use it consistently.
5. Keep DEMO_ONLY=true and ENABLE_AI=false for the public sandbox. FoodAssist runs local shortcuts, expiry parsing, confirmations and listing recommendations. The public demo needs no OpenAI key. For a separately access-controlled trial, an operator can enable AI and configure OPENAI_API_KEY as a server secret. The local budget ledger in /tmp resets on restart. It cannot enforce a lasting spend limit.
6. The Blueprint disables automatic code deploys. For subsequent releases, deploy the specific tested commit from the service dashboard. Blueprint changes can still update resources. Record the previous good commit so you can redeploy it if needed. Redeploying reseeds demo data.

## Troubleshooting startup

If the log says `Listening on http://127.0.0.1:8188`, use the root Dockerfile's default command, set `HOST=0.0.0.0` and let Render supply `PORT`. The launcher also forces the public bind address when `RENDER_EXTERNAL_HOSTNAME` is set.

If `GET /health/` returns 500 with `EACCES: permission denied, mkdir 'data'`, check the deployed commit and Dockerfile. The shared request hook opens SQLite before the health handler runs. With `DEMO_ONLY=false`, a request without a demo cookie needs `/app/data/foodconnect.sqlite`. The image must create `/app/data` for the `node` user. Look for `install -d -m 0700 -o node -g node /app/data` and `test -w /app/data` in the final build stage. A disk mounted over that directory must also allow writes by the runtime user.

For a temporary registration trial, keep `DEMO_ONLY=false`. The Blueprint defaults to demo mode, so check the service settings after syncing it. `ENABLE_AI` and `AI_LEDGER_DIR` control FoodAssist separately. Neither changes the database path. Without persistent storage, registrations and donations can disappear on restart or redeploy.

After deploying, check that `/health/` returns HTTP 200 with `ok` and that `/` loads. The local `node web/render-origin-test.mjs` rehearsal checks registration and login in one disposable container and the demo reset in another.

## Presentation checks

- Two minutes before presenting, open the service and check /health/ returns ok. Render [spins down idle free services after 15 minutes](https://render.com/docs/free) and waking one can take about a minute. A restart, spin-down or deploy clears all sessions and donations. Avoid deploying or resetting during the presentation.
- Open /login/ in four separate browser profiles or devices. Use donor1, ngo1, ngo3 and admin. Four tabs in a shared profile use one login.
- Post a donation with a future deadline. Confirm it appears for both NGOs without reloading. Claim it from one NGO and confirm that the second cannot claim the same donation. Record pickup and feedback. Check history and impact.
- If the remote demo is unavailable, use the locally tested image. Run `docker run --rm -p 127.0.0.1:18080:8000 -e ORIGIN=http://127.0.0.1:18080 -e ENABLE_AI=false foodconnect:ui-check` and open http://127.0.0.1:18080/login/ on the presentation computer. This starts fresh data.

## Local rehearsal

Use Node 24, Docker with Linux cgroup v2, and Chromium. Run from the repository root.

```sh
npm ci
npm ci --prefix web
npx playwright install chromium
npm test --prefix web
npm run check --prefix web
bash web/test-render.sh
node web/render-origin-test.mjs
TEST_CPU=0.15 TEST_MEMORY=512m bash web/test-render.sh --reuse-image
```

The default limits follow [Render's free compute plan](https://render.com/docs/compute-plans). The load script resets the simulation. Run it only in the dedicated test container. Browser checks run outside the service container. These tests cannot measure hosted networking, cold starts or paid API latency.
