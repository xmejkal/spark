"""What each module may know of a release of the app, with no release code loaded: its name, how a started program learns which one it is, and the
lock that one change at a time holds. The steps of an update are the module `releases` (`platform_base/release.py`). Stdlib only."""
import contextlib
import os
import re
from pathlib import Path

from platform_base.core.project_lock import locked_file

#: A release: a full commit ID of git (SHA-1, or SHA-256).
COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
#: A supervisor names the release here, its full commit, for what it starts and asks: a release folder or an image holds no git to ask.
RELEASE = "PLATFORM_RELEASE"
#: The lock of an update or a go-back, beside the record: one runs at a time on a machine.
LOCK = ".releases.lock"


@contextlib.contextmanager
def one_at_a_time(home):
    """The lock that an update, a go-back, a move of the store and the owner's own start and stop share. A ValueError when another one holds it."""
    held = locked_file(Path(home) / LOCK, wait=False)
    if held is None:
        raise ValueError("another update, go-back, start or stop of this app runs")
    try:
        yield
    finally:
        os.close(held)
