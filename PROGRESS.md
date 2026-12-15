## Render startup repair

- [x] Bind to all interfaces on Render and create a private SQLite directory owned by the runtime user. Check write access at build time and exercise both modes in `web/render-origin-test.mjs`.

Reproduced the health failure from `436b4a9` in Docker with `DEMO_ONLY=false`. The patched image passed the same probe and a burst of requests with `ENABLE_AI=true` and no API key. These results cover local containers only.

```text
Before
GET /health/ HTTP 500
Error: EACCES: permission denied, mkdir 'data'

After
ℹ tests 12
ℹ pass 12
ℹ fail 0
ℹ skipped 0
svelte-check found 0 errors and 0 warnings
node:node drwx------ /app/data
Listening on http://0.0.0.0:10000
GET /health/ HTTP 200
HTTP 200 responses for / and /health/ at 8 concurrent: 64 / 64
DEMO_ONLY=false: health 200, HEAD / 200, non-root SQLite signup and login passed
PORT=10000, derived HTTPS origin, Secure + HttpOnly cookies, valid login 200, foreign origin 403
Confirmed 55 packs. Restart cleared the demo session and test donation. Fresh login passed.
```

## FoodAssist redesign on the SvelteKit branch

- [x] Solid launcher and header, Markdown, borderless composer, listing carousel and feedback.
- [x] Options requests preserve the unfinished donation behind Resume draft.

Browser and service checks plus local Docker at 0.15 CPU and 512 MiB. Final line records peak cgroup memory in bytes.

~~~text
ℹ tests 9
ℹ suites 0
ℹ pass 9
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2429.482188
svelte-check found 0 errors and 0 warnings
Options, resume, carousel, feedback, responsive layout passed
Login []
Admin []
NGO []
Donor []
Impact []
Four interactive sessions passed
donor1 confirmed, session preserved
ngo1 confirmed, session preserved
Full lifecycle 10 p50 121 p95 190 max 190 ms
4 concurrent, 150 req/s 32 p50 25 p95 43 max 48 ms
8 concurrent, 135 req/s 64 p50 48 p95 105 max 121 ms
16 concurrent, 129 req/s 128 p50 93 p95 204 max 228 ms
32 concurrent, 143 req/s 256 p50 103 p95 587 max 1296 ms
64 concurrent, 219 req/s 512 p50 198 p95 469 max 2064 ms
180391936
~~~

## Messenger release

- [x] Responsive messenger, scoped confirmations, source previews and exact listing navigation.
- [x] Verified forwarded login, AI chat and listing focus in Chromium. Local Docker results below use 0.15 CPU and 512 MiB. The last line is peak cgroup memory in bytes.

~~~text
ℹ tests 8
ℹ suites 0
ℹ pass 8
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 576.402471
svelte-check found 0 errors and 0 warnings
Login []
Admin []
NGO []
Donor []
Impact []
Four interactive sessions passed
donor1 confirmed, session preserved
ngo1 confirmed, session preserved
Full lifecycle 10 p50 103 p95 186 max 186 ms
4 concurrent, 154 req/s 32 p50 6 p95 88 max 88 ms
8 concurrent, 158 req/s 64 p50 18 p95 101 max 181 ms
16 concurrent, 130 req/s 128 p50 99 p95 179 max 301 ms
32 concurrent, 159 req/s 256 p50 121 p95 309 max 1263 ms
64 concurrent, 224 req/s 512 p50 198 p95 407 max 1889 ms
261136384
~~~

# Node and SvelteKit release

The active preview uses Node 24 and SvelteKit. Earlier Django milestones below describe the preserved checkpoint.

- [x] One origin and service, reactive role dashboards, live updates, scoped cache, simulation and local account separation.
- [x] Restored bowl and leaves logo, shadcn-svelte controls, accessible password fields, responsive screens and floating role guide.
- [x] Conditional claims, verification, collection, quality survey and impact.
- [x] Optional OpenAI Decisions routing and streaming Responses with bounded history. No-key mode retains shortcuts and pickup sorting.
- [x] Docker and Render packaging for one disposable service. No remote deployment.

