# Local staging and Modal testing

Local Docker Compose is the staging environment. Run
`VERIFY_STAGING_SQL=1 VERIFY_RECOVERY=1 make verify-web verify-client-contract`
from a clean checkout with the pinned browser tooling installed. This uses
an isolated PostgreSQL database, disposable credentials, synthetic policies,
and loopback API and web ports. GitHub Actions runs verification only.
The Railway/Vercel/Aiven rehearsal from Leg 5 is superseded.

## Modal full preview

Build and check the exact local candidate first. Confirm the Modal CLI
profile and the `BROWSER` opener in the operator terminal. Reserve a $1
entry in the operator testing ledger and run the preview from the candidate
checkout using a unique alphanumeric case identifier.

```sh
python scripts/modal-qualify.py preview --commit HEAD --run-id YOURCASE \
  --approved-reservation 1 --remaining-testing-budget AVAILABLE_AMOUNT
```

The launcher sends committed source files only, checks the protected
endpoint, and runs the Chromium journey against it before invoking the
local browser opener. Read the temporary demo passphrase privately from
the mode-600 file reported by the launcher. The username is `testuser`.
The connect link is a short-lived credential. Keep it out of transcripts.
If the browser needs to be reopened, use
`python scripts/modal-qualify.py open --sandbox-id SANDBOX_ID`.
If the configured opener times out, read the mode-600 link file in the
operator terminal and open it in your browser. When finished, stop the VM
with `python scripts/modal-qualify.py stop --sandbox-id SANDBOX_ID` and
remove the local passphrase and access-link files. The VM shuts down after
15 minutes without a gateway request and has a 30-minute maximum lifetime.
The idle watcher reads a private NGINX counter and keeps no request logs.

The preview publishes a Modal Connect Token endpoint for the gateway only.
The gateway streams API responses, strips the Modal cookie before proxying,
and forwards the application bearer separately. Hosted builds continue to
use the direct API origin. The preview includes the synthetic regression
fixtures and the [public university policy pilot](public-policy-pilot.md).

### One live policy case in the preview

Add `--live-case --provider-reservation 0.03` to the authorized `preview`
command for the IIT Bombay to Stanford graduate application. The launcher
reads the two restricted provider keys from ignored `stage.env` or
`.env.stage`. It injects them into the disposable VM command. The API
container receives the keys at runtime. The uploaded source archive and
the frontend receive no keys.

The gateway serves the frontend and API. PostgreSQL stays on the private
Docker network. The case runs through the ordinary job API before handoff.
The preview uses the 25-institution ROR fixture and the verified Stanford
University identity. Exa searches the two approved university domains and
retrieves source pages. GPT-6 Luna extracts exact passages for the case.
The issuer target starts from the transcript request form listed by IIT
Bombay’s Academic Office. The readiness check requires both institutions
to appear in the plan. The result and cost summary contain public URLs,
operation names, and aggregate usage. [Academic Office forms](https://acad.iitb.ac.in/academics/forms)

The ledger enforces the same total provider reservation before and after
handoff. The $0.03 option covers one cold two-institution check. Use
`--provider-reservation 0.06` for up to two such checks within the approved
testing allowance. The user can use **Research again** to create a new
plan from the current checked sources. A repeat stage can reuse the
cached excerpts. The preview without `--live-case` uses test evidence.

## Modal qualification

After the preview check, reserve a separate $1 ledger entry and run the
same commit with `qualify` in place of `preview`. The qualification VM has
no opener. It tests migration replay, browser and recovery scenarios,
PostgreSQL/Valkey/Kafka, and the API load and Lighthouse gates in separate
phases. The API benchmark has one vCPU and 500 MB. PostgreSQL, Valkey and
Kafka each have one vCPU and 1 GiB, and PostgreSQL uses a disposable 1 GiB
filesystem. When the VM presents three schedulable CPUs, the API and
PostgreSQL use separate CPUs and the load generator uses the third. Valkey
and Kafka run in separate infrastructure phases with PostgreSQL. Preserve
the reported per-phase results, including failures.
The $1 per run is a reservation against the existing testing allowance.
Reconcile actual usage in the Modal dashboard before retrying.

[Modal networking](https://modal.com/docs/guide/sandbox-networking) ·
[Modal VM runtime](https://modal.com/docs/guide/runtime-and-platform) ·
[Modal pricing](https://modal.com/pricing)
