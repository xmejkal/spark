#!/usr/bin/env python3
"""
The Prague time now, to paste into a message (P1749, R12.2 "Stamp, never type"). A session has no clock, so a time it
types runs ahead of the real one: a time in a card comment, a handoff or a note is pasted from this, in the same command.

    python3 tools/now.py    # 2026-12-08T09:14:03+01:00
"""

import argparse
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from platform_base.core.clock import SystemClock  # noqa: E402

HELP = ("print the Prague time (Europe/Prague) now, to the second, with its offset, for example "
        "2026-12-08T09:14:03+01:00. A time in a card comment, a handoff or a note is pasted from this output, in the "
        "same command, and never typed. It exits 0")


def stamp_now(clock=SystemClock):
    """The clock's time in Europe/Prague, ISO 8601 to the second, with the offset (P1749)."""
    # Not zone_time.stamp: that one keeps the machine's zone for the store; this one is Prague on any machine.
    return clock.now().astimezone(ZoneInfo("Europe/Prague")).isoformat(timespec="seconds")


def main(argv=None, clock=SystemClock):
    argparse.ArgumentParser(description=HELP).parse_args(argv)
    print(stamp_now(clock))
    return 0


if __name__ == "__main__":
    sys.exit(main())
