#!/usr/bin/env python3
"""
The state of the work at every session start, the day-close (P102c; docs/2026-10-05-session-status-design.md) and a
card's move (P1021).

    board.py status [--when-in DIR ...]          # both boards in a dozen lines; nothing outside the named folders
    board.py list [--json]                       # every card of both boards as JSON, from the saved read (P2112)
    board.py close [--date D] [--dry-run] LINE|- # the day-close, as a status update on the spark board
    board.py move CARD STAGE [--waiting-on WHO] [--dry-run]  # a card's move, the gate's limits checked first (P1021)

It reads the boards through the PO's own gh login: board_read.py's one GraphQL query per 100 items
of a board, page after page until the whole board is read, 1 point a page (GitHub allows 5,000 GraphQL points an hour,
shared with everything else), REST for pull requests. The working days come from local git, so
being offline costs the status, never the session: every call gives up after STATUS_TIMEOUT seconds. It writes only
the day-close and a card's move. A move checks the gate's limits on a copy of the board first (move_problems()), and
writes the Status, and Waiting on and Waiting since with --waiting-on, only when no new sentence of the gate names the
card. A move reads no inflow. The status, the list, the close and a move's limit check read the boards through a saved read, kept in
the cache folder (board_read.cache_home()) for SPARK_BOARD_READ_SECONDS seconds (120; 0 is off) and ended by a move that is not a dry run or a close that posted
(board_read.SavedBacklogReader, P2031); a move reads its own card fresh. Every verb ends with one line of what its reads cost in GraphQL points, "board: the board
read cost N GraphQL points in C calls; R of L left this hour" (check_backlog.cost_line, P1987).

The status and the close also print two lines (P1020): the inflow, "filed in 7 days: N, closed: M", from one more
GraphQL query of two searches, and the retro's age, "last retro: R11, D days ago", from scrum/RETROSPECTIVES.md. Either
one slipping puts the close at risk. The close ends with the time it was written (P1749). The status names each Discovery or Design card more than
7 days in its stage in one line marked `!` (P1750, R12.3); the close is not at risk over it.

The status also shows a view of the release (P1838), from the same board read, with no new query: `next:`, the
release's done count and open cards, the cards filed since the last close with the bugs found, and the last walk of each
phase from `walks.jsonl` in the store (P1839 writes it). Each block that cannot run says so alone. Two lines more (P1847):
`later:`, one line for each version slice after the release's with its open cards, and `gaps:`, the phases whose last walk
is missing or did not pass; neither says that a phase works.
"""

import argparse
import contextlib
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_backlog  # noqa: E402
from now import stamp_now  # noqa: E402
import board_read  # noqa: E402
from board_read import FAILURES, RATE, Unreadable, asked, cause, to_items, unread  # noqa: E402
from spark.core.outcomes import COULD_NOT_RUN  # noqa: E402
from spark.flow.flow_codes import PHASES  # noqa: E402  (the walk's phases: the product's one list)
from spark.records import store  # noqa: E402

OWNER = "xmejkal"
#: Each board: its name in the status, its project number, the repository it holds (P102a's spec §2).
BOARDS = (("spark", 2, "spark"), ("bin", 1, "sisuo-brain-transplant"))
SPARK_NUMBER = {name: number for name, number, _ in BOARDS}["spark"]  #: spark's project number, the board a saved read is told by (P2031)
#: More days than this waiting on the PO is named (the weekly look, P102a's spec §3).
WAIT_TOO_LONG = 3
#: A Discovery or Design card more than this many days in its stage is named (R12.3, P1750).
STAGE_TOO_LONG = 7
UNDATED = check_backlog.UNDATED  #: an undated wait sorts after every dated one, as in the gate's waiting sentence
READY_LOW = 2  #: at two Ready pulls its next card from the column before (the spec's cadences: "Ready is down to two")
#: The stages a session pulls through, each from the nearest one before it that holds a card: kanban pull (the PO,
#: 2026-12-04, 2026-12-05 and 2026-12-08, P1787: "whenever there's nothing in a column ... it pulls it from the top of
#: the previous one"). Review fills from Build and is never pulled into.
PULLS = ("Idea", "Discovery", "Design", "Ready", "Build")
TRIAL_CHECK = "2026-11-02"
#: Seconds each gh call may take at a session start before the status is skipped; a close may wait longer.
STATUS_TIMEOUT = 8
CLOSE_TIMEOUT = 60
#: The inflow counts the issues filed and closed in this many calendar days, today included (P1020).
INFLOW_DAYS = 7
#: A retro older than this many days puts the close at risk (P1020, the PO in R11.1).
RETRO_DAYS = 7
#: The inflow's one query: two searches by their aliases, each asking only for its count.
INFLOW = ("query($filed:String!,$closed:String!){" + RATE + " filed:search(type:ISSUE,query:$filed,first:0){issueCount} "
          "closed:search(type:ISSUE,query:$closed,first:0){issueCount}}")
#: A retro's heading in scrum/RETROSPECTIVES.md: "## R11 — 2026-11-22, on 33 days after R10".
RETRO_HEADING = re.compile(r"^## (R(\d+)) — (\d{4}-\d{2}-\d{2})", re.MULTILINE)
RETROS = Path(__file__).resolve().parent.parent / "scrum" / "RETROSPECTIVES.md"


def age(iso, today):
    """Whole days from an ISO date or timestamp to today."""
    return (today - dt.date.fromisoformat(iso[:10])).days


#: A P-number and the colon or dash after it (P1847): "P1610: three checks" is cut to "P1610"; a title with no P-number
#: ("Later: a stranger's first install") is cut only at the dash.
_P_TITLE = re.compile(r"(P\d+\w*)(?:: | — )")


def _short(item):
    title = item["content"]["title"]
    found = _P_TITLE.match(title)
    return "%s (#%s)" % (found.group(1) if found else title.split(" — ")[0], item["content"]["number"])


def _flight_marks(item):
    """
    What a card in flight is besides a card: from its labels, the expedite's holder and a bench session; from its
    wait, a card that waits on the PO, which the gate counts apart (check_backlog.waits_apart, the one rule; a bench
    session that waits carries the mark too, and the gate counts it in no total). A label
    is echoed on whichever board's card carries it; the gate leaves out of its total only the bin's bench cards.
    """
    labels = item.get("labels", [])
    marks = [mark for mark in (check_backlog.EXPEDITE, check_backlog.BENCH) if mark in labels]
    if check_backlog.waits_apart(item):
        marks.append("waits on %s" % check_backlog.THE_PO)
    return "".join(" (%s)" % mark for mark in marks)


def in_flight(items, today):
    """
    The cards in a working stage, with their stage and days there, counted as the check counts them (one rule) — with
    one difference the line itself says: a card labelled `bench` is listed and marked, though the gate leaves a bin's
    bench card out of its total (a bench session is the PO's hands); the card labelled `expedite` is marked, so the
    expedite's holder shows; and a card that waits on the PO is listed and marked, though the gate counts it in its
    lane's waiting total and not in the flight (a bench session in no total).
    """
    return ["%s %s %d d%s" % (i["status"], _short(i), age(i["status_changed"], today), _flight_marks(i)) for i in items
            if i.get("status") in check_backlog.IN_FLIGHT and check_backlog.is_open(i) and check_backlog.counts(i)]


