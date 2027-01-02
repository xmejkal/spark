"""The secrets of an app's server: an environment variable first, then the safe place of the system (`platform_base.keys`). And what `ps` says of a
recorded process. From spark's `servers/mcp/token_store.py`, with its names as parameters."""

import contextlib
import os
import signal
import sys

from platform_base.keys import (ACCOUNT, MIN_TOKEN_LENGTH, NAME_SHAPE, TOKEN_SHAPE, FileToken, KeychainToken, end_group, is_token,  # noqa: F401  as before
                                key_place, run_command, signal_group, write_private)

PATH_ACCOUNT, WEB_ACCOUNT = "path", "web"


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


def command_of(pid, runner=run_command):
    """What `ps` shows as the command of `pid` (its whole line: `-ww`, else Linux cuts it at `COLUMNS`), or None when no process has that pid."""
    code, said = runner(["ps", "-p", str(pid), "-o", "command=", "-ww"])
    return said.strip() or None if code == 0 else None


def ps_answers(runner=run_command):
    """Whether this computer can say what a process is."""
    return runner(["ps", "-p", str(os.getpid()), "-o", "command="])[0] != 127  # then `command_of` gives None for a process that runs, too


def end_recorded(pid, command, runner, kill, sleep):
    """End the process group that `pid` leads, as long as `ps` shows the whole `command` for it. True when it is gone, False when it stays also after SIGKILL."""
    for number in (signal.SIGTERM, signal.SIGKILL):
        with contextlib.suppress(OSError):  # it ended by itself just now
            kill(pid, number)
        for _ in range(20):
            if command_of(pid, runner) != command:
                return True
            sleep(0.1)
    return False


class EnvironmentToken:
    """Strategy: the token in an environment variable. A value that is no token counts as none."""

    def __init__(self, variable, environ=None):
        self.variable, self.environ = variable, os.environ if environ is None else environ

    def read(self):
        found = self.environ.get(self.variable, "").strip()
        return found if is_token(found) else None


def web_keeper(names, system=None):
    """Where `--keep-token` keeps the token of the page."""
    return key_place(names.service, WEB_ACCOUNT, system)


class TokenStore:
    """The parts in order: the first that holds a token wins."""

    def __init__(self, parts):
        self.parts = list(parts)

    @classmethod
    def of(cls, names):
        return cls([EnvironmentToken(names.token_variable), key_place(names.service)])

    def read(self):
        return next((found for found in (part.read() for part in self.parts) if found), None)
