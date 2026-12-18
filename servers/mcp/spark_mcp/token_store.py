"""Where the secrets of an app's server live: an environment variable, then the macOS Keychain; and the private files beside them.
The Keychain part takes a runner, so that a test never touches the real Keychain. A token goes to `security` through the stdin of
`security -i`, never through argv, which `ps` shows. From spark's `servers/mcp/token_store.py`, with its names as parameters."""

import contextlib
import os
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from spark_mcp.authenticator import MIN_TOKEN_LENGTH

ACCOUNT, PATH_ACCOUNT, WEB_ACCOUNT = "bearer", "path", "web"
TOKEN_SHAPE = re.compile(r"[A-Za-z0-9_-]+")
#: A name goes into a command line of `security -i`, so it holds no space, quote or newline.
NAME_SHAPE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")


class AppNames:
    """What an app's server is called: the Keychain item, the variables and the command line that the sentences name. `AppNames("spark",
    "python -m spark_mcp")` gives spark's own `spark-mcp`, `SPARK_MCP_TOKEN` and `SPARK_MCP_TUNNEL`."""

    def __init__(self, app, command=None):
        if not NAME_SHAPE.fullmatch(app):
            raise ValueError("an app's name is letters, digits, '-' and '_', and starts with a letter: %r" % app)
        self.app, self.command = app, command or "%s %s" % (sys.executable, sys.argv[0])
        self.service = app + "-mcp"
        stem = app.upper().replace("-", "_")
        self.token_variable, self.tunnel_variable = stem + "_MCP_TOKEN", stem + "_MCP_TUNNEL"


def is_token(text):
    """True for what `secrets.token_urlsafe` makes and is long enough to count; anything else is no token."""
    return bool(text) and len(text) >= MIN_TOKEN_LENGTH and TOKEN_SHAPE.fullmatch(text) is not None


def end_group(child, seconds=5):
    """End `child`, which leads its own process group (`start_new_session`), and all that it started. A shell script that runs a program
    without `exec` (Homebrew's and Tailscale's own wrappers) leaves the program on when only the script is ended."""
    for number in (signal.SIGTERM, signal.SIGKILL):
        with contextlib.suppress(OSError):  # the group is empty already
            os.killpg(child.pid, number)
        with contextlib.suppress(subprocess.TimeoutExpired):
            child.wait(seconds)


def run_command(arguments, text=None, timeout=30):
    """The default runner: (exit code, stdout) of one command, with `text` on its stdin. A missing program, or one that is not done in
    `timeout` seconds, is exit code 127; its whole process group is ended then, and on a stop of this process too."""
    try:
        child = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 start_new_session=True)
    except OSError:
        return 127, ""
    try:
        said = child.communicate(text, timeout=timeout)[0]
    except BaseException as cut:  # Ctrl-C or a stop does not reach the other group by itself
        end_group(child)
        for pipe in (child.stdin, child.stdout, child.stderr):
            pipe.close()
        if isinstance(cut, (OSError, subprocess.SubprocessError)):
            return 127, ""
        raise
    return child.returncode, said


def write_private(path, text):
    """`text` as the whole file `path`, readable by the person alone, and never inside a git work tree, where it could be committed.
    A write that fails halfway leaves the old file. A link at `path` is replaced, never written through."""
    path = Path(path).parent.resolve() / Path(path).name
    if any((parent / ".git").exists() for parent in path.parents):
        raise ValueError("%s is inside a git work tree: name a path outside it" % path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, part = tempfile.mkstemp(dir=path.parent, prefix=".")  # mkstemp makes it 0600
    try:
        with open(descriptor, "w", encoding="utf-8") as out:
            out.write(text)
        os.replace(part, path)
    except BaseException:
        Path(part).unlink(missing_ok=True)
        raise


class EnvironmentToken:
    def __init__(self, variable, environ=None):
        self.variable, self.environ = variable, os.environ if environ is None else environ

    def read(self):
        found = self.environ.get(self.variable, "").strip()
        return found if is_token(found) else None


class KeychainToken:
    def __init__(self, service, runner=run_command, account=ACCOUNT):
        self.service, self.runner, self.account = service, runner, account

    def _run(self, command):
        return self.runner(["security", "-i"], command + "\n")

    def read(self):
        code, said = self._run("find-generic-password -s %s -a %s -w" % (self.service, self.account))
        lines = [line.replace("security> ", "").strip() for line in said.splitlines()]
        found = next((line for line in reversed(lines) if line), "")
        return found if code == 0 and is_token(found) else None

    def write(self, token):
        self._run("add-generic-password -s %s -a %s -w %s -U" % (self.service, self.account, token))

    def delete(self):
        self._run("delete-generic-password -s %s -a %s" % (self.service, self.account))


class TokenStore:
    """The parts in order: the first that holds a token wins."""

    def __init__(self, parts):
        self.parts = list(parts)

    @classmethod
    def of(cls, names):
        return cls([EnvironmentToken(names.token_variable), KeychainToken(names.service)])

    def read(self):
        return next((found for found in (part.read() for part in self.parts) if found), None)
