# FoodConnect deployment rehearsal · 15 December 2026

**Recommendation**  Use one free Docker web service for the four-person demo. The source was built from an extracted release ZIP. No service was deployed to Render. Hosted latency, spin-up time and third-party API calls are outside this measurement.

## Results

| Local runtime limit | 4 concurrent reads, p95 | Slowest of 10 donation cycles | 64 concurrent reads, p95 | Peak container memory |
| --- | ---: | ---: | ---: | ---: |
| 0.10 CPU, 512 MB | 96 ms | 295 ms | 1,696 ms | 58.4 MB |
| 0.15 CPU, 512 MiB | 86 ms | 184 ms | 991 ms | 58.1 MB |

The first row follows the [Render free plan](https://render.com/docs/compute-plans). Its cgroup memory limit is 512,000,000 bytes, a conservative interpretation of 512 MB. Peak readings use decimal megabytes. Both runs had swap disabled. The browser, test driver and Docker build ran outside these runtime limits. Results are short local samples, not a guarantee of hosted capacity.

Each run kept four authenticated SSE connections open. Ten donation cycles checked posting, visibility, two NGOs racing to claim the same donation, one winner and one conflict, collection and feedback. The read test reused those four accounts for eight requests per worker to the state endpoint. The 64-worker test measures a burst, not 64 distinct users.

Chromium verified sign-in, the shared dashboard, food search, month-only expiry, confirmation, preserving a session, tablet and phone layouts and reduced motion. The standard browser checks include automated accessibility scans of login, admin, NGO, donor and impact screens. Initial runs found browser errors on a resize and a transition timeout during navigation. The release skips stalled snapshots after 500 ms, handles cancellation, and fails verification on uncaught page errors.

An additional local test used PORT=10000 and a synthetic RENDER_EXTERNAL_HOSTNAME without an ORIGIN override. It checked the HTTPS cookie flags and CSRF behavior, published 55 packs with confirmation, restarted the instance and verified that the test donation and session disappeared. It simulated TLS termination and did not contact Render.

## Reproduce

See [the deployment guide](docs/render.md) in the source archive. Run only against a disposable container. The load and browser suites reset the simulation. The root render.yaml passed local validation against [Render's Blueprint JSON schema](https://render.com/schema/render.yaml.json).

## Unit tests

```text
> web@1.0.0 test
> node --test store.test.js

✔ PBKDF2 salts and checks passwords (869.399317ms)
✔ demo scopes and cache invalidation (23.02303ms)
✔ one winner, one collection, scoped survey (8.840758ms)
✔ no-key recommendations respect capacity, exclusions and role (6.721716ms)
✔ conversation rolls off old pairs without splitting the latest turn (5.001626ms)
✔ ambiguous help links stay inside the active role (0.845844ms)
✔ chat keeps available food out of active claims and history (4.818154ms)
✔ chat approval is scoped, replay safe and cancellable (9.217927ms)
✔ reply ratings remain scoped and separate from food surveys (7.806324ms)
✔ greetings and unknown messages do not trigger listing results (4.04003ms)
✔ month-only expiry retains the donor's month without inventing a deadline (3.812603ms)
✔ packs are publishable after approval with a valid future deadline (10.886311ms)
ℹ tests 12
ℹ suites 0
ℹ pass 12
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 1286.482634
```

## Svelte diagnostics

```text
> web@1.0.0 check
> svelte-kit sync && svelte-check

Loading svelte-check in workspace: /tmp/foodconnect-package.kCiP9r/web
Getting Svelte diagnostics...

svelte-check found 0 errors and 0 warnings
```

## Simulated Render hostname and restart

```text
PORT=10000, derived HTTPS origin, Secure + HttpOnly cookies, valid login 200, foreign origin 403
Confirmed 55 packs. Restart cleared the demo session and test donation. Fresh login passed.
```

## 0.10 CPU and 512 MB

```text
Image sha256:6bfb49c7c1aee774a2443c8a6bcf784e20139faf17296e7b2cab5e2a81031aa7 CPU nanocores 100000000 memory bytes 512000000
cpu.max 10000 100000
memory.max 512000000
memory.swap.max 0
Health ok
Login 200, foreign site 403, invalid CSRF token 403
Full lifecycle 10 p50 202 p95 295 max 295 ms
4 concurrent, 105 req/s 32 p50 8 p95 96 max 96 ms
8 concurrent, 92 req/s 64 p50 96 p95 190 max 199 ms
16 concurrent, 107 req/s 128 p50 103 p95 291 max 692 ms
32 concurrent, 82 req/s 256 p50 197 p95 907 max 2599 ms
64 concurrent, 155 req/s 512 p50 190 p95 1696 max 2798 ms
Peak bytes after load 56279040
320 px, prompt focus, search, validation, edit and motion passed. Distinct frame positions [ 1, 1, 1 ]
390 px, prompt focus, search, validation, edit and motion passed. Distinct frame positions [ 17, 17, 17 ]
1440 px, prompt focus, search, validation, edit and motion passed. Distinct frame positions [ 13, 17, 17 ]
Login []
Admin []
NGO []
Donor []
Impact []
Four interactive sessions passed
Greetings, options, resume, carousel, feedback, responsive layout passed
Pack quantity and month-only expiry passed
donor1 confirmed, session preserved
ngo1 confirmed, session preserved
Peak bytes overall 58351616
low 0
high 0
max 0
oom 0
oom_kill 0
oom_group_kill 0
Health after tests ok
```

## 0.15 CPU and 512 MiB

```text
Image sha256:6bfb49c7c1aee774a2443c8a6bcf784e20139faf17296e7b2cab5e2a81031aa7 CPU nanocores 150000000 memory bytes 536870912
cpu.max 15000 100000
memory.max 536870912
memory.swap.max 0
Health ok
Login 200, foreign site 403, invalid CSRF token 403
Full lifecycle 10 p50 133 p95 184 max 184 ms
4 concurrent, 115 req/s 32 p50 9 p95 86 max 88 ms
8 concurrent, 159 req/s 64 p50 18 p95 97 max 102 ms
16 concurrent, 178 req/s 128 p50 88 p95 183 max 347 ms
32 concurrent, 123 req/s 256 p50 103 p95 771 max 1787 ms
64 concurrent, 224 req/s 512 p50 105 p95 991 max 1799 ms
Peak bytes after load 56008704
320 px, prompt focus, search, validation, edit and motion passed. Distinct frame positions [ 1, 1, 1 ]
390 px, prompt focus, search, validation, edit and motion passed. Distinct frame positions [ 17, 17, 17 ]
1440 px, prompt focus, search, validation, edit and motion passed. Distinct frame positions [ 12, 17, 17 ]
Login []
Admin []
NGO []
Donor []
Impact []
Four interactive sessions passed
Greetings, options, resume, carousel, feedback, responsive layout passed
Pack quantity and month-only expiry passed
donor1 confirmed, session preserved
ngo1 confirmed, session preserved
Peak bytes overall 58052608
low 0
high 0
max 0
oom 0
oom_kill 0
oom_group_kill 0
Health after tests ok
```
