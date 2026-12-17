"""The person's three token jobs for spark's MCP server over HTTP (P1581), with no SDK: refuse to serve without a token, make one,
revoke it. The token is shown only to a terminal, never to an agent's transcript, and only once."""

import secrets

from spark_mcp.authenticator import CACHE_SECONDS
from spark_mcp.names import ENV_NAME
from spark_mcp.token_store import is_token, run_command as run_security

NO_TOKEN = ("no token: run `python -m spark_mcp --make-token` in your own terminal first (or set %s to a token of at least 32 characters). "
            "The server never serves --http without one" % ENV_NAME)
FOLLOWS = "Note: a running --http server follows within about %d seconds." % CACHE_SECONDS
NOT_A_TERMINAL = ("--make-token shows the token once, only to a terminal. Run it in your own terminal, not through an agent or a pipe, "
                  "so that no transcript or log holds it")


def start_refusal(tokens):
    """None when a token is held, else the one sentence that says what to do."""
    return None if tokens.read() else NO_TOKEN


def ignored_variable_line(environ):
    """The one stderr line for a variable that is set but is no token, so it is skipped; never its value. None otherwise."""
    held = environ.get(ENV_NAME, "").strip()
    if not held or is_token(held):
        return None
    return "%s is set but ignored: it is not a token of 32 or more characters of A-Z a-z 0-9 - _" % ENV_NAME


class TokenMaker:
    def __init__(self, keychain, environ, copier=run_security):
        self.keychain, self.environ, self.copier = keychain, environ, copier

    def make(self, out):
        """Make and keep a new token, then show it once on `out`, a terminal. Returns the exit code."""
        if not out.isatty():
            print(NOT_A_TERMINAL, file=out)
            return 2
        token = secrets.token_urlsafe(32)
        self.keychain.write(token)
        if self.keychain.read() != token:
            print("could not keep the token in the macOS Keychain. Nothing was shown. On another system set %s yourself" % ENV_NAME, file=out)
            return 1
        copied = self.copier(["pbcopy"], token)[0] == 0
        print(self._words(token, copied), file=out)
        return 0

    def _words(self, token, copied):
        lines = ["A new token is kept in the macOS Keychain (item spark-mcp). It is shown here once and never again.",
                 "",
                 "    %s" % token,
                 "",
                 ("It is on your clipboard." if copied else "It could not be copied (pbcopy failed): copy it from here.") +
                 " In claude.ai: Settings, Connectors, Add custom connector, open Advanced, then either",
                 "  - Request headers: header Authorization with the value  Bearer %s" % token,
                 "  - or, in the form with Send as: Authorization: Bearer, the token alone:  %s" % token,
                 "Claude cannot edit a connector's auth after adding it: remove the old connector and add it again.",
                 FOLLOWS]
        if self.environ.get(ENV_NAME):
            lines.append("%s is set and wins over the Keychain: unset it, or the server serves that token and not this one." % ENV_NAME)
        return "\n".join(lines)

    def revoke(self, out):
        self.keychain.delete()
        if self.keychain.read():
            print("The token is still in the macOS Keychain: `security` did not remove it. Nothing else was changed.", file=out)
            return 1
        print("The token is removed from the macOS Keychain. --http now refuses to start until you make a new one. " + FOLLOWS, file=out)
        if self.environ.get(ENV_NAME):
            print("%s is still set and still serves: unset it to revoke that token too." % ENV_NAME, file=out)
        return 0


def kept_secret_path(keychain):
    """The secret path that `--online` keeps (P1755): the held one, else a new one that is written and read back. None for a Keychain
    that keeps nothing, so the caller says so and serves a path that is new on this start."""
    held = keychain.read()
    if held is None:
        keychain.write(secrets.token_urlsafe(24))
        held = keychain.read()
    return held


def make_path(keychain, out):
    """`--make-path`: a new secret path, kept. The path is never shown, so it needs no terminal. Returns the exit code."""
    old = keychain.read()
    keychain.write(secrets.token_urlsafe(24))
    kept = keychain.read()
    if kept is None or kept == old:
        print("could not keep a new secret path in the macOS Keychain. Nothing was changed", file=out)
        return 1
    print("A new secret path is kept in the macOS Keychain (item spark-mcp, account path). The next --online has a new connector URL: in "
          "claude.ai remove the spark connector and add it again, with that URL and the same token. A run that is on keeps its URL until it ends.",
          file=out)
    return 0
