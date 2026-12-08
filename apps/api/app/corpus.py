"""Run the approved, resumable public registry discovery pilot."""
import argparse
import asyncio
import json
import os
from urllib.parse import urlsplit

import httpx
from psycopg import AsyncConnection, Error
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

from .providers import PRICE_VERSION, SEARCH_URL, ProviderUnavailable, canonical_url, confirmed_cost, post_json


async def query(conn, sql, params=()):
    return await (await conn.execute(sql, params)).fetchall()


def candidates(response: dict, allowed: list[str]) -> list[str] | None:
    results = response.get("results")
    if not isinstance(results, list):
        return None
    urls = []
    for row in results[:5]:
        if not isinstance(row, dict) or not isinstance(row.get("url"), str):
            continue
        if (url := canonical_url(row["url"])) and urlsplit(url).hostname in allowed and url not in urls:
            urls.append(url)
    return urls


async def discover(conn, client: httpx.AsyncClient, key: str, cap: int, limit: int) -> dict:
    if not conn.autocommit:
        raise ValueError("Corpus discovery requires short autocommit database calls")
    work = await query(conn, """
        SELECT id,query,domain_hints FROM credevia.corpus_discovery
        WHERE status='planned' ORDER BY institution_id,role,language LIMIT %s
    """, (limit,))
    dispatched = 0
    for task in work:
        task_id = task["id"]
        reservation, = await query(conn, "SELECT credevia.reserve_corpus_search(%s,%s,%s) AS allowed",
                                   (task_id, cap, PRICE_VERSION))
        if not reservation["allowed"]:
            status, = await query(conn, "SELECT status FROM credevia.corpus_discovery WHERE id=%s", (task_id,))
            if status["status"] == "planned":
                break
            continue
        dispatched += 1
        try:
            result = await post_json(client, SEARCH_URL, key, {
                "query": task["query"], "numResults": 5, "type": "lite", "includeDomains": task["domain_hints"],
            })
            urls = candidates(result, task["domain_hints"])
            cost = confirmed_cost("exa_search", result)
        except ProviderUnavailable:
            urls, cost = None, None
        saved, = await query(conn, "SELECT credevia.finish_corpus_search(%s,%s,%s) AS saved", (task_id, urls, cost))
        if not saved["saved"]:
            raise RuntimeError("Corpus result could not be finalized")
        await asyncio.sleep(0.125)

    status = await query(conn, """
        SELECT role,language,status,count(*) AS tasks,
               count(*) FILTER (WHERE cardinality(candidates)>0) AS tasks_with_candidates
        FROM credevia.corpus_discovery GROUP BY role,language,status ORDER BY role,language,status
    """)
    return {"requests_dispatched": dispatched, "progress": status}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-microusd", type=int, required=True)
    parser.add_argument("--limit", type=int, default=66)
    args = parser.parse_args()
    if not 1 <= args.budget_microusd <= 500_000 or not 1 <= args.limit <= 66:
        parser.error("Corpus pilot limits the budget to $0.50 and dispatch to 66 tasks")
    try:
        dsn, key = os.environ["CORPUS_DATABASE_URL"], os.environ["EXA_INGEST_API_KEY"]
        if (os.getenv("CORPUS_PRICE_VERSION") != PRICE_VERSION or not key or not key.isascii()
                or any(char.isspace() for char in key)):
            raise ValueError
        options = conninfo_to_dict(dsn)
        if options.get("host") not in {"localhost", "127.0.0.1", "::1"} and options.get("sslmode") != "verify-full":
            raise ValueError
        async with await AsyncConnection.connect(dsn, row_factory=dict_row, autocommit=True, connect_timeout=3,
                                                 options="-c statement_timeout=3000 -c lock_timeout=1000") as conn:
            async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(12, connect=3)) as client:
                print(json.dumps(await discover(conn, client, key, args.budget_microusd, args.limit)), flush=True)
    except (KeyError, ValueError, Error, RuntimeError):
        raise SystemExit("Corpus discovery failed. Check the dedicated database role, Exa key and price version.") from None


if __name__ == "__main__":
    asyncio.run(main())
