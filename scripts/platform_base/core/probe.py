"""A health check of an app: a probe returns (status, observed), or (status, observed, numbers), and `run_check` makes its Check. The status card shows it (`status`),
and each adapter of a port has a probe (`ports`)."""

import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

#: The words of a check's status, as the health check format has them, best first.
STATUSES = ("pass", "warn", "fail")
#: A path anywhere in a probe's text (a web address is no path), so the check hides that text.
PATH_IN_TEXT = re.compile(r"(?:^|[\s(=:'\"])(?:~/|/[^/\s]+/|[A-Za-z]:[\\/])|file:")
#: What a number is called: plain small words, so that no name, path or address of the person comes out as one.
COUNTED = re.compile(r"[a-z][a-z ]{0,40}")
HIDDEN = "its text names a path, so it is not shown"


@dataclass(frozen=True)
class Check:
    """Value: one health check's answer. `status` is one of STATUSES; `observed` is a short text a person reads, and `numbers` a few counts
    or sizes by their plain names ({"things": 12}). A number that is not known has no row."""

    name: str
    status: str
    observed: str
    numbers: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.name.strip():
            raise ValueError("a check has a name")
        if self.status not in STATUSES:
            raise ValueError("a check's status is one of %s, not %r" % (", ".join(STATUSES), self.status))


def is_number(value):
    """Whether `value` is a number that a check can show: finite, and no yes or no."""
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:  # a whole number that no float holds
        return False


def _known(numbers):
    """The numbers that a check can show, of whatever a probe gave as them."""
    return {name: number for name, number in numbers.items() if isinstance(name, str) and COUNTED.fullmatch(name) and is_number(number)} if isinstance(numbers, dict) else {}


def run_check(name, probe):
    """The Check of `probe()`, which returns (status, observed) and can add its numbers. A probe that raises fails, with its error as the text,
    so one broken check never hides the others. Only the error's type is shown: its text may name a path or a secret."""
    try:
        status, observed, *more = probe()
        return Check(name, status, HIDDEN if PATH_IN_TEXT.search(str(observed)) else str(observed),
                     _known(more[0]) if more else {})
    except Exception as error:  # noqa: BLE001  a status reports every failure; it never crashes on one
        return Check((name or "").strip() or "unnamed", "fail", type(error).__name__)


def store_probe(folder):
    """A probe: whether the store's folder (a path, or a store with `home`) can be written. It writes nothing and names
    no path."""
    def probe():
        here = Path(folder if isinstance(folder, (str, Path)) else folder.home)
        while not here.exists() and here != here.parent:  # the first write makes the folders that are not there yet
            here = here.parent
        return ("pass", "writable") if here.is_dir() and os.access(here, os.W_OK) else ("fail", "not writable")
    return probe
