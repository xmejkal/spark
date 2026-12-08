"""The write lock of a project (P1724): one flock on `<project>/.spark/write.lock`, so a second process or thread that writes the same project
is refused at once with `write_running`, never queued. `locked_file` is also what `edit_layout.save` locks its own file with."""

import contextlib
import fcntl
import os
import threading
from pathlib import Path

from spark.core import codes
from spark.core.errors import SparkError

LOCK_FILE = Path(".spark") / "write.lock"


def locked_file(path, wait=True):
    """The descriptor of `path` (made when new) with an exclusive flock on it, which closing releases; with `wait` false, None at once when
    another descriptor holds it. The file holds no byte and is never deleted: deleting it lets two holders hold two inodes."""
    fd = os.open(path, os.O_CREAT | os.O_RDWR)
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
    it asks) or when it is free, else false at once. `release()` does nothing in a thread that does not hold it. `held(name)` takes it for a
    block and refuses with `write_running` when it cannot, and gives back only what it took itself."""

    _held = {}  # (thread, project) -> descriptor

    def __init__(self, project):
        self.project = Path(project).resolve()

    @property
    def _key(self):  # per call: the web's one slot is made in one thread and taken in others
        return (threading.get_ident(), self.project)

    def take(self):
        if self._key in self._held:
            return True
        try:
            fd = locked_file(self.project / LOCK_FILE, wait=False)
        except OSError:  # no `.spark` (a new folder, or no project: the lock makes none) or unwritable: hold nothing, the run's own write says
            return True
        if fd is None:
            return False
        self._held[self._key] = fd
        return True

    def release(self):
        fd = self._held.pop(self._key, None)
        if fd is not None:
            os.close(fd)

    @contextlib.contextmanager
    def held(self, name):
        already = self._key in self._held
        if not already and not self.take():
            raise write_running(name)
        try:
            yield
        finally:
            if not already:
                self.release()