## Local release verification

The following output covers service tests, browser automation, origin and token checks, and a synthetic Docker exercise with 0.15 CPU and 512 MiB. Four sessions keep SSE open. Each of ten lifecycles includes two concurrent claim attempts with one expected conflict. The final sweep issues parallel dashboard reads across those four sessions. This measures warm local HTTP response times. It excludes public network latency, cold starts and paid AI latency. The final number is peak cgroup memory in bytes.

```text

> web@1.0.0 test
> node --test store.test.js

✔ PBKDF2 salts and checks passwords (546.246184ms)
✔ demo scopes and cache invalidation (9.479255ms)
✔ one winner, one collection, scoped survey (11.474764ms)
✔ no-key recommendations respect capacity, exclusions and role (7.603314ms)
✔ conversation rolls off old pairs without splitting the latest turn (3.428348ms)
✔ ambiguous help links stay inside the active role (0.818434ms)
✔ chat keeps available food out of active claims and history (0.649072ms)
ℹ tests 7
ℹ suites 0
ℹ pass 7
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 679.565689
svelte-check found 0 errors and 0 warnings
Login 200, foreign site 403, invalid CSRF token 403
Streaming navigation passed
Registration, password controls and session restoration passed
Login []
Admin []
NGO []
Donor []
Impact []
Four interactive sessions passed
Full lifecycle 10 p50 103 p95 191 max 191 ms
4 concurrent, 159 req/s 32 p50 9 p95 82 max 84 ms
8 concurrent, 155 req/s 64 p50 21 p95 100 max 179 ms
16 concurrent, 143 req/s 128 p50 96 p95 209 max 470 ms
32 concurrent, 151 req/s 256 p50 123 p95 573 max 1232 ms
64 concurrent, 231 req/s 512 p50 104 p95 1307 max 1875 ms
49545216
 ```

# PROGRESS.md — Live Build Checklist (1:1 with PROJECT_SPEC.md)

> The agent ticks each box only when it meets the Definition of Done (implemented + reachable/aesthetic + event-wired/reactive + tested + secure + documented). Keep this honest — it is the proof that nothing was skipped.

## Phase 0 — Scaffold
- [x] Django project + apps (accounts, donations, events, analytics, core)
- [x] Aiven MySQL connected via .env, migration round-trip verified
- [x] Tailwind CLI build + base layout + custom CSS layer + theme tokens (green/white/orange)
- [x] Event-bus skeleton (signals) + SSE/WebSocket push endpoint
- [x] README, .env.example, requirements.txt, package.json, LICENSE (Apache 2.0)
- [x] Seed/fixtures command


## Auth & roles
- [x] Register (role-aware), login, logout
- [x] Password hashing PBKDF2/Argon2 (NOT MD5)
- [x] NGO starts unverified; banned flag respected


## Admin module
- [x] Secure admin login
- [x] NGO verification queue (approve/reject from documents)
- [x] Monitor all active + past donations
- [x] Manage/ban users
- [x] System metrics dashboard
- [x] Events: ngo_verified, user_banned


## Donor module
- [x] Registration (name/address/phone)
- [x] Post donation (food, quantity, expiry, address, image)
- [x] Geolocation prefill of address
- [x] Track status (Available → Claimed → Collected)
- [x] Donation history
- [x] Impact score + leaderboard rank visible
- [x] Event: donation_posted + live feed push
- [x] Animated green ✓ "Thank You" confirmation


## NGO / Volunteer module
- [x] Registration + document upload (awaits verification)
- [x] Browse available food (sorted by time, urgency-highlighted)
- [x] Claim donation (concurrency-safe lock)
- [x] Donor contact reveal + "Call Now" button
- [x] Confirm collection (sets collected_at)
- [x] Post-collection quality survey (Yes/No)
- [x] Requests table created (future UI flagged)
- [x] Events: donation_claimed, donation_collected


