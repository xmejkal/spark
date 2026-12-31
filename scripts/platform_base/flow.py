"""
The flow of any item: stages with limits, how long each item is in its stage, who does it, and a change log that says who
changed what. An app says what its items are and reads them from its own store. `items` here is {item id: item}, in the
app's own order, and an item is {"stage": its stage or None, "since": the ISO time it came to that stage or None,
"waiting": whom it waits for or None, "done": True when its work in that stage is finished and it waits to be pulled}.
This module holds no app's words.

An app may split stages into two halves, doing and done, and names them in `split`. A limit counts both halves.

`days`, `pulls` and STAGE_TOO_LONG hold no lanes and no stage names: the app says which stages are marked old and which are
low.
"""
import contextlib
import json
import os
from datetime import date
from pathlib import Path

from platform_base.core.clock import SystemClock
from platform_base.core.project_lock import locked_file
from platform_base.core.zone_time import parsed

#: The verbs of a change log row. A `found` row is the first sight of an item.
FOUND, MOVED, DOER = "found", "moved", "doer"
#: The verbs of a run on an item: somebody started working on it, stopped, or stopped with an error.
STARTED, STOPPED, FAILED = "started", "stopped", "failed"
#: A run with no end after this many hours is not shown as working: whoever ran it is gone.
RUN_GONE_HOURS = 4
#: An item more than this many days in its stage is marked, in the stages the app names.
STAGE_TOO_LONG = 7


class ChangeLog:
    """One JSON line per change: at (with its zone), who, verb, subject, from, to.

    `where` is the log's file. With `key`, `where` is a store (`read`, and `write` with `was`) that holds the log under that
    key: a row added while somebody else writes it is refused (`store_changed`), never lost. The monthly ledger of paid calls takes the
    file form alone."""

    def __init__(self, where, clock=SystemClock(), key=None):
        self.path = Path(where) if key is None else None
        self.store, self.key, self.clock = None if key is None else where, key, clock
        #: The damaged lines that the last rows() left out.
        self.skipped = 0

    def _held(self):
        """The log's bytes, or None when there is no log yet."""
        if self.key is not None:
            return self.store.read(self.key)
        return self.path.read_bytes() if self.path.is_file() else None

    def rows(self):
        """Every row that can be read. A damaged line is left out and counted in `skipped`, never deleted."""
        lines = (self._held() or b"").decode("utf-8", errors="replace").splitlines()
        found, self.skipped = [], 0
        for line in lines:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                row["verb"], row["subject"], row["to"]
            except (ValueError, KeyError, TypeError, IndexError):
                self.skipped += 1
                continue
            found.append(row)
        return found

    def add(self, who, verb, subject, before, after):
        row = {"at": self.clock.now().isoformat(timespec="seconds"), "who": who, "verb": verb, "subject": subject,
               "from": before, "to": after}
        held = self._held()
        line = ("\n" if held and not held.endswith(b"\n") else "") + json.dumps(row) + "\n"
        if self.key is not None:
            self.store.write(self.key, (held or b"") + line.encode("utf-8"), was=held)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as out:
            out.write(line)

    @contextlib.contextmanager
    def alone(self):
        """No other `alone` holds the log's file in this block. A log in a store has no file: there the run's own write lock holds the others off."""
        if self.key is not None:
            yield
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        open(self.path, "a").close()  # made as `add` makes it, and not with the lock's own rights
        held = locked_file(self.path)  # the log itself: rows are only added to it, so it is never another file
        try:
            yield
        finally:
            os.close(held)


def record(log, who, items):
    """Write a row for each item that the log does not hold at its stage, and return those rows' (id, before, after)."""
    if not _changes(log, items)[1]:
        return []
    with log.alone():  # another program may have written them since that look
        known, changed = _changes(log, items)
        for subject, before, after in changed:
            log.add(who, MOVED if subject in known else FOUND, subject, before, after)
    return changed


def _changes(log, items):
    """({subject: the stage that the log holds}, the (id, before, after) of each item that is not at its stage)."""
    known = {row["subject"]: row["to"] for row in log.rows() if row["verb"] in (FOUND, MOVED)}
    return known, [(i, known.get(i), item["stage"]) for i, item in items.items() if i not in known or known[i] != item["stage"]]


def _hours_ago(at, now):
    """Hours from the ISO time `at` to `now`, or None when `at` is no time with its zone."""
    try:
        return (now - parsed(at)).total_seconds() / 3600
    except (TypeError, ValueError):
        return None


def working(rows, now):
    """
    Who is on which item now, from a change log's run rows: {subject: {"who", "state": "working" or "failed", "at"}}. A
    run is one `started` row until the next `stopped` or `failed` row of the same subject and who. A failure is shown
    until somebody starts on the item again, or until a run on it is as old as RUN_GONE_HOURS.
    """
    runs, failed = {}, {}
    for row in rows:
        verb, subject, who, at = row["verb"], row["subject"], row.get("who"), row.get("at")
        if verb == STARTED:
            runs.setdefault((subject, who), []).append(at)
            failed.pop(subject, None)
        elif verb in (STOPPED, FAILED):
            if runs.get((subject, who)):
                runs[(subject, who)].pop()
            if verb == FAILED:
                failed[subject] = {"who": who, "state": "failed", "at": at}

    def fresh(at):
        hours = _hours_ago(at, now)
        return hours is not None and hours < RUN_GONE_HOURS

    said = {subject: run for subject, run in failed.items() if fresh(run["at"])}
    for (subject, who), starts in runs.items():
        if starts and fresh(starts[-1]):
            said[subject] = {"who": who, "state": "working", "at": starts[-1]}
    return said


