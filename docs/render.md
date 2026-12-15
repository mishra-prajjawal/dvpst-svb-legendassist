# FoodConnect deployment and rollback

2026-12-15 · Draft for operator review. No services have been provisioned.

Use one Render Docker web instance with one Uvicorn process. The in-memory notification queue does not cross workers. Render supplies PORT. Configure the environment placeholders in render.yaml. ALLOWED_HOSTS takes comma-separated hostnames. Provide a random Django SECRET_KEY, the Aiven MySQL DATABASE_URL and its CA certificate as a secret file at /etc/secrets/ca.pem. Set MEDIA_ENDPOINT to the HTTPS S3 API endpoint, with region and credentials scoped to one private bucket. Block public access. Verify TLS and proxy handling before opening ingress.

## Upgrade rehearsal

1. In a maintenance window stop writes. Save and restore-test an encrypted MySQL backup and the corresponding media snapshot outside Git. Inventory migration versions, counts, scores and file keys. Review any historic demo accounts and disable them before public access.
2. Copy donation_images and verification_documents to the private bucket under the same keys without overwriting existing objects. Verify lengths and checksums for every referenced file. Halt for missing objects or mismatches.
3. Rehearse on an isolated synthetic MySQL database and private storage emulator. Review migrate --plan. Migration donations.0002 adds a nullable serving count and index, then backfills 500 records at a time. MySQL DDL may commit independently. Only start the candidate after backup verification. Startup applies migrations before serving.
4. Check /health/, collectstatic output, host and cookie settings, signup, admin verification, private file authorization, expiry, concurrent claims, scoring and dashboard reconnection. Compare account, listing, claim, feedback and score totals. Keep public traffic closed until gates pass.
5. If checks fail, stop writes, restore the paired backup and prior application in isolation, verify totals and media again. Reconcile any intervening writes before reopening. Never seed demo logins into the live database. Demo mode uses a separate disposable database per process. Keep one worker and writable temporary storage. Set FOODCONNECT_DEMO=false to disable the shared simulation.

## Privacy and monitoring

MySQL holds roles, password hashes, sessions, contact details, pickup locations, optional coordinates, listing and feedback records. Donor usernames and scores appear publicly on the leaderboard. Verified NGOs see pickup addresses. Participants receive counterpart contact details after a claim. Private photos and organizational documents are accessed by short-lived signed URLs. Review existing object permissions and lifecycle policies. Document retention, deletion, backup expiry and incident contacts before launch. Keep signed links and personal data out of logs.

Only dashboard pages open the stream. Signals after commit send refresh hints without personal fields. A fresh authorized request retrieves dashboard content. Monitor disconnects, failed refreshes, MySQL connections, response percentiles, memory, CPU and storage errors. Confirm idle streams do not exhaust threads under the intended workload.
