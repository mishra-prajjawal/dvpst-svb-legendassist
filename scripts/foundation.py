"""Check the first-leg contracts and record sanitized per-test usage."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from enum import StrEnum

ROOT = Path(__file__).resolve().parents[1]


class Stage(StrEnum):
    APPLICATION = "APPLICATION"
    FINAL_DOCUMENTS = "FINAL_DOCUMENTS"


class AcademicStatus(StrEnum):
    STUDYING = "STUDYING"
    RESULTS_PENDING = "RESULTS_PENDING"
    COMPLETION_CONFIRMED = "COMPLETION_CONFIRMED"
    AWARDED = "AWARDED"
    UNKNOWN = "UNKNOWN"


class Outcome(StrEnum):
    ROUTE_AVAILABLE = "ROUTE_AVAILABLE"
    ROUTE_WITH_REQUIREMENTS = "ROUTE_WITH_REQUIREMENTS"
    WAIT_FOR_AWARD = "WAIT_FOR_AWARD"
    CHECK_ACADEMIC_STATUS = "CHECK_ACADEMIC_STATUS"
    ASK_ADMISSIONS = "ASK_ADMISSIONS"
    CHECK_PROGRAM = "CHECK_PROGRAM"
    SERVICE_INTERRUPTED = "SERVICE_INTERRUPTED"
    OUTSIDE_SCOPE = "OUTSIDE_SCOPE"


def sql(statement, **variables):
    environment = os.environ | {
        "PGPASSWORD": Path("/run/secrets/verify_pg").read_text().strip(),
        "PGCONNECT_TIMEOUT": "5",
    }
    arguments = ["psql", "-XAtq", "-v", "ON_ERROR_STOP=1"]
    for key, value in variables.items():
        arguments.extend(("-v", f"{key}={value}"))
    return subprocess.run(
        arguments, input=statement, text=True, env=environment, check=True,
        stdout=subprocess.PIPE, timeout=30,
    ).stdout.strip()


def reserve(run, case, estimate, bucket="testing"):
    """Serialize reservations for this test allowance, including uncertain charges."""
    return sql("""
        BEGIN;
        SELECT 1 FROM credevia.test_allowances WHERE bucket = :'bucket' FOR UPDATE \\g /dev/null
        INSERT INTO credevia.test_usage
            (run_id, case_id, commit_id, bucket, estimate_microusd, status)
        SELECT :'run', :'case', :'sha', bucket, :'estimate'::bigint, 'reserved'
        FROM credevia.test_allowances allowance
        WHERE bucket = :'bucket' AND :'estimate'::bigint >= 0
          AND :'estimate'::bigint <= limit_microusd - COALESCE((
              SELECT sum(COALESCE(confirmed_microusd, estimate_microusd))
              FROM credevia.test_usage AS used WHERE used.bucket = allowance.bucket
          ), 0)
        ON CONFLICT (run_id, case_id) DO NOTHING
        RETURNING 1;
        COMMIT;
    """, run=run, case=case, bucket=bucket, estimate=estimate,
        sha=os.environ.get("VERIFY_SHA", "unknown")) == "1"


def record(run, case, elapsed_ms, status):
    updated = sql("""
        UPDATE credevia.test_usage
        SET duration_ms = :'duration', confirmed_microusd = 0,
            usage_units = 0, usage_kind = 'offline', status = :'status'
        WHERE run_id = :'run' AND case_id = :'case' AND status = 'reserved'
          AND estimate_microusd = 0
        RETURNING 1;
    """, duration=elapsed_ms, status=status, run=run, case=case)
    assert updated == "1"
    print(json.dumps({"run": run, "case": case, "duration_ms": elapsed_ms,
                      "usage": "offline", "charge_microusd": 0, "status": status}), flush=True)


def check(case, operation):
    run = os.environ["VERIFY_RUN_ID"]
    assert reserve(run, case, 0), "test usage reservation rejected"
    start = time.monotonic()
    result = "failed"
    try:
        operation()
        result = "passed"
    finally:
        record(run, case, round(1000 * (time.monotonic() - start)), result)


def fixtures():
    document = json.loads((ROOT / "data/fixtures/decisions.json").read_text())
    evidence = document["evidence"]
    cases = document["cases"]
    assert len(cases) == len({case["id"] for case in cases}) == 5
    for case in cases:
        def validate(case=case):
            Stage(case["stage"])
            AcademicStatus(case["status"])
            outcome = Outcome(case["outcome"])
            refs = case["evidence"]
            assert refs and len(refs) == len(set(refs))
            roles = {evidence[ref]["role"] for ref in refs}
            assert roles <= {"issuer", "recipient"}
            assert all(evidence[ref]["passage"].strip() for ref in refs)
            if outcome in (Outcome.ROUTE_AVAILABLE, Outcome.ROUTE_WITH_REQUIREMENTS):
                assert roles == {"issuer", "recipient"}
        check(case["id"], validate)


def token_contrast():
    tokens = dict(re.findall(r"--([\w-]+):\s*#([a-fA-F0-9]{6})",
                             (ROOT / "apps/web/styles/tokens.css").read_text()))

    def luminance(color):
        channels = [int(color[index:index + 2], 16) / 255 for index in (0, 2, 4)]
        linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
                  for value in channels]
        return sum(channel * weight for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

    for foreground, background, minimum in (
        ("foreground", "background", 4.5), ("muted-foreground", "background", 4.5),
        ("primary-foreground", "primary", 4.5), ("accent-foreground", "accent", 4.5),
        ("destructive-foreground", "destructive", 4.5), ("input", "background", 3),
        ("ring", "background", 3),
    ):
        low, high = sorted(luminance(tokens[key]) for key in (foreground, background))
        assert (high + 0.05) / (low + 0.05) >= minimum, (foreground, background)


def runner_limits():
    cgroup = Path("/sys/fs/cgroup")
    quota, period = (cgroup / "cpu.max").read_text().split()
    assert int(quota) * 100 == int(period) * 15
    assert int((cgroup / "memory.max").read_text()) == 512 * 1024 * 1024


def schema():
    assert sql("SELECT count(*) FROM credevia.schema_versions WHERE version = 1;") == "1"
    assert sql("""
        SELECT has_table_privilege('credevia_read', 'credevia.institutions', 'SELECT')
           AND NOT has_table_privilege('credevia_read', 'credevia.institutions', 'INSERT')
           AND NOT has_table_privilege('credevia_read', 'credevia.test_usage', 'SELECT');
    """) == "t"


def allowance():
    from concurrent.futures import ThreadPoolExecutor

    run = os.environ["VERIFY_RUN_ID"] + "-synthetic"
    try:
        with ThreadPoolExecutor(max_workers=5) as executor:
            requests = [executor.submit(reserve, run, f"budget-{index}", 2_000_001, "ci_cd")
                        for index in range(5)]
            assert sum(request.result() for request in requests) == 1
        assert not reserve(run, "too-large", 12_000_001)
        assert reserve(run, "exact", 12_000_000)
        assert not reserve(run, "exact", 12_000_000)
        assert not reserve(run, "under-reconciliation", 1)
        assert sql("""
            UPDATE credevia.test_usage SET confirmed_microusd = 11999999, status = 'passed'
            WHERE run_id = :'run' AND case_id = 'exact' RETURNING 1;
        """, run=run) == "1"
        assert reserve(run, "remaining", 1)
    finally:
        sql("DELETE FROM credevia.test_usage WHERE run_id = :'run';", run=run)


def main():
    mode = sys.argv[1]
    if mode == "migrate":
        sql((ROOT / "apps/api/migrations/001_foundation.sql").read_text())
    elif mode == "core":
        check("schema-grants", schema)
        check("test-allowances", allowance)
        fixtures()
        check("design-token-contrast", token_contrast)
        check("runner-resource-limits", runner_limits)
        print("verify memory_peak=" + Path("/sys/fs/cgroup/memory.peak").read_text().strip(), flush=True)
    elif mode == "persistence":
        def verify():
            assert sql("SELECT 1 FROM credevia.test_usage WHERE run_id = :'run' "
                       "AND case_id = 'schema-grants' AND status = 'passed';",
                       run=os.environ["VERIFY_RUN_ID"]) == "1"
        check("postgres-persistence", verify)
    elif mode == "reserve-offline":
        assert reserve(os.environ["VERIFY_RUN_ID"], sys.argv[2], 0)
    elif mode == "record-offline":
        record(os.environ["VERIFY_RUN_ID"], sys.argv[2], int(sys.argv[3]), sys.argv[4])
    else:
        raise SystemExit("unknown verification mode")


if __name__ == "__main__":
    main()
