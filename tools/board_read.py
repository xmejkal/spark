#!/usr/bin/env python3
"""
The one reader of the GitHub Projects boards (P811), shared by the pre-push gate (check_backlog.py) and the status and
day-close (board.py). It asks GitHub's GraphQL API for what the limits and the status need and nothing more: one query
per 100 items of a board, page after page until the whole board is read (P168), each field by its name. A page costs 1
point of the 5,000 an hour that GitHub allows the account, and every answer carries what it cost (rateLimit), so a
caller can say what a read spent; every GraphQL read of the board tools is asked through asked(), so each says its cost (P1987). It imports neither of its
two callers. Each run of either appends one line to the read log (log_read(), P2031), so a later look can say who spends
the points.

The seam is BacklogReader's one shape (P2031): board(number), projects(), item(item_id), saved(number), age(number),
fresh() and drop(). GhBacklogReader asks gh. SavedBacklogReader wraps it and keeps each whole board in the store for
SPARK_BOARD_READ_SECONDS (120; 0 is off) in cache_home(), $XDG_CACHE_HOME/spark or ~/.cache/spark; only board.py uses it, and the push gate reads fresh (W6).

    from board_read import read_board, to_items, unread
    project = read_board(2, ask)            # ask(*gh_args) -> the answer as JSON; spent=[] collects the costs
    cards, short = to_items(project), unread("the spark board", project)

Every failure to read — gh missing, refused, timed out, an answer that is no JSON or not the board's shape — is one
error, Unreadable, whose message is the cause as a could-not-run line says it (cause()).
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Protocol

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from now import stamp_now  # noqa: E402
from spark.records import store  # noqa: E402

OWNER = "xmejkal"
#: How a board read in part is said: "holds 12 items, 10 were read" (unread()).
SHORT = "holds %d items, %d were read"
#: How a board whose items held no issue at all is said (unread()): judging it would be "0 open, the limits hold" over
#: a board nobody read (W1), so it is a partial read too.
NO_CARDS = "holds %d items and none of them was read as an issue"
#: The most pages read_board() turns, counted as pages asked, not items read: 50 pages of 100 items. A hasNextPage that
#: never falls — an empty page with a cursor — cannot hold a push or a session start forever; the board is then short.
MOST_PAGES = 50
#: What every answer says it cost, so a caller can say what a read spent (P811).
RATE = "rateLimit{cost remaining limit}"
#: The projects of OWNER by title: the gate finds its boards by their titles, not their numbers.
PROJECTS = "query($login:String!){%s user(login:$login){projectsV2(first:100){nodes{number title}}}}" % RATE
#: What a board item's node asks (QUERY's items, ITEM_QUERY's one item): the item's id, its issue and the four fields.
NODE = """id content{... on Issue{number title createdAt closed stateReason body repository{name} labels(first:10){nodes{name}} parent{number closed} milestone{title}}}
  status:fieldValueByName(name:"Status"){... on ProjectV2ItemFieldSingleSelectValue{name updatedAt}}
  slice:fieldValueByName(name:"Slice"){... on ProjectV2ItemFieldSingleSelectValue{name}}
  waitingOn:fieldValueByName(name:"Waiting on"){... on ProjectV2ItemFieldSingleSelectValue{name}}
  waitingSince:fieldValueByName(name:"Waiting since"){... on ProjectV2ItemFieldDateValue{date}}"""
#: One page of a board (P168, P811): the project's id and status updates (board.py's close posts to the id and reads its
#: day-closes from the updates), and 100 items, each with its board item's id (board.py's move writes through it, P1021)
#: and an issue's number, title, body, when it was filed, whether it closed and why (createdAt closed stateReason, P1838; P1837 reads them too), repository, labels, parent story and milestone title (P2069), and the four fields the limits and the status read, each asked by its name — a renamed field answers null, which is
#: a card with no Status (check_backlog.no_status_on). A draft or a pull request answers an empty content.
QUERY = """query($login:String!,$number:Int!,$after:String){%s user(login:$login){projectV2(number:$number){id
 items(first:100,after:$after){totalCount pageInfo{hasNextPage endCursor} nodes{%s}}
 statusUpdates(first:20,orderBy:{field:CREATED_AT,direction:DESC}){nodes{startDate status body}}}}}""" % (RATE, NODE)
#: One board item by its node id (P2031): a move reads its own card fresh with it, for 1 point.
ITEM_QUERY = "query($id:ID!){%s node(id:$id){... on ProjectV2Item{%s}}}" % (RATE, NODE)
#: Each field of QUERY's nodes and the key a card carries it under (the shape check_backlog reads), with the key of its
#: value.
FIELDS = (("status", "status", "name"), ("slice", "slice", "name"), ("waitingOn", "waiting on", "name"),
          ("waitingSince", "waiting since", "date"))
#: What a read could not use: a missing gh, a refusal, a timeout, an answer that was no JSON or not the board's shape.
FAILURES = (OSError, subprocess.SubprocessError, RuntimeError, ValueError, KeyError, TypeError, AttributeError)


#: The saved read (P2031): its folder in the store, the setting (environment) that gives its life in seconds, 0 for off,
#: and its default.
FOLDER = "saved-board-read"
SETTING = "SPARK_BOARD_READ_SECONDS"
DEFAULT_SECONDS = 120
#: The read log's file name in the cache folder (P2031): one JSON line per run that asked GitHub.
READ_LOG = "board-reads.jsonl"


class Unreadable(RuntimeError):
    """A board, or the project list, that could not be read; its message is the cause (cause())."""


def cause(error):
    """
    Why gh could not be asked, as a could-not-run line says it: the first line gh wrote on stderr that says anything
    ("To get started with GitHub CLI, please run:  gh auth login" — gh's own line), else the message of a RuntimeError
    that gives one (board.py's gh says gh's first line so), else the exception's name — a missing gh, a timeout with
    nothing said, an answer that was no JSON, a key it lacked.
    """
    said = getattr(error, "stderr", None) or ""
    if isinstance(said, bytes):  # a timed-out run's output comes back as bytes whatever text= said
        said = said.decode(errors="replace")
    first = next((line.strip() for line in said.splitlines() if line.strip()), None)
    if first is None and isinstance(error, RuntimeError) and str(error):
        first = str(error)
    return first or type(error).__name__


def open_parent(parent):
    """
    The number of the story a task rides on, from GitHub's `parent { number closed }` (None when it has none), else None
    for a closed parent too: a finished story holds no place in a limit, so its task is the open work and counts as a card
    of its own (P146). The gate and the status read this one rule, so they cannot disagree about who rides.
    """
    if not parent or parent.get("closed"):
        return None
    return parent.get("number")


def asked(ask, spent, *args):
    """
    `ask`'s answer's data for the GraphQL call `args`, its rateLimit added to `spent` when it carries one; any failure is
    Unreadable. The one way every GraphQL read of the board tools is asked, so each says what it cost (P1987).
    """
    try:
        data = ask("api", "graphql", *args)["data"]
    except FAILURES as error:
        raise Unreadable(cause(error)) from None
    if spent is not None and isinstance(data, dict) and data.get("rateLimit"):
        spent.append(data["rateLimit"])
    return data


def cache_home():
    """
    The folder of the saved read and the read log (P2031): $XDG_CACHE_HOME/spark, else ~/.cache/spark. Not the store,
    which a sync commits to git every few minutes. Read at call time, so a test points it at scratch (tests/suite_temp.py).
    """
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "spark"


def log_read(spent, path=None, argv=None, saved_s=None):
    """
    Append one line to the read log `path` (default: READ_LOG in cache_home(), P2031): when (the Prague time), the command line, the parent process's id,
    the points spent and the calls asked. Nothing when `spent` is empty. A log that cannot be written is swallowed: it
    never stops a push or a session start. `saved_s` is the age of a saved read that answered, else None.
    """
    if not spent:
        return
    line = {"at": stamp_now(), "argv": list(sys.argv if argv is None else argv), "ppid": os.getppid(),
            "points": sum(each["cost"] for each in spent), "calls": len(spent), "saved_s": saved_s}
    try:
        target = Path(path or cache_home() / READ_LOG)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(target, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(descriptor, "w") as log:
            log.write(json.dumps(line) + "\n")
    except OSError:
        pass


def projects(ask, spent=None):
    """{title: number} of OWNER's projects, from one PROJECTS query; Unreadable when it could not be read."""
    data = asked(ask, spent, "-f", "query=" + PROJECTS, "-F", "login=" + OWNER)
    try:
        return {p["title"]: p["number"] for p in data["user"]["projectsV2"]["nodes"]}
    except FAILURES as error:
        raise Unreadable(cause(error)) from None


def _page(number, after, ask, spent):
    """One page of the project numbered `number`: the first when `after` is None, else the one after that cursor."""
    cursor = ["-f", "after=" + after] if after else []
    data = asked(ask, spent, "-f", "query=" + QUERY, "-F", "login=" + OWNER, "-F", "number=%d" % number, *cursor)
    try:
        project = data["user"]["projectV2"]
        if project is None:  # GitHub answers a number with no project as null: say which, not a TypeError
            raise Unreadable("no project numbered %d under %s" % (number, OWNER))
        project["items"]["totalCount"], project["items"]["pageInfo"]["hasNextPage"]  # the shape, or Unreadable here
        return project
    except FAILURES as error:
        raise Unreadable(cause(error)) from None


def read_board(number, ask, spent=None):
    """
    The project numbered `number` under OWNER, whole: its first page's id and status updates, and every page's items
    joined under "items" (P168). Each page is one QUERY asked through `ask` (gh's arguments in, the answer's JSON out),
    `after` the cursor the last one ended on, MOST_PAGES at most; each page's cost is added to `spent` when given. A board
    whose pages held fewer items than its totalCount comes back short: unread() says so.
    """
    first = page = _page(number, None, ask, spent)
    nodes, pages = list(page["items"]["nodes"]), 1
    while page["items"]["pageInfo"]["hasNextPage"] and pages < MOST_PAGES:
        page = _page(number, page["items"]["pageInfo"]["endCursor"], ask, spent)
        nodes += page["items"]["nodes"]
        pages += 1
    first["items"]["nodes"] = nodes
    return first


def to_items(project):
    """
    The board's issues in the shape check_backlog reads — status, slice, milestone (its title, or None), waiting on, waiting since, labels, the open
    parent story's number (open_parent) and content {number, title, body, repo} — with when each card's Status last
    changed, and the board item's id as `item_id` (None when the node has none), which board.py's move writes through
    (P1021). A draft or a pull request on the board is no backlog item and is skipped (P811). Unreadable for a node that
    is not the board's shape.
    """
    items = []
    try:
        for node in project["items"]["nodes"]:
            content = node.get("content") or {}
            if "number" not in content or "repository" not in content:
                continue  # a draft or a pull request on the board is no backlog item
            item = {"labels": [label["name"] for label in content["labels"]["nodes"]],
                    "parent": open_parent(content.get("parent")),
                    "content": {"number": content["number"], "title": content["title"], "body": content.get("body") or "",
                                "repo": content["repository"]["name"],
                                "created": content.get("createdAt"), "closed": content.get("closed"),
                                "state_reason": content.get("stateReason")}}
            for field, key, value in FIELDS:
                item[key] = (node.get(field) or {}).get(value)
            item["milestone"] = (content.get("milestone") or {}).get("title")
            item["status_changed"] = (node.get("status") or {}).get("updatedAt")
            item["item_id"] = node.get("id")
            items.append(item)
    except FAILURES as error:
        raise Unreadable(cause(error)) from None
    return items


def unread(subject, project):
    """
    How the board was read only in part — `subject` and SHORT: "the spark board holds 130 items, 1 were read", "it holds
    25 items, 2 were read" — or NO_CARDS when items came and none of them was an issue, or None when every item came.
    The gate and the status say could-not-run over spark's board with it (W1), and set the bin's aside with it.
    """
    nodes = project["items"]["nodes"]
    held, read = project["items"]["totalCount"], len(nodes)
    if held > read:
        return "%s %s" % (subject, SHORT % (held, read))
    if nodes and not to_items(project):
        return "%s %s" % (subject, NO_CARDS % read)
    return None


class BacklogReader(Protocol):
    """
    The seam every board read goes through (P2031), and its two members' one shape. `board(number)` is read_board's project,
    `projects()` is {title: number}, `item(item_id)` is one board item read fresh. `saved(number)` says whether this run's
    board came from the saved read, `age(number)` how old in whole seconds, `fresh()` is a reader that never serves a
    saved read, and `drop()` ends the saved reads after a write.
    """

    def board(self, number): ...

    def projects(self): ...

    def item(self, item_id): ...

    def saved(self, number): ...

    def age(self, number): ...

    def fresh(self): ...

    def drop(self): ...


class GhBacklogReader(BacklogReader):
    """
    The BacklogReader that asks GitHub through `ask`, the costs added to `spent`; it never saves, so `saved()` is False,
    `age()` is None, `fresh()` is itself and `drop()` does nothing. SavedBacklogReader wraps it.
    """

    def __init__(self, ask, spent=None):
        self.ask, self.spent = ask, spent

    def board(self, number):
        return read_board(number, self.ask, self.spent)

    def projects(self):
        return projects(self.ask, self.spent)

    def item(self, item_id):
        """The board item `item_id` as a node of QUERY's items (None when GitHub knows none), 1 point."""
        return asked(self.ask, self.spent, "-f", "query=" + ITEM_QUERY, "-f", "id=" + item_id)["node"]

    def saved(self, number):
        return False

    def age(self, number):
        return None

    def fresh(self):
        return self

    def drop(self):
        """Nothing is saved, so nothing is dropped."""


class SavedBacklogReader(BacklogReader):
    """
    A BacklogReader that keeps each whole board read in cache_home() for `seconds` and serves it to the next run (P2031),
    so a session start and a move do not each pay for the board. It wraps `inner`, which reads what is not saved.
    A saved read is stale, and read fresh, when it is `seconds` old or older, or when it started at or before the last
    drop(): a write through board.py. Only board() is saved; projects() and item() always reach `inner`. Never the
    push gate's reader: the gate reads fresh (W6).
    """

    def __init__(self, inner, folder, seconds, clock=time.time):
        self.inner, self.folder, self.seconds, self.clock = inner, Path(folder), seconds, clock
        self._ages = {}  # the boards this run was served, by number, each its age in whole seconds

    @classmethod
    def from_setting(cls, inner, environ=os.environ):
        """The reader with the life that SETTING gives (a whole number of seconds): unset DEFAULT_SECONDS; not a number or below 0 is 0, off."""
        try:
            seconds = max(0, int(environ.get(SETTING, DEFAULT_SECONDS)))
        except ValueError:
            seconds = 0
        return cls(inner, cache_home() / FOLDER, seconds)

    def _dropped(self):
        """The largest time in the drops file (0 for none): a broken line is skipped."""
        try:
            lines = (self.folder / "drops").read_text().splitlines()
        except OSError:
            return 0.0
        times = []
        for line in lines:
            try:
                times.append(float(line))
            except ValueError:
                pass
        return max(times, default=0.0)

    def _read(self, number):
        """The saved board `number`, or None: missing, broken, too old, from the future or started before a drop."""
        try:
            saved = json.loads((self.folder / ("board-%d.json" % number)).read_text())
            started, read = saved["started"], saved["read"]
            age = self.clock() - started
            if 0 <= age < self.seconds and started > self._dropped():
                self._ages[number] = int(age)
                return read
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _save(self, number, started, read):
        """Keep `read`, which began at `started`, unless saving is off or a drop came after it began; a failed write is swallowed."""
        if self.seconds == 0 or started <= self._dropped():
            return
        try:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            store.replace_file(self.folder / ("board-%d.json" % number), json.dumps({"started": started, "read": read}), True)
        except OSError:
            pass

    def board(self, number):
        read = self._read(number)
        if read is not None:
            return read
        started = self.clock()  # before the read, so a write during it makes the save stale
        project = self.inner.board(number)
        if unread("", project) is None:
            self._save(number, started, project)
        return project

    def projects(self):
        return self.inner.projects()

    def item(self, item_id):
        return self.inner.item(item_id)

    def saved(self, number):
        return number in self._ages

    def age(self, number):
        return self._ages.get(number)

    def fresh(self):
        """The reader that never serves a saved read, for a caller that reads again: what this run was served is no longer its read."""
        self._ages.clear()
        return self.inner

    def drop(self):
        """A write happened: end every saved read. One short append to the drops file, so two sessions that drop at once both keep their line."""
        try:
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            descriptor = os.open(self.folder / "drops", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(descriptor, "w") as drops:
                drops.write("%f\n" % self.clock())
            for each in self.folder.glob("board-*.json"):
                each.unlink(missing_ok=True)
        except OSError:
            pass
