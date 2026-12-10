"""Observe held-out inputs against the reviewed corpus in disposable Compose."""
import asyncio
import json
import os
import sys

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from pydantic import ValidationError

from app.domain import JobInput
from app.worker import plan_from_rows, read_institutions, read_rules


async def main() -> None:
    cases = json.load(sys.stdin)["cases"]
    observations = []
    profiles = set()
    async with AsyncConnectionPool(os.environ["DATABASE_URL"], kwargs={"row_factory": dict_row},
                                   min_size=1, max_size=1, open=False) as pool:
        async with pool.connection() as conn:
            identity = await (await conn.execute("SELECT current_database() AS name")).fetchone()
            if identity["name"] != "policy_eval":
                raise SystemExit("Use the isolated policy evaluation database.")
        for case in cases:
            case_id = case["id"]
            try:
                request = JobInput.model_validate(case["input_profile"])
                key = request.model_dump_json()
                if key in profiles:
                    raise SystemExit(f"Duplicate normalized evaluation profile for {case_id}.")
                profiles.add(key)
                names = await read_institutions(pool, request)
                source = names.get(request.source_institution_id)
                destination = names.get(request.destination_institution_id)
                if source is None or destination is None:
                    raise SystemExit(f"Evaluation case {case_id} references an unavailable institution.")
                rows = await read_rules(pool, request)
                plan = plan_from_rows(request, source, destination, rows)
            except ValidationError:
                raise SystemExit(f"Invalid input or evidence for case {case_id}.") from None
            sources = {row.id: row.url for row in plan.evidence}
            observations.append({
                "id": case_id, "outcome": plan.outcome, "action": plan.primaryAction.kind,
                "action_url": plan.primaryAction.url, "document": plan.document.officialName if plan.document else None,
                "evidence_urls": sorted(set(sources.values())),
                "conditions": [{"text": item.text, "sources": [sources[ref] for ref in item.evidenceIds]}
                               for item in plan.materialConditions],
            })
    print(json.dumps({"policy_evaluation": observations}, ensure_ascii=False))


asyncio.run(main())
