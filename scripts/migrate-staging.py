"""Replay schema migrations on the isolated staging database over verified TLS."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "credevia_staging"
OWNER = "credevia_staging_migrator"


def run_psql(env, *args):
    # Connection settings and credentials are absent from argv.
    subprocess.run(["psql", "-Xq", "-v", "ON_ERROR_STOP=1", *args], env=env,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=45)


def main():
    try:
        url = urlsplit(os.environ["MIGRATION_DATABASE_URL"])
        ca = os.environ["DATABASE_CA_PEM"]
        if (url.scheme not in ("postgres", "postgresql") or not url.hostname
                or url.path != f"/{DATABASE}" or url.username != OWNER or not url.password
                or url.query not in ("", "sslmode=verify-full") or url.fragment or not ca.strip()):
            raise ValueError
        with TemporaryDirectory() as directory:
            cert = Path(directory) / "aiven.pem"
            cert.write_text(ca, encoding="utf-8")
            env = {"PATH": os.environ["PATH"], "PGHOST": url.hostname, "PGPORT": str(url.port or 5432),
                   "PGDATABASE": DATABASE, "PGUSER": OWNER, "PGPASSWORD": unquote(url.password),
                   "PGSSLMODE": "verify-full", "PGSSLROOTCERT": str(cert), "PGCONNECT_TIMEOUT": "5",
                   "PGOPTIONS": "-c statement_timeout=15000 -c lock_timeout=3000"}
            run_psql(env, "-c", "DO $$ BEGIN IF current_database() <> 'credevia_staging' OR "
                      "current_user <> 'credevia_staging_migrator' OR pg_is_in_recovery() OR "
                      "current_setting('transaction_read_only') <> 'off' OR "
                      "EXISTS (SELECT FROM pg_roles WHERE rolname=current_user AND rolsuper) "
                      "THEN RAISE EXCEPTION 'Unsafe staging connection'; END IF; END $$")
            files = sorted((ROOT / "apps/api/migrations").glob("*.sql"))
            for _ in range(2):
                for sql in files:
                    run_psql(env, "-f", str(sql))
            run_psql(env, "-f", str(ROOT / "scripts/staging-fixtures.sql"))
    except (KeyError, ValueError, OSError, subprocess.SubprocessError):
        raise SystemExit("Staging migration failed. Check the restricted role, TLS access, and isolated database.")
    print("Staging migrations, replay, role checks, and synthetic seed passed")


if __name__ == "__main__":
    main()
