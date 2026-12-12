"""
Where spark keeps what it keeps, and how bytes get there (P88; docs/2026-10-04-store-design.md §6.1).

The person's store is one folder outside every repository: the kept documents, the catalog, the drawer, the shelf, the
history, the projects list, the tools list. Its place was spelled `Path.home() / ".local" / "share" / "spark"` in two
scripts and read once at import, so the suite kept away from the real one only by patching sixteen constants by hand —
and a test that forgot one would have written into the person's store. Now `home()` reads it on every call.

This module owns *where* and *how bytes move*; `record_kind` owns what a record must be.
"""

import atexit
import contextlib
import contextvars
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import sys
import tempfile
import threading
import urllib.parse
from pathlib import Path

from spark.records import records_codes
from spark.core.part_name import PART_SUFFIX, clear_dead_parts, part_of
from spark.core import outcomes
from spark.core.errors import CodedMessageError
from spark.core.text_guards import FILE_NAME_MAX_BYTES, file_name_problem  # noqa: F401  (moved there; kept here as `store.file_name_problem`)

try:
    import fcntl
except ImportError:  # spark installs on macOS and Linux (README); where there is no fcntl, a write takes no lock
    fcntl = None

#: The plugin's own folder: spark's library of parts and boards ships here, read-only.
PLUGIN = Path(__file__).resolve().parents[3]

#: The suite never touches the person's store (P88). A process running unittest gets a scratch one here, at
#: import, whatever SPARK_HOME it inherited (spark's own refusals tell people to set it), and every script it
#: starts inherits the scratch one. A test needing a store of its own patches the environment after import.
#: No script imports unittest — tests/test_store.py proves it — so a real run never takes this branch.
#: The scratch store goes when the process exits (P172): the one made here, never the SPARK_HOME it replaced.
if "unittest" in sys.modules:
    os.environ["SPARK_HOME"] = _suite_home = tempfile.mkdtemp(prefix="spark-suite-")
    atexit.register(shutil.rmtree, _suite_home, True)
    os.environ["CLAUDE_CODE_SESSION_ID"] = "spark-suite"  # P97: a test's steps never name the person's own session


def _spark_home():
    """The SPARK_HOME of the environment, or None."""
    return os.environ.get("SPARK_HOME")


def home():
    """The store's folder, read from the environment on every call (§6.1): SPARK_HOME, else `default_store()`."""
    return Path(_spark_home()) if _spark_home() else default_store()


def default_store():
    """The store with no SPARK_HOME, whatever it says now: XDG_DATA_HOME/spark, else ~/.local/share/spark (P1286)."""
    if os.environ.get("XDG_DATA_HOME"):
        return Path(os.environ["XDG_DATA_HOME"]) / "spark"
    return Path.home() / ".local" / "share" / "spark"


def read_given_env():
    """The environment a caller sets to reach this store: `{"SPARK_HOME": <whole path>}` when this run had a SPARK_HOME,
    else None (P473). A relative one is made whole, since the caller runs from any folder (P283)."""
    given = _spark_home()
    return {"SPARK_HOME": str(Path(given).resolve())} if given else None


def page_with_store(items, start, op, argv, budget=3400):
    """outcomes.page, with this store on the next step's env, so a caller in a fresh environment pages the same drawer
    (P473). `budget` is the page's, less what the caller's other data takes (P1769)."""
    shown, truncated = outcomes.page(items, start, op, argv, budget=budget)
    if truncated and truncated["next"]:
        outcomes.add_env(truncated["next"], read_given_env())
    return shown, truncated


def prefix_home(line):
    """`line` for a person to run later, led by SPARK_HOME=<this store> when this run had one (P463): the line then
    sees the same downloads and grants. Only the value is quoted, so the shell reads an assignment."""
    given = read_given_env()
    return "SPARK_HOME=%s %s" % (shlex.quote(given["SPARK_HOME"]), line) if given else line


