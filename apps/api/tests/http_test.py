import concurrent.futures
import json
import os
import re
import secrets
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

origin = os.getenv("TEST_ORIGIN", "http://localhost:3000")
password = os.environ["TEST_PASSWORD"]
base = os.getenv("TEST_API_ORIGIN", "http://127.0.0.1:8000")
if base != "http://127.0.0.1:8000":
    assert re.fullmatch(r"https://[A-Za-z0-9.-]+", base)
    assert re.fullmatch(r"https://[A-Za-z0-9.-]+", origin)


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


urlopen = build_opener(NoRedirects()).open


def call(path, *, data=None, token=None, key=None, status=200, request_origin=origin):
    headers = {"Origin": request_origin}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if key:
        headers["Idempotency-Key"] = key
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(base + path, headers=headers,
                      data=json.dumps(data).encode() if data is not None else None)
    try:
        response = urlopen(request, timeout=6)
    except HTTPError as exc:
        response = exc
    with response:
        raw = response.read()
        assert response.status == status, (response.status, status)
        assert response.headers["Cache-Control"] == "no-store"
        return json.loads(raw) if raw else None


login = {"username": "testuser", "password": password}
for marker in "xyz":
    call("/v1/auth/session", token=marker * 43, status=401)
call("/v1/auth/login", data=login, request_origin="https://wrong.invalid", status=403)
call("/v1/auth/login", data={"username": "testuser", "password": "incorrect"}, status=401)
first = call("/v1/auth/login", data=login)["token"]
second = call("/v1/auth/login", data=login)["token"]
assert first != second and len(first) == 43
assert "token" not in call("/v1/auth/session", token=first)
institutions = call("/v1/institutions?q=Synthetic")
assert len(institutions) == 2
identities = {row["display_name"]: row["id"] for row in institutions}
body = {"source_institution_id": identities["Synthetic Issuer"],
        "destination_institution_id": identities["Synthetic Destination"],
        "stage": "APPLICATION", "academic_status": "COMPLETION_CONFIRMED"}
key = str(uuid4())
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    results = list(executor.map(lambda _: call("/v1/jobs", data=body, token=first, key=key, status=202), range(3)))
assert len({item["job_id"] for item in results}) == 1
path = "/v1/jobs/" + results[0]["job_id"]
call("/v1/jobs", data={**body, "academic_status": "AWARDED"}, token=first, key=key, status=409)
call(path, token=second, status=404)
call(path + "/cancel", data={}, token=second, status=404)
first_stream = Request(base + path + "/events?after=0",
                       headers={"Authorization": f"Bearer {first}"})
with urlopen(first_stream, timeout=6) as response:
    assert response.readline().strip() == b"id: 1"
    assert response.readline().strip() == b"event: accepted"
for _ in range(60):
    view = call(path, token=first)
    if view["state"] not in ("QUEUED", "RUNNING"):
        break
    time.sleep(0.2)
assert view["state"] == "COMPLETED" and view["plan"]["outcome"] == "ROUTE_AVAILABLE", view
assert len(view["plan"]["evidence"]) == 2 and view["last_event_seq"] == 2
stream = Request(base + path + "/events?after=1",
                 headers={"Authorization": f"Bearer {first}"})
with urlopen(stream, timeout=6) as response:
    events = response.read().decode()
    assert response.headers["Cache-Control"] == "no-store"
    assert "event: completed" in events and "event: accepted" not in events, events
    assert "Completion letter" not in events
call(path + "/events?after=0", token=second, status=404)
call(path + "/export", token=second, status=404)
assert call(path + "/export", token=first)["request"]["academic_status"] == "COMPLETION_CONFIRMED"
view_token, management = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
share = {"view_token": view_token, "management_token": management}
share_key = str(uuid4())
assert call(path + "/share", data=share, token=first, key=share_key) == call(
    path + "/share", data=share, token=first, key=share_key)
public_path = "/v1/plans/" + view_token
assert "academicStatus" not in call(public_path)["context"]
call("/v1/auth/logout", data={}, token=first, status=204)
call("/v1/auth/logout", data={}, token=first, status=204)
call(path, token=first, status=401)
print("Authenticated HTTP job, concurrent retry, ownership, CORS and logout passed")

assert call(public_path)["outcome"] == "ROUTE_AVAILABLE"
for candidate, expected in ((view_token, 404), (management, 204)):
    request = Request(base + public_path, method="DELETE",
                      headers={"Authorization": f"Bearer {candidate}", "Origin": origin})
    try:
        response = urlopen(request, timeout=6)
    except HTTPError as exc:
        response = exc
    with response:
        assert response.status == expected
call(public_path, status=404)
print("SSE replay, export, share idempotency, logout survival and independent revocation passed")

pilot = os.getenv("TEST_PUBLIC_POLICY_PILOT", "disabled")
if pilot != "disabled":
    oxford, = call("/v1/institutions?q=University%20of%20Oxford")
    twente, = call("/v1/institutions?q=University%20of%20Twente")
    assert (oxford["display_name"], twente["display_name"]) == ("University of Oxford", "University of Twente")
    cases = (
        ("APPLICATION", "ASK_ADMISSIONS", "www.ox.ac.uk"),
        ("FINAL_DOCUMENTS", "WAIT_FOR_AWARD" if pilot == "fresh" else "ASK_ADMISSIONS", "www.utwente.nl"),
    )
    for stage, outcome, source_host in cases:
        request = {**body, "source_institution_id": oxford["id"], "destination_institution_id": twente["id"],
                   "stage": stage}
        job = call("/v1/jobs", data=request, token=second, key=str(uuid4()), status=202)
        for _ in range(60):
            view = call("/v1/jobs/" + job["job_id"], token=second)
            if view["state"] not in ("QUEUED", "RUNNING"):
                break
            time.sleep(0.2)
        assert view["state"] == "COMPLETED"
        assert view["plan"]["outcome"] == outcome
        evidence_origins = [item["url"].split("/")[2] for item in view["plan"]["evidence"]]
        assert evidence_origins == ([source_host] if pilot == "fresh" else [])
    call("/v1/auth/logout", data={}, token=second, status=204)
    print(f"Oxford–Twente public-policy pilot passed with {pilot} evidence")
