import asyncio
from types import SimpleNamespace
from django.test import TestCase
from .sse import SSEManager


class StreamTests(TestCase):
    def test_anonymous_denied(self):
        self.assertEqual(self.client.get("/events/stream/").status_code, 403)

    async def test_targeting_and_cleanup(self):
        bus = SSEManager()
        streams = [bus.stream(SimpleNamespace(pk=i, role="Donor")) for i in range(2)]
        for stream in streams:
            await anext(stream)
        bus.notify(1)
        await asyncio.sleep(0)
        self.assertEqual([e.is_set() for e in bus.clients], [False, True])
        self.assertEqual(await anext(streams[1]), "data: refresh\n\n")
        for stream in streams:
            await stream.aclose()
        self.assertFalse(bus.clients)
