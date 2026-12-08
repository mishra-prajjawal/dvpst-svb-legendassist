"""Read explicitly supplied server configuration."""
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict


@dataclass(frozen=True)
class ProviderSettings:
    exa_key: str = field(repr=False)
    openai_key: str = field(repr=False)
    model: str
    limit_microusd: int
    rpm: int
    tpm: int

    @classmethod
    def load(cls, mode: str) -> "ProviderSettings | None":
        enabled = os.getenv("PROVIDER_LIVE_ENABLED", "0")
        if enabled == "0":
            return None
        if enabled != "1" or os.getenv("PROVIDER_PRICE_VERSION") != "2026-12-08":
            raise RuntimeError("Live providers require an approved price version")
        exa_key, openai_key = os.getenv("EXA_API_KEY", ""), os.getenv("OPENAI_API_KEY", "")
        model = os.getenv("OPENAI_MODEL", "")
        try:
            limit = int(os.getenv("PROVIDER_SPEND_LIMIT_MICROUSD", ""))
            rpm, tpm = int(os.getenv("OPENAI_STAGE_RPM", "")), int(os.getenv("OPENAI_STAGE_TPM", ""))
        except ValueError:
            raise RuntimeError("Live provider spend and rate limits required") from None
        ceiling = 500_000 if mode == "local" else 8_000_000
        if (not 1 <= limit <= ceiling or not 1 <= rpm <= 1_000_000 or not 1 <= tpm <= 100_000_000
                or model != "gpt-6-luna" or not exa_key or not openai_key
                or any(not key.isascii() or any(c.isspace() for c in key) for key in (exa_key, openai_key))):
            raise RuntimeError("Invalid live provider configuration")
        return cls(exa_key, openai_key, model, limit, rpm, tpm)


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)
    ca_pem: str | None = field(default=None, repr=False)
    password_hash: str | None = field(default=None, repr=False)
    origins: tuple[str, ...] = ()
    mode: str = "hosted"
    providers: ProviderSettings | None = field(default=None, repr=False)

    @classmethod
    def load(cls) -> "Settings":
        mode = os.getenv("CREDEVIA_MODE", "hosted")
        if mode not in {"local", "hosted"}:
            raise RuntimeError("Invalid CREDEVIA_MODE")
        database_url = os.getenv("DATABASE_URL", "")
        ca_pem = os.getenv("DATABASE_CA_PEM") or None
        try:
            options = conninfo_to_dict(database_url)
        except ProgrammingError:
            raise RuntimeError("Invalid database configuration") from None
        if mode == "hosted" and (not ca_pem or options.get("sslmode") != "verify-full"):
            raise RuntimeError("Hosted mode requires a verified PostgreSQL TLS configuration")
        origins = tuple(value.strip() for value in os.getenv("ALLOWED_ORIGINS", "").split(",") if value.strip())
        for origin in origins:
            parts = urlsplit(origin)
            schemes = {"http", "https"} if mode == "local" else {"https"}
            if (parts.scheme not in schemes or not parts.hostname or parts.username is not None
                    or origin != f"{parts.scheme}://{parts.netloc}"):
                raise RuntimeError("ALLOWED_ORIGINS requires exact origins")
        return cls(database_url, ca_pem, os.getenv("DEMO_PASSWORD_HASH") or None, origins, mode,
                   ProviderSettings.load(mode))