## Core logic
- [x] Single claim state-machine service
- [x] Concurrency: select_for_update / atomic conditional update
- [x] Concurrency test: simultaneous claims → exactly one wins
- [x] Expired items flagged + excluded from claimable list
- [x] Impact points awarded on collection


## Analytics / impact
- [x] Total servings/KG saved
- [x] Per-user Social Impact Score
- [x] Charts on report page
- [x] Leaderboard on landing/home


## Screens
- [x] Landing + leaderboard
- [x] Auth screens
- [x] Donor dashboard
- [x] NGO dashboard
- [x] Admin panel
- [x] Analytics/impact report
- [x] 404 / empty / error states


## UI/UX bar
- [x] Mobile-first, fast on entry-level phones
- [x] Green/white + orange-urgency theme tokens
- [x] Readable sans-serif typography
- [x] Donate flow ≤ ~30s / 3 steps, large inputs/dropdowns
- [x] Live no-refresh updates everywhere specified
- [x] Accessibility: contrast, hit targets, semantic HTML, ARIA live regions, keyboard + screen-reader


## Non-functional
- [x] Dashboard < ~2s load
- [x] FKs + constraints + indexes
- [x] Security: CSRF, parameterized ORM (no SQLi), per-role authz, secrets in env
- [x] Scalable structure (add cities without core rewrite)


## Testing (Phase 2)
- [x] Unit tests incl. invalid input
- [x] Integration tests for full flows
- [x] Concurrency/race test
- [x] Endpoint stress test (latency numbers recorded)
- [x] Mobile dry-run on every screen
- [x] Security probes (SQLi, cross-role, CSRF)


## Docs (synopsis alignment)
- [x] Architecture note (MVT mapping)
- [x] ER diagram + schema (Mermaid /docs)
- [x] DFD Level 0/1/2 (Mermaid /docs)
- [x] README local-run guide against Aiven MySQL


## Local run
- [x] Clone → documented steps → working app on localhost against Aiven MySQL


## Demo & Deployment Fixes (Render Optimization)
- [x] Fixed root-level `/signup/` routing and pre-selection query parameters
- [x] Fixed logout redirection to `core:home` namespace
- [x] Integrated one-click pre-fill login drawer for demo users
- [x] Dockerized the application (Dockerfile + docker-compose.yml)
- [x] Enabled SQLite Write-Ahead Logging (WAL) and 15s busy_timeout in apps.py
- [x] Implemented BannedUserMiddleware to instantly terminate session of banned accounts

## 2026-12-15 · FoodConnect pivot

Earlier checkboxes describe upstream history. Source 3fcdaa2 imported at 23502a1. New branch retains FoodConnect registration and Aiven MySQL requirements. See docs/render.md for the release checklist.

Local Python 3.14, Django 5.2, SQLite. All 41 Django tests passed in 96.419 seconds including anonymous event denial and recipient isolation. Chromium with axe reported zero findings and no horizontal overflow on home, login, NGO signup, documentation and 404 at 390 and 1440 pixels. No manual accessibility certification. The browser check writes only homepage captures under /tmp.

Docker build and isolated MySQL download canceled for disk cleanup. Clean Docker, MySQL race and migration rehearsal, private storage, authenticated browser coverage, dependency review, full lint/type checks, Lighthouse, constrained load and baseline comparison remain open. The short SQLite test timings cannot establish production capacity. No live data or deployment touched. Release blocked until verified.

## Apple Design local preview

- [x] Responsive landing page, role links, section navigation, keyboard skip link, press feedback and accessibility preferences.
- [x] Rebuilt Tailwind and restarted the ASGI preview on 127.0.0.1 port 8188 after collecting static files. Restart after CSS changes to refresh cached file lengths.
- [x] Chromium at 390 and 1440 px passed both signup paths and keyboard, reduced motion and high contrast checks. No axe violations or overflow on home, login, NGO signup, docs or 404.
- [x] Local SQLite suite passed 41 tests in 65.335s. Mean response times over 30 requests were 5.6 ms for home, 11.2 ms for donors and 5.2 ms for NGOs. Aiven and authenticated browser checks remain open.

