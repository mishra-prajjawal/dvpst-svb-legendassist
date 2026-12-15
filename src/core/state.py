"""Scope database selection to the current request across sync and async Django."""

from contextvars import ContextVar
from functools import wraps
from django.db import transaction

database = ContextVar("foodconnect_database", default="default")


class StateRouter:
    def db_for_read(self, model, **hints):
        return database.get()

    db_for_write = db_for_read


def atomic_action(fn):
    @wraps(fn)
    def run(*args, **kwargs):
        with transaction.atomic(using=database.get()):
            return fn(*args, **kwargs)

    return run
