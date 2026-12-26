"""The write lock of a project (P1724): one flock on the project folder itself, so a second process or thread that writes the same project
waits `WAIT` seconds at most, and is then refused with `write_running`. `locked_file` is also what `edit_layout.save` locks its own file with."""

import contextlib
import fcntl
import os
import re
import threading
import time
from pathlib import Path

from platform_base.core import codes
from platform_base.core.errors import SparkError, permission_denied, refused_by_system

#: How long a writer waits for another one, in seconds. A person's press and an agent's line write for a few milliseconds each, so the two of them
#: never refuse each other; a run that takes long, such as a build, still refuses the next one.
#: shortcut: over HTTP each waiting writer holds one of the server's 40 threads, so with more writers than that a read waits too; queue the writes before that many share one app
WAIT = 2


def locked_file(path, wait=True, flags=os.O_CREAT | os.O_RDWR):
    """The descriptor of `path` (by default a file, made when new; it holds no byte and is never deleted, since deleting it lets two holders
    hold two inodes) with an exclusive flock on it, which closing releases; with `wait` false, None at once when another descriptor holds it."""
    fd = os.open(path, flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    except BaseException:
        os.close(fd)
        raise
    return fd


def write_running(name):
    """The SparkError of run `name` that finds the project's write lock held (the code holds the fix)."""
    return SparkError("%s: another run that is not read-only is still running on this project", name, code=codes.WRITE_RUNNING)


class ProjectWriteLock:
    """Service: the write lock of `project`, the one place of a run that writes it: `take()` is true for the thread that holds it (again, as often as
    it asks) or when it is free within `WAIT`, else false. `release()` does nothing in a thread that does not hold it. `held(name)` takes it for a
    block and refuses with `write_running` when it cannot, and gives back only what it took itself. With a `job` (`Operation.own_lock`) both take the
    lock of that job alone, a file `.<job>.lock` in the folder: it holds up another run of the job and no other write. `release()` gives back all."""

    _held = {}  # (thread, project, job or None) -> descriptor

    def __init__(self, project):
        self.project = Path(project).resolve()

    def _key(self, job):  # per call: the web's one slot is made in one thread and taken in others
        return (threading.get_ident(), self.project, job)

    def take(self, job=None):
        if self._key(job) in self._held:
            return True
        until = time.monotonic() + WAIT
        # the folder itself, so a project with no `.spark` is held too, and nothing is made; a lock of a job is a file, as the store's own is
        target = {"path": self.project, "flags": os.O_RDONLY} if job is None else {"path": self.project / (".%s.lock" % re.sub(r"\W", "-", job))}
        try:
            while (fd := locked_file(**target, wait=False)) is None and time.monotonic() < until:
                time.sleep(0.005)  # flock itself has no time limit
        except FileNotFoundError:  # a first `--keep` into a folder that is not made yet: nothing to hold
            return True
        except PermissionError as denied:  # P1802: a folder the system refuses is a refusal, not a crash
            raise (permission_denied(denied) if refused_by_system(denied) else denied) from None
        if fd is None:
            return False
        self._held[self._key(job)] = fd
        return True

    def release(self):
        for key in list(self._held):
            if key[:2] == self._key(None)[:2]:
                os.close(self._held.pop(key))

    @contextlib.contextmanager
    def held(self, name, job=None):
        already = self._key(job) in self._held
        if not already and not self.take(job):
            raise write_running(name)
        try:
            yield
        finally:
            fd = None if already else self._held.pop(self._key(job), None)  # none too when the folder was not made yet
            if fd is not None:
                os.close(fd)