def format_rerun_line(script, arguments):
    """The line a person runs in their own terminal: `script` by its whole path, so it runs from any folder (P283),
    then `arguments`, each quoted where the shell needs it, led by the store this run used (P463)."""
    return prefix_home(shlex.join([str(Path(script).resolve())] + [str(argument) for argument in arguments]))


#: What lives under the home (§5.1); every path into the store is one of these.
#: `sources`: kept documents (P61, P62a) — ONE store outside the plugin, because a published plugin cannot carry
#: vendor documents; each file under its own checksum, so a record finds it without searching. A record holds the
#: pointer (`documents`), never the file.
#: `catalog`: everything research has read and not chosen (P83) — a candidate keeps its part facts (pinout, power,
#: body, the cited facts: the PO, 2026-10-04) and no seller listings, which go stale before anyone reads them (W21).
#: `boards`: one record per physical board the person deployed to, by its MAC (P215, D23, D44) — not a board file.
#: `board-shelf`: the board files the person chose before, from any project (P989): the shelf's own `boards` folder.
#: `grants`: one live grant per physical board, by its MAC: the yes the person typed for a time limit (P253, D12), and the
#: file `direct_flashing_disallowed`, which keeps every grant from answering a deploy with no simulation (P1029).
#: `known-boards`: one record per project folder, the board its looks read after the person's yes (P865).
#: `registered-projects`: the projects that are not spark's and record their deploys, by name (P920).
#: `launcher`: the file a tool outside spark runs to reach `bench.py` (P920).
#: `passage-index`: the passage index, derived from the records and rebuilt by `parts.py --index-passages` (P1415).
#: A new place is classified in `storage.py` too: served or outside (P1036).
PLACES = {"sources": "sources", "catalog": "catalog", "downloads": "downloads", "tools": "tools.json",
          "drawer": "drawer", "drawer-import": "drawer-import", "shelf": "shelf", "projects": "projects.json",
          "history": "history.jsonl", "boards": "boards", "grants": "grants", "known-boards": "known-boards",
          "registered-projects": "registered-projects.json", "launcher": "launcher/bench.py", "board-shelf": "shelf/boards",
          "passage-index": "index/passages.sqlite"}


def place(name):
    """The path of one of the store's places, under today's home."""
    return home() / PLACES[name]


def layers(kind, library, project=None, drafts=False):
    """
    Where records of one kind are read from, nearest first (§5.5): the project's own, the shelf (the parts and the board
    files the person chose before, from any project; a board's in the shelf's `boards` folder, P989), spark's library,
    then — only for parts, and only when drafts are asked for — the catalog.
    `library` is the plugin's folder for the kind, which the module that ships it names.
    """
    rows = [("project", Path(project) / kind)] if project else []
    rows.append(("shelf", place("shelf" if kind == "parts" else "board-shelf")))
    rows.append(("library", Path(library)))
    rows += [("catalog", place("catalog"))] if kind == "parts" and drafts else []
    return rows


def records(kind, library, project=None, drafts=False, skip=()):
    """{id: (layer, path)} for every record in every layer, the nearest winning — the one walk (§6.1)."""
    found = {}
    for layer, folder in reversed(layers(kind, library, project, drafts)):
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            if path.name not in skip:
                found[path.stem] = (layer, path)
    return dict(sorted(found.items()))


#: The places only the person should see (§5.8): files 0600 in folders 0700, and never inside a git work tree,
#: where one `git add .` would publish them.
PRIVATE = ("drawer", "drawer-import", "shelf", "projects", "history", "boards", "grants", "known-boards",
           "registered-projects", "launcher", "board-shelf", "passage-index")

#: A key names one file inside a place, and only that: lower-case letters, digits and '-'.
PLAIN = re.compile(r"[a-z0-9][a-z0-9-]*")

#: The only URL schemes spark's one door opens (§6.5), for a cited URL and for every redirect it follows. A `file:`, `ftp:`
#: or `data:` URL — or a redirect to one — is how a hostile source would read the person's files or reach a server of its
#: own choosing.
WEB_SCHEMES = ("http", "https")


