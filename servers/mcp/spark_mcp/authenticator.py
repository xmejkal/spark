"""Who may reach spark's MCP server over HTTP (P1581). `Authenticator` is the Strategy: `allows(authorization)` says yes or no to
the value of one request's `Authorization` header. `BearerToken` is the first, `OAuth` the later one (it will pass `auth=` and
`token_verifier=` to the SDK instead of wrapping the app). `AuthMiddleware` is pure ASGI and has no SDK import."""

import hmac

#: The shortest token that counts: `secrets.token_urlsafe(32)` makes 43 characters, and nothing shorter is a token.
MIN_TOKEN_LENGTH = 32


class BearerToken:
    SCHEME = b"bearer "

    def __init__(self, expected):
        if len(expected or "") < MIN_TOKEN_LENGTH:
            raise ValueError("a bearer token has at least %d characters" % MIN_TOKEN_LENGTH)
        self._expected = expected.encode()

    def allows(self, authorization):
        """True only for `Bearer <the token>` (the scheme is case-insensitive, RFC 7235); `authorization` is the header's bytes or None."""
        if not authorization or authorization[:len(self.SCHEME)].lower() != self.SCHEME:
            return False
        return hmac.compare_digest(authorization[len(self.SCHEME):], self._expected)


class AuthMiddleware:
    """Outermost: a request without the right credential gets a bare 401 before any Host or path answer. A lifespan passes."""

    def __init__(self, app, authenticator):
        self.app, self.authenticator = app, authenticator

    @staticmethod
    def _the_one(headers):
        """The value of the Authorization header when there is exactly one, else None: two of them are refused, whatever their order."""
        found = [value for name, value in headers if name == b"authorization"]
        return found[0] if len(found) == 1 else None

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket") or self.authenticator.allows(self._the_one(scope["headers"])):
            return await self.app(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        await send({"type": "http.response.start", "status": 401, "headers": [(b"www-authenticate", b"Bearer"), (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})
