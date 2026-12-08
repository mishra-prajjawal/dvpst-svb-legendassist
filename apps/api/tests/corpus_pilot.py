"""Check corpus resumption and budget isolation with a provider test double."""
import asyncio
import json

import httpx
from psycopg import AsyncConnection
from psycopg.rows import dict_row

from app.corpus import discover, query


async def main():
    requests = []

    def transport(request):
        body = json.loads(request.content)
        assert request.headers["authorization"] == "Bearer synthetic-exa"
        assert str(request.url) == "https://api.exa.ai/search"
        assert body["type"] == "lite" and body["numResults"] == 5
        hosts = body["includeDomains"]
        assert 1 <= len(hosts) <= 5
        host = hosts[0]
        requests.append(body["query"])
        if len(requests) == 2:
            return httpx.Response(503)
        domain = f"https://{host}/admissions"
        values = {"results": [{"url": domain}, {"url": domain + "/"}, {"url": "https://unreviewed.invalid/"}],
                  "costDollars": {"total": 0.004}}
        return httpx.Response(200, stream=httpx.ByteStream(json.dumps(values).encode()))

    async with await AsyncConnection.connect("", autocommit=True, row_factory=dict_row) as conn:
        access, = await query(conn, """
            SELECT has_table_privilege(current_user,'credevia.plans','SELECT') AS private_data,
                   has_table_privilege(current_user,'credevia.provider_reservations','INSERT') AS direct_ledger
        """)
        assert not access["private_data"] and not access["direct_ledger"]
        async with httpx.AsyncClient(transport=httpx.MockTransport(transport)) as client:
            assert (await discover(conn, client, "synthetic-exa", 1, 66))["requests_dispatched"] == 0
            assert (await discover(conn, client, "synthetic-exa", 4000, 66))["requests_dispatched"] == 1
            assert (await discover(conn, client, "synthetic-exa", 8000, 66))["requests_dispatched"] == 1
            assert (await discover(conn, client, "synthetic-exa", 8000, 66))["requests_dispatched"] == 0
        assert len(requests) == 2
        rows = await query(conn, """SELECT status,candidates FROM credevia.corpus_discovery
                                   WHERE status<>'planned' ORDER BY status""")
        assert [row["status"] for row in rows] == ["complete", "uncertain"]
        assert len(rows[0]["candidates"]) == 1 and rows[1]["candidates"] is None
        coverage, = await query(conn, "SELECT count(*) AS tasks,count(DISTINCT institution_id) AS institutions "
                                       "FROM credevia.corpus_discovery")
        assert coverage == {"tasks": 66, "institutions": 25}
    print("Corpus pilot verified 25 identities, 66 tasks, restricted access and resumable spend limits")


asyncio.run(main())
