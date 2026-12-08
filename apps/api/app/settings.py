"""Read explicitly supplied server configuration."""
import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict


@dataclass(frozen=True)
class Settings:
    database_url: str = field(repr=False)
    ca_pem: str | None = field(default=None, repr=False)
    password_hash: str | None = field(default=None, repr=False)
    origins: tuple[str, ...] = ()
    mode: str = "hosted"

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
        return cls(database_url, ca_pem, os.getenv("DEMO_PASSWORD_HASH") or None, origins, mode)
