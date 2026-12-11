"""Verify both sides of a real application through the protected preview gateway."""
import json
import os
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


def call(path, *, token=None, body=None, key=None):
    headers = {"Origin": os.environ["VERIFY_WEB_ORIGIN"]}
    if token:
        headers["X-Credevia-Session"] = "Bearer " + token
    if key:
        headers["Idempotency-Key"] = key
    if body is not None:
        headers["Content-Type"] = "application/json"
    with urlopen(Request("http://127.0.0.1:8080/api/v1" + path, headers=headers,
                         data=json.dumps(body).encode() if body is not None else None), timeout=8) as response:
        return json.load(response) if response.status != 204 else None


def main():
    token = call("/auth/login", body={"username": "testuser", "password": os.environ["VERIFY_PREVIEW_PASSWORD"]})["token"]
    try:
        institutions = []
        names = ("Indian Institute of Technology Bombay", "Stanford University")
        for name in names:
            record, = call("/institutions?" + urlencode({"q": name}))
            if record["display_name"] != name:
                raise RuntimeError("Registry did not return the expected institution")
            institutions.append(record["id"])
        job = call("/jobs", token=token, key=str(uuid4()), body={
            "source_institution_id": institutions[0], "destination_institution_id": institutions[1],
            "stage": "APPLICATION", "academic_status": "STUDYING",
        })
        for _ in range(50):
            result = call("/jobs/" + job["job_id"], token=token)
            if result["state"] not in {"QUEUED", "RUNNING"}:
                plan = result["plan"] or {}
                action = plan.get("primaryAction") or {}
                print(json.dumps({
                    "state": result["state"], "outcome": plan.get("outcome"), "action": action.get("kind"),
                    "sources": sorted({source["url"] for source in plan.get("evidence", [])}),
                }), flush=True)
                if result["state"] != "COMPLETED" or not set(names).issubset(
                    source["institution"] for source in plan.get("evidence", [])
                ):
                    raise RuntimeError("Live application check did not return guidance from both institutions")
                return
            time.sleep(1)
        raise RuntimeError("Live application job did not finish within the preview check")
    finally:
        call("/auth/logout", token=token, body={})


if __name__ == "__main__":
    main()