## Local simulation and forms

- [x] Shared field styling, independent password visibility, validation feedback and autofill attributes. Chromium verified both toggles after a rejected signup.
- [x] Local Try demo links, simulation banner, 22 selectable accounts, 40 listings, six months of metrics, reset and exit. Separate SQLite database, sessions and event stream on the application origin.
- [x] Browser checks passed at 320, 390, 768 and 1440 pixels for signup, picker, four role states and analytics. Desktop axe scans passed. Verified live approval, posting, claim, collection, feedback, reset, switching and session isolation.
- [x] SQLite suite passed 41 tests in 98.738s plus 3 new preview tests in 0.094s separately. Mean over 30 requests was 2.4 ms for home, 5.2 ms for donor and 5.3 ms for NGO. Aiven remains unverified.

## Same-origin demo state
- [x] Demo entry and exit use relative links and a browser session cookie. The configured site serves both modes, including production when FOODCONNECT_DEMO is enabled. App data, sessions, CSRF cookies and SSE audiences stay separate.
- [x] Verified switching, resetting and restoring the original account, with 45 Django tests passing in 81.287s on SQLite. Both browser suites passed including same-origin checks, live updates and responsive role dashboards. No production deployment or Aiven test performed.

- [x] Codespaces preview now trusts only the workspace HTTPS origin for the selected port in addition to direct same-origin requests. Reproduced 403 before the fix. Replayed forwarded headers for normal and demo requests and verified donor, NGO and admin sign-in. Invalid origins and missing tokens still failed. Ran 46 tests in 61.456s, OK.

- [x] Correction after testing the actual Codespaces tunnel. The relay rewrites Origin to HTTP localhost on the forwarded port. The preview accepts that exact origin too. Chromium through the external HTTPS URL reached donor, NGO and admin dashboards with three successful login redirects, then signed out and exited demo mode.

- [x] Added a Lucide search icon to dashboard search. Verified demo NGO sign-in and text spacing at 320, 390 and 1440px in Chromium.

- [x] Refreshed navigation, forms, dashboard and impact cards. FoodAssist uses caret-only focus and compact editable donations. The donation wizard now uses shared time and quantity controls, step motion, and editable review.
- [x] Chromium verified search, prompt focus, negative quantity rejection, retained edits and transitions at 320, 390 and 1440 pixels. Svelte check reported 0 errors and 0 warnings. Node tests passed 9/9.
- [x] [Render Docker rehearsal](RENDER-TEST.md) passed with 0.15 CPU, 512 MiB, swap disabled, four active sessions and bursts to 64 simultaneous state requests. Repeat with `bash web/test-render.sh`.

- [x] Fixed page, picker, tab and FoodAssist transitions. Chromium observed 17 distinct horizontal positions per donation step at 390 and 1440 px, one position with reduced motion, and a stable 579 px card in the 390 px preview.
- [x] Replayed Donate food, Hello world, Hello and Resume draft through the forwarded 8192 URL. The draft remained intact and greetings showed zero listing cards or sources. Both local preview ports serve one app instance. Ten unit tests passed and the updated constrained Docker rehearsal passed.

- [x] FoodAssist keeps an explicit expiry month and year, requests the missing day and local time and accepts packs at review and publication. All 12 unit tests passed, Svelte reported zero errors and warnings, and the donor and NGO browser flows passed. Published only in the isolated test instance. The forwarded 8192 preview returned HTTP 200 for the January 2027 example and the review was cancelled.

- [x] [Render release rehearsal](RENDER-TEST.md) passed from the extracted source bundle. Verified the Blueprint schema, simulated HTTPS sign-in and restart, 12/12 unit tests, and zero Svelte diagnostics. Four browser sessions passed with 0.10 CPU and 512 MB (96 ms p95 state reads, 58.4 MB peak) and 0.15 CPU and 512 MiB (86 ms, 58.1 MB). Fixed resize and timeout errors during view transitions and made uncaught browser errors fail the test.