class StoreError(CodedMessageError):
    """Error: a store spark cannot read, or a write it will not make. The message is the whole sentence; its values are flattened (P444), and its `code` is records_codes'."""


#: What a write says when its `.part` is taken by a link, a folder or a FIFO, or made again by another run (P1054). The second still happens to `keep`, whose `.part` has the fixed name.
PART_IN_THE_WAY = "%s is in the way: spark makes a new file there before the file takes its name, and never writes through a link, a folder or a FIFO — delete it if it is not yours"
PART_BEING_WRITTEN = "%s is being written by another run: run it again once that one is done"


class PartTakenError(FileExistsError):
    """Error: a `.part` taken by a link, a folder, a FIFO or another run (P1054). An OSError, so each caller of a write answers it."""


def _clear_part(part):
    """Remove the regular `.part` a killed write left, and refuse anything else there. One gone was renamed by another run."""
    with contextlib.suppress(FileNotFoundError):
        if not stat.S_ISREG(os.lstat(part).st_mode):
            raise PartTakenError(PART_IN_THE_WAY % part) from None
        os.unlink(part)


def _new_part(part, mode):
    """The descriptor of `part`, made new at `mode` (P1054): O_EXCL never follows a link, so nothing outside is written."""
    for _ in range(2):
        try:
            return os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)  # O_EXCL also refuses a link at the name
        except FileExistsError:
            _clear_part(part)
    raise PartTakenError(PART_BEING_WRITTEN % part)


def slug(text):
    """A key made from words (§5.1): lower case, letters and digits joined by '-', at most 60 — never a raw label or SKU."""
    made = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:60].rstrip("-")
    return made or "entry"


def inside_git(path):
    """The git work tree a path is or would be inside, or None — walked up from the path, which need not exist yet."""
    resolved = Path(path).resolve()
    for folder in [resolved, *resolved.parents]:
        if (folder / ".git").exists():
            return folder
    return None


def write_file(path, text, private=False):
    """
    A whole file (§6.1): written to `.part` and renamed, so a write that fails halfway leaves the old file whole and no
    `.part` behind — and only when the bytes differ, so a retried write changes nothing. A private file is 0600, and its
    `.part` is made new at 0600 before it holds a byte. Returns whether it changed.
    """
    path = Path(path)
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        if private:
            os.chmod(path, 0o600)
        return False
    replace_file(path, text, private)
    return True


def replace_file(path, text, private=False):
    """
    Write `path` whole, whatever it holds now (P1035 PR 2): `text`, a str or bytes (P1723), goes to `.part`, renamed over it, so a write
    that fails halfway leaves the old file whole and no `.part` behind (a killed one leaves its own, removed by the next write). A link or a FIFO at `path` is replaced by the file,
    never written through. Its `.part` is its own (`part_of`, P1608) and made new (P1054); a link, a folder or a FIFO at the old fixed `.part`
    is PartTakenError, a file a killed older write left there is removed, as is any `.part` of a dead process (`clear_dead_parts`), and a private one is 0600 before it holds a byte. `write_file` calls it once the bytes
    differ; the page calls it directly, so an old page that is not UTF-8 never stops its write.
    """
    path = Path(path)
    _clear_part(path.with_name(path.name + PART_SUFFIX))  # the fixed name no write uses now: a link, a folder or a FIFO there is refused, what a killed older write left is removed
    clear_dead_parts(path)
    part = part_of(path)
    descriptor = _new_part(part, 0o600 if private else 0o666)  # before the try: a `.part` it refused is never removed
    try:
        with open(descriptor, "wb") as out:
            out.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        part.replace(path)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def write_json(name, key, data):
    """
    Put one JSON file into a place (§5.1) and say whether it changed. `key` names the file inside the place (None for a
    place that is itself a file). A private place is written 0600 in 0700 folders, never inside a git work tree.
    """
    target = find_file(name, key)
    _make_ready(name, target)
    return write_file(target, json.dumps(data, indent=2, ensure_ascii=False) + "\n", name in PRIVATE)


