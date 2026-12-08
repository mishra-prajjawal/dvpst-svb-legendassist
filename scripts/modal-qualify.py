"""Prepare one approved, time-limited Modal VM from a committed candidate."""
import argparse
from decimal import Decimal
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT = 1800


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--run-id")
    parser.add_argument("--approved-reservation", type=Decimal)
    parser.add_argument("--remaining-testing-budget", type=Decimal)
    args = parser.parse_args()
    compute = TIMEOUT * (3 * Decimal("0.00003942") + 12 * Decimal("0.00000667"))
    print(f"30-minute maximum VM compute estimate: ${compute:.2f}. Run reservation: $1.00.", flush=True)
    if args.approved_reservation is None:
        return
    if (
        not args.run_id or not args.run_id.isascii() or not args.run_id.isalnum()
        or args.approved_reservation != Decimal("1")
        or args.remaining_testing_budget is None or not args.remaining_testing_budget.is_finite()
        or not Decimal("1") <= args.remaining_testing_budget <= Decimal("12")
    ):
        parser.error("Supply the approved $1 ledger reservation, available allowance, and alphanumeric run ID.")

    import modal
    from modal.stream_type import StreamType

    commit = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", args.commit + "^{commit}"],
        cwd=ROOT, text=True,
    ).strip()
    with tempfile.TemporaryDirectory() as directory:
        archive = Path(directory) / "candidate.tar"
        files = ["Dockerfile.modal", "Dockerfile.verify", ".dockerignore", "Makefile", "compose.yaml",
                 "compose.backend.yaml", "compose.web.yaml", "apps", "contracts", "data", "scripts"]
        tracking = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", commit, "--", *files],
                                           cwd=ROOT, text=True).splitlines()
        required = {"Dockerfile.modal", "apps/api/Dockerfile", "scripts/modal-vm.sh", "apps/api/tests/benchmark.sql"}
        if not required.issubset(tracking) or any(
            any(part.startswith(".env") or part.endswith(".env") for part in Path(path).parts)
            for path in tracking
        ):
            parser.error("The exact committed candidate must contain the verification files and no environment files.")
        with archive.open("wb") as output:
            subprocess.run(["git", "archive", commit, "--", *files], cwd=ROOT, stdout=output, check=True)
        dockerfile = Path(directory) / "Dockerfile"
        dockerfile.write_bytes(subprocess.check_output(["git", "show", f"{commit}:Dockerfile.modal"], cwd=ROOT))
        image = modal.Image.from_dockerfile(dockerfile).add_local_file(archive, "/candidate.tar")
        app = modal.App.lookup("credevia-test", create_if_missing=True)
        sandbox = modal.Sandbox.create(
            "dockerd", image=image, app=app, name=f"leg4-{args.run_id}",
            runtime="vm", cpu=(3, 3), memory=(12288, 12288), timeout=TIMEOUT,
            tags={"test_run": args.run_id, "commit": commit},
            readiness_probe=modal.Probe.with_exec("docker", "info", interval_ms=1000),
        )
        try:
            sandbox.wait_until_ready()
            process = sandbox.exec("bash", "-ec", "mkdir -p /candidate; tar xf /candidate.tar -C /candidate; "
                                   "cd /candidate; bash scripts/modal-vm.sh",
                                   timeout=TIMEOUT - 60, env={"VERIFY_CANDIDATE_SHA": commit},
                                   stderr=StreamType.STDOUT)
            for line in process.stdout:
                print(line, end="", flush=True)
            raise SystemExit(process.wait())
        finally:
            sandbox.terminate()


if __name__ == "__main__":
    main()
