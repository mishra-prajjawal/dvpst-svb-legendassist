from core.state import database
import asyncio
from threading import Lock


class SSEManager:
    """Coalesce notifications. Only an authorized dashboard GET returns data."""

    def __init__(self):
        self.clients = {}
        self.lock = Lock()

    async def stream(self, user):
        event = asyncio.Event()
        with self.lock:
            self.clients[event] = (
                asyncio.get_running_loop(),
                user.pk,
                user.role,
                getattr(getattr(user, "_state", None), "db", "default"),
            )
        try:
            yield "data: refresh\n\n"
            for _ in range(20):
                try:
                    await asyncio.wait_for(event.wait(), 15)
                    event.clear()
                    yield "data: refresh\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            with self.lock:
                self.clients.pop(event, None)

    def notify(self, account, feed=True):
        with self.lock:
            for event, (loop, pk, role, alias) in self.clients.items():
                if alias != database.get():
                    continue
                if pk == account or role == "Admin" or (feed and role == "NGO"):
                    if not loop.is_closed():
                        loop.call_soon_threadsafe(event.set)


sse_manager = SSEManager()