def write_place(name, text):
    """Put `text` into a place that is itself a file (P920: the launcher), as `write_json` puts a JSON file: the git
    refusal and the 0700 folders first, then a private file 0600. Returns whether it changed."""
    target = find_file(name, None)
    _make_ready(name, target)
    return write_file(target, text, name in PRIVATE)


#: The name of a mark file: lower-case letters and '_', so it never meets a file `write_json` names by a plain key.
MARK = re.compile(r"[a-z][a-z_]*")


def write_mark(name, mark, text):
    """Put the file `mark` into a place (P1029: grants/direct_flashing_disallowed), as `write_json` puts a JSON file: the
    git refusal and the 0700 folders first, then a private file 0600. Returns the file's path."""
    if not MARK.fullmatch(mark):
        raise StoreError("%r is not a mark name — lower-case letters and '_'", mark, code=records_codes.KEY_NOT_PLAIN)
    target = place(name) / mark
    _make_ready(name, target)
    write_file(target, text, name in PRIVATE)
    return target


#: The stores this process holds, as (thread, home) pairs: what makes `locked()` re-entrant for the thread that holds one.
_HELD = set()


#: How often `_hold_home` starts again when another process moved the folder under it, before it refuses.
HOLD_TRIES = 100


def _remove_empty(made):
    """Take away each folder of `made` that is empty, the deepest first. One that holds something stays."""
    for folder in sorted(made, key=lambda each: len(each.parts), reverse=True):
        try:
            folder.rmdir()
        except OSError:
            pass


def _make_missing(folder, made):
    """Make `folder` and each missing folder above it, and add to `made` only those that this call's own `mkdir` made."""
    for each in reversed((folder, *folder.parents)):
        try:
            if not each.is_dir():
                os.mkdir(each)
                made.add(each)
        except FileExistsError:  # another process made it this moment, or a file is in the way
            pass


def _take(folder):
    """`folder` open and held with `flock`, or None when the folder at the path is not the one held any more."""
    held = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(held, fcntl.LOCK_EX)
        if os.path.samestat(os.fstat(held), os.stat(folder)):
            return held
    except OSError:
        os.close(held)
        raise
    os.close(held)
    return None


def _hold_home(tries=HOLD_TRIES, take=_take):
    """The store's folder, open and held, and the set of folders this call made for it, so it never removes what
    another process made. Another holder may remove an empty folder while this call makes, opens or waits for it.
    The folder at the path is then not the one held, or an error says that it is gone, and the call starts again. A
    file in the way and a folder spark may not open are refused at once. A refusal removes only the folders above
    the store: it holds no lock, and the store's folder at the path may be one that another process holds."""
    folder, made, cannot = Path(os.path.abspath(home())), set(), OSError("the folder changed each time spark took it")
    for _ in range(tries):
        try:
            _make_missing(folder, made)
            held = take(folder)
            if held is not None:
                return held, made
        except (NotADirectoryError, PermissionError) as raised:
            cannot = raised
            break
        except OSError as raised:
            cannot = raised
    _remove_empty(made - {folder})
    # as `_make_ready` (P496): a SPARK_HOME that names a file, or a folder spark may not open
    raise StoreError("cannot make %s for spark's store (%s): point SPARK_HOME at a folder you can write", folder, cannot,
                     code=records_codes.STORE_NOT_WRITABLE)


@contextlib.contextmanager
def locked():
    """
    One writer at a time (§6.1): the store held from a write's plan to its last byte, so two agents writing at once cannot
    each write what the other never read — a part reserved twice, a count lost. The lock is on the store's own folder
    and is no file (P922): one store has one lock whatever the process's environment, and no stray file is in a
    repository. A folder the lock made for a store that did not exist goes again when nothing was written into it, so
    a dry run and a refused write leave nothing. Only when several processes take a store that does not exist at one
    moment, an empty folder above it can stay. The operating system lets go of the lock when its holder exits. A
    `locked()` inside a `locked()` of the same store, in the same thread, passes through and only the outermost lets
    go: a second `flock` on a second open folder would wait behind the first for ever. Where the system has no
    `flock`, nothing is held."""
    holder = (threading.get_ident(), str(home().resolve()))
    if holder in _HELD or not fcntl:
        yield
        return
    held, made = _hold_home()
    _HELD.add(holder)
    try:
        yield
    finally:
        _HELD.discard(holder)
        _remove_empty(made)  # under the lock, so a waiter sees that its folder is gone and starts again
        os.close(held)


