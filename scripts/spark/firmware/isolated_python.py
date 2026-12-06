"""
One isolated Python child, started once for the firmware area (P1208): the import check starts one per module and the
project's own tests one for the whole run. Both reach it through the `run` of an OutsideWorld, so a test gives a Fake.
"""

import os
import re
import subprocess
import sys
from collections import namedtuple

# --- MVP ---
#: Value: what one child did. `timed_out` is True when it did not return in time, and then `returncode` is None and the
#: streams are empty; else `returncode`, `stdout` and `stderr` are the child's.
ChildRun = namedtuple("ChildRun", "timed_out returncode stdout stderr")
#: The names of the environment variables a child gets, and no others (P1678, after P1534's block list let SSH_AUTH_SOCK,
#: `*_AUTH`, PASSPHRASE and DATABASE_URL through): a project's own code runs in the child and is a stranger's. Each name
#: is a whole name (`fullmatch`, case kept), and the `LC_` names are the seven locale ones.
ALLOWED_NAME = re.compile(
    r"PATH"  # finds the programs the project's tests start
    r"|HOME"  # the home folder that tools and a test's `~` look up
    r"|LANG|LC_(?:ALL|CTYPE|COLLATE|MESSAGES|MONETARY|NUMERIC|TIME)"  # the text encoding and locale of what the child prints
    r"|TMPDIR"  # where `tempfile` makes a test's folders
    r"|TZ"  # the zone a test's times are read in
)


class IsolatedPython:
    """
    Adapter: starts `python3 -I -B SCRIPT ARGS...` through `run`, which runs a program as `subprocess.run` does
    (`OutsideWorld.run`), and says how it ended. -B: no __pycache__ in the person's folder. -I: the child's own folder and
    the current folder stay off sys.path, so a project cannot import the child's file. The child has no stdin to read, and only
    the environment variables of ALLOWED_NAME.
    """

    def __init__(self, run, environ=None):
        """`environ`: the environment the child starts from, kept to ALLOWED_NAME; the process's own (`os.environ`) when None."""
        self._run = run
        self._environ = os.environ if environ is None else environ

    def call(self, script, args, cwd, timeout_s):
        """The ChildRun of SCRIPT with ARGS inside the folder CWD, cut off after TIMEOUT_S seconds."""
        command = [sys.executable, "-I", "-B", str(script)] + [str(argument) for argument in args]
        try:
            done = self._run(command, cwd=str(cwd), capture_output=True, text=True, errors="replace",
                             stdin=subprocess.DEVNULL, timeout=timeout_s,
                             env={name: value for name, value in self._environ.items() if ALLOWED_NAME.fullmatch(name)})
        except subprocess.TimeoutExpired:
            return ChildRun(True, None, "", "")
        return ChildRun(False, done.returncode, done.stdout, done.stderr)
# --- end MVP ---