def too_long_in_stage(items, today):
    """in_flight()'s words for each card more than STAGE_TOO_LONG days in Discovery or Design since its Status changed (R12.3)."""
    return in_flight([i for i in items if i.get("status") in ("Discovery", "Design")
                      and age(i["status_changed"], today) > STAGE_TOO_LONG], today)


def _waits(items, today):
    """
    (Waiting since, sentence) for each open card waiting on someone; more than WAIT_TOO_LONG days is marked. The status
    heads the list "waits on the PO", so a wait on anyone else says who: `A (#1) on Anna since …`.
    """
    said = []
    for i in items:
        if not i.get("waiting on") or not check_backlog.is_open(i):
            continue
        on = "" if i["waiting on"] == check_backlog.THE_PO else " on %s" % i["waiting on"]
        since = i.get("waiting since")
        if since:
            days = age(since, today)
            said.append((since, "%s%s since %s, %d d%s" % (_short(i), on, since, days, " !" if days > WAIT_TOO_LONG else "")))
        else:
            said.append((UNDATED, _short(i) + on))
    return said


def all_waiting(boards, today):
    """Every wait on either board, oldest first (the spec, §1), an undated one last; the bin's are named by their board."""
    said = sorted((since, _on_board(name, text)) for name, items in boards for since, text in _waits(items, today))
    return [text for _, text in said]


def ready(items):
    """The Ready column in the board's own order, which is the PO's (W11)."""
    return [_short(i) for i in items if i.get("status") == "Ready"]


def _pullable(items):
    """
    spark's lane's cards as the gate counts them (check_backlog.counts, lane_of, waits_apart): no epic, no task riding
    on its story, no sound-lane card, no closed card, and no card in flight that waits on the PO (P1787, P1977).
    """
    return [i for i in items if check_backlog.is_open(i) and check_backlog.counts(i) and not check_backlog.waits_apart(i)
            and check_backlog.lane_of(i) is check_backlog.LANES[0]]


def pull_from(items, stage):
    """
    The card `stage` pulls next, as (its stage, its words), or None: the top card, in the board's order, of the nearest
    stage before it that holds one and waits on nobody, so an empty column's pull goes on upstream (P1787).
    """
    for before in reversed(PULLS[:PULLS.index(stage)]):
        held = [i for i in _pullable(items) if i.get("status") == before and not i.get("waiting on")]
        if held:
            return before, _short(held[0])
    return None


def pulls(items):
    """
    One '!' line for each stage in PULLS that is empty in spark's lane, and for Ready at READY_LOW or fewer, naming its
    pull (P1787). A card is named once, on the line of the stage nearest Build that pulls it.
    """
    said, named = [], set()
    for stage in reversed(PULLS[1:]):
        held = sum(1 for i in _pullable(items) if i.get("status") == stage)
        if held and not (stage == "Ready" and held <= READY_LOW):
            continue
        source = pull_from(items, stage)
        if (source and source[1]) in named:
            continue
        named.add(source and source[1])
        words = "pull the top of %s: %s" % source if source else "nothing to pull before it — file an Idea"
        said.append("  ! %s is %s — %s" % (stage, "down to %d" % held if held else "empty", words))
    return said[::-1]


def missing_close(work_days, close_days, today):
    """The last working day before today when no close covers it, or None (only that day: a restart needs one line)."""
    last = max((day for day in work_days if day < today), default=None)
    if last is not None and (not close_days or max(close_days) < last):
        return last
    return None


def work_days(dirs, since):
    """
    The days since `since` with a commit on any branch in the git folders among dirs — a branch-only day is a working
    day too, and local git answers offline (the PO, 2026-10-05). A date alone means that date at the current time of day
    to git, which would lose the first day's morning, so the window opens at midnight. A hook's GIT_* variables would
    point git at another repository, so they are left out.
    """
    own, days = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, set()
    for folder in dirs:
        listed = subprocess.run(["git", "-C", str(Path(folder).expanduser()), "log", "--all", "--since=%s 00:00" % since.isoformat(),
                                 "--format=%cd", "--date=format-local:%Y-%m-%d"],
                                capture_output=True, text=True, timeout=STATUS_TIMEOUT, env=own)
        if not listed.returncode:
            days |= {dt.date.fromisoformat(line) for line in listed.stdout.split()}
    return days


def inside(cwd, dirs):
    """Whether cwd lies within one of dirs."""
    here = Path(cwd).resolve()
    return any(here == Path(d).expanduser().resolve() or Path(d).expanduser().resolve() in here.parents for d in dirs)


def _on_board(name, said):
    """A sentence about a card, named by its board unless it is spark's."""
    return ("" if name == "spark" else name + " ") + said


def _boards_join(boards, each, today):
    return [_on_board(name, said) for name, items in boards for said in each(items, today)]


#: Where a release's open cards are finished first, nearest Done first (P1838); the board's order stays within a stage.
FINISH_FIRST = ("Review", "Build", "Ready", "Design", "Discovery", "Idea")
#: GitHub's stateReason of an issue closed without being done; any other close (COMPLETED, or none) is a finished card.
NOT_DONE = ("NOT_PLANNED", "DUPLICATE")
_VERBS = {"Ready": "pull", "Idea": "refine"}


def _dropped(item):
    """Closed as not planned or a duplicate: such a card is neither done, open, new nor found (P1838)."""
    return bool(item["content"].get("closed")) and item["content"].get("state_reason") in NOT_DONE


def release_lines(items, today):
    """
    The release block (P1838): `next:`, the done count, and each open card with its stage and days. The release is the
    cards of check_backlog.RELEASE_CARDS that stand on check_backlog.RELEASE_SLICE and count against the limits (no epic,
    no task on its story), the dropped ones left out: a closed card of an earlier release still on the slice is no
    release card. No release card gives no lines.
    """
    release = [i for i in items if i.get("slice") == check_backlog.RELEASE_SLICE and check_backlog.counts(i)
               and i["content"]["number"] in check_backlog.RELEASE_CARDS and not _dropped(i)]
    if not release:
        return []
    left = [i for i in release if check_backlog.is_open(i)]
    free = sorted((i for i in left if not i.get("waiting on")),
                  key=lambda i: FINISH_FIRST.index(i["status"]) if i.get("status") in FINISH_FIRST else len(FINISH_FIRST))
    words = ["%s %s%s%s" % (i.get("status") or "no stage", _short(i),
                            " %d d" % age(i["status_changed"], today) if i.get("status_changed") else "",
                            " (waits on %s)" % i["waiting on"] if i.get("waiting on") else "") for i in left]
    if free:
        first = free[0]
        nxt = "next: %s %s %s" % (_VERBS.get(first.get("status"), "finish"), first.get("status") or "no stage", _short(first))
    elif left:
        nxt = "next: every open card of the release waits: " + ", ".join(words)
    else:
        nxt = ("next: every card of %s is Done — the PO walks it on his bench, then tags it"
               % check_backlog.RELEASE_SLICE)
    return [nxt, "release %s: %d of %d done" % (check_backlog.RELEASE_SLICE, len(release) - len(left), len(release)),
            "  open: " + (", ".join(words) or "nothing")]


#: The version at the head of a slice's name, "v0.12 Architecture" (P1847); `match`, never `search`.
VERSION = re.compile(r"v(\d+)\.(\d+) ")