def locked_for(path):
    """`locked()` when `path` is a file of the store, else nothing to hold: a project's own file needs no store (P1817)."""
    return locked() if home().resolve() in Path(path).resolve().parents else contextlib.nullcontext()


def require_plain_key(name, key):
    """StoreError `key_not_plain` for a `key` of the place `name` that is not plain. None passes: a place that is one file."""
    if key is not None and not PLAIN.fullmatch(key):
        raise StoreError("%r is not a plain key — lower-case letters, digits and '-' — so it could leave %s", key, name, code=records_codes.KEY_NOT_PLAIN)


def find_file(name, key):
    """The path that `write_json` writes `key` to in the place `name` (None for a place that is one file). It builds the
    path and does not check that the file is there. StoreError `key_not_plain` for a key that is not plain (§5.1)."""
    require_plain_key(name, key)
    return place(name) / (key + ".json") if key is not None else place(name)


def _make_ready(name, target):
    """Refuse a private target inside git, make its parent folder, and tighten the folders to 0700 (§5.8) — before any bytes move."""
    private = name in PRIVATE
    if private and inside_git(target):
        raise StoreError("%s would be inside the git work tree at %s — what you own stays out of every repository; "
                           "point SPARK_HOME at a folder outside it", target, inside_git(target), code=records_codes.STORE_IN_REPOSITORY)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if private:
            for folder in (home(), target.parent):
                os.chmod(folder, 0o700)
    except OSError as cannot:  # P496: a SPARK_HOME that names a file, or a folder spark may not write
        raise StoreError("cannot make %s for spark's store (%s): point SPARK_HOME at a folder you can write", target.parent, cannot, code=records_codes.STORE_NOT_WRITABLE)


def copy_folder(name, source, key):
    """Copy a folder into a place under a plain key, as `write_json` writes a file: the same key check and git refusal; in a private place every folder ends 0700 and every file 0600."""
    find_file(name, key)  # the key check
    target = place(name) / key
    _make_ready(name, target)
    shutil.copytree(source, target, dirs_exist_ok=True)
    if name in PRIVATE:
        os.chmod(target, 0o700)
        for found in target.rglob("*"):
            os.chmod(found, 0o700 if found.is_dir() else 0o600)


def projects():
    """{name: folder} of the person's projects (§5.5), as /spark:init listed them."""
    path = place("projects")
    if not path.is_file():
        return {}
    try:
        listed = json.loads(path.read_text(encoding="utf-8"))
    except OSError as cannot:  # P920: a file spark may not read
        raise StoreError("%s cannot be read (%s) — fix its permissions", path, cannot, code=records_codes.FILE_REFUSED)
    except ValueError as broken:
        raise StoreError("%s is not JSON (%s) — fix it, or delete it and run /spark:init in each project", path, broken, code=records_codes.RECORD_FILE_BROKEN)
    if not isinstance(listed, dict) or not all(isinstance(folder, str) for folder in listed.values()):
        raise StoreError("%s is not an object of project folders — fix it, or delete it and run /spark:init in each project", path, code=records_codes.RECORD_FILE_BROKEN)
    return {name: Path(folder) for name, folder in listed.items()}


_ONLY_PROJECT = contextvars.ContextVar("spark_only_project", default=None)


@contextlib.contextmanager
def only_project(folder):
    """While it holds, in this context, `projects_in_view` gives only the listed project at `folder` (P1943): over one project, the tools read
    and list only that project. `projects` stays the whole list, which its writers and the name checks read."""
    token = _ONLY_PROJECT.set(Path(folder).resolve())
    try:
        yield
    finally:
        _ONLY_PROJECT.reset(token)


