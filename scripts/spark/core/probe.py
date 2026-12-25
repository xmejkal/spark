"""A health check of an app: a probe returns (status, observed), and `run_check` makes its Check. The status card shows it (`status`),
and each adapter of a port has a probe (`ports`)."""

import os
import re
from dataclasses import dataclass
from pathlib import Path

#: The words of a check's status, as the health check format has them, best first.
STATUSES = ("pass", "warn", "fail")
#: A path anywhere in a probe's text (a web address is no path), so the check hides that text.
PATH_IN_TEXT = re.compile(r"(?:^|[\s(=:'\"])(?:~/|/[^/\s]+/|[A-Za-z]:[\\/])|file:")
HIDDEN = "its text names a path, so it is not shown"


@dataclass(frozen=True)
class Check:
    """Value: one health check's answer. `status` is one of STATUSES; `observed` is a short text a person reads."""

    name: str
    status: str
    observed: str

    def __post_init__(self):
        if not self.name.strip():
            raise ValueError("a check has a name")
        if self.status not in STATUSES:
            raise ValueError("a check's status is one of %s, not %r" % (", ".join(STATUSES), self.status))


def run_check(name, probe):
    """The Check of `probe()`, which returns (status, observed). A probe that raises fails, with its error as the text,
    so one broken check never hides the others. Only the error's type is shown: its text may name a path or a secret."""
    try:
        status, observed = probe()
        return Check(name, status, HIDDEN if PATH_IN_TEXT.search(str(observed)) else str(observed))
    except Exception as error:  # noqa: BLE001  a status reports every failure; it never crashes on one
        return Check((name or "").strip() or "unnamed", "fail", type(error).__name__)


def store_probe(folder):
    """A probe: whether the store's folder (a path, or a store with `home`) can be written. It writes nothing and names
    no path."""
    def probe():
        folder_path = Path(getattr(folder, "home", folder))
        here = folder_path if folder_path.exists() else folder_path.parent
        return ("pass", "writable") if os.access(here, os.W_OK) else ("fail", "not writable")
    return probe