def _version(name):
    """A slice's version as numbers, (0, 12), or None for a name with no version at its head."""
    found = VERSION.match(name or "")
    return tuple(map(int, found.groups())) if found else None


def later_lines(items):
    """
    One line for each version slice after the release's, in version order (P1847): its open cards, counted as the release
    block counts them (no epic, no riding task, no Done or dropped card). shortcut: no cap on a line; a release is about
    ten cards, and a long line is itself the signal.
    """
    now = _version(check_backlog.RELEASE_SLICE)
    later = {}
    for i in items:
        version = _version(i.get("slice"))
        if version and version > now and check_backlog.counts(i) and check_backlog.is_open(i):
            later.setdefault((version, i["slice"]), []).append(i)
    return ["  later: %s — %d open: %s" % (name, len(cards), ", ".join(_short(i) for i in cards))
            for (_, name), cards in sorted(later.items())]


#: The most new cards the new line names by number (P1838).
NEW_NAMED = 10


def new_lines(items, since):
    """
    The cards of spark's repository filed since the last close, the close day included, and the bugs among them named
    apart as found (P1838): one line, or none with no `since`. A card closed as not planned or a duplicate is counted
    nowhere.
    shortcut: `since` is a date and a close has no time, so the cards of the close day show again; read the close's
    `stamped` line if that confuses.
    """
    if since is None:
        return []
    day = since.isoformat()
    new = [i for i in items if i["content"].get("repo") == "spark" and (i["content"].get("created") or "")[:10] >= day
           and not _dropped(i)]
    bugs = [i for i in new if "bug" in i.get("labels", [])]
    cards = [i for i in new if i not in bugs]
    said = "  filed since %s (the close day included): " % day
    if not new:
        return [said + "nothing"]
    named = ", ".join("#%s" % i["content"]["number"] for i in cards[:NEW_NAMED]) + (
        " and %d more" % (len(cards) - NEW_NAMED) if len(cards) > NEW_NAMED else "")
    found = "found %d bug%s: %s" % (len(bugs), "" if len(bugs) == 1 else "s", ", ".join(_short(i) for i in bugs)) if bugs else "found none"
    return [said + "%d card%s%s, %s" % (len(cards), "" if len(cards) == 1 else "s", " (%s)" % named if cards else "", found)]


#: The file in the store that holds each walk of a phase, one JSON line each: {"step", "result", "at", "by"} (P1838 reads
#: it; P1839 writes it).
WALKS = "walks.jsonl"
_WALK_KEYS = ("step", "result", "at", "by")


#: A walk line's commit: its own "commit" key, else the first word of its note when that is a sha (P1839 writes
#: "<commit> browser walk: <steps>").
_SHA = re.compile(r"[0-9a-f]{7,40}")


def on_origin_main(commit):
    """
    Whether `commit` is an ancestor of origin/main in this repository: True (exit 0), False (exit 1), or None when git
    could not say (exit 128 for an unknown sha or no origin/main, a missing git, a timeout): the walk line is then unread.
    """
    root = Path(__file__).resolve().parent.parent
    try:
        code = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", commit, "origin/main"],
                              capture_output=True, timeout=STATUS_TIMEOUT).returncode
    except (OSError, subprocess.SubprocessError):
        return None
    return {0: True, 1: False}.get(code)


def last_walks(path, on_main=on_origin_main):
    """
    ({phase: its last walk line}, the count of lines unreadable) from the walks file, the newest line of a phase first. A
    missing file is no walk. A line that is no JSON object with the four keys, has a step that is no phase or an `at` that
    is no text, or whose commit git could not place (`on_main(commit)` gives None) is counted, never dropped in silence.
    A line whose commit is not on origin/main (`on_main` gives False; a seam a test fakes) is skipped: a branch's walk
    counts only after its merge (P1839, fix 2). A line with no commit, the PO's own walk, always counts. `on_main` is
    asked only for a line that would be its phase's last.
    """
    last, unreadable = {}, 0
    if not path.exists():
        return last, unreadable
    for text in reversed(path.read_text().splitlines()):
        try:
            line = json.loads(text)
            walk = {key: line[key] for key in _WALK_KEYS}
            word = str(line.get("note") or "").split(" ")[0]
            commit = line.get("commit") or (word if _SHA.fullmatch(word) else None)
            if walk["step"] not in PHASES or not isinstance(walk["at"], str):
                raise ValueError(text)
        except (ValueError, KeyError, TypeError, AttributeError):
            unreadable += 1
            continue
        if walk["step"] in last:
            continue
        counts = True if not commit else on_main(commit)
        if counts is None:
            unreadable += 1
        elif counts:
            last[walk["step"]] = walk
    return last, unreadable


def walk_lines(last, unreadable):
    """The last walk of each phase in the journey's order, then the phases never walked; a '!' when one did not pass or a line was unreadable."""
    walked = ["%s %s %s (%s)" % (step, last[step]["at"][:10], last[step]["result"], last[step]["by"])
              for step in PHASES if step in last]
    never = [step for step in PHASES if step not in last]
    said = walked + (["never: " + ", ".join(never)] if never else []) + (["%d lines unread" % unreadable] if unreadable else [])
    bad = unreadable or any(walk["result"] != "passed" for walk in last.values())
    return [("  ! " if bad else "  ") + "last walked: " + ", ".join(said)]


def gap_lines(last, unreadable):
    """
    The gaps (P1847): each phase, in PHASES order, whose last walk is missing or did not pass. A line nobody read keeps
    the '!' and is said, so 'none' is never said over it; the word 'works' is never used.
    """
    gaps = ["%s (never)" % step if step not in last else "%s (%s %s)" % (step, last[step]["result"], last[step]["at"][:10])
            for step in PHASES if step not in last or last[step]["result"] != "passed"]
    mark = "  ! " if gaps or unreadable else "  "
    if not (gaps or unreadable):
        return [mark + "gaps: none, each phase's last walk passed"]
    said = "%d line%s unread" % (unreadable, "" if unreadable == 1 else "s")
    if not gaps:
        return [mark + "gaps unknown: " + said]
    return [mark + "gaps, no passed walk: " + ", ".join(gaps) + (", and " + said if unreadable else "")]


def _walk_and_gap_lines(walked):
    """The last walks and the gaps from one read of the walks file."""
    last, unreadable = walked()
    return walk_lines(last, unreadable) + gap_lines(last, unreadable)


def _block(name, make):
    """make()'s lines, or one '!' line that says this block could not run and why: one block failing hides no other (P1838)."""
    try:
        return make()
    except Exception as failed:  # W1: a look not made is could-not-run
        return ["  ! %s: %s — %s" % (name, COULD_NOT_RUN, failed or type(failed).__name__)]


def view_lines(spark, today, since=None, walked=None):
    """The status view's blocks (P1838): the release, the new cards since `since` (a date), the last walks (last_walks())."""
    lines = (_block("release", lambda: release_lines(spark, today)) + _block("later", lambda: later_lines(spark))
             + _block("new", lambda: new_lines(spark, since)))
    return lines + (_block("last walked", lambda: _walk_and_gap_lines(walked)) if walked else [])


