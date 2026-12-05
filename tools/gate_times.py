"""
Where the push gate's time goes (P1568, #2230): `tools/check_commit.py` keeps each step's seconds in the store, and this
tool shows them.

    python3 tools/gate_times.py [--days N]

`<store>/gate-times.jsonl` holds one line per step a gate ran, all of one gate written at its end:

    {"step": "suite", "s": 372.1, "start": "2026-12-05T21:14:03+01:00", "commit": "2ca8490", "run": "story"}

`step` is archive, checks, drift, rows, suite, size, board, or gate (the whole); `s` is seconds from the monotonic clock;
`start` is the step's start with the machine's zone; `run` is story, quick or full. A write that fails is told in one
line and never changes the gate's exit code. The reader prints each step's runs, total and mean seconds and share,
largest total first, with a bar; a line that does not parse is counted, never dropped in silence.
A developer's tool, not the product: no Operation, no frontend (it measures the team's gate, P495).
"""

import argparse
import contextlib
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from spark.records import store  # noqa: E402

FILE = "gate-times.jsonl"
#: The whole gate's own line: not a step, so the chart's shares are of it and it is never counted twice.
WHOLE = "gate"
BAR_WIDTH = 30


def _stamp():
    """Now, with the machine's zone, in whole seconds (as the mutation ledger's `date`)."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


class GateTimes:
    """The steps of one gate in order; `lines` and `append` turn them into the file's lines."""

    def __init__(self):
        self.steps = []
        self.run = None  # story, quick or full: set when the gate knows it

    @contextlib.contextmanager
    def step(self, name):
        """Time the block, even when it raises or the gate returns inside it. No I/O."""
        start, began = _stamp(), time.monotonic()
        try:
            yield
        finally:
            self.steps.append((name, round(time.monotonic() - began, 1), start))

    def lines(self, commit, run):
        return [json.dumps({"step": name, "s": seconds, "start": start, "commit": commit, "run": run}, separators=(",", ":"))
                for name, seconds, start in self.steps]

    def append(self, path, commit, run):
        """Write the lines in one write; None when written, else the reason it was not. Never raises on the disk."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            end_last_line = "\n" if store._last_line_is_open(path) else ""  # one torn-line rule, the history's
            with open(path, "a", encoding="utf-8") as kept:
                kept.write(end_last_line + "".join(line + "\n" for line in self.lines(commit, run)))
        except (OSError, ValueError) as reason:
            return str(reason)
        return None


def read(path, days=None, now=None):
    """(records, broken): the file's parsed lines (those of the last `days` days when given) and the count that did not parse."""
    records, broken = [], 0
    if not path.is_file():
        return records, broken
    since = None if days is None else (now or datetime.now().astimezone()) - timedelta(days=days)
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            seconds, start = float(record["s"]), datetime.fromisoformat(record["start"])
            name = str(record["step"])
        except (ValueError, KeyError, TypeError):
            broken += 1
            continue
        if since is None or start >= since:
            records.append({"step": name, "s": seconds, "start": start})
    return records, broken


def table(records):
    """Rows (step, runs, total, mean, share, bar) by total seconds, largest first; share is of the steps' sum, the whole gate apart."""
    totals = {}
    for record in records:
        runs, total = totals.get(record["step"], (0, 0.0))
        totals[record["step"]] = (runs + 1, total + record["s"])
    parts = sum(total for name, (_, total) in totals.items() if name != WHOLE) or 1
    largest = max((total for _, total in totals.values()), default=0) or 1
    return [(name, runs, total, total / runs, 100 * total / parts, "#" * max(1, round(BAR_WIDTH * total / largest)) if total else "")
            for name, (runs, total) in sorted(totals.items(), key=lambda item: item[1][1], reverse=True)]


def report(path, days=None):
    """The lines the reader prints."""
    records, broken = read(path, days)
    if not records and not broken:
        return ["no gate times yet in %s" % path]
    out = []
    if records:
        first, last = min(r["start"] for r in records), max(r["start"] for r in records)
        gates = sum(1 for r in records if r["step"] == WHOLE)
        span = max((last - first).total_seconds() / 86400, 1)
        out.append("%d gates from %s to %s, %.1f a day" % (gates, first.date(), last.date(), gates / span))
        out.append("  %-9s %5s %9s %8s %6s" % ("step", "runs", "total s", "mean s", "share"))
        for name, runs, total, mean, share, bar in table(records):
            out.append("  %-9s %5d %9.0f %8.1f %5.0f%%  %s" % (name, runs, total, mean, share if name != WHOLE else 100, bar))
    if broken:
        out.append("%d line(s) did not parse and are not counted" % broken)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="Where the push gate's time goes: the steps' seconds that check_commit.py keeps in the store.")
    parser.add_argument("--days", type=int, help="read only the last N days (default: every line)")
    given = parser.parse_args(sys.argv[1:] if argv is None else argv)
    print("\n".join(report(store.home() / FILE, given.days)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
