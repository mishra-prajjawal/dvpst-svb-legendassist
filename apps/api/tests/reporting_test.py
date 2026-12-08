"""Assert the serialized envelope using the installed SDK and an offline transport."""
import io
import os

from sentry_sdk.transport import Transport

from app.reporting import Reporter, build_client, configure_reporter


class OfflineTransport(Transport):
    def __init__(self, options):
        super().__init__(options)
        self.payloads = []

    def capture_envelope(self, envelope):
        stream = io.BytesIO()
        envelope.serialize_into(stream)
        self.payloads.append(stream.getvalue())


canary = "PRIVATE_CANARY_KEY"
client = build_client("https://fixture@example.invalid/1", "staging", "a" * 40, OfflineTransport)
client.capture_event({"message": canary})
client.capture_event({"message": "worker_unavailable", "request": {"data": canary},
                      "extra": {"secret": canary}, "user": {"id": canary}})
reporter = Reporter(client)
reporter.report("unexpected_api_failure")
reporter.report("unexpected_api_failure")
payloads = client.transport.payloads
assert len(payloads) == 2, payloads
assert all(canary.encode() not in payload for payload in payloads)
assert b"worker_unavailable" in payloads[0] and b"unexpected_api_failure" in payloads[1]
os.environ["SENTRY_ENABLED"] = "true"
os.environ["SENTRY_DSN"] = "https://fixture@example.invalid/1"
assert configure_reporter("local").client is None
assert configure_reporter("hosted").client is None
reporter.close()
print("Sentry offline envelope allowlist and default-off controls passed")