def status_lines(boards, prs, closes, worked, today, bin_why="no bin board was given", disk=None, inflow_and_retro=None,
                 since=None, walked=None):
    """
    The status, both boards: boards [(name, items)], prs [(repo, number, title, draft)], closes [(date, first line)],
    worked {date}. The bin's cards count in the verdict as at the gate (the spark lane's flight, the expedite, an undated wait);
    with no bin among the boards that is said with `bin_why` — gather()'s cause for setting it aside — and spark's cards
    are counted alone. UnknownStage (check_backlog) for a card in a stage the gate does not know or a spark board with
    no Status on any card: the caller says could-not-run (P167). `inflow_and_retro` is inflow_and_retro_lines()'s list
    or None: its lines come after the board's, a line that slips marked '!' (P1020). `disk` is the disk line
    (disk_status) or None; it comes last.
    """
    spark = dict(boards)["spark"]
    # Where a card stands is the gate's one rule (check_backlog.stage_of): a stage it does not know, or a board with no
    # Status on any card, is UnknownStage out of here — main() prints could-not-run — and a card with no Status is said.
    unstaged = check_backlog.no_stage(spark, dict(boards).get("bin"))
    verdict = check_backlog.problems(spark, bin_items=dict(boards).get("bin"))
    unread_bin = [] if dict(boards).get("bin") is not None else [check_backlog.BIN_UNREAD % bin_why]
    lines = ["spark — %d open, %s · trial check %s" % (sum(1 for i in spark if check_backlog.is_open(i)),
                                                        "the limits hold" if not verdict else "%d problem(s)" % len(verdict),
                                                        TRIAL_CHECK)]
    lines += ["  ! " + sentence for sentence in [*verdict, *([unstaged] if unstaged else []), *unread_bin]]
    gap = missing_close(worked, {day for day, _ in closes}, today)
    view = view_lines(spark, today, since, walked)
    if view:  # P1838: a '!' line (a missing close, a broken limit) comes above `next:`
        lines += (["  ! the day of %s has no close — write it first" % gap.isoformat()] if gap else []) + view
        gap = None
    lines.append("  in flight: " + (", ".join(_boards_join(boards, in_flight, today)) or "nothing"))
    old = _boards_join(boards, too_long_in_stage, today)
    if old:
        lines.append("  ! over %d days in Discovery or Design — finish, split or send back with its why (R12.3): %s"
                     % (STAGE_TOO_LONG, ", ".join(old)))
    lines.append("  waits on the PO: " + (", ".join(all_waiting(boards, today)) or "nothing"))
    lines.append("  Ready: " + (", ".join(ready(spark)) or "empty"))
    lines += pulls(spark)
    lines.append("  open PRs: " + (", ".join("%s #%s %s%s" % (repo, number, title[:48], " (draft)" if draft else "")
                                             for repo, number, title, draft in prs) or "none"))
    if closes:
        day, line = max(closes)
        lines.append("  last close %s: %s" % (day.isoformat(), line))
    if gap:
        lines.append("  ! the day of %s has no close — write it first" % gap.isoformat())
    lines += [("  ! " if slips else "  ") + said for said, slips in inflow_and_retro or []]
    return lines + ([disk] if disk else [])


POST = ("mutation($p:ID!,$d:Date!,$s:ProjectV2StatusUpdateStatus!,$b:String!){createProjectV2StatusUpdate("
        "input:{projectId:$p,startDate:$d,status:$s,body:$b}){statusUpdate{id}}}")


def closes_from(project):
    """The board's day-closes: (start date, first line), skipping updates made by hand with no start date."""
    said = []
    for update in project["statusUpdates"]["nodes"]:
        if update.get("startDate"):
            lines = (update.get("body") or "").strip().splitlines()
            said.append((dt.date.fromisoformat(update["startDate"]), lines[0] if lines else ""))
    return said


def close_update(line, boards, close_days, day, today, inflow_and_retro=()):
    """
    (status, body) of a day's close: at risk when a limit breaks, the PO has been waited on too long, or a line of
    `inflow_and_retro` (inflow_and_retro_lines()) slips; its lines end the body (P1020). One close a day.
    """
    if day in close_days:
        raise ValueError("%s is closed already — one close a day" % day.isoformat())
    spark = dict(boards)["spark"]
    waits = all_waiting(boards, today)
    risky = bool(check_backlog.problems(spark, bin_items=dict(boards).get("bin"))) or any(w.endswith("!") for w in waits)
    risky = risky or any(slips for _, slips in inflow_and_retro)
    body = "\n\n".join([line.strip(), "in flight: " + (", ".join(_boards_join(boards, in_flight, today)) or "nothing"),
                        "waits on the PO: " + (", ".join(waits) or "nothing"), *(said for said, _ in inflow_and_retro)])
    return ("AT_RISK" if risky else "ON_TRACK"), body


def _gh(*args, timeout=CLOSE_TIMEOUT):
    try:
        done = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError("gh did not answer in %d s" % timeout) from None
    if done.returncode:
        raise RuntimeError((done.stderr.strip().splitlines() or ["gh failed"])[0])
    return json.loads(done.stdout) if done.stdout.strip() else None


#: The project's fields by name, each with its id and a single select's options (P1021). move() writes through these ids,
#: so no id is written in the code.
FIELDS_QUERY = ("query($p:ID!){" + RATE + " node(id:$p){... on ProjectV2{fields(first:50){nodes{... on ProjectV2FieldCommon{id name} "
                "... on ProjectV2SingleSelectField{options{id name}}}}}}}")
#: The three fields a move writes, by their names on the board.
STATUS, WAITING_ON, WAITING_SINCE = "Status", "Waiting on", "Waiting since"
#: One field set and one field cleared, each an aliased mutation in a document of move(): alias, project, item, field.
SET = "%s:updateProjectV2ItemFieldValue(input:{projectId:%s,itemId:%s,fieldId:%s,value:{%s:%s}}){projectV2Item{id}}"
CLEAR = "%s:clearProjectV2ItemFieldValue(input:{projectId:%s,itemId:%s,fieldId:%s}){projectV2Item{id}}"


def read_fields(project_id, ask, spent=None):
    """
    {name: {"id": id, "options": {name: id}}} of the project's fields, from one FIELDS_QUERY (its cost added to `spent`);
    Unreadable if not read.
    """
    data = asked(ask, spent, "-f", "query=" + FIELDS_QUERY, "-f", "p=" + project_id)
    try:
        return {field["name"]: {"id": field["id"], "options": {o["name"]: o["id"] for o in field.get("options") or ()}}
                for field in data["node"]["fields"]["nodes"] if field.get("name")}
    except FAILURES as error:
        raise Unreadable(cause(error)) from None


def names_card(number, sentence):
    """Whether a gate sentence names spark's card `number` as a whole token: `#1488`, never `#14880` or `bin #1488`."""
    return re.search(r"(?<!bin )(?<![\w#])#%d(?!\d)" % number, sentence) is not None


def _card(spark, number):
    """Spark's card `number` of spark's repository (the board holds issues of other repositories too); ValueError."""
    for item in spark:
        if item["content"].get("repo") == "spark" and item["content"].get("number") == number:
            return item
    raise ValueError("#%d is not a card of spark's board" % number)


