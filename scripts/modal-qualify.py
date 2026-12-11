"""Run a protected preview or qualification on a disposable Modal VM."""
import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os
from pathlib import Path
import re
import secrets
import shlex
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT = 1800
RESOURCES = {"preview": (1, 4096), "qualify": (3, 12288)}
PREVIEW_DONE = "/tmp/credevia-preview-ended"
LIVE_CASE_REPORT = "/tmp/credevia-live-case.jsonl"
ARCHIVE_PATHS = ["Dockerfile.modal", "Dockerfile.verify", ".dockerignore", "Makefile", "compose.yaml",
                 "compose.backend.yaml", "compose.web.yaml", "apps", "contracts", "data", "scripts"]


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def probe(url, headers=None):
    try:
        with build_opener(NoRedirects()).open(Request(url, headers=headers or {}), timeout=15) as response:
            return response.status
    except HTTPError as error:
        error.close()
        return error.code


def credentials(sandbox):
    access = sandbox.create_connect_token(port=8080)
    url = urlsplit(access.url)
    if url.scheme != "https" or not url.hostname or url.username or url.query or url.fragment:
        raise RuntimeError("Invalid Modal preview endpoint")
    return access


def connect_url(access):
    return access.url.rstrip("/") + "/?" + urlencode({"_modal_connect_token": access.token})


def write_private_link(access):
    fd, path = tempfile.mkstemp(prefix="credevia-modal-link-")
    with os.fdopen(fd, "w") as url_file:
        url_file.write(connect_url(access) + "\n")
    print(f"Protected browser link file: {path}", flush=True)


