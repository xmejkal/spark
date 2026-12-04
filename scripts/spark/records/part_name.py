"""The name of one write's `.part` (P1608): its own by process and by a random word, so a second writer never removes the first's live one."""

import os
import secrets

PART_SUFFIX = ".part"


def part_of(path):
    """The `.part` of one write of `path`, in its folder: `record.json.<pid>.<word>.part`."""
    return path.with_name("%s.%d.%s%s" % (path.name, os.getpid(), secrets.token_hex(4), PART_SUFFIX))