def moved(item, stage, waiting_on, today):
    """
    A copy of the card as the move leaves it: in `stage`, and with `waiting_on` waiting on WHO since the card's own date
    when it already waits on the same one with a date, else since today. A move to Done clears the wait. A card that
    waits with no date and gets no `waiting_on` keeps no date: the check never passes on a value the board does not get.
    """
    after = dict(item, status=stage)
    if waiting_on:
        same = item.get("waiting on") == waiting_on and item.get("waiting since")
        after.update({"waiting on": waiting_on, "waiting since": item["waiting since"] if same else today.isoformat()})
    if stage == "Done":
        after.update({"waiting on": None, "waiting since": None})
    return after


def move_problems(boards, number, stage, waiting_on=None, today=None):
    """
    The gate's sentences that refuse moving spark's card `number` to `stage` (P1021): check_backlog.problems() on a copy
    of spark's cards with the card moved (moved()), and the bin's, each sentence that was not there before the move and
    names the card (names_card()). An old broken limit, or a stage that stays over its limit after a card leaves it,
    refuses nothing. ValueError for a stage the gate does not know or a card not on spark's board; UnknownStage as
    problems() raises it.
    """
    if stage not in check_backlog.STAGES:
        raise ValueError('"%s" is no stage of the board: %s' % (stage, ", ".join(check_backlog.STAGES)))
    spark, bin_items = dict(boards)["spark"], dict(boards).get("bin")
    item = _card(spark, number)
    after = [moved(i, stage, waiting_on, today or dt.date.today()) if i is item else i for i in spark]
    before = check_backlog.problems(spark, bin_items=bin_items)
    return [said for said in check_backlog.problems(after, bin_items=bin_items)
            if said not in before and names_card(number, said)]


def _write(document, ask):
    """Send one GraphQL document through `ask`: None when it was written, else the cause (gh's error or GraphQL's)."""
    try:
        answer = ask("api", "graphql", "-f", "query=" + document)
    except FAILURES as error:
        return cause(error)
    errors = answer.get("errors") if isinstance(answer, dict) else None
    return (errors[0].get("message") or "GraphQL error") if errors else None


def move(boards, project_id, fields, number, stage, waiting_on, today, ask, dry_run=False):
    """
    (exit code, lines) of moving spark's card `number` to `stage` (P1021). `fields` is read_fields()'s answer. It checks
    first (move_problems()) and writes nothing over a refusing sentence, a field or option the board lacks, or a card it
    cannot find. Then it writes in two calls through `ask`, each only after the one before held no error, because GitHub
    runs a document's mutations one by one with no rollback: with `waiting_on`, Waiting on and Waiting since, then the
    Status; to Done with a wait, the Status, then both waits cleared; else the Status alone. A failed call says what was
    written and what was not. `dry_run` checks and writes nothing.
    """
    missing = [name for name in (STATUS, WAITING_ON, WAITING_SINCE) if name not in fields]
    if missing:
        return 1, ["move: could-not-run — the board has no field '%s'" % missing[0]]
    if stage not in fields[STATUS]["options"]:
        return 1, ["move: could-not-run — the board's Status has no option '%s'" % stage]
    options = fields[WAITING_ON]["options"]
    if waiting_on and waiting_on not in options:
        return 1, ["move: refused — '%s' is no option of Waiting on: %s" % (waiting_on, ", ".join(options))]
    try:
        refusals = move_problems(boards, number, stage, waiting_on, today)
    except ValueError as refused:
        return 1, ["move: refused — %s" % refused]
    except check_backlog.UnknownStage as unplaced:
        return 1, ["move: could-not-run — %s" % unplaced]
    if refusals:
        return 1, ["move: refused — " + said for said in refusals]
    item = _card(dict(boards)["spark"], number)
    if not item.get("item_id"):
        return 1, ["move: could-not-run — the board gave no item id for #%d" % number]
    after = moved(item, stage, waiting_on, today)
    clears = stage == "Done" and bool(item.get("waiting on") or item.get("waiting since"))
    same = item.get("status") == stage  # a write of the same Status could reset the card's days in its stage (P1750)
    said = "#%d stays in %s" % (number, stage) if same else "%s #%d to %s" % ("would move" if dry_run else "moved", number, stage)
    said += (", waiting on %s since %s" % (waiting_on, after["waiting since"]) if waiting_on else "")
    said += ", its wait cleared" if clears else ""
    if same and not waiting_on and not clears:
        said = "#%d is already in %s, its Status was not written" % (number, stage)
    if dry_run:
        return 0, [said + " (dry run — nothing written)"]
    target = tuple(json.dumps(each) for each in (project_id, item["item_id"]))

    def field(name):
        return json.dumps(fields[name]["id"])
    status = "mutation{%s}" % (SET % ("status", *target, field(STATUS), "singleSelectOptionId",
                                      json.dumps(fields[STATUS]["options"][stage])))
    # A call that failed may have written in part or timed out after GitHub took it: its own fields "may not have been".
    if waiting_on:
        wait = "mutation{%s %s}" % (SET % ("waitOn", *target, field(WAITING_ON), "singleSelectOptionId",
                                           json.dumps(options[waiting_on])),
                                    SET % ("waitSince", *target, field(WAITING_SINCE), "date",
                                           json.dumps(after["waiting since"])))
        calls = [(wait, "Waiting on and Waiting since may not have been written, the Status was not"),
                 (status, "Waiting on and Waiting since were written, the Status may not have been")]
    elif clears:
        clear = "mutation{%s %s}" % (CLEAR % ("waitOn", *target, field(WAITING_ON)),
                                     CLEAR % ("waitSince", *target, field(WAITING_SINCE)))
        calls = [(status, "the Status may not have been written, its wait was not cleared"),
                 (clear, "the Status was written (Done), its wait may not have been cleared")]
    else:
        calls = [(status, "the Status may not have been written")]
    for document, unwritten in [c for c in calls if not (same and c[0] == status)]:
        failed = _write(document, ask)
        if failed:
            return 1, ["move: could-not-run — %s: %s" % (failed, unwritten)]
    return 0, [said]


def _asking(timeout):
    """The gh that a read asks, giving up after `timeout` seconds."""
    return lambda *args: _gh(*args, timeout=timeout)


def _reader(ask, spent):
    """The reader a verb reads its boards through (P2031): GitHub, with the saved read before it (SPARK_BOARD_READ_SECONDS)."""
    return board_read.SavedBacklogReader.from_setting(board_read.GhBacklogReader(ask, spent))


