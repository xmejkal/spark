"""Who is calling, and how the person's yes to the call came: what any module may ask, with no server. A server that proves a caller puts it here for the
request (`server/authenticator.py`); the command line, stdio and a test have none. Stdlib only."""

from __future__ import annotations  # `str | None` on Python 3.9

import contextlib
import contextvars
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Caller:
    """Value: who is calling, as the strategy proved it: `subject` ("owner" for the owner's bearer token), the OAuth `client` id or
    None, and the `scopes` the caller holds ("*" is every scope)."""

    subject: str
    client: str | None = None
    scopes: frozenset = frozenset()


#: The holder of the owner's bearer token: every scope.
OWNER = Caller("owner", scopes=frozenset({"*"}))
#: The sign-in subjects (OAuth `sub`) of the owner, comma-separated, who count as the owner over HTTP too.
OWNER_SUBJECTS = "PLATFORM_PLAN_OWNERS"

_caller = contextvars.ContextVar("platform_base_caller", default=None)
#: How the yes of the call that runs now came: "card" for a card's press, "question" for the person's answer to the chat, "page" for a
#: button of the app's page, else None.
CAME = contextvars.ContextVar("came", default=None)


def current_caller():
    """The `Caller` of the request being served over HTTP, or None outside one (stdio, a test, a lifespan)."""
    return _caller.get()


@contextlib.contextmanager
def as_caller(caller):
    """Run a block with `caller` as its `current_caller()`: for each server that knows who is calling."""
    held = _caller.set(caller)
    try:
        yield
    finally:
        _caller.reset(held)


def for_the_owner(caller=None):
    """True when the work may run as the owner: no caller over HTTP (the command line, stdio, a test), the owner's bearer
    token (the `OWNER` object itself, never a caller that only holds the same values), or an OAuth subject that
    PLATFORM_PLAN_OWNERS names. `caller` defaults to `current_caller()`. Call it in the
    request before work leaves it: a subprocess, a `threading.Thread` or `run_in_executor` has no caller, so it passes there."""
    caller = current_caller() if caller is None else caller
    return caller is None or caller is OWNER or caller.subject in owner_subjects()  # `is`: a token's claims never make the owner


def owner_subjects(environ=None):
    """The sign-in subjects that PLATFORM_PLAN_OWNERS names in `environ` (default `os.environ`), as a set."""
    value = (os.environ if environ is None else environ).get(OWNER_SUBJECTS, "")
    return {name.strip() for name in value.split(",") if name.strip()}
