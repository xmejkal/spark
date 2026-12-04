"""The name of one write's `.part` (P1608): its own by process and by a random word, so a second writer never removes the first's live one."""

import contextlib
import glob
import os
import re
import secrets

PART_SUFFIX = ".part"
#: What follows the file's name in a `.part` that `part_of` made: `.<pid>.<word>.part`.
OWN_PART = re.compile(r"\.(\d+)\.[0-9a-f]{8}" + re.escape(PART_SUFFIX))


def part_of(path):
    """The `.part` of one write of `path`, in its folder: `record.json.<pid>.<word>.part`."""
    return path.with_name("%s.%d.%s%s" % (path.name, os.getpid(), secrets.token_hex(4), PART_SUFFIX))


def _alive(pid):
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, OverflowError, ValueError):  # a pid that no process can have
        return False
    except PermissionError:  # the process is there, another user's
        pass
    return True


def clear_dead_parts(path):
    """Remove the `.part` files of `path` that a killed write left: those whose process id is gone, never one whose process lives. Only a
    regular file or a link goes, and a failure never stops the write. On a folder shared across machines (NFS, a synced folder) a live
    writer's pid can look dead; spark's projects are local."""
    for part in path.parent.glob(glob.escape(path.name) + ".*" + PART_SUFFIX):
        found = OWN_PART.fullmatch(part.name[len(path.name):])
        if found and (part.is_symlink() or part.is_file()) and not _alive(int(found.group(1))):
            with contextlib.suppress(OSError):
                part.unlink(missing_ok=True)
