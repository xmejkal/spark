"""Who may reach the server over HTTP (P1581), and who is calling. `Authenticator` is the Strategy: `await check(authorization)`
answers the value of one request's `Authorization` header with a `Caller` or a `Refusal` (specs/auth/design.md, seam 1).
`BearerToken` is the first member, `OAuth` the later one (it will pass `auth=` and `token_verifier=` to the SDK instead of
wrapping the app). `AuthMiddleware` is pure ASGI and has no SDK import; it keeps the `Caller` for the request in
`current_caller()` of `core/caller.py`, which every module asks. `Health` is the one path that asks nobody, on the page and over HTTP."""

from __future__ import annotations  # `str | None` on Python 3.9

import hmac
import re
import time
from dataclasses import dataclass

from platform_base.core.caller import OWNER, OWNER_SUBJECTS, Caller, _caller, current_caller, for_the_owner, owner_subjects  # noqa: F401  as before

#: The shortest token that counts: `secrets.token_urlsafe(32)` makes 43 characters, and nothing shorter is a token.
MIN_TOKEN_LENGTH = 32
#: The open liveness route, for a watcher such as Docker's HEALTHCHECK or Gatus.
HEALTH_PATH = "/health"
HEALTH = b'{"status":"pass"}'
#: How long a running server keeps the token it read (P1607): a revoke or a new token reaches it within this many seconds.
CACHE_SECONDS = 5


@dataclass(frozen=True)
class Refusal:
    """Value: why a request is refused, the HTTP `status` (401, or 403 for a missing scope) and the whole `WWW-Authenticate` value."""

    status: int
    challenge: bytes


#: The refusal of a request with no right credential: a bare challenge, so nothing about the server is told (RFC 6750 3).
UNAUTHORIZED = Refusal(401, b"Bearer")


def no_owner(environ=None):
    """The sentence that refuses an OAuth start while PLATFORM_PLAN_OWNERS names no one, or None: `/mcp` would refuse everyone."""
    if owner_subjects(environ):
        return None
    return ("%s names no owner, so /mcp would refuse everyone: set it to your sign-in subject (with WorkOS, your user ID, "
            "user_...)" % OWNER_SUBJECTS)


async def serve_as(caller, app, scope, receive, send):
    """Serve one request with `caller` as its `current_caller()`, and none after it: for each member that proves a caller."""
    held = _caller.set(caller)
    try:
        return await app(scope, receive, send)
    finally:
        _caller.reset(held)


class BearerToken:
    """Strategy: one token in the header `Authorization: Bearer`. A call without it, or with another one, is refused."""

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
    """A request without the right credential gets a bare 401 before any Host or path answer. A lifespan passes, and so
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


class OnlyLogin:
    """Decorator: behind `tailscale serve`, only the person who is signed in to the private network as `login` gets an answer, for any path. The proxy says who
    calls in LOGIN and takes away what the caller wrote there; it says nothing of a caller from the internet (Funnel) or a tagged device, so those are refused.
    The proxy lets the caller choose `Host`, so a call counts as this computer's own only when the proxy left no sign on it. A program on this computer
    can write each of these headers: the token stays its guard. shortcut: a login with letters beyond ASCII comes in another form and is refused."""

    LOGIN, FORWARDED = b"tailscale-user-login", b"x-forwarded-host"
    REFUSED = b"This page is for its owner only. Sign in to Tailscale on this device with the owner's account."

    def __init__(self, app, login):
        self.app, self.login = app, login.encode()

    def _may(self, headers):
        said = [value for name, value in headers if name == self.LOGIN]
        if said or any(name == self.FORWARDED for name, _ in headers):
            return said == [self.login]
        return all(re.fullmatch(rb"(127\.0\.0\.1|localhost)(:[0-9]+)?", value) for name, value in headers if name == b"host")

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket") or self._may(scope["headers"]):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        await send({"type": "http.response.start", "status": 403, "headers": [
            (b"content-type", b"text/plain; charset=utf-8"), (b"cache-control", b"no-store"), (b"content-length", str(len(self.REFUSED)).encode())]})
        await send({"type": "http.response.body", "body": self.REFUSED})


class Health:
    """Decorator: `GET /health` answers `{"status":"pass"}` as `application/health+json` (draft-inadarei-api-health-check)
    with no sign-in, and nothing more (it skips the Host check: "pass" tells nothing): no version, no checks and no probe run, as those help an attacker. The rest goes to
    `app`; `app-status` keeps the details behind sign-in. It is here and not in `http`, so that the page alone does not load `http`."""

    def __init__(self, app):
        self.app = app

    def __getattr__(self, name):  # the wrapped app's parts stay reachable, such as `Joined.page`
        return getattr(self.app, name)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") != HEALTH_PATH or scope.get("method") not in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        await send({"type": "http.response.start", "status": 200, "headers": [
            (b"content-type", b"application/health+json"), (b"cache-control", b"no-store"),
            (b"content-length", str(len(HEALTH)).encode())]})
        await send({"type": "http.response.body", "body": b"" if scope["method"] == "HEAD" else HEALTH})
