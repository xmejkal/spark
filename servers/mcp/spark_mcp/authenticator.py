"""Who may reach spark's MCP server over HTTP (P1581). `Authenticator` is the Strategy: `allows(authorization)` says yes or no to
the value of one request's `Authorization` header. `BearerToken` is the first, `OAuth` the later one (it will pass `auth=` and
`token_verifier=` to the SDK instead of wrapping the app). `AuthMiddleware` is pure ASGI and has no SDK import."""

import hmac
import time

#: The shortest token that counts: `secrets.token_urlsafe(32)` makes 43 characters, and nothing shorter is a token.
MIN_TOKEN_LENGTH = 32
#: How long a running server keeps the token it read (P1607): a revoke or a new token reaches it within this many seconds.
CACHE_SECONDS = 5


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


class AuthMiddleware:
    """Outermost: a request without the right credential gets a bare 401 before any Host or path answer. A lifespan passes, and so
    does a GET of one of `open_paths`, exactly (P1687: `--web` serves its bundle at `/`, which holds no data, no path and no token)."""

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
        if scope["type"] not in ("http", "websocket") or self._open(scope) or self.authenticator.allows(self._the_one(scope["headers"])):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        await send({"type": "http.response.start", "status": 401, "headers": [(b"www-authenticate", b"Bearer"), (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})
