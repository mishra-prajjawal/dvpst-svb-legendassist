# FoodConnect

FoodConnect connects local donors and verified NGOs. One Node 24 process serves SvelteKit pages, role-specific actions, SQLite and live events. The active application is in web/. The earlier Django code in the repository is retained for reference.

## Local preview

Use Node 24 and npm. From the repository root run

```sh
npm ci --prefix web
npm run check --prefix web
npm test --prefix web
npm run build --prefix web
cd web
HOST=127.0.0.1 npm start
```

Open http://localhost:8188/ or /login/?demo=true. Use the same host throughout. Set ORIGIN to an exact external origin without a trailing slash when proxying. In Codespaces, build with the same PORT you use to run. The build trusts that workspace's exact forwarded origin. Keep the preview private when AI is enabled.

For the disposable presentation run `docker compose up --build` from the repository root instead. It uses the same port with 0.15 CPU and 512 MiB. Stop the local process first. See [Render setup](docs/render.md).

## Walkthrough

Sign in or choose Try demo on either account form. The simulation banner identifies the shared sandbox. Use separate browser profiles for simultaneous roles. Select a profile to fill both fields. The initial 22 users include 12 donors, eight NGOs and two administrators. The 40 donations cover active and past pickups.

1. Use admin to review and approve ngo2. Watch its dashboard update.
2. Use donor1 to post a donation with a future pickup deadline.
3. Open ngo1 and try the floating sparkle button. Pick a capacity or leave it blank. Claim food, mark it collected and submit feedback.
4. Check donor history and community impact. Reset demo clears all simulated activity and sessions for everyone. Exiting demo restores your separate local session.

Local registration writes to web/data/foodconnect.sqlite. To create a local administrator, register a fresh donor with no posts, stop the app and run `node admin.mjs USERNAME` in web/. Restart and sign in. Demo mode never needs this. There is no automatic migration from MySQL.

## Optional AI

AI is off by default. The guide sorts by expiry and serving capacity without credentials. With a private root .env containing OPENAI_API_KEY, run from web/

```sh
ENABLE_AI=true HOST=127.0.0.1 node --env-file=../.env start.mjs
```

The same server key powers Decisions and streaming Responses. The guide maps requests to role-specific screens. A person confirms each write. Messages are sent to OpenAI with response storage enabled. Keep private details out of questions. Chat uses gpt-6-luna fast, up to 512 output tokens and a stable cache key. Input is limited to 60,000 serialized UTF-8 bytes including a system prompt capped at 768 bytes. These conservative limits fit inside 64k and 768 tokens. Up to 16 recent exchanges and compact topic labels are kept per session. Cache hits depend on the provider.

The single-process local ledger reserves four cents per operation before calling OpenAI and stops after 400 cents reserved. This is an estimate, not a billing cap. Keep the ledger in web/data and check actual usage separately. The Docker ledger is temporary. Leave public demo AI disabled.

## Verification

Install browser tools from the repository root with `npm ci` and `npx playwright install chromium`. Run these against a fresh disposable instance. The browser suite resets shared state and the load suite writes donations.

```sh
TEST_URL=http://localhost:8188 node web/login-test.mjs
TEST_URL=http://localhost:8188 node web/browser.cjs
TEST_URL=http://localhost:8188 node web/load.mjs
```

For registration use a local instance with DEMO_ONLY=false and run `TEST_URL=http://localhost:8188 node web/regular.cjs`. Set TEST_AI=true only for a paid live check with the key enabled.

## Messenger

The sparkle launcher opens a desktop panel or a full-screen chat at 700px and below. Close it with the top-right button or Escape. Donors can enter “20 servings of pasta”, choose the best-before time, review and publish. Verified NGOs can find, claim and collect food. Each write requires a separate confirmation. Confirmations expire after ten minutes. The regular form remains available for photo uploads.

On a disposable instance, run `TEST_URL=http://localhost:8188 node web/messenger.cjs` to test approvals, cancellation and login continuity. This test creates and collects donations. The public preview runs on 8188. A local test container is temporary and its port is not a second preview.

## FoodAssist

Open the green star on a donor or verified NGO dashboard. Ask “Can you list options?” for available shortcuts. A pending donation collapses into Resume draft. Browse results with a swipe or the previous and next controls. The source disclosure above a reply links to the records used.

Thumbs up and thumbs down save ratings to the current FoodConnect database. A negative rating includes a reason and optional comment. The feedback endpoint stores a turn identifier and the rating, without copying the chat transcript. Demo feedback disappears on reset or restart. These ratings do not affect food-quality scores.

Run `TEST_URL=http://localhost:8188 node web/foodassist.cjs` against a fresh disposable simulation to check the composer, draft recovery, carousel and feedback controls.