def gather(timeout=CLOSE_TIMEOUT, ask=None, now=None, spent=None, inflow=True, reader=None):
    """
    (both boards, their open PRs, the spark board's closes, its id, why the bin's board was set aside or None, the
    inflow: (filed, closed), or the cause it could not be read as a string). The spark board read only in part (unread()) is RuntimeError: the status and the close say could-not-run over it, and judge
    nothing (W1). The bin's board is read for the spark lane's flight, the expedite and its waits alone, so one read in part, or
    with no Status on any card (check_backlog.no_status_on), is left out of the boards and its cause handed back —
    spark's cards are counted alone and the bin's unread line says why, as the gate does it (check_backlog.fetch):
    one convention for the bin's failing, so the two readers cannot disagree over it. The inflow (inflow_of(), P1020)
    is asked last, so a board not read asks no search and waits no second time. Every read goes through `ask` (gh's
    arguments in, the answer's JSON out; default: gh, giving up after `timeout` seconds). `now` is the clock, an aware
    datetime (default: the real one), which sets the inflow's UTC date. The cost of each answer is added to `spent` when
    given (P1987). `inflow` False asks no search and hands back None: a move reads no inflow. `reader` (a BacklogReader,
    default GhBacklogReader over `ask`) reads each board (P2031).
    """
    ask = ask or _asking(timeout)
    reader = reader or board_read.GhBacklogReader(ask, spent)
    boards, prs, closes, project_id, bin_why = [], [], [], None, None
    for name, number, repo in BOARDS:
        project = reader.board(number)
        items = to_items(project)
        if name == "spark":
            short = unread("the spark board", project)
            if short:
                raise RuntimeError(short)
            project_id, closes = project["id"], closes_from(project)
        else:
            bin_why = unread("it", project)
            if bin_why is None and check_backlog.no_status_on(items):
                bin_why = check_backlog.BIN_NO_STATUS % len(items)
        if name == "spark" or bin_why is None:
            boards.append((name, items))
        prs += [(name, pr["number"], pr["title"], pr["draft"])
                for pr in ask("api", "repos/%s/%s/pulls?state=open" % (OWNER, repo))]
    return boards, prs, closes, project_id, bin_why, (inflow_of(utc_today(now), ask, spent) if inflow else None)


def utc_today(now=None):
    """
    The date in UTC of `now`, an aware datetime (default: the clock). GitHub reads a search's dates in UTC, so the
    inflow's window ends on it (P1020).
    """
    return (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).date()


def inflow_counts(day, ask, spent=None):
    """
    (filed, closed): the issues of spark's repository filed and closed in the INFLOW_DAYS days that end on `day`, a UTC
    date, from one GraphQL query (INFLOW) asked through `ask` (its cost added to `spent`). `is:issue` leaves the pull requests out. Any failure is
    Unreadable with its cause, as board_read says it.
    """
    window = "%s..%s" % ((day - dt.timedelta(days=INFLOW_DAYS - 1)).isoformat(), day.isoformat())
    search = "repo:%s/spark is:issue %s:%s"
    data = asked(ask, spent, "-f", "query=" + INFLOW, "-f", "filed=" + search % (OWNER, "created", window),
                 "-f", "closed=" + search % (OWNER, "closed", window))
    try:
        return data["filed"]["issueCount"], data["closed"]["issueCount"]
    except FAILURES as error:
        raise Unreadable(cause(error)) from None


def inflow_of(day, ask, spent=None):
    """
    inflow_counts(), or the cause it could not be read. A fake or broken gh can raise anything, and the status must
    never fail over the inflow (a fake gh raises StopIteration).
    """
    try:
        return inflow_counts(day, ask, spent)
    except Exception as error:  # any failure is the line's cause, never a traceback
        return cause(error)


def last_retro(text):
    """(name, date) of the newest retro in RETROSPECTIVES.md's text, by its date, then its number; None with none."""
    found = [(dt.date.fromisoformat(date), int(number), name) for name, number, date in RETRO_HEADING.findall(text)]
    if not found:
        return None
    date, _, name = max(found)
    return name, date


