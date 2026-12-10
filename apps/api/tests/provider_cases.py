"""Exercise the four-institution pilot through leased jobs and the HTTP API."""
import asyncio
import json
import os
import secrets
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

import httpx
from psycopg import AsyncConnection

from app.main import create_app
from app.domain import Stage
from app.providers import CONTENTS_URL, RESPONSES_URL, SEARCH_URL, Page, Providers, ProviderUnavailable, Target, canonical_url
from app.settings import ProviderSettings, Settings


def observe(identifier, plan):
    sources = {row["id"]: row["url"] for row in plan["evidence"]}
    return {"id": identifier, "outcome": plan["outcome"], "action": plan["primaryAction"]["kind"],
            "action_url": plan["primaryAction"]["url"],
            "document": (plan["document"] or {}).get("officialName"), "evidence_urls": sorted(set(sources.values())),
            "conditions": [{"text": item["text"], "sources": [sources[ref] for ref in item["evidenceIds"] if ref in sources]}
                           for item in plan["materialConditions"]]}


async def main():
    settings = Settings.load()
    live = os.getenv("VERIFY_STAGE_PROVIDERS") == "1"
    case_calls = []
    origin = settings.origins[0]
    async with await AsyncConnection.connect(settings.database_url) as conn:
        rows = await (await conn.execute("""
            SELECT r.canonical_url,r.anchor,r.predicates,r.role,r.stage,i.display_name
            FROM credevia.policy_reviews r JOIN credevia.institutions i ON i.id=r.institution_id WHERE r.active
        """)).fetchall()
    assert len(rows) == 7
    dispatch_map = {(name, role, stage): url for url, _, _, role, stage, name in rows}
    by_url = {}
    for url, anchor, predicates, *_ in rows:
        by_url.setdefault(url, {})[anchor] = {"kind": predicates["kind"], "meaning": predicates["meaning"],
                                             "passage": anchor}

    def fake(request):
        endpoint = str(request.url)
        data = json.loads(request.content)
        private = {"TEST_PASSWORD", "private-canary", "qualification_level", "academic_status", "userIdentifier"}
        assert all(word not in request.content.decode() for word in private)
        if endpoint == SEARCH_URL:
            query = data["query"]
            name = next(name for name, _, _ in dispatch_map if query.startswith(name))
            url = next(url for key, url in dispatch_map.items() if key[0] == name
                       and canonical_url(url).removeprefix("https://") in data["includeDomains"])
            return payload({"results": [{"url": url}, {"url": "https://unreviewed.invalid/"}],
                            "costDollars": {"total": 0.004}})
        if endpoint == CONTENTS_URL:
            url, = data["urls"]
            assert data["maxAgeHours"] == 0 and url in by_url
            return payload({"statuses": [{"id": url, "status": "success", "source": "crawled"}],
                            "results": [{"url": url, "text": "\n".join(by_url[url])}], "costDollars": {"total": 0.001}})
        assert endpoint == RESPONSES_URL
        assert data["model"] == "gpt-6-luna" and data["service_tier"] == "fast" and data["store"] is False
        request_input = json.loads(data["input"])
        public_text = request_input["public_policy"]
        rules = [rule for mapping in by_url.values() for anchor, rule in mapping.items() if anchor in public_text]
        rules = list({rule["passage"]: rule for rule in rules}.values())
        assert set(request_input["review_anchors"]) == {rule["passage"] for rule in rules}
        return payload({"status": "completed", "service_tier": "fast", "usage": {"input_tokens": 200, "output_tokens": 60},
                        "output": [{"type": "message", "content": [{"type": "output_text",
                            "text": json.dumps({"rules": rules})}]}]})

    def payload(body):
        return httpx.Response(200, stream=httpx.ByteStream(json.dumps(body).encode()))

    class CountingTransport(httpx.AsyncBaseTransport):
        def __init__(self, transport):
            self.transport = transport
            self.statuses = Counter()

        async def handle_async_request(self, request):
            label = {SEARCH_URL: "exa_search", CONTENTS_URL: "exa_contents", RESPONSES_URL: "openai"}.get(str(request.url))
            assert label is not None, "Unexpected provider endpoint"
            case_calls.append(label)
            try:
                response = await self.transport.handle_async_request(request)
            except httpx.RequestError:
                self.statuses[f"{label}:transport_error"] += 1
                raise
            self.statuses[f"{label}:{response.status_code}"] += 1
            return response

        async def aclose(self):
            print(json.dumps({"provider_http_status": self.statuses}, sort_keys=True), flush=True)
            await self.transport.aclose()

    if not live:
        url = "https://www.ox.ac.uk/students/graduation/certificates"
        target = Target("University of Oxford", "issuer", Stage.APPLICATION, url, "en")
        for bad in ("https://127.0.0.1/", "https://www.ox.ac.uk@other.invalid/", "https://www.ox.ac.uk/%2f",
                    "https://www.ox.ac.uk/students/../private", "https://www.ox.ac.uk/?secret=value"):
            assert canonical_url(bad) is None

        async def direct(_kind, _maximum, _tokens, send):
            return await send()

        for fault in ("off-domain", "redirect", "cached", "quota", "oversize", "malformed"):
            def fail(request):
                if fault == "quota":
                    return httpx.Response(429)
                if fault == "oversize":
                    return httpx.Response(200, stream=httpx.ByteStream(b"x" * 145000))
                if fault == "malformed":
                    return httpx.Response(200, stream=httpx.ByteStream(b"{"))
                if request.url.path == "/search":
                    return payload({"results": [{"url": url if fault != "off-domain" else "https://unreviewed.invalid/"}]})
                assert fault != "off-domain"
                return payload({"results": [{"url": "https://other.invalid/" if fault == "redirect" else url,
                                             "text": "Official degree information"}],
                                "statuses": [{"id": url, "status": "success",
                                              "source": "cached" if fault == "cached" else "crawled"}]})

            async with httpx.AsyncClient(transport=httpx.MockTransport(fail)) as rejected:
                try:
                    result = await Providers(rejected, "synthetic", "synthetic", "gpt-6-luna").discover(target, direct)
                except ProviderUnavailable:
                    assert fault in {"quota", "oversize", "malformed"}
                else:
                    assert result is None and fault not in {"quota", "oversize", "malformed"}

        def hallucinated_quote(_request):
            return payload({"status": "completed", "output": [{"type": "message", "content": [{
                "type": "output_text", "text": json.dumps({"rules": [{
                    "kind": "issue", "meaning": "COMPLETION", "passage": "An invented source quotation",
                }]})}]}]})

        async with httpx.AsyncClient(transport=httpx.MockTransport(hallucinated_quote)) as rejected:
            page = Page(url, "Official degree instructions with no matching quotation", datetime.now(timezone.utc))
            extracted = await Providers(rejected, "synthetic", "synthetic", "gpt-6-luna").extract(target, page, direct)
            assert extracted == ()
        settings = replace(settings, providers=ProviderSettings("synthetic-exa", "synthetic-openai", "gpt-6-luna",
                                                                500_000, 30, 120_000))
    assert settings.providers is not None
    transport = CountingTransport(httpx.AsyncHTTPTransport(trust_env=False) if live else httpx.MockTransport(fake))
    app = create_app(settings, provider_transport=transport)
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url=origin, headers={"Origin": origin},
    ) as client:
        async def call(method, path, *, body=None, token=None, key=None, status=200):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            if key:
                headers["Idempotency-Key"] = key
            response = await client.request(method, path, json=body, headers=headers)
            assert response.status_code == status, (path.split("/")[2], response.status_code, status)
            return response.json() if response.content else None

        async def login():
            logged = await call("POST", "/v1/auth/login", body={"username": "testuser", "password": os.environ["TEST_PASSWORD"]})
            return logged["token"]

        first, second = await login(), await login()
        institutions = {}
        for query, name in (("Oxford University", "University of Oxford"), ("Cambridge University", "University of Cambridge"),
                            ("ETH Zürich", "ETH Zurich"), ("Universiteit Twente", "University of Twente")):
            response = await client.get("/v1/institutions", params={"q": query})
            record, = response.json()
            assert record["display_name"] == name
            institutions[name] = record["id"]

        async def complete(job, token):
            for _ in range(425):
                result = await call("GET", "/v1/jobs/" + job["job_id"], token=token)
                if result["state"] not in ("QUEUED", "RUNNING"):
                    assert result["state"] == "COMPLETED", result["state"]
                    return result["plan"]
                await asyncio.sleep(0.1)
            raise AssertionError("Job did not reach a terminal state")

        async def begin(issuer, recipient, stage, academic, token, qualification=None, key=None):
            job = {"source_institution_id": institutions[issuer], "destination_institution_id": institutions[recipient],
                   "stage": stage, "academic_status": academic}
            if qualification is not None:
                job["qualification_level"] = qualification
            return await call("POST", "/v1/jobs", body=job, key=key or str(uuid4()), token=token, status=202)

        oxford, eth, twente, cambridge = "University of Oxford", "ETH Zurich", "University of Twente", "University of Cambridge"
        cold = await begin(oxford, eth, "APPLICATION", "COMPLETION_CONFIRMED", first, key="private-canary-" + str(uuid4()))
        plan = await complete(cold, first)
        assert plan["clarification"] == "BACHELOR_DEGREE" and plan["outcome"] == "ASK_ADMISSIONS", (
            plan["outcome"], plan["clarification"], sorted({item["url"] for item in plan["evidence"]}),
        )
        assert len(case_calls) == 6
        root = "/v1/jobs/" + cold["job_id"]
        key, answers = str(uuid4()), {"qualification_level": "BACHELOR"}
        await call("POST", root + "/continue", body=answers, key=key, token=second, status=404)
        child = await call("POST", root + "/continue", body=answers, key=key, token=first, status=202)
        replayed = await call("POST", root + "/continue", body=answers, key=key, token=first, status=202)
        assert replayed["job_id"] == child["job_id"]
        await call("POST", root + "/continue", body=answers, key=str(uuid4()), token=first, status=409)
        plan = await complete(child, first)
        assert plan["outcome"] == "ROUTE_WITH_REQUIREMENTS"
        assert len(plan["materialConditions"]) == 2
        assert {item["institution"] for item in plan["evidence"]} == {oxford, eth}
        assert all(item["evidenceIds"] for item in plan["materialConditions"])
        observations = [observe("oxford-eth-application", plan)]
        warm = await begin(oxford, eth, "APPLICATION", "COMPLETION_CONFIRMED", first, "BACHELOR")
        assert (await complete(warm, first))["outcome"] == "ROUTE_WITH_REQUIREMENTS"
        assert len(case_calls) == 6

        share_key = secrets.token_urlsafe(32)
        await call("POST", root + "/share", token=first, key=str(uuid4()), status=200,
                   body={"view_token": share_key, "management_token": secrets.token_urlsafe(32)})
        shared = await call("GET", "/v1/plans/" + share_key)
        assert "clarification" not in shared and "academicStatus" not in shared["context"]
        await call("DELETE", "/v1/jobs/" + child["job_id"], token=first, status=204)
        await call("GET", root, token=first, status=404)
        await call("GET", "/v1/plans/" + share_key, status=404)

        scenarios = [
            ("oxford-twente-final", oxford, twente, "FINAL_DOCUMENTS", "COMPLETION_CONFIRMED", "WAIT_FOR_AWARD", first),
            ("oxford-twente-application", oxford, twente, "APPLICATION", "COMPLETION_CONFIRMED", "ASK_ADMISSIONS", first),
            ("cambridge-eth-application", cambridge, eth, "APPLICATION", "COMPLETION_CONFIRMED", "ASK_ADMISSIONS", second),
            ("oxford-eth-final", oxford, eth, "FINAL_DOCUMENTS", "COMPLETION_CONFIRMED", "ASK_ADMISSIONS", second),
            ("oxford-eth-studying", oxford, eth, "APPLICATION", "STUDYING", "ASK_ADMISSIONS", second),
        ]
        for identifier, issuer, recipient, stage, status, outcome, session in scenarios:
            current = await begin(issuer, recipient, stage, status, session, "BACHELOR")
            plan = await complete(current, session)
            assert plan["outcome"] == outcome, (issuer, recipient, stage, plan["outcome"])
            observations.append(observe(identifier, plan))
            if outcome == "WAIT_FOR_AWARD":
                assert plan["primaryAction"]["url"].startswith("https://www.utwente.nl/")
        assert len(case_calls) == 15, len(case_calls)
        assert transport.statuses == {"exa_search:200": 5, "exa_contents:200": 5, "openai:200": 5}
    print("Six public-policy cases, cold and warm resolution, clarification ownership and deletion passed")
    print(json.dumps({"policy_evaluation": observations}, ensure_ascii=False))


asyncio.run(main())
