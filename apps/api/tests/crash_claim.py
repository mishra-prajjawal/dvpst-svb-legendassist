"""Commit the same lease acquisition as the worker, then exit abruptly."""
import os

from psycopg import connect

with connect(os.environ["DATABASE_URL"]) as connection:
    job = connection.execute("SELECT id FROM credevia.claim_job()").fetchone()
    assert job is not None and str(job[0]) == "00000000-0000-0000-0000-000000000092"
os._exit(97)
