"""Who may reach the server over HTTP (P1581), and who is calling. `Authenticator` is the Strategy: `await check(authorization)`
answers the value of one request's `Authorization` header with a `Caller` or a `Refusal` (specs/auth/design.md, seam 1).
`BearerToken` is the first member, `OAuth` the later one (it will pass `auth=` and `token_verifier=` to the SDK instead of
wrapping the app). `AuthMiddleware` is pure ASGI and has no SDK import; it keeps the `Caller` for the request in
`current_caller()`."""

from __future__ import annotations  # `str | None` on Python 3.9

import contextvars
import hmac
import os
import time
from dataclasses import dataclass

#: The shortest token that counts: `secrets.token_urlsafe(32)` makes 43 characters, and nothing shorter is a token.
MIN_TOKEN_LENGTH = 32
#: How long a running server keeps the token it read (P1607): a revoke or a new token reaches it within this many seconds.
CACHE_SECONDS = 5


@dataclass(frozen=True)
class Caller:
    """Value: who is calling, as the strategy proved it: `subject` ("owner" for the owner's bearer token), the OAuth `client` id or
    None, and the `scopes` the caller holds ("*" is every scope)."""

    subject: str
    client: str | None = None
    scopes: frozenset = frozenset()


@dataclass(frozen=True)
class Refusal:
    """Value: why a request is refused, the HTTP `status` (401, or 403 for a missing scope) and the whole `WWW-Authenticate` value."""

    status: int
    challenge: bytes


#: The holder of the owner's bearer token: every scope.
OWNER = Caller("owner", scopes=frozenset({"*"}))
#: The refusal of a request with no right credential: a bare challenge, so nothing about the server is told (RFC 6750 3).
UNAUTHORIZED = Refusal(401, b"Bearer")

_caller = contextvars.ContextVar("platform_base_caller", default=None)


def current_caller():
    """The `Caller` of the request being served over HTTP, or None outside one (stdio, a test, a lifespan)."""
    return _caller.get()


#: The sign-in subjects (OAuth `sub`) of the owner, comma-separated, who count as the owner over HTTP too.
OWNER_SUBJECTS = "PLATFORM_PLAN_OWNERS"


def for_the_owner(caller=None):
    """True when the work may run as the owner: no caller over HTTP (the command line, stdio, a test), the owner's bearer
    token (the `OWNER` object itself, never a caller that only holds the same values), or an OAuth subject that
    PLATFORM_PLAN_OWNERS names. `caller` defaults to `current_caller()`. Call it in the
    request before work leaves it: a subprocess, a `threading.Thread` or `run_in_executor` has no caller, so it passes there."""
    caller = current_caller() if caller is None else caller
    return caller is None or caller is OWNER or caller.subject in owner_subjects()  # `is`: a token's claims never make the owner


def no_owner(environ=None):
    """The sentence that refuses an OAuth start while PLATFORM_PLAN_OWNERS names no one, or None: `/mcp` would refuse everyone."""
    if owner_subjects(environ):
        return None
    return ("%s names no owner, so /mcp would refuse everyone: set it to your sign-in subject (with WorkOS, your user ID, "
            "user_...)" % OWNER_SUBJECTS)


def owner_subjects(environ=None):
    """The sign-in subjects that PLATFORM_PLAN_OWNERS names in `environ` (default `os.environ`), as a set."""
    value = (os.environ if environ is None else environ).get(OWNER_SUBJECTS, "")
    return {name.strip() for name in value.split(",") if name.strip()}


async def serve_as(caller, app, scope, receive, send):
    """Serve one request with `caller` as its `current_caller()`, and none after it: for each member that proves a caller."""
    held = _caller.set(caller)
    try:
        return await app(scope, receive, send)
    finally:
        _caller.reset(held)


class BearerToken:
    SCHEME = b"bearer "

    def __init__(self, expected, clock=time.monotonic):
        """`expected` is the token, or a callable that reads it (the token store's `read`), asked again after CACHE_SECONDS (P1607)."""
        if not callable(expected) and len(expected or "") < MIN_TOKEN_LENGTH:
            raise ValueError("a bearer token has at least %d characters" % MIN_TOKEN_LENGTH)
        self._read, self._clock, self._at, self._held = (expected if callable(expected) else lambda: expected), clock, None, None

    def _expected(self):
        """The token as bytes, or None when the store holds none: every request is then refused (fail closed).
        shortcut: a read blocks the loop for as long as `security` takes (30 s at most), once per window; upgrade when a request must not wait."""
        now = self._clock()
        if self._at is None or now - self._at >= CACHE_SECONDS:
            self._held, self._at = None, now  # a reader that raises leaves no token for the whole window: refused, and read once
            held = self._read()
            self._held = held.encode() if held and len(held) >= MIN_TOKEN_LENGTH else None
        return self._held

    def allows(self, authorization):
        """True only for `Bearer <the token>` (the scheme is case-insensitive, RFC 7235); `authorization` is the header's bytes or None."""
        if not authorization or authorization[:len(self.SCHEME)].lower() != self.SCHEME:
            return False
        expected = self._expected()
        return expected is not None and hmac.compare_digest(authorization[len(self.SCHEME):], expected)

    async def check(self, authorization):
        """The owner for the right token, else the bare 401 refusal. The token read stays a blocking shortcut (see `_expected`)."""
        return OWNER if self.allows(authorization) else UNAUTHORIZED


class AuthMiddleware:
    """Outermost: a request without the right credential gets a bare 401 before any Host or path answer. A lifespan passes, and so
    does a GET of one of `open_paths`, exactly (P1687: `--web` serves its page at `/`, which holds no data, no path and no token)."""

    def __init__(self, app, authenticator, open_paths=()):
        self.app, self.authenticator, self.open_paths = app, authenticator, tuple(open_paths)

    def _open(self, scope):
        return scope["type"] == "http" and scope.get("method") == "GET" and scope["path"] in self.open_paths

    @staticmethod
    def _the_one(headers):
        """The value of the Authorization header when there is exactly one, else None: two of them are refused, whatever their order."""
        found = [value for name, value in headers if name == b"authorization"]
        return found[0] if len(found) == 1 else None

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket") or self._open(scope):
            return await self.app(scope, receive, send)
        answer = await self.authenticator.check(self._the_one(scope["headers"]))
        if isinstance(answer, Caller):
            return await serve_as(answer, self.app, scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        await send({"type": "http.response.start", "status": answer.status,
                    "headers": [(b"www-authenticate", answer.challenge), (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})