def projects_in_view():
    """{name: folder} of the projects a run may read and list: `projects()`, or only the project of the `only_project` that holds."""
    listed, only = projects(), _ONLY_PROJECT.get()
    return listed if only is None else {name: folder for name, folder in listed.items() if folder.resolve() == only}


# --- MVP --- P431 (OC6): a project's name is two things, the one on the list and the one it will have
def find_listed_name(folder):
    """The name a project's folder has on the person's list (§5.5), or None when it is not on it. It reads the list only."""
    folder = Path(folder).resolve()
    return next((name for name, where in projects().items() if where.resolve() == folder), None)


def plan_listed_name(folder):
    """
    The name the project's folder holds on the list, or will hold once `add_project` lists it — `name-2` when another
    folder that still exists has the folder's name. A folder already on the list keeps its name, however its path is
    spelled. It says the name and writes nothing, as `plan_set` and `plan_pick` say what they would write.
    """
    folder = Path(folder).resolve()
    named = find_listed_name(folder)
    if named:
        return named
    listed = {name: str(where) for name, where in projects().items()}
    name, number = folder.name, 2
    while name in listed and Path(listed[name]).is_dir():
        name, number = "%s-%d" % (folder.name, number), number + 1
    return name


def add_project(folder):
    """Put a project on the list under the name `plan_listed_name` gives, and return that name. A folder already on it is not written again."""
    folder = Path(folder).resolve()
    name = plan_listed_name(folder)
    listed = {listed_name: str(where) for listed_name, where in projects().items()}
    if name not in listed or Path(listed[name]).resolve() != folder:
        listed[name] = str(folder)
        write_json("projects", None, listed)
    return name
# --- end MVP ---


#: What makes two history lines one event (§5.7): a line whose key fields equal an earlier one's is not written again.
EVENT_KEYS = {"step": ("project", "step", "session", "start"), "reused": ("project", "need", "part", "board", "entry"),
              "passed_over": ("project", "need", "part", "board", "entry"), "built": ("project", "board", "parts")}


def events():
    """
    The history (§5.7), every line in order — [] before the first. A blank line is no event and is passed over, as a
    transcript's is (cost.py); any other line that is not an event is named by its number, never skipped.
    """
    path = place("history")
    said = []
    # Bytes, not text: str.splitlines() also cuts at U+2028, U+0085 and the like, which a reason may hold unescaped
    # (ensure_ascii=False), and one whole line would read as two broken ones. Bytes cut only at \n, \r and \r\n.
    for number, line in enumerate(path.read_bytes().splitlines() if path.is_file() else [], 1):
        if not line.strip():
            continue  # a hand edit's last Enter stopped every reader of the history: --step, --pick, --tally and built
        try:
            event = json.loads(line.decode("utf-8"))
        except ValueError:  # not JSON, or not UTF-8 (UnicodeDecodeError is a ValueError)
            event = None
        if not (isinstance(event, dict) and isinstance(event.get("event"), str)):
            raise StoreError("%s line %d is not a history event — fix it by hand", path, number, code=records_codes.RECORD_FILE_BROKEN)
        said.append(event)
    return said


