"""The write lock of a project (P1724): one flock on `<project>/.spark/write.lock`, so a second process or thread that writes the same project
is refused at once with `write_running`, never queued. `locked_file` is also what `edit_layout.save` locks its own file with."""

import contextlib
import fcntl
import os
import threading
from pathlib import Path

from spark.core import codes
from spark.core.errors import SparkError

#: What a run that writes a project says to a second one while the first runs (the code holds the fix).
WRITE_RUNNING_SENTENCE = "%s: another run that is not read-only is still running on this project"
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


class ProjectWriteLock:
    """The write lock of `project`, as the one place of a run that writes it: `take()` is true for the thread that holds it (again, as often as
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
        if not self.project.is_dir():  # a first `--keep` into a new folder: nothing to lock yet, and none is made
            return True
        try:
            (self.project / LOCK_FILE).parent.mkdir(exist_ok=True)
            fd = locked_file(self.project / LOCK_FILE, wait=False)
        except OSError:  # shortcut: a folder spark cannot write holds nothing, so the run's own write says what is wrong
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
            raise SparkError(WRITE_RUNNING_SENTENCE, name, code=codes.WRITE_RUNNING)
        try:
            yield
        finally:
            if not already:
                self.release()
