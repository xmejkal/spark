"""
Times as spark stores and says them (P291, P315, P401): in the machine's zone, with the zone. A module with no spark
imports, so that the store's readers and the grant both use it without importing each other.
"""

import datetime

from platform_base.core.language import later, t


def parsed(iso):
    """The moment of an ISO 8601 text. Python reads a Z after a time (UTC) only from 3.11, so it becomes +00:00 here. A Z after a
    day alone stays, and is refused."""
    ends = isinstance(iso, str) and iso.endswith("Z") and len(iso) > len("2026-12-18Z")
    return datetime.datetime.fromisoformat(iso[:-1] + "+00:00" if ends else iso)


def stamp(moment):
    """A time as the store keeps it: ISO 8601 to the second, in the machine's zone, with the zone."""
    return moment.astimezone().isoformat(timespec="seconds")


def say_in_local_zone(iso):
    """A stored time with its zone, said in the machine's zone (P315): a grant kept in UTC before P291 too."""
    return stamp(parsed(iso))


def with_zone(iso):
    """`iso` when it is a time that parses and carries its zone, else None: a time `is_after` can compare."""
    try:
        return iso if parsed(iso).tzinfo else None
    except (TypeError, ValueError):
        return None


def is_after(moment, since):
    """True when the time `moment` is later than `since`, both ISO with their zones; a time that does not parse, or that
    carries no zone against one that does, is not after."""
    try:
        return parsed(moment) > parsed(since)
    except (TypeError, ValueError):
        return False


#: The twelve month words (P1062): the one list for a day said in words, here, in `wired_board.day_of` and in the page
#: script's words block.
MONTHS = (later("Jan"), later("Feb"), later("Mar"), later("Apr"), later("May"), later("Jun"), later("Jul"), later("Aug"), later("Sep"), later("Oct"), later("Nov"), later("Dec"))


def day_and_time(iso):
    """A stored time said as "23 Nov 2026, 14:18" in the machine's zone (P1062); a time that does not parse, as written."""
    try:
        moment = parsed(iso).astimezone()
    except (TypeError, ValueError):
        return iso
    return t("%d %s %d, %02d:%02d") % (moment.day, t(MONTHS[moment.month - 1]), moment.year, moment.hour, moment.minute)