def _last_line_is_open(path):
    """Whether the file's last line has no newline — a hand edit can leave it so, and an append would glue itself onto it."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    with open(path, "rb") as history:
        history.seek(-1, os.SEEK_END)
        return history.read(1) != b"\n"


def recorded(event, history):
    """Whether `history` holds an event of the same kind and key as `event` (§5.7): what `append_event` does not write again."""
    keys = EVENT_KEYS[event["event"]]
    return any(other.get("event") == event["event"] and all(other.get(key) == event.get(key) for key in keys) for other in history)


def append_event(event):
    """
    One event onto the history (§5.7) — not written when an event with the same key is there. Returns whether it was.
    Looking and appending are two steps, so the caller holds `locked()` across both (`parts.main` does).
    """
    if recorded(event, events()):
        return False
    target = place("history")
    _make_ready("history", target)
    end_last_line = "\n" if _last_line_is_open(target) else ""
    with open(target, "a", encoding="utf-8") as history:
        history.write(end_last_line + json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.chmod(target, 0o600)
    return True


def _must_be_web(url, redirected_from=None):
    """
    Raise a StoreError unless the door may open `url`: http or https — and `file:` only while the suite runs, whose tests
    fetch files, never the network (the suite guard above: no script imports unittest, so a real run never gets it).
    `redirected_from` is the URL that was asked for, when `url` is where the answer ended.
    """
    scheme = urllib.parse.urlsplit(url).scheme.lower()
    if scheme in WEB_SCHEMES + (("file",) if "unittest" in sys.modules else ()):
        return
    if redirected_from:
        raise StoreError("%s was redirected to a URL whose scheme is %s, and spark follows a redirect only to http or https",
                           redirected_from, scheme or "missing", code=records_codes.URL_REFUSED)
    raise StoreError("%s is not fetched: its scheme is %s, and spark opens only http and https", url, scheme or "missing", code=records_codes.URL_REFUSED)


#: The most bytes one download brings back (P1817): a larger answer is refused, never read whole into memory. A
#: constant until a person needs another size.
DOWNLOAD_MAX_BYTES = 50 * 1024 * 1024


def fetch(url, method="GET", max_bytes=DOWNLOAD_MAX_BYTES):
    """
    spark's one door to the network (§6.5): one download — or, with HEAD, only whether the URL answers, and then the body
    is never read. Nothing else in spark's code opens a URL, and each call is counted from the session's transcript (§6.7).
    It opens http and https URLs only, and follows a redirect only to the same. A URL that does not answer is a
    StoreError, never empty bytes. It reads at most `max_bytes` (P1817): a larger file is `document_too_large` and an
    answer that stops short of its Content-Length is `url_unreachable`, so no partial file is ever returned."""
    import http.client
    import urllib.request
    try:
        _must_be_web(url)
        with urllib.request.urlopen(urllib.request.Request(url, method=method, headers={"User-Agent": "spark"}), timeout=30) as answer:
            _must_be_web(answer.geturl(), redirected_from=url)
            body = b"" if method == "HEAD" else answer.read(max_bytes + 1)
            if len(body) <= max_bytes and getattr(answer, "length", None):  # `read(amt)` hides a short body (http/client.py)
                raise http.client.IncompleteRead(body, answer.length)
    except StoreError:
        raise
    except Exception as unreachable:  # noqa: BLE001 — every way of not answering is the same answer here
        raise StoreError("%s does not answer (%s)", url, unreachable, code=records_codes.URL_UNREACHABLE)
    if len(body) > max_bytes:
        raise StoreError("%s is larger than %d MB, the most spark downloads, so it was not downloaded", url,
                         max_bytes // (1024 * 1024), code=records_codes.DOCUMENT_TOO_LARGE)
    return body


def keep(payload, name):
    """
    The document store's checked keep (§6.2): a file under its checksum, written to `.part`, read back and checked, then
    renamed — what does not match what was fetched is deleted and named, never kept. Returns the checksum. A name that
    `file_name_problem` refuses (a path out of the sources, a control character, one too long to keep) is refused before
    anything is made. A keep that fails for any reason leaves no `.part` behind: `--kept` lists a file under `sources` that
    no record cites yet, so a stray one would read as kept. Its `.part` is made new, as `replace_file`'s is (P1054).
    """
    problem = file_name_problem(name)
    if problem:
        raise StoreError("%s", problem, code=records_codes.FILE_NAME_REFUSED)
    digest = hashlib.sha256(payload).hexdigest()
    folder = place("sources") / digest
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / (name + PART_SUFFIX)
    descriptor = _new_part(part, 0o666)  # before the try: a `.part` it refused is never removed
    try:
        with open(descriptor, "wb") as out:
            out.write(payload)
        if hashlib.sha256(part.read_bytes()).hexdigest() != digest:
            raise StoreError("%s was not kept: what was written is not what was fetched", name, code=records_codes.DOCUMENT_NOT_KEPT)
        part.replace(folder / name)
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    return digest