def open_browser(access):
    opener = shlex.split(os.environ.get("BROWSER", ""))
    if not opener:
        raise RuntimeError("Configure BROWSER in the operator terminal and reopen by sandbox ID")
    try:
        completed = subprocess.run(
            [*opener, connect_url(access)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError("Browser opener failed. Reopen from the operator terminal by sandbox ID") from None
    if completed.returncode:
        raise RuntimeError("Browser opener failed. Reopen from the operator terminal by sandbox ID")


def browser_smoke(access, password):
    web = access.url.rstrip("/")
    if probe(web + "/example") not in (401, 403, 404):
        raise RuntimeError("Modal preview did not reject an unauthenticated request")
    cookie = {"Cookie": "_modal_connect_token=" + access.token}
    if probe(web + "/example", cookie) != 200 or probe(web + "/api/v1/institutions?q=Synthetic", cookie) != 200:
        raise RuntimeError("Protected app or its API did not respond")
    env = {**os.environ, "TEST_WEB_ORIGIN": web, "TEST_API_ORIGIN": web + "/api",
           "TEST_MODAL_CONNECT_TOKEN": access.token, "TEST_DEMO_PASSWORD": password}
    with tempfile.TemporaryDirectory() as results:
        result = subprocess.run(["npm", "test", "--", "--output", results], cwd=ROOT / "apps/web", env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
    if result.returncode:
        raise RuntimeError("Protected browser journey failed")
    print("Protected Chromium journey passed", flush=True)


def create_archive(commit, directory):
    archive = directory / "candidate.tar"
    tracking = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", commit, "--", *ARCHIVE_PATHS],
                                       cwd=ROOT, text=True).splitlines()
    required = {"Dockerfile.modal", "apps/api/Dockerfile", "scripts/modal-vm.sh", "apps/api/tests/benchmark.sql"}
    blocked = {".git", ".venv", "venv", "node_modules", ".next", "test-results", "artifacts", "temp_inst"}
    if not required.issubset(tracking) or any(
        any(part in blocked or part.startswith(".env") or part.endswith(".env") for part in Path(path).parts)
        for path in tracking
    ):
        raise RuntimeError("Candidate must contain the verification files and exclude secrets and generated artifacts")
    with archive.open("wb") as output:
        subprocess.run(["git", "archive", commit, "--", *ARCHIVE_PATHS], cwd=ROOT, stdout=output, check=True)
    dockerfile = directory / "Dockerfile"
    dockerfile.write_bytes(subprocess.check_output(["git", "show", f"{commit}:Dockerfile.modal"], cwd=ROOT))
    return dockerfile, archive


def stage_keys():
    names = {"EXA_API_KEY", "OPENAI_API_KEY"}
    path = next((ROOT / name for name in ("stage.env", ".env.stage") if (ROOT / name).is_file()), None)
    if path is None:
        raise RuntimeError("Supply the restricted stage provider keys in an ignored stage file")
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, raw = line.partition("=")
        if not separator or name not in names:
            continue
        value = re.split(r"\s+#", raw, maxsplit=1)[0].strip()
        if name in values or not value or not value.isascii() or any(c.isspace() for c in value):
            raise RuntimeError(f"Invalid or duplicate stage setting {name}")
        values[name] = value
    if values.keys() != names:
        raise RuntimeError("Both restricted stage provider keys are required")
    return values


def launch(args):
    os.environ.setdefault("MODAL_IMAGE_BUILDER_VERSION", "2025.06")
    import modal
    from modal.stream_type import StreamType

    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", args.commit + "^{commit}"], cwd=ROOT, text=True,
    ).strip()
    if args.mode == "preview" and subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
    ).strip() != commit:
        raise RuntimeError("Check out the candidate before running its browser smoke")
    provider_env = stage_keys() if args.live_case else {}

    cores, mib = RESOURCES[args.mode]
    with tempfile.TemporaryDirectory() as directory:
        dockerfile, archive = create_archive(commit, Path(directory))
        image = modal.Image.from_dockerfile(dockerfile).add_local_file(archive, "/candidate.tar")
        app = modal.App.lookup("credevia-test", create_if_missing=True)
        entrypoint = ["dockerd"]
        if args.mode == "preview":
            entrypoint = ["bash", "-ec", f"""
                dockerd & daemon=$!
                until test -e {PREVIEW_DONE}; do
                    if ! kill -0 "$daemon"; then wait "$daemon"; exit 1; fi
                    sleep 1
                done
                kill "$daemon"
                wait "$daemon"
            """]
        sandbox = modal.Sandbox.create(
            *entrypoint, image=image, app=app, name=f"{args.mode}-{args.run_id}",
            runtime="vm", cpu=(cores, cores), memory=(mib, mib), timeout=TIMEOUT,
            tags={"test_run": args.run_id, "commit": commit, "mode": args.mode},
            readiness_probe=modal.Probe.with_exec("docker", "info", interval_ms=1000),
        )
        handed_off = False
        try:
            print(f"Sandbox {sandbox.object_id} started for {commit}", flush=True)
            expiry = datetime.now(timezone.utc) + timedelta(seconds=TIMEOUT)
            sandbox.wait_until_ready()
            env = {"VERIFY_CANDIDATE_SHA": commit}
            password = ""
            if args.mode == "preview":
                access = credentials(sandbox)
                env.update(VERIFY_WEB_ORIGIN=access.url.rstrip("/"), VERIFY_PREVIEW_PASSWORD=secrets.token_hex(24))
                password = env["VERIFY_PREVIEW_PASSWORD"]
                if args.live_case:
                    limit = str(int(args.provider_reservation * 1_000_000))
                    env.update(provider_env, VERIFY_LIVE_PREVIEW="1", VERIFY_LIVE_PREVIEW_LIMIT_MICROUSD=limit)
            command = ("mkdir -p /candidate; tar xf /candidate.tar -C /candidate; "
                       f"cd /candidate; bash scripts/modal-vm.sh {args.mode}")
            if args.mode == "preview":
                command = (f"trap 'touch {PREVIEW_DONE}' EXIT; "
                           f"{{ {command}; }} > /tmp/credevia-preview.log 2>&1")
            process = sandbox.exec("bash", "-ec", command, timeout=TIMEOUT, env=env,
                                   stderr=StreamType.STDOUT)
            if args.mode == "qualify":
                for line in process.stdout:
                    print(line, end="", flush=True)
                return process.wait()

            authorization = {"Cookie": "_modal_connect_token=" + access.token}
            query = "Stanford" if args.live_case else "Synthetic"
            endpoint = access.url.rstrip("/") + "/api/v1/institutions?q=" + query
            ready_by = time.monotonic() + 480
            while time.monotonic() < ready_by:
                if probe(endpoint, authorization) == 200:
                    break
                if process.poll() is not None:
                    raise RuntimeError("Preview stack exited before readiness")
                time.sleep(3)
            else:
                raise RuntimeError("Preview stack readiness timed out")
            if args.live_case:
                web = access.url.rstrip("/")
                if probe(web) not in (401, 403, 404) or probe(web, authorization) != 200:
                    raise RuntimeError("Live preview protection or frontend check failed")
                report = sandbox.exec("sh", "-ec", 'for i in $(seq 1 65); do '
                                      'if [ -s "$1" ]; then exec cat "$1"; fi; sleep 1; done; exit 1',
                                      "sh", LIVE_CASE_REPORT, timeout=70)
                summary = report.stdout.read()
                if report.wait() != 0 or not summary.strip():
                    raise RuntimeError("The live application case did not verify both institutions")
                print(summary.strip(), flush=True)
                print(f"Protected frontend URL: {web}", flush=True)
                write_private_link(access)
            else:
                browser_smoke(access, password)
            fd, path = tempfile.mkstemp(prefix="credevia-demo-")
            with os.fdopen(fd, "w") as secret_file:
                secret_file.write(password + "\n")
            print(f"Demo passphrase file: {path}. VM deadline: {expiry.isoformat()}.", flush=True)
            try:
                open_browser(access)
                print("Modal preview dispatched to browser.", flush=True)
            except RuntimeError as exc:
                print(str(exc), flush=True)
                if not args.live_case:
                    write_private_link(access)
            handed_off = True
            return 0
        finally:
            if not handed_off:
                sandbox.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=(*RESOURCES, "open", "stop"), default="qualify")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--sandbox-id")
    parser.add_argument("--run-id")
    parser.add_argument("--approved-reservation", type=Decimal)
    parser.add_argument("--remaining-testing-budget", type=Decimal)
    parser.add_argument("--live-case", action="store_true", help="Run one metered real enrolment case in the preview")
    parser.add_argument("--provider-reservation", type=Decimal)
    args = parser.parse_args()
    if args.live_case:
        if args.mode != "preview" or args.provider_reservation not in (Decimal("0.03"), Decimal("0.06")):
            parser.error("A live preview uses a separate $0.03 or $0.06 provider reservation")
    elif args.provider_reservation is not None:
        parser.error("Provider reservations are only used by --live-case")
    if args.mode in {"open", "stop"}:
        if not args.sandbox_id:
            parser.error("Supply --sandbox-id")
        import modal

        sandbox = modal.Sandbox.from_id(args.sandbox_id)
        if args.mode == "open":
            access = credentials(sandbox)
            try:
                open_browser(access)
            except RuntimeError:
                write_private_link(access)
                return 1
        else:
            sandbox.terminate()
        return 0

    cores, mib = RESOURCES[args.mode]
    compute = TIMEOUT * (cores * Decimal("0.00003942") + mib * Decimal("0.00000667") / 1024)
    print(f"{args.mode}: 30-minute VM compute estimate ${compute:.2f}. Run reservation $1.00.", flush=True)
    if args.approved_reservation is None:
        return 0
    if (
        not args.run_id or not args.run_id.isascii() or not args.run_id.isalnum() or len(args.run_id) > 35
        or args.approved_reservation != Decimal("1")
        or args.remaining_testing_budget is None or not args.remaining_testing_budget.is_finite()
        or not Decimal("1") <= args.remaining_testing_budget <= Decimal("12")
        or args.live_case and args.remaining_testing_budget < Decimal("1") + args.provider_reservation
    ):
        parser.error("Supply the approved $1 ledger reservation, available allowance, and alphanumeric run ID.")
    return launch(args)


if __name__ == "__main__":
    raise SystemExit(main())
