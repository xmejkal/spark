"""P1581: the bearer-token guard of spark's MCP server over HTTP, with no SDK and never the real Keychain."""

import asyncio
import hmac
import io
import os
import secrets
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "servers" / "mcp"))

from spark_mcp.authenticator import CACHE_SECONDS, AuthMiddleware, BearerToken  # noqa: E402
from spark_mcp.token_commands import NO_TOKEN, NOT_A_TERMINAL, TokenMaker, ignored_variable_line, start_refusal  # noqa: E402
from spark_mcp.names import ENV_NAME, NAMES  # noqa: E402
from spark_mcp.token_store import EnvironmentToken, KeychainToken, TokenStore, run_command  # noqa: E402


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
        self.assertFalse(self.guard.allows(b"Digest " + self.token.encode()))  # a scheme as long as Bearer's, so a dropped check would see the token
        self.assertFalse(self.guard.allows(self.token.encode()))

    def test_a_wrong_token_of_any_length_is_refused(self):
        self.assertFalse(self.guard.allows(b"Bearer " + a_token().encode()))
        self.assertFalse(self.guard.allows(b"Bearer " + self.token.encode()[:-1]))
        self.assertFalse(self.guard.allows(b"Bearer " + self.token.encode() + b"x"))
        self.assertFalse(self.guard.allows(b"Bearer "))

    def test_the_compare_is_hmac_compare_digest(self):
        calls, real = [], hmac.compare_digest

        def spy(first, second):
            calls.append((first, second))
            return real(first, second)

        hmac.compare_digest = spy
        try:
            self.guard.allows(b"Bearer " + self.token.encode())
        finally:
            hmac.compare_digest = real
        self.assertEqual(calls, [(self.token.encode(), self.token.encode())])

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

    def test_two_authorization_headers_are_refused_in_either_order(self):
        good, wrong = b"Bearer " + self.token.encode(), b"Bearer " + a_token().encode()
        for pair in ((wrong, good), (good, wrong), (good, good)):
            sent = []

            async def send(message):
                sent.append(message)

            headers = [(b"authorization", value) for value in pair]
            asyncio.run(self.middleware({"type": "http", "headers": headers, "path": "/x"}, None, send))
            self.assertEqual(sent[0]["status"], 401)
        self.assertEqual(self.reached, [])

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

    def test_an_open_path_passes_a_get_with_no_token_and_only_that_exact_path_and_method(self):
        """P1687: `--web` serves its bundle at `/` with no credential; /mcp, a longer path and a POST to `/` still need the token."""
        self.middleware = AuthMiddleware(self.middleware.app, self.middleware.authenticator, open_paths=("/",))
        sent = []

        async def send(message):
            sent.append(message)

        for path, method in (("/", "GET"), ("/mcp", "GET"), ("//", "GET"), ("/", "POST")):
            asyncio.run(self.middleware({"type": "http", "headers": [], "path": path, "method": method}, None, send))
        self.assertEqual(self.reached, ["http"])
        self.assertEqual([message["status"] for message in sent if "status" in message], [401, 401, 401])
        self.assertEqual(self.run_scope("websocket", path="/"), [{"type": "websocket.close", "code": 1008}])

    def test_a_websocket_without_the_token_is_closed_and_a_lifespan_passes(self):
        self.assertEqual(self.run_scope("websocket"), [{"type": "websocket.close", "code": 1008}])
        self.assertEqual(self.reached, [])
        self.run_scope("lifespan")
        self.assertEqual(self.reached, ["lifespan"])


class FakeKeychain:
    """The runner of a test: a dict stands for the Keychain, and the commands it was given are kept."""

    def __init__(self, held=None):
        self.held, self.commands, self.arguments = held, [], []

    def __call__(self, arguments, text=None):
        self.arguments.append(arguments)
        self.commands.append(text)
        if text.startswith("find-generic-password"):
            return (0, "%s\n" % self.held) if self.held else (44, "")
        if text.startswith("add-generic-password"):
            self.held = text.split(" -w ")[1].split()[0]
        if text.startswith("delete-generic-password"):
            self.held = None
        return 0, ""


