"""Send only fixed operational errors through an optional isolated SDK client."""
import logging
import os
import re
import time
from urllib.parse import urlsplit

LOG = logging.getLogger(__name__)
CODES = {
    "unexpected_api_failure": ("api", "error"),
    "worker_unavailable": ("worker", "error"),
    "invalid_reviewed_evidence": ("worker", "warning"),
}


class Reporter:
    def __init__(self, client=None):
        self.client = client
        self.next_report: dict[str, float] = {}

    def report(self, code: str) -> None:
        if self.client is None or code not in CODES:
            return
        now = time.monotonic()
        if now < self.next_report.get(code, 0):
            return
        self.next_report[code] = now + 60
        try:
            self.client.capture_event({"message": code})
        except Exception:
            LOG.warning("Operational error reporting unavailable")

    def close(self) -> None:
        if self.client is not None:
            try:
                self.client.close(timeout=1)
            except Exception:
                LOG.warning("Operational error reporting shutdown failed")


def build_client(dsn, environment, release, transport=None):
    from sentry_sdk import Client

    def before_send(event, _hint):
        code = event.get("message")
        if not isinstance(code, str) or code not in CODES:
            return None
        component, severity = CODES[code]
        return {
            "event_id": event["event_id"],
            "timestamp": event["timestamp"],
            "platform": "python",
            "message": code,
            "level": severity,
            "fingerprint": [code],
            "tags": {"component": component},
            "environment": environment,
            "release": release,
        }

    return Client(
        dsn=dsn, environment=environment, release=release, transport=transport,
        before_send=before_send, default_integrations=False,
        auto_session_tracking=False, send_client_reports=False,
        before_send_log=lambda _log, _hint: None, before_send_metric=lambda _metric, _hint: None,
        traces_sample_rate=None, trace_propagation_targets=[],
        profile_session_sample_rate=0, max_breadcrumbs=0,
        data_collection={"user_info": False, "http_headers": [], "http_bodies": [],
                         "frame_context_lines": 0, "frame_local_variables": False},
        transport_queue_size=8, shutdown_timeout=1,
    )


def configure_reporter(mode: str) -> Reporter:
    if mode != "hosted" or os.getenv("SENTRY_ENABLED") != "true":
        return Reporter()
    dsn = os.getenv("SENTRY_DSN", "")
    environment = os.getenv("SENTRY_ENVIRONMENT", "")
    release = os.getenv("SENTRY_RELEASE", "")
    try:
        endpoint = urlsplit(dsn)
        if (
            endpoint.scheme == "https"
            and re.fullmatch(r"o\d+\.ingest(?:\.(?:us|de))?\.sentry\.io", endpoint.hostname or "")
            and endpoint.port in (443, None)
            and re.fullmatch(r"[a-fA-F0-9]{32}", endpoint.username or "")
            and endpoint.password is None and not endpoint.query and not endpoint.fragment
            and re.fullmatch(r"/\d+", endpoint.path)
            and environment in {"staging", "production"}
            and re.fullmatch(r"[a-f0-9]{40}", release)
        ):
            return Reporter(build_client(dsn, environment, release))
    except Exception:
        pass
    LOG.warning("Operational error reporting disabled due to configuration")
    return Reporter()