def days(since, today):
    """Whole days from an ISO date or timestamp to `today`, or None when `since` is None. A time with a zone counts from its day in this machine's zone."""
    if since is None:
        return None
    moment = parsed(since)
    return (today - (moment.astimezone() if moment.tzinfo else moment).date()).days


def _limit(limits, stage):
    limit = limits.get(stage)
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
        raise ValueError("the limit of %s must be a whole number above 0, not %r" % (stage, limit))
    return limit


def _held(items, stage, but=None):
    """How many open items stage `stage` holds, without item `but`: a closed item takes no place in a stage."""
    return sum(1 for i, item in items.items() if item["stage"] == stage and i != but and not item.get("closed"))


def summary(items, stages, limits, today, rows=(), marked=()):
    """
    One entry per stage of `stages`, in order: its count, its limit (None: none set), whether it is over, and its items
    with `days` in the stage (None: not known), `old` (more than STAGE_TOO_LONG days, only in a stage of `marked`) and
    `doer` (from the change log's `rows`). An item of no listed stage comes under a last entry whose stage is None.
    """
    doers = {row["subject"]: row["to"] for row in rows if row["verb"] == DOER}

    def entry(stage, ids):
        limit = _limit(limits, stage)
        held = []
        for i in ids:
            age = days(items[i].get("since"), today)
            held.append({"id": i, "days": age, "old": stage in marked and age is not None and age > STAGE_TOO_LONG, "doer": doers.get(i),
                         "waiting": items[i].get("waiting"), "done": bool(items[i].get("done"))})
        return {"stage": stage, "count": len(held), "limit": limit, "over": limit is not None and _held(items, stage) > limit,
                "items": held}

    out = [entry(stage, [i for i, item in items.items() if item["stage"] == stage]) for stage in stages]
    rest = [i for i, item in items.items() if item["stage"] not in stages]
    return out + [entry(None, rest)] if rest else out


def _can_go(items, stage, split):
    """The open items of `stage` that a later stage may take: none that waits, and of a split stage only the done ones."""
    return [i for i, item in items.items() if item["stage"] == stage and not item.get("closed") and not item.get("waiting")
            and (stage not in split or item.get("done"))]


def ready_to_move(items, chain, limits, split=(), queues=()):
    """
    What can move on now: (the next stage, the items, the stage they are in, its free places or None for no limit), for
    each stage of `chain` whose next one has room. The items are those done in a split stage, and those of a `queues`
    stage, where work is only kept until it is taken.
    """
    said = []
    for before, stage in zip(chain, chain[1:]):
        if before not in split and before not in queues:
            continue
        ids, limit = _can_go(items, before, split), _limit(limits, stage)
        free = None if limit is None else limit - _held(items, stage)
        if ids and (free is None or free > 0):
            said.append((stage, ids, before, free))
    return said


def pulls(items, chain, low=None, split=()):
    """
    What to pull now. `chain` names the stages that work is pulled through, first to last. For each stage after the first
    that holds no item, or no more than `low[stage]` items: (the stage, the item to pull or None, the stage it comes from
    or None, how many the stage holds). The item is the top one of the nearest earlier stage that holds one that is not
    closed and waits for nobody, and of a split stage a done one, so an empty stage's pull goes on upstream. An item is
    named once, at the stage nearest the end.
    """
    free = {i: item for i, item in items.items() if not item.get("closed")}
    said, named = [], set()
    for at in range(len(chain) - 1, 0, -1):
        held = sum(1 for item in free.values() if item["stage"] == chain[at])
        if held > (low or {}).get(chain[at], 0):
            continue
        source = next(((i, before) for before in reversed(chain[:at]) for i in _can_go(free, before, split)), (None, None))
        if source[0] is not None and source[0] in named:
            continue
        named.add(source[0])
        said.append((chain[at],) + source + (held,))
    return said[::-1]


def finish_first(items, limits, waiting_limit=None):
    """
    What must be finished before anything new is pulled: (stage, held, limit) for each stage that holds more open items
    than its limit, and (None, held, limit) when more than `waiting_limit` open items wait for somebody. Empty: pull.
    """
    free = [item for item in items.values() if not item.get("closed")]
    counted = [(stage, _held(items, stage), _limit(limits, stage)) for stage in limits]
    counted.append((None, sum(1 for item in free if item.get("waiting")), _limit({"waiting": waiting_limit}, "waiting")))
    return [(stage, held, limit) for stage, held, limit in counted if limit is not None and held > limit]


def move_refused(items, limits, subject, stage):
    """Why item `subject` must not move to `stage` now, or None: a full stage takes no item, so work is pulled."""
    limit = _limit(limits, stage)
    held = _held(items, stage, but=subject)
    if limit is None or (subject in items and items[subject]["stage"] == stage) or held < limit:
        return None
    return "%s is full (%d of %d): finish an item there first" % (stage, held, limit)