class TokenStoreTest(unittest.TestCase):
    def test_the_environment_wins_over_the_keychain_and_the_keychain_is_not_asked(self):
        env_token, kept = a_token(), FakeKeychain(a_token())
        store = TokenStore([EnvironmentToken(ENV_NAME, {ENV_NAME: env_token}), KeychainToken(NAMES.service, kept)])
        self.assertEqual(store.read(), env_token)
        self.assertEqual(kept.commands, [])

    def test_the_default_parts_are_the_environment_then_the_keychain(self):
        self.assertEqual([type(part) for part in TokenStore.of(NAMES).parts], [EnvironmentToken, KeychainToken])

    def test_without_the_variable_the_keychain_answers_and_with_neither_there_is_no_token(self):
        kept = FakeKeychain(a_token())
        self.assertEqual(TokenStore([EnvironmentToken(ENV_NAME, {}), KeychainToken(NAMES.service, kept)]).read(), kept.held)
        self.assertIsNone(TokenStore([EnvironmentToken(ENV_NAME, {}), KeychainToken(NAMES.service, FakeKeychain())]).read())

    def test_a_short_or_odd_token_in_either_part_is_no_token(self):
        for bad in ("", "a" * 31, "has a space " + "a" * 40, "x" * 40 + "\x00"):
            self.assertIsNone(EnvironmentToken(ENV_NAME, {ENV_NAME: bad}).read(), repr(bad))
            self.assertIsNone(KeychainToken(NAMES.service, FakeKeychain(bad)).read(), repr(bad))

    def test_the_keychain_gets_the_token_on_stdin_of_security_i_and_never_in_argv(self):
        token, kept = a_token(), FakeKeychain()
        keychain = KeychainToken(NAMES.service, kept)
        keychain.write(token)
        self.assertEqual(keychain.read(), token)
        keychain.delete()
        self.assertIsNone(keychain.read())
        self.assertEqual(kept.arguments, [["security", "-i"]] * 4)
        self.assertIn(token, kept.commands[0])
        self.assertTrue(kept.commands[0].startswith("add-generic-password -s spark-mcp -a bearer -w "))
        self.assertTrue(kept.commands[0].rstrip().endswith("-U"))

    def test_the_default_runner_passes_the_text_on_stdin_to_the_program_on_the_path(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = os.path.join(folder, "security")
            with open(fake, "w") as script:
                script.write("#!/bin/sh\necho \"args: $*\"\n/bin/cat\n")
            os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
            real = os.environ["PATH"]
            os.environ["PATH"] = folder
            try:
                code, said = run_command(["security", "-i"], "find-generic-password\n")
                missing = run_command(["nothing-here"], "x")
            finally:
                os.environ["PATH"] = real
            self.assertEqual((code, said), (0, "args: -i\nfind-generic-password\n"))
            self.assertEqual(missing, (127, ""))


class Terminal(io.StringIO):
    def __init__(self, tty):
        super().__init__()
        self.tty = tty

    def isatty(self):
        return self.tty


class TokenCommandsTest(unittest.TestCase):
    def maker(self, environ=None, copied=0):
        self.kept, self.copied = FakeKeychain(), []

        def copier(arguments, text=None):
            self.copied.append((arguments, text))
            return copied, ""

        return TokenMaker(KeychainToken(NAMES.service, self.kept), environ or {}, copier)

    def test_no_token_is_a_refusal_and_a_token_is_none(self):
        self.assertEqual(start_refusal(TokenStore([EnvironmentToken(ENV_NAME, {}), KeychainToken(NAMES.service, FakeKeychain())])), NO_TOKEN)
        self.assertIn("--make-token", NO_TOKEN)
        self.assertIsNone(start_refusal(TokenStore([EnvironmentToken(ENV_NAME, {ENV_NAME: a_token()})])))

    def test_make_token_refuses_when_it_is_not_a_terminal_and_shows_and_keeps_nothing(self):
        maker, out = self.maker(), Terminal(False)
        self.assertEqual(maker.make(out), 2)
        self.assertEqual(out.getvalue().strip(), NOT_A_TERMINAL)
        self.assertEqual((self.kept.commands, self.kept.held, self.copied), ([], None, []))

    def test_make_token_on_a_terminal_keeps_copies_and_shows_both_dialog_forms_once(self):
        maker, out = self.maker(), Terminal(True)
        self.assertEqual(maker.make(out), 0)
        token = self.kept.held
        self.assertTrue(len(token) >= 32)
        self.assertEqual(self.copied, [(["pbcopy"], token)])
        shown = out.getvalue()
        self.assertIn("Bearer " + token, shown)
        self.assertIn("the token alone:  " + token, shown)
        self.assertIn("on your clipboard", shown)
        self.assertEqual(TokenStore([KeychainToken(NAMES.service, self.kept)]).read(), token)

    def test_a_keychain_that_does_not_keep_it_shows_no_token(self):
        out = Terminal(True)
        maker = TokenMaker(KeychainToken(NAMES.service, lambda arguments, text=None: (1, "")), {}, lambda arguments, text=None: (0, ""))
        self.assertEqual(maker.make(out), 1)
        self.assertIn("Nothing was shown", out.getvalue())

    def test_a_failed_copy_is_said_and_the_set_variable_is_named(self):
        maker, out = self.maker({ENV_NAME: a_token()}, copied=1), Terminal(True)
        maker.make(out)
        self.assertIn("pbcopy failed", out.getvalue())
        self.assertIn("%s is set and wins" % ENV_NAME, out.getvalue())

    def test_a_revoke_that_leaves_the_token_says_so_and_fails(self):
        token = a_token()

        class Stubborn(FakeKeychain):
            def __call__(self, arguments, text=None):
                return super().__call__(arguments, text) if not text.startswith("delete") else (1, "")

        out = Terminal(False)
        code = TokenMaker(KeychainToken(NAMES.service, Stubborn(token)), {}, None).revoke(out)
        self.assertEqual(code, 1)
        self.assertIn("still in the macOS Keychain", out.getvalue())
        self.assertNotIn("is removed", out.getvalue())
        self.assertNotIn(token, out.getvalue())

    def test_a_variable_that_is_set_but_no_token_is_named_and_never_shown(self):
        odd = "short-" + a_token()[:5]
        line = ignored_variable_line({ENV_NAME: odd})
        self.assertIn("%s is set but ignored" % ENV_NAME, line)
        self.assertNotIn(odd, line)
        self.assertIsNone(ignored_variable_line({ENV_NAME: a_token()}))
        self.assertIsNone(ignored_variable_line({}))
        self.assertIsNone(ignored_variable_line({ENV_NAME: ""}))

    def test_revoke_deletes_the_keychain_item_and_names_a_variable_that_still_serves(self):
        maker, out = self.maker(), Terminal(False)
        self.kept.held = a_token()
        self.assertEqual(maker.revoke(out), 0)
        self.assertIsNone(self.kept.held)
        self.assertNotIn(ENV_NAME, out.getvalue())
        maker, out = self.maker({ENV_NAME: a_token()}), Terminal(False)
        maker.revoke(out)
        self.assertIn("%s is still set and still serves" % ENV_NAME, out.getvalue())


class LiveTokenTest(unittest.TestCase):
    """P1607: a running server reads the token again within the cache window, so a revoke or a new token reaches it."""

    def setUp(self):
        self.kept, self.now = FakeKeychain(a_token()), [100.0]
        self.guard = BearerToken(TokenStore([KeychainToken(NAMES.service, self.kept)]).read, clock=lambda: self.now[0])

    def header(self, token):
        return b"Bearer " + token.encode()

    def test_a_revoke_refuses_the_next_request_past_the_cache_and_a_missing_token_fails_closed(self):
        old = self.kept.held
        self.assertTrue(self.guard.allows(self.header(old)))
        TokenMaker(KeychainToken(NAMES.service, self.kept), {}).revoke(Terminal(False))
        self.now[0] += CACHE_SECONDS + 0.1
        self.assertFalse(self.guard.allows(self.header(old)))
        self.assertFalse(self.guard.allows(b"Bearer "))

    def test_a_new_token_is_accepted_and_the_old_one_refused_past_the_cache(self):
        old, new = self.kept.held, a_token()
        self.assertTrue(self.guard.allows(self.header(old)))
        self.kept.held = new
        self.now[0] += CACHE_SECONDS + 0.1
        self.assertFalse(self.guard.allows(self.header(old)))
        self.assertTrue(self.guard.allows(self.header(new)))

    def test_within_the_cache_window_the_store_is_read_once(self):
        old = self.kept.held
        for _ in range(3):
            self.guard.allows(self.header(old))
        self.now[0] += CACHE_SECONDS - 0.5
        self.guard.allows(self.header(old))
        self.assertEqual(len(self.kept.commands), 1)

    def test_a_reader_that_raises_refuses_requests_and_is_read_once_per_window(self):
        calls = []

        def failing():
            calls.append(1)
            raise OSError("store down")

        guard = BearerToken(failing, clock=lambda: self.now[0])
        header = self.header(a_token())
        with self.assertRaises(OSError):
            guard.allows(header)
        self.assertFalse(guard.allows(header))
        self.assertFalse(guard.allows(header))
        self.assertEqual(len(calls), 1)
        self.now[0] += CACHE_SECONDS + 0.1
        with self.assertRaises(OSError):
            guard.allows(header)
        self.assertEqual(len(calls), 2)

    def test_the_revoke_and_make_words_say_a_running_server_follows_within_seconds(self):
        out = Terminal(False)
        TokenMaker(KeychainToken(NAMES.service, self.kept), {}).revoke(out)
        self.assertIn("a running --http server follows within about %d seconds" % CACHE_SECONDS, out.getvalue())
        out = Terminal(True)
        TokenMaker(KeychainToken(NAMES.service, self.kept), {}, lambda *a: (0, "")).make(out)
        self.assertIn("a running --http server follows within about %d seconds" % CACHE_SECONDS, out.getvalue())


if __name__ == "__main__":
    unittest.main()