def read_retro(path=RETROS):
    """
    last_retro() of the file at `path`, or the cause: a file not read, one that is no UTF-8, a heading whose date is no
    real day, or no retro heading. A typo in one heading never loses the board's lines (the PR review of P1020).
    """
    try:
        newest = last_retro(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:  # UnicodeDecodeError is a ValueError, and so is 2026-11-31
        return "%s: %s" % (path.name, getattr(error, "strerror", None) or str(error) or type(error).__name__)
    return newest or "no heading '## R<n> — <date>' in %s" % path.name


def inflow_and_retro_lines(inflow, retro, today):
    """
    [(line, slips)]: the inflow's line and the retro's age line (P1020). `inflow` is (filed, closed) or the cause it
    could not be read, `retro` (name, date) or the cause. More filed than closed slips, and so does a retro more than
    RETRO_DAYS days before `today`. A look not made is could-not-run and slips (W1).
    """
    if isinstance(inflow, str):
        said = [("filed in %d days: %s — %s" % (INFLOW_DAYS, COULD_NOT_RUN, inflow), True)]
    else:
        filed, closed = inflow
        said = [("filed in %d days: %d, closed: %d" % (INFLOW_DAYS, filed, closed), filed > closed)]
    if isinstance(retro, str):
        said.append(("last retro: %s — %s" % (COULD_NOT_RUN, retro), True))
    else:
        name, date = retro
        days = (today - date).days
        said.append(("last retro: %s, %d days ago" % (name, days), days > RETRO_DAYS))
    return said


def not_made(said):
    """The lines of inflow_and_retro_lines() that could not be made: the close posts nothing over them."""
    return [line for line, _ in said if ": %s — " % COULD_NOT_RUN in line]


GB = 10**9
#: Under this much free disk, the session start says so (P435): a mutation run or a store copy can fill the rest.
LOW_DISK_BYTES = 10 * GB


#: The codes after `disk:`; an agent keys on these and not on the English after the dash.
DISK_LOW = "low"


# --- MVP ---
def disk_line(free_bytes):
    """
    The one line that warns of low disk, or None when there is enough. The code after `disk:` is DISK_LOW. The number is
    floored to 0.1 GB, so a disk just under the limit never reads as the limit.
    """
    if free_bytes >= LOW_DISK_BYTES:
        return None
    return "disk: %s — %.1f GB free, under %d GB" % (DISK_LOW, free_bytes // (GB // 10) / 10, LOW_DISK_BYTES // GB)


# --- MVP ---
def disk_status(folder=None):
    """
    The disk line for the disk that holds `folder` (default: the temp folder); could-not-run with its cause when the disk
    cannot be read (W1). Finding the temp folder is inside the guard too.
    """
    try:
        return disk_line(shutil.disk_usage(folder or tempfile.gettempdir()).free)
    except OSError as unread:
        return "disk: %s — %s" % (COULD_NOT_RUN, unread.strerror or type(unread).__name__)


#: What each verb's --help says it does, each claim read off the code below (P146 council, C3): status_lines() for what
#: the status prints, close_update() for when a close is at risk and the day it refuses, main() for the exit codes.
STATUS_HELP = ("print the state of both boards: the gate's verdict, the cards in flight (expedite and bench marked), "
               "every wait oldest first ('!' past three days), Ready in the PO's order, a line marked '!' for each of "
               "Discovery, Design, Ready and Build that is empty in spark's lane, and for Ready down to one or two, "
               "naming the top card of the nearest stage before it that holds one, to pull (kanban pull, P1787; no "
               "epic, task or card that waits; each card named once; with none, it says to file an Idea), open PRs, the last close and a working day left without one. A card more than 7 days in Discovery "
               "or Design since its Status changed is named in one line marked '!' (R12.3). A card in flight that waits on the PO "
               "is marked '(waits on the PO)': the gate counts it apart from the cards in work. A board it could not read, "
               "or a card "
               "in a stage the gate does not know, makes the whole status one line, could-not-run with its cause; cards "
               "with no Status are said; the bin's board read in part, or with no Status on any card, is set aside and "
               "said, and spark's cards are counted alone. After the board's lines come two more: 'filed in 7 days: N, "
               "closed: M' counts the issues of spark's repository filed and closed in the last 7 days in UTC, and "
               "'last retro: R11, D days ago' names the newest retro in scrum/RETROSPECTIVES.md. Each is marked '!' "
               "when it puts the close at risk or could not be read (could-not-run). "
               "Above 'in flight', one view of the release from the same board read (P1838): 'next:' the open card nearest Done that "
               "waits on nobody, 'release …: D of N done' with its open cards (the cards of check_backlog.RELEASE_CARDS on the "
               "release's slice), 'filed since <last close>' the cards filed since, the close day included, and the bugs found "
               "among them, and 'last walked' each phase's last walk, read from walks.jsonl in the store: a walk counts once "
               "its commit is on origin/main, and 'gaps' names each phase whose last walk is missing or did not pass (never 'works'; "
               "'gaps: none' only with no unread line). 'later: <slice> — N open: …' lists the open cards of each later version slice. A block that cannot run says '! <block>: could-not-run — <cause>' and hides no "
               "other. The missing-close '!' line moves above 'next:' when the view shows. "
               "With under 10 GB free in the temp folder's disk, a last line "
               "'disk: low — …' says so. It always exits 0, since a session start must never fail")
LIST_HELP = ("print every card of both boards as JSON, {\"spark\": [...], \"bin\": [...]}, each with its status, slice, "
             "milestone, waiting on, waiting since, labels, parent and content (number, title, repo, created, closed, "
             "state_reason; no body: read it through REST), through the saved read when there is one (up to 120 s old, "
             "SPARK_BOARD_READ_SECONDS), so it costs no GraphQL points while that read is fresh (P2112). Stdout holds "
             "the JSON and nothing else; the cost line and the age of a saved read go to stderr. A spark board read in "
             "part or not at all is could-not-run on stderr, with exit 1 and no JSON. The bin's board read in part, or "
             "with no Status on any card, is left out with its reason on stderr. --json is accepted and changes nothing")
CLOSE_HELP = ("post the day's one status update to spark's board: the line, then what is in flight and what waits on the "
              "PO; a card in flight that waits on him carries the mark '(waits on the PO)'. It is at risk when the gate "
              "finds a problem or a wait is older than three days, else on track. It is at risk too when more cards "
              "were filed than closed in 7 days or the last retro is more than 7 days old, and the update ends with "
              "those two lines (see status), then 'stamped <Prague time>', the time it was written (tools/now.py). It "
              "refuses a day already closed (exit 1), and exits 1 with could-not-run when the boards could not be read "
              "or a card is in a stage the gate does not know, or the inflow or the last retro could not be read. "
              "The status, the close and the move end with a line of what their reads cost in GraphQL points (P1987), and say when spark's board came from the saved read: it is kept 120 s (SPARK_BOARD_READ_SECONDS, 0 for off) in $XDG_CACHE_HOME/spark, else ~/.cache/spark, and a close that posted ends it")
MOVE_HELP = ("move a card of spark's board to a stage (P1021). It checks the gate's limits on a copy of the board first: "
             "a gate sentence that is new after the move and names the card refuses the move (exit 1), with each "
             "sentence, and nothing is written. A limit that other cards broke before the move refuses nothing. Else it "
             "writes the card's Status. With --waiting-on it first writes Waiting on and Waiting since. Waiting since is "
             "today's date. It keeps the card's own date only when it already waits on the same one and has a date. A "
             "move to Done clears both after its Status. A card that is not on spark's board, or a WHO that is no "
             "option of Waiting on, is refused (exit 1). A board it could not read, the bin's board read in part, a "
             "field or a Status option the board lacks, or a write that failed is could-not-run (exit 1), and a failed "
             "write says what was written. It reads no inflow, and ends with a line of what its reads cost in GraphQL points. It checks the limits on a saved read of the boards when there is one (up to 120 s old, SPARK_BOARD_READ_SECONDS), reads its own card fresh, and a move that is not a dry run ends the saved read. A card already in that stage gets no Status write, in case a write of the same Status resets its days in the stage. A stage that is not one of the seven, or --waiting-on with Done, exits 2")


def _move_main(args, ask):
    """`board.py move`: gather() both boards, read the fields, and move() the card; the exit code."""
    spent = []
    reader = _reader(ask, spent)
    try:
        code, lines = _move_lines(args, ask, spent, reader)
    finally:  # a move that crashed after its write still drops the saved read
        if not args.dry_run:
            reader.drop()
    print("\n".join(lines))
    _say_cost(spent, reader)
    return code


def _from_saved(reader):
    """What the cost line says when spark's board came from the saved read, with its age (P2031); None when it was read fresh."""
    return "spark's board from the saved read, %d s old" % reader.age(SPARK_NUMBER) if reader.saved(SPARK_NUMBER) else None


def _say_cost(spent, reader):
    """
    Print the cost line of what this run asked GitHub (P1987); nothing when no answer carried a cost. When spark's board
    came from the saved read, the line says so with its age (P2031).
    """
    age = reader.age(SPARK_NUMBER)
    from_saved = _from_saved(reader)
    if spent:
        print(check_backlog.cost_line(spent, "board") + ("; " + from_saved if from_saved else ""))
    board_read.log_read(spent, saved_s=age)


def _list_main():
    """
    `board.py list` (P2112): both boards' cards as JSON on stdout, each as to_items() gives it without its body, through
    the saved read when there is one. Nothing else goes to stdout: the cost line, the saved read's age and the bin's
    reason go to stderr. A spark board read in part or not at all is could-not-run (exit 1, no JSON); the bin's, as in
    gather(), is left out with its reason.
    """
    spent = []
    reader = _reader(_asking(STATUS_TIMEOUT), spent)
    cards = {}
    try:
        for name, number, _ in BOARDS:
            project = reader.board(number)
            items = to_items(project)
            why = unread("the spark board" if name == "spark" else "it", project)
            if name != "spark" and why is None and check_backlog.no_status_on(items):
                why = check_backlog.BIN_NO_STATUS % len(items)
            if why is None:
                cards[name] = [dict(item, content={k: v for k, v in item["content"].items() if k != "body"}) for item in items]
            elif name == "spark":
                raise RuntimeError(why)
            else:
                print("board: the %s board is left out — %s" % (name, why), file=sys.stderr)
    except FAILURES as unreachable:  # RuntimeError, OSError, a node of the wrong shape: could-not-run, never a traceback
        print("board: %s — %s" % (COULD_NOT_RUN, unreachable), file=sys.stderr)
        return 1
    finally:
        with contextlib.redirect_stdout(sys.stderr):
            _say_cost(spent, reader)
            if not spent and _from_saved(reader):
                print("board: " + _from_saved(reader))
    print(json.dumps(cards))
    return 0


def _with_fresh_card(boards, number, reader):
    """
    `boards` with spark's card `number` read fresh through its board item (1 call, P2031), in place of the saved one and
    with its parent; None for a miss: the card is not on the saved board, holds no item id, or the item is null or not
    this card.
    """
    spark = dict(boards)["spark"]
    held = next((i for i in spark if (i["content"]["repo"], i["content"]["number"]) == ("spark", number)), None)
    node = reader.item(held["item_id"]) if held and held.get("item_id") else None
    fresh = to_items({"items": {"nodes": [node]}}) if node else []
    if not fresh or (fresh[0]["content"]["repo"], fresh[0]["content"]["number"]) != ("spark", number):
        return None
    return [(name, [fresh[0] if i is held else i for i in items] if name == "spark" else items) for name, items in boards]


def _move_lines(args, ask, spent, reader):
    """
    (exit code, lines) of `board.py move`; the cost of each read is added to `spent`. A move reads no inflow. From a saved
    read it takes the limits' other cards, and reads its own card fresh (_with_fresh_card): what it writes and whether
    it writes come from that card, never from a saved one (P2031). A miss reads both boards fresh, as without a saved read.
    """
    try:
        boards, _, _, project_id, bin_why, _ = gather(ask=ask, spent=spent, inflow=False, reader=reader)
        if reader.saved(SPARK_NUMBER):
            refreshed = _with_fresh_card(boards, args.card, reader)
            if refreshed is None:
                # fresh() also clears the ages this run was served, so the cost line does not claim the saved read
                boards, _, _, project_id, bin_why, _ = gather(ask=ask, spent=spent, inflow=False, reader=reader.fresh())
            else:
                boards = refreshed
    except FAILURES as unreachable:  # AttributeError too: a node of the wrong shape is could-not-run, not a traceback
        return 1, ["board: %s — %s" % (COULD_NOT_RUN, unreachable)]
    if bin_why is not None:  # the lane's flight would be counted without the bin's cards
        return 1, ["move: could-not-run — " + check_backlog.BIN_UNREAD % bin_why]
    try:
        fields = read_fields(project_id, ask, spent)
    except Unreadable as unread_fields:
        return 1, ["move: could-not-run — the board's fields: %s" % unread_fields]
    return move(boards, project_id, fields, args.card, args.stage, args.waiting_on, dt.date.today(), ask,
                dry_run=args.dry_run)


def main(argv=None, ask=None):
    """The CLI. `ask` is the gh that `move` reads and writes through (default: gh), so a test passes a fake one."""
    parser = argparse.ArgumentParser(description="The state of both boards, spark's and the bin's, at a session start, "
                                                 "every card of both as JSON (list, P2112), "
                                                 "the day-close as a status update on spark's board (P102c), and a "
                                                 "card's move after the gate's limits are checked (P1021). It reads "
                                                 "and writes through the PO's own gh login, and writes only the "
                                                 "day-close and a card's move.")
    verbs = parser.add_subparsers(dest="verb", required=True)
    verbs.add_parser("status", help=STATUS_HELP, description=STATUS_HELP).add_argument(
        "--when-in", nargs="+", metavar="DIR", help="the PO's project folders: nothing shows outside them, and their git "
                                                    "history gives the working days (default: the current folder's)")
    verbs.add_parser("list", help=LIST_HELP, description=LIST_HELP).add_argument(
        "--json", action="store_true", help="accepted and changes nothing: list prints JSON only")
    close = verbs.add_parser("close", help=CLOSE_HELP, description=CLOSE_HELP)
    close.add_argument("line", help="the day's one line, or - to read it from stdin")
    close.add_argument("--date", help="the day to close, YYYY-MM-DD (default: today), for a day missed: the update's "
                                      "start date. What it shows is still today's flight and waits, and the inflow "
                                      "and the retro's age still count from today")
    close.add_argument("--dry-run", action="store_true",
                       help="print the update and post nothing (a day already closed is still refused)")
    moving = verbs.add_parser("move", help=MOVE_HELP, description=MOVE_HELP)
    moving.add_argument("card", type=int, help="the card's issue number in spark's repository")
    moving.add_argument("stage", choices=check_backlog.STAGES, help="the stage it moves to")
    moving.add_argument("--waiting-on", metavar="WHO", help="who the card waits on, an option of the board's Waiting on "
                                                            "field, such as 'the PO'. Not with Done")
    moving.add_argument("--dry-run", action="store_true", help="check the move and say it. It writes nothing")
    args = parser.parse_args(argv)
    if args.verb == "move":
        if args.waiting_on and args.stage == "Done":
            parser.error("--waiting-on is not taken with Done: a move to Done clears the wait")
        return _move_main(args, ask or (lambda *gh_args: _gh(*gh_args)))
    if args.verb == "list":
        return _list_main()
    if args.verb == "status" and args.when_in and not inside(os.getcwd(), args.when_in):
        return 0
    today = dt.date.today()
    if args.verb == "status":
        disk = disk_status()  # its own guard: a disk not read never hides the board's lines
        spent = []
        reader = _reader(_asking(STATUS_TIMEOUT), spent)
        try:
            boards, prs, closes, _, bin_why, inflow = gather(STATUS_TIMEOUT, spent=spent, reader=reader)
            since = max((day for day, _ in closes), default=today - dt.timedelta(days=14))
            seen = inflow_and_retro_lines(inflow, read_retro(), today)
            print("\n".join(status_lines(boards, prs, closes, work_days(args.when_in or [os.getcwd()], since), today,
                                         bin_why=bin_why or "no bin board was given", disk=disk,
                                         inflow_and_retro=seen, since=since,
                                         walked=lambda: last_walks(store.home() / WALKS, on_main=on_origin_main))))
        except Exception as broken:  # a session start must never fail (the spec, §2); W1: a look not made is could-not-run
            print("board: could-not-run — %s" % (broken or type(broken).__name__))
            if disk:
                print(disk)
        _say_cost(spent, reader)
        return 0
    spent = []
    reader = _reader(_asking(CLOSE_TIMEOUT), spent)
    try:
        return _close_main(args, today, spent, reader)
    finally:  # a day-close POST that raised still says what the reads cost
        _say_cost(spent, reader)


def _close_main(args, today, spent, reader):
    """`board.py close`: gather() both boards, post the day-close; the exit code. Each read's cost is added to `spent`."""
    try:
        boards, prs, closes, project_id, _, inflow = gather(spent=spent, reader=reader)
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError, KeyError, TypeError) as unreachable:
        print("board: could-not-run — %s" % unreachable)
        return 1
    seen = inflow_and_retro_lines(inflow, read_retro(), today)
    unmade = not_made(seen)
    if unmade:  # a short gh failure must not post an AT_RISK that stays on the board (W1)
        print("\n".join(unmade))
        return 1
    day = dt.date.fromisoformat(args.date) if args.date else today
    try:
        state, body = close_update(sys.stdin.read() if args.line == "-" else args.line, boards,
                                   {d for d, _ in closes}, day, today, inflow_and_retro=seen)
    except ValueError as refused:
        print("close: refused — %s" % refused)
        return 1
    except check_backlog.UnknownStage as unplaced:  # a stage the gate does not know: nothing judged, nothing posted (P167)
        print("board: could-not-run — %s" % unplaced)
        return 1
    body += "\n\nstamped %s" % stamp_now()
    print("close %s (%s):\n%s" % (day.isoformat(), state, body))
    if args.dry_run:
        print("(dry run — nothing posted)")
        return 0
    try:
        _gh("api", "graphql", "-f", "query=" + POST, "-f", "p=" + project_id, "-f", "d=" + day.isoformat(),
            "-f", "s=" + state, "-f", "b=" + body)
    finally:  # a POST that landed and then timed out still ends the saved read, so a retry reads the posted close
        reader.drop()
    print("posted on the spark board")
    return 0


if __name__ == "__main__":
    sys.exit(main())
