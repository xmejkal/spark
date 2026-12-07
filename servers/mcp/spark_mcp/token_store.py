"""Where the bearer token of spark's MCP server lives (P1581): the environment variable `SPARK_MCP_TOKEN`, then the macOS Keychain.
Each part is a small class and `TokenStore` asks them in order. The Keychain part takes a runner, so that a test never touches the
real Keychain. The token goes to `security` through the stdin of `security -i`, never through argv, which `ps` shows."""

import os
import re
import subprocess

from spark_mcp.authenticator import MIN_TOKEN_LENGTH

ENV_NAME = "SPARK_MCP_TOKEN"
SERVICE, ACCOUNT, PATH_ACCOUNT = "spark-mcp", "bearer", "path"
TOKEN_SHAPE = re.compile(r"[A-Za-z0-9_-]+")


def is_token(text):
    """True for what `secrets.token_urlsafe` makes and is long enough to count; anything else is no token."""
    return bool(text) and len(text) >= MIN_TOKEN_LENGTH and TOKEN_SHAPE.fullmatch(text) is not None


def run_security(arguments, text=None):
    """The default runner: (exit code, stdout) of one command, with `text` on its stdin. A missing program is exit code 127."""
    try:
        done = subprocess.run(arguments, input=text, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return 127, ""
    return done.returncode, done.stdout


class EnvironmentToken:
    def __init__(self, environ=None):
        self.environ = os.environ if environ is None else environ

    def read(self):
        found = self.environ.get(ENV_NAME, "").strip()
        return found if is_token(found) else None


class KeychainToken:
    def __init__(self, runner=run_security, account=ACCOUNT):
        self.runner, self.account = runner, account

    def _run(self, command):
        return self.runner(["security", "-i"], command + "\n")

    def read(self):
        code, said = self._run("find-generic-password -s %s -a %s -w" % (SERVICE, self.account))
        lines = [line.replace("security> ", "").strip() for line in said.splitlines()]
        found = next((line for line in reversed(lines) if line), "")
        return found if code == 0 and is_token(found) else None

    def write(self, token):
        self._run("add-generic-password -s %s -a %s -w %s -U" % (SERVICE, self.account, token))

    def delete(self):
        self._run("delete-generic-password -s %s -a %s" % (SERVICE, self.account))


class TokenStore:
    """The parts in order: the first that holds a token wins."""

    def __init__(self, parts=None):
        self.parts = [EnvironmentToken(), KeychainToken()] if parts is None else list(parts)

    def read(self):
        return next((found for found in (part.read() for part in self.parts) if found), None)
