"""Verify the opt-in timing header contains only fixed stage labels and numbers."""
import json
import os
import re
from urllib.request import Request, urlopen
from uuid import uuid4

BASE = "http://localhost:8000"
HEADERS = {"Origin": os.environ["TEST_ORIGIN"], "Content-Type": "application/json"}


def post(path, body, headers):
    with urlopen(Request(BASE + path, data=json.dumps(body).encode(), headers=headers), timeout=5) as response:
        return json.load(response)


auth = post("/v1/auth/login", {"username": "testuser", "password": os.environ["TEST_PASSWORD"]}, HEADERS)
headers = {**HEADERS, "Authorization": f"Bearer {auth['token']}", "Idempotency-Key": str(uuid4())}
job = post("/v1/jobs", {"source_institution_id": "00000000-0000-0000-0000-000000000001",
                        "destination_institution_id": "00000000-0000-0000-0000-000000000002",
                        "stage": "APPLICATION", "academic_status": "COMPLETION_CONFIRMED"}, headers)
with urlopen(Request(BASE + "/v1/jobs/" + job["job_id"], headers=headers), timeout=5) as response:
    data = response.headers["Server-Timing"].split(", ")
    assert all(re.fullmatch(r"[a-z]+;dur=[0-9.]+", item) for item in data)
    assert {item.split(";")[0] for item in data} == {"pool", "authorize", "query", "validate", "release", "response", "loop"}
    print("Local API timing header passed", ", ".join(data))
