"""The one whole-file write of the platform, `write_file`, and the name of its `.part` (P1608): its own by process and by a random
word, so a second writer never removes the first's live one."""

import contextlib
import glob
import os
import re
import secrets
import stat
import time
from pathlib import Path

PART_SUFFIX = ".part"
#: What follows the file's name in a `.part` that `part_of` made: `.<pid>.<word>.part`.
OWN_PART = re.compile(r"\.(\d+)\.[0-9a-f]{8}" + re.escape(PART_SUFFIX))


def part_of(path):
    """The `.part` of one write of `path`, in its folder: `record.json.<pid>.<word>.part`."""
    return path.with_name("%s.%d.%s%s" % (path.name, os.getpid(), secrets.token_hex(4), PART_SUFFIX))


#: Whether this is Windows, for the few places that must go its way: there an open file keeps its name, and holds its folder in its place.
WINDOWS = os.name == "nt"


def _alive(pid):
    if WINDOWS:  # a signal 0 is Ctrl-C there
        return _alive_on_windows(pid)
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, OverflowError, ValueError):  # a pid that no process can have
        return False
    except PermissionError:  # the process is there, another user's
        pass
    return True


def _alive_on_windows(pid):
    import ctypes
    if pid >= 2 ** 32:
        return False
    system = ctypes.WinDLL("kernel32", use_last_error=True)
    system.OpenProcess.restype = ctypes.c_void_p
    held = system.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE: the right to wait for its end
    if not held:
        return ctypes.get_last_error() == 5  # it is there, and another user's
    try:
        return system.WaitForSingleObject(ctypes.c_void_p(held), 0) != 0  # 0: it has ended
    finally:
        system.CloseHandle(ctypes.c_void_p(held))


def past_a_reader(change, *names):
    """`change(*names)`, such as `os.replace`. Windows refuses it while a reader or a virus scanner has the file open: it waits for them, a second at most."""
    for _ in range(100 if WINDOWS else 0):
        try:
            return change(*names)
        except PermissionError:
            time.sleep(0.01)
    return change(*names)


def clear_dead_parts(path):
    """Remove the `.part` files of `path` that a killed write left: those whose process id is gone, never one whose process lives. Only a
    regular file or a link goes, and a failure never stops the write. On a folder shared across machines (NFS, a synced folder) a live
    writer's pid can look dead; spark's projects are local."""
    for part in path.parent.glob(glob.escape(path.name) + ".*" + PART_SUFFIX):
        found = OWN_PART.fullmatch(part.name[len(path.name):])
        if found and (part.is_symlink() or part.is_file()) and not _alive(int(found.group(1))):
            with contextlib.suppress(OSError):
                part.unlink(missing_ok=True)


#: What a write says when a `.part` is taken by a link, a folder or a FIFO, or made again by another run (P1054).
PART_IN_THE_WAY = ("%s is in the way: a write makes a new file there before the file takes its name, and never writes through a "
                   "link, a folder or a FIFO — delete it if it is not yours")
PART_BEING_WRITTEN = "%s is being written by another run: run it again once that one is done"


class PartTakenError(FileExistsError):
    """Error: a `.part` taken by a link, a folder, a FIFO or another run (P1054). An OSError, so each caller of a write answers it."""


def clear_part(part):
    """Remove the regular `.part` a killed write left, and refuse anything else there. One gone was renamed by another run."""
    with contextlib.suppress(FileNotFoundError):
        if not stat.S_ISREG(os.lstat(part).st_mode):
            raise PartTakenError(PART_IN_THE_WAY % part) from None
        os.unlink(part)


def new_part(part, mode):
    """The descriptor of `part`, made new at `mode` (P1054): O_EXCL never follows a link, so nothing outside is written."""
    for _ in range(2):
        try:
            return os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)  # O_EXCL also refuses a link at the name
        except FileExistsError:
            clear_part(part)
    raise PartTakenError(PART_BEING_WRITTEN % part)


def write_file(path, data, private=False, replace=None):
    """`data` (str as UTF-8, or bytes) as the whole file `path`, whose folder is there, and whether it changed. Equal bytes write
    nothing, so a retried write changes nothing. Else the bytes go to this write's own `.part`, made new (a private one at 0600
    before it holds a byte), synced and renamed over `path` with `replace` (default `os.replace`): a write that fails halfway
    leaves the old file whole and no `.part`. A link or a FIFO at `path` is replaced, never written through. A link, a folder or
    a FIFO at the fixed `<name>.part` that older writers used is PartTakenError; a file a killed write left there or under its
    own name is removed first. Every OSError is the caller's to answer."""
    path, data = Path(path), data.encode("utf-8") if isinstance(data, str) else data
    clear_part(path.with_name(path.name + PART_SUFFIX))
    clear_dead_parts(path)
    if not path.is_symlink() and path.is_file() and path.read_bytes() == data:
        if private:
            os.chmod(path, 0o600)
        return False
    part = part_of(path)
    descriptor = new_part(part, 0o600 if private else 0o666)  # before the try: a `.part` it refused is never removed
    try:
        with open(descriptor, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())  # else a power cut can leave the new name on an empty file
        replace(part, path) if replace else past_a_reader(os.replace, part, path)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    return True
