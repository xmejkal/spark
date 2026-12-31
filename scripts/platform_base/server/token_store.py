"""Where the secrets of an app's server live: an environment variable, then the macOS Keychain; and the private files beside them.
The Keychain part takes a runner, so that a test never touches the real Keychain. A token goes to `security` through the stdin of
`security -i`, never through argv, which `ps` shows. From spark's `servers/mcp/token_store.py`, with its names as parameters."""

import contextlib
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

from platform_base.core.app_home import data_home_of
from platform_base.core.part_name import write_file
from platform_base.server.authenticator import MIN_TOKEN_LENGTH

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


def signal_group(pid, number):
    """Send `number` to the process group that `pid` leads. Windows has no such groups: there its own command ends the program and all that hangs on it, but not what a program started that has ended before."""
    if hasattr(os, "killpg"):
        os.killpg(pid, number)
    else:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], stdin=subprocess.DEVNULL, capture_output=True, check=False)


def end_group(child, seconds=5):
    """End `child`, which leads its own process group (`start_new_session`), and all that it started. A shell script that runs a program
    without `exec` (Homebrew's and Tailscale's own wrappers) leaves the program on when only the script is ended."""
    for number in (signal.SIGTERM, getattr(signal, "SIGKILL", signal.SIGTERM)):
        with contextlib.suppress(OSError):  # the group is empty already
            signal_group(child.pid, number)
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


def write_private(path, text):
    """`text` as the whole file `path`, readable by the person alone, and never inside a git work tree, where it could be committed.
    A write that fails halfway leaves the old file. A link at `path` is replaced, never written through."""
    path = Path(path).parent.resolve() / Path(path).name
    if any((parent / ".git").exists() for parent in path.parents):
        raise ValueError("%s is inside a git work tree: name a path outside it" % path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_file(path, text, private=True)


class EnvironmentToken:
    """Strategy: the token in an environment variable. A value that is no token counts as none."""

    def __init__(self, variable, environ=None):
        self.variable, self.environ = variable, os.environ if environ is None else environ

    def read(self):
        found = self.environ.get(self.variable, "").strip()
        return found if is_token(found) else None


class KeychainToken:
    """Strategy: the token in the macOS Keychain, under the name `service`."""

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


class FileToken:
    """Strategy: the token in a file that the person alone can read, on a computer with no Keychain, such as a Raspberry Pi."""

    def __init__(self, path):
        self.path = Path(path)

    def read(self):
        try:
            found = self.path.read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            return None
        return found if is_token(found) else None

    def write(self, token):
        with contextlib.suppress(OSError, ValueError):  # as the Keychain: who reads it after this sees that nothing was kept
            write_private(self.path, token + "\n")

    def delete(self):
        with contextlib.suppress(FileNotFoundError):  # any other fault is said: a token that stays still opens the page
            self.path.unlink()


def web_keeper(names, system=None):
    """Where `--keep-token` keeps the token of the page: the Keychain on a Mac, else the file `web-token` beside the app's store."""
    if (sys.platform if system is None else system) == "darwin":
        return KeychainToken(names.service, account=WEB_ACCOUNT)
    return FileToken(data_home_of(names.service) / "web-token")


class TokenStore:
    """The parts in order: the first that holds a token wins."""

    def __init__(self, parts):
        self.parts = list(parts)

    @classmethod
    def of(cls, names):
        return cls([EnvironmentToken(names.token_variable), KeychainToken(names.service)])

    def read(self):
        return next((found for found in (part.read() for part in self.parts) if found), None)
