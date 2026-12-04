"""P1581: the bearer-token guard of spark's MCP server over HTTP, with no SDK and never the real Keychain."""

import asyncio
import hmac
import secrets
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

from spark_mcp.authenticator import AuthMiddleware, BearerToken  # noqa: E402


def a_token():
    return secrets.token_urlsafe(32)


class BearerTokenTest(unittest.TestCase):
    def setUp(self):
        self.token = a_token()
        self.guard = BearerToken(self.token)

    def test_the_right_token_is_allowed_and_the_scheme_is_case_insensitive(self):
        self.assertTrue(self.guard.allows(b"Bearer " + self.token.encode()))
        self.assertTrue(self.guard.allows(b"bearer " + self.token.encode()))

    def test_no_header_an_empty_one_and_another_scheme_are_refused(self):
        self.assertFalse(self.guard.allows(None))
        self.assertFalse(self.guard.allows(b""))
        self.assertFalse(self.guard.allows(b"Basic " + self.token.encode()))
        self.assertFalse(self.guard.allows(self.token.encode()))

    def test_a_wrong_token_of_any_length_is_refused(self):
        self.assertFalse(self.guard.allows(b"Bearer " + a_token().encode()))
        self.assertFalse(self.guard.allows(b"Bearer " + self.token.encode()[:-1]))
        self.assertFalse(self.guard.allows(b"Bearer " + self.token.encode() + b"x"))
        self.assertFalse(self.guard.allows(b"Bearer "))

    def test_the_compare_is_hmac_compare_digest(self):
        with mock.patch("hmac.compare_digest", wraps=hmac.compare_digest) as compare:
            self.guard.allows(b"Bearer " + self.token.encode())
        compare.assert_called_once_with(self.token.encode(), self.token.encode())

    def test_an_empty_or_short_token_is_no_token(self):
        for short in (None, "", "a" * 31):
            with self.assertRaises(ValueError, msg=repr(short)):
                BearerToken(short)
        BearerToken("a" * 32)


class AuthMiddlewareTest(unittest.TestCase):
    def setUp(self):
        self.token = a_token()
        self.reached = []

        async def app(scope, receive, send):
            self.reached.append(scope["type"])

        self.middleware = AuthMiddleware(app, BearerToken(self.token))

    def run_scope(self, kind, authorization=None, path="/x"):
        sent = []

        async def send(message):
            sent.append(message)

        headers = [(b"authorization", authorization)] if authorization else []
        asyncio.run(self.middleware({"type": kind, "headers": headers, "path": path}, None, send))
        return sent

    def test_the_right_token_reaches_the_app(self):
        self.run_scope("http", b"Bearer " + self.token.encode())
        self.assertEqual(self.reached, ["http"])

    def test_no_token_gets_a_bare_401_with_an_empty_body_whatever_the_path(self):
        for path in ("/", "/x", "/anything/mcp"):
            sent = self.run_scope("http", path=path)
            self.assertEqual(sent[0]["status"], 401, path)
            self.assertEqual(dict(sent[0]["headers"])[b"www-authenticate"], b"Bearer")
            self.assertEqual(sent[1]["body"], b"")
        self.assertEqual(self.reached, [])

    def test_a_websocket_without_the_token_is_closed_and_a_lifespan_passes(self):
        self.assertEqual(self.run_scope("websocket"), [{"type": "websocket.close", "code": 1008}])
        self.assertEqual(self.reached, [])
        self.run_scope("lifespan")
        self.assertEqual(self.reached, ["lifespan"])


if __name__ == "__main__":
    unittest.main()
