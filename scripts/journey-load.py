"""Bounded local-only mixed workload; uses normal credentials and admission rules."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import md5
import json
import os
from statistics import quantiles
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4
from math import ceil


def call(path, *, token=None, body=None, key=None, profile=None):
    headers = {"Origin": "http://localhost:13000"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if key:
        headers["Idempotency-Key"] = key
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = Request("http://localhost:18000" + path, headers=headers,
                  data=json.dumps(body).encode() if body is not None else None)
    with urlopen(req, timeout=5) as response:
        if profile is not None:
            for item in response.headers.get("Server-Timing", "").split(", "):
                name, separator, value = item.partition(";dur=")
                if separator:
                    profile[name] = float(value)
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qualification", action="store_true")
    parser.add_argument("--sustained", action="store_true", help="Use 15 minutes of normal qualification traffic")
    parser.add_argument("--requests", type=int, default=50)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--write-percent", type=int, choices=(10, 30), default=10)
    args = parser.parse_args()
    if args.qualification:
        qualification(sustained=args.sustained)
        return
    if args.sustained:
        parser.error("--sustained requires --qualification")
    if not 1 <= args.requests <= 2000 or not 1 <= args.workers <= 50:
        parser.error("request or concurrency limit exceeded")
    auth = call("/v1/auth/login", body={"username": "testuser", "password": os.environ["TEST_DEMO_PASSWORD"]})
    institutions = {row["display_name"]: row["id"] for row in call("/v1/institutions?q=Synthetic")}
    body = {"source_institution_id": institutions["Synthetic Issuer"],
            "destination_institution_id": institutions["Synthetic Destination"],
            "stage": "APPLICATION", "academic_status": "COMPLETION_CONFIRMED"}
    token = auth["token"]
    initial = call("/v1/jobs", token=token, body=body, key=str(uuid4()))
    job = f'/v1/jobs/{initial["job_id"]}'

    def measure(number):
        write = number % 10 < args.write_percent // 10
        operation = "job-create" if write else "job-read"
        started = time.monotonic()
        try:
            if write:
                call("/v1/jobs", token=token, body=body, key=str(uuid4()))
            else:
                call(job, token=token)
            return operation, "accepted", (time.monotonic() - started) * 1000
        except HTTPError as error:
            return operation, str(error.code), 0
        except (URLError, TimeoutError):
            return operation, "transport-error", 0

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        results = list(executor.map(measure, range(args.requests)))
    totals = Counter(f"{operation}:{status}" for operation, status, _ in results)
    latency = {}
    for operation in ("job-create", "job-read"):
        accepted = [ms for name, status, ms in results if name == operation and status == "accepted"]
        if len(accepted) > 1:
            percentiles = quantiles(accepted, n=100, method="inclusive")
            latency[operation] = {name: round(ms, 2) for name, ms in
                                  zip(("p50", "p95", "p99", "max"), [percentiles[49], percentiles[94],
                                          percentiles[98], max(accepted)])}
    print(json.dumps({"wall_seconds": round(time.monotonic() - started, 2),
                      "concurrent_workers": args.workers, "write_percent": args.write_percent,
                      "counts": totals, "accepted_latency_ms": latency}))



def qualification(*, sustained=False):
    body = {"schema_version": 1, "stage": "APPLICATION", "academic_status": "COMPLETION_CONFIRMED",
            "source_institution_id": "00000000-0000-0000-0000-000000000001",
            "destination_institution_id": "00000000-0000-0000-0000-000000000002"}

    def measure(number, writes, rate, burst):
        user = number % 1000 + 1
        token = str(user).rjust(43, "b")
        job = "/v1/jobs/" + str(UUID(bytes=md5(f"benchmark job {user}".encode(), usedforsecurity=False).digest()))
        operation = "read"
        key = None
        if number % 10 < writes:
            operation = "fresh" if burst or number % (40 * rate) == 0 else "replay"
            key = str(uuid4()) if operation == "fresh" else f"benchmark-replay-{user}"
        started = time.monotonic()
        profile = {}
        try:
            call("/v1/jobs" if key else job, token=token, body=body if key else None, key=key,
                 profile=profile)
            status = "ok"
        except HTTPError as error:
            status = str(error.code)
        except (URLError, TimeoutError):
            status = "transport-error"
        return operation, status, (time.monotonic() - started) * 1000, profile

    failed = False
    normal_seconds = 450 if sustained else 120
    for phase, duration, rate, writes in [("warmup", 20, 5, 0), ("normal-90-10", normal_seconds, 10, 1),
                                          ("normal-70-30", normal_seconds, 10, 3), ("overload", 10, 40, 3)]:
        results = []
        pending = set()
        started = time.monotonic()
        peak = 0
        burst = phase == "overload"
        batch = 20 if sustained and burst else 1
        with ThreadPoolExecutor(max_workers=24) as executor:
            for number in range(duration * rate):
                offset = (number // batch * batch) / rate
                time.sleep(max(0, started + offset - time.monotonic()))
                done = {item for item in pending if item.done()}
                results.extend(item.result() for item in done)
                pending.difference_update(done)
                if len(pending) >= 24:
                    results.append(("scheduler", "overload", 0, {}))
                    continue
                pending.add(executor.submit(measure, number, writes, rate, burst))
                peak = max(peak, len(pending))
            results.extend(item.result() for item in pending)
        counts = Counter(f"{operation}:{status}" for operation, status, _, _ in results)
        latency = {}
        for operation in ("read", "replay", "fresh", "all"):
            samples = sorted(ms for kind, status, ms, _ in results
                             if status == "ok" and operation in (kind, "all"))
            if samples:
                latency[operation] = {f"p{p}": round(samples[ceil(len(samples) * p / 100) - 1], 2)
                                      for p in (50, 95, 99, 100)}
        stages = {}
        for _, _, _, stages_ms in results:
            for stage, ms in stages_ms.items():
                stages.setdefault(stage, []).append(ms)
        print(json.dumps({"phase": phase, "configured_sessions": 1000,
                          "offered_rps": rate, "peak_in_flight": peak,
                          "submission_batch_size": batch,
                          "wall_seconds": round(time.monotonic() - started, 2),
                          "counts": counts, "milliseconds": latency,
                          "stage_p99_ms": {stage: round(sorted(values)[ceil(len(values) * 0.99) - 1], 3)
                                           for stage, values in stages.items()}}), flush=True)
        if phase.startswith("normal"):
            failed |= any(not key.endswith(":ok") for key in counts) or not latency.get("all")
            failed |= any(item["p99"] > 13 for item in latency.values())
    if failed:
        raise SystemExit("Normal API workload missed its acceptance gate")


if __name__ == "__main__":
    main()
