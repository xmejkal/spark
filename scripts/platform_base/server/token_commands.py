"""The person's three token jobs for an app's server over HTTP, with no SDK: refuse to serve without a token, make one, revoke it.
The token is shown only to a terminal, never to an agent's transcript, and only once. From spark's `servers/mcp/token_commands.py`."""

import secrets

from platform_base.server.authenticator import CACHE_SECONDS
from platform_base.server.token_store import EnvironmentToken, is_token, run_command

FOLLOWS = "Note: a running server follows within about %d seconds." % CACHE_SECONDS
NOT_A_TERMINAL = ("--make-token shows the token once, only to a terminal. Run it in your own terminal, not through an agent or a pipe, "
                  "so that no transcript or log holds it")


def no_token(names):
    """The sentence for a start with no token: how to make one."""
    return ("no token: run `%s --make-token` in your own terminal first (or set %s to a token of at least 32 characters). "
            "The server never serves HTTP without one" % (names.command, names.token_variable))


def start_refusal(tokens, names):
    """None when a token is held, else the one sentence that says what to do."""
    return None if tokens.read() else no_token(names)


def ignored_variable_line(names, environ):
    """The one stderr line for a variable that is set but is no token, so it is skipped; never its value. None otherwise."""
    held = environ.get(names.token_variable, "").strip()
    if not held or is_token(held):
        return None
    return "%s is set but ignored: it is not a token of 32 or more characters of A-Z a-z 0-9 - _" % names.token_variable


class TokenMaker:
    """Service: makes, shows once and removes the token of the app `names`, for its owner in their own terminal."""

    def __init__(self, names, keychain, environ, copier=run_command):
        self.names, self.keychain, self.environ, self.copier = names, keychain, environ, copier

    def make(self, out):
        """Make and keep a new token, then show it once on `out`, a terminal. Returns the exit code."""
        if not out.isatty():
            print(NOT_A_TERMINAL, file=out)
            return 2
        token = secrets.token_urlsafe(32)
        self.keychain.write(token)
        if self.keychain.read() != token:
            print("could not keep the token in %s. Nothing was shown. Set %s yourself"
                  % (self.keychain.place, self.names.token_variable), file=out)
            return 1
        copied = self.copier(["pbcopy"], token)[0] == 0
        print(self._words(token, copied), file=out)
        return 0

    def _words(self, token, copied):
        lines = ["A new token is kept in %s. It is shown here once and never again." % self.keychain.place,
                 "",
                 "    %s" % token,
                 "",
                 ("It is on your clipboard." if copied else "It could not be copied (pbcopy failed): copy it from here.") +
                 " In claude.ai: Settings, Connectors, Add custom connector, open Advanced, then either",
                 "  - Request headers: header Authorization with the value  Bearer %s" % token,
                 "  - or, in the form with Send as: Authorization: Bearer, the token alone:  %s" % token,
                 "Claude cannot edit a connector's auth after adding it: remove the old connector and add it again.",
                 FOLLOWS]
        if EnvironmentToken(self.names.token_variable, self.environ).read():
            lines.append("%s is set and wins over the kept one: unset it, or the server serves that token and not this one."
                         % self.names.token_variable)
        return "\n".join(lines)

    def revoke(self, out):
        held, left = self.keychain.read(), False
        try:
            self.keychain.delete()
        except OSError:
            left = True
        if left or self.keychain.read():
            print("The token is still in %s: it could not be removed. Nothing else was changed." % self.keychain.place, file=out)
            return 1
        serves = EnvironmentToken(self.names.token_variable, self.environ).read()
        print("%s %s. %s %s" % ("The token is removed from" if held else "No token was kept in", self.keychain.place,
                                "%s is still set and still serves: unset it to revoke that token too." % self.names.token_variable if serves
                                else "The server over HTTP now refuses to start until you make a new one.", FOLLOWS), file=out)
        return 0


def kept_secret_path(keychain):
    """The secret path that the app keeps: the held one, else a new one that is written and read back. None for a place that keeps
    nothing, so the caller says so and serves a path that is new on this start."""
    held = keychain.read()
    if held is None:
        keychain.write(secrets.token_urlsafe(32))
        held = keychain.read()
    return held


def make_path(names, keychain, out):
    """`--make-path`: a new secret path, kept. The path is never shown, so it needs no terminal. Returns the exit code."""
    old = keychain.read()
    keychain.write(secrets.token_urlsafe(32))
    kept = keychain.read()
    if kept is None or kept == old:
        print("could not keep a new secret path in %s. Nothing was changed" % keychain.place, file=out)
        return 1
    print("A new secret path is kept in %s. The next --online has a new connector URL: in "
          "claude.ai remove the %s connector and add it again, with that URL and the same token. A run that is on keeps its URL until it ends."
          % (keychain.place, names.app), file=out)
    return 0
