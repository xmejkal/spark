"""An app's store, the port `store` of `ports.PORTS`: where the person's data lives. `Store` is the base of its adapters:
the app's private folder, its lock and its list of projects, which stay on this machine whatever store is picked. The
first adapter, `folder`, is `MemoryStore`, a private folder of the person's (0700, its files 0600), never inside a git
work tree; `sqlite` is `sqlite_store.SqliteStore`. `STORES` is the port's built-in table and `store_for` makes the store
that the app's settings pick, with the app's name and its private folder. Cut from spark's
`scripts/spark/records/store.py` and `paths_privacy.py` at its commit 53734a5e3."""

import contextlib
import errno
import json
import os
import re
import stat
import threading
from pathlib import Path

from spark.core import app_home
from spark.core.codes import Code
from spark.core.errors import SparkError
from spark.core.part_name import PART_SUFFIX, write_file
from spark.core.privacy import Pasted, Privacy
from spark.core.probe import store_probe
from spark.core.project_lock import locked_file
from spark.base.ports import Adapter, pick

STORE_IN_REPOSITORY = Code("store_in_repository", "the store would be inside a git work tree, and what the person owns stays out of every repository",
                           "give the app a store folder outside every git work tree")
KEY_NOT_PLAIN = Code("key_not_plain", "a key is plain lower-case names joined by '/' of the app's own inside the store, and this one is not",
                   "give lower-case names joined by '/', such as facts/work.md, and none of the store's own")
STORE_CHANGED = Code("store_changed", "what the store holds under that key is not what was read, so nothing is written",
                     "read it again, then make the change on what it holds now")
STORE_NOT_WRITABLE = Code("store_not_writable", "the store's folder cannot be made or written where the app points it",
                          "point the app's store at a folder you can write")
FILE_REFUSED = Code("file_refused", "a file of the store could not be read, written, removed or listed: the sentence names it",
                    "fix the file the sentence names, or its permissions, then run again")
RECORD_FILE_BROKEN = Code("record_file_broken", "a file of the store is not JSON, or not in its shape",
                          "fix the file the sentence names by hand, then run again")
#: A name of one file or folder of the store: lower-case letters, digits and '-'.
PLAIN = re.compile(r"[a-z0-9][a-z0-9-]*")
PROJECTS_FILE = "projects.json"
#: An app's key: plain names joined by '/'.
KEY = re.compile(r"[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*")
#: The machine's own names at the top of a store (the projects, the online run and its log, the spend cap, its log and the run ledger
#: with its PAUSE file, which a Mac also opens as `pause`): no key names one of them or anything under it. The machine's
#: newer files have dot names (`.settings.json`, `.store.lock`, `.store.sqlite3` and its side files), which no key has.
#: The feedback notes are the person's data, so they are keys under `feedback/`.
OWN = ("caps.json", "mcp-online.json", "mcp-online.log", "pause", PROJECTS_FILE, "runs.jsonl", "spend.jsonl", "spend.lock")
#: `write`'s `was` when the caller read nothing: replace whatever is there.
ANY = object()
#: Where the app's private folder is (`core.app_home`, which the settings read too), named here for the store's callers.
expanded, home_of, data_home_of = app_home.expanded, app_home.home_of, app_home.data_home_of


def _is_key(key):
    """A key: plain names, none of the platform's own at the top, and none that ends in `.part`, which a write in progress has."""
    return (isinstance(key, str) and KEY.fullmatch(key) is not None and key.split("/")[0] not in OWN
            and not key.endswith(PART_SUFFIX))


class Store(Adapter):
    """Strategy: the person's memory of the app `app`, whatever holds its values: the base of every adapter of the store
    port. The app's private folder `home`, which the app chooses, stays on this machine whatever store is picked: the
    base holds it, its lock, its list of projects and the mask of its paths, and a subclass gives where the values live.
    `version` is the app's, kept on each feedback note.

    The contract of `read`, `write`, `keys`, `delete` and `locked`, which `platform_base.contracts.store.StoreContractTest`
    checks for every store:
    - A key is plain lower-case names joined by '/', such as `facts/work.md`: `[a-z0-9][a-z0-9._-]*` each. Any other
      key, one of the platform's own names (`OWN`) and one that ends in `.part` is a SparkError `key_not_plain`, and nothing is read or
      changed. A key is never also the folder of another key. The store follows no link: a key through one is refused.
    - A value is bytes, private to the person. A failure to read, write, remove or list is a SparkError `file_refused`.
    - `write` with `was` changes a value only if the store still holds what the caller read: of two writers with one
      `was`, one wins and the other is a SparkError `store_changed`.
    - `locked()` holds the store for this thread from a change's plan to its last write: any other holder waits. Inside it,
      `write` and `delete` take it again without waiting, and only the outermost lets go. A read never waits.
    - A store that cannot be made or written where the app points it is a SparkError `store_not_writable`."""

    #: The error each refusal of the store is: a SparkError, or an app's own subclass that its callers catch (spark's StoreError).
    error = SparkError
    #: (thread, home) of each store this process holds: what lets `locked()` pass through for the thread that holds it, so
    #: two stores of one folder (a copy from one to the other) are one holder.
    _held = set()
    #: The folder as the app gave it, for the mask. None in a subclass that does not call this `__init__`: the mask then has `home` alone.
    given = None

    def __init__(self, app, home, version=None, how_to_list=None):
        """`how_to_list` is the app's words for putting a folder on the list, such as `init_project.py --project FOLDER`:
        the line of an empty list and the fix of a broken one name it. None names nothing."""
        self.given = expanded(home).absolute()  # a line can print the path as the app wrote it, through a link
        self.app, self.home, self.version = app, self.given.resolve(), version
        self.how_to_list = how_to_list

    def read(self, key):
        """The bytes last written to `key`, or None for a key that the store does not hold."""
        raise NotImplementedError

    def write(self, key, data, was=ANY):
        """`data` (bytes) as the whole value of `key`, new or replaced: a write that fails halfway leaves the old value.
        `was` is the bytes the caller read, or None for no such key yet: when the store holds something else, a SparkError
        `store_changed`, and nothing is changed."""
        raise NotImplementedError

    def keys(self, prefix=""):
        """The keys that start with `prefix`, sorted; `prefix` is text, not a folder (`facts` finds `facts-old.md` too)."""
        raise NotImplementedError

    def delete(self, key):
        """Remove `key` and its value; a key that the store does not hold is no error."""
        raise NotImplementedError

    def checked(self, key):
        """`key`, or a refusal `key_not_plain` for what is no key of the store (the contract above)."""
        if not _is_key(key):
            raise self.error("%r is not a key of the store", str(key), code=KEY_NOT_PLAIN)
        return key

    def probe(self):
        """(status, observed): whether the store's folder can be written. It writes nothing and names no path."""
        return store_probe(self)()

    def privacy_for(self, project, secrets=(), pasted=Pasted()):
        """The mask of a run's paths: the project's, the store's and the home folder's, each value of `secrets` as `***`,
        and the places a person pastes (`pasted`) as they are."""
        return Privacy.of(project, self.given or self.home, Path.home(), secrets, pasted)

    def folder(self, *parts):
        """The folder `parts` of the store, made private with each folder above it in the store; refused inside a git work tree."""
        target = self.home.joinpath(*parts)
        try:
            real = target.resolve()  # a link into a git work tree is inside it
        except (OSError, RuntimeError) as cannot:  # a link that loops: RuntimeError before Python 3.13
            raise self.error("cannot make %s for the store (%s)", target, cannot, code=STORE_NOT_WRITABLE) from None
        if any((folder / ".git").exists() for folder in (real, *real.parents)):
            raise self.error("%s would be inside a git work tree", target, code=STORE_IN_REPOSITORY)
        try:
            target.mkdir(parents=True, exist_ok=True)
            for depth in range(len(parts) + 1):
                os.chmod(self.home.joinpath(*parts[:depth]), 0o700)
        except OSError as cannot:
            raise self.error("cannot make %s for the store (%s)", target, cannot, code=RECORD_FILE_BROKEN if parts and self.home.is_dir() and cannot.errno != errno.ELOOP
                             else STORE_NOT_WRITABLE) from None  # a link that loops, from Python 3.13 on
        return target

    def write_own(self, path, data):
        """For the platform's own files, which have no key: `data` as the whole private file `path` in a folder that is made."""
        try:
            write_file(path, data, private=True)
        except OSError as cannot:
            raise self.error("%s cannot be written (%s)", path, cannot, code=FILE_REFUSED) from None

    @contextlib.contextmanager
    def locked(self):
        """Hold the store for this thread (the contract above): here the file `.store.lock` in the store's folder, which is made, and
        never the folder itself, which a run's ProjectWriteLock holds. One holder at a time on this machine. The lock is no record, so a
        store inside a git work tree is held too (its private writes are refused there, as `folder` says), and the store is known by
        where it really is: two spellings of one folder are one holder."""
        try:
            holder = (threading.get_ident(), self.home.resolve())
        except (OSError, RuntimeError) as cannot:  # a link that loops: RuntimeError before Python 3.13
            raise self.error("cannot make %s for the store (%s)", self.home, cannot, code=STORE_NOT_WRITABLE) from None
        if holder in self._held:
            yield
            return
        try:
            self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
            held = locked_file(self.home / ".store.lock")
        except OSError as cannot:  # a file in the store's place or in the lock's, or a folder the app may not write
            raise self.error("cannot make %s for the store (%s)", self.home / ".store.lock", cannot, code=STORE_NOT_WRITABLE) from None
        self._held.add(holder)
        try:
            yield
        finally:
            self._held.discard(holder)
            os.close(held)

    def projects(self):
        """{name: folder} of the person's projects."""
        path = self.home / PROJECTS_FILE
        try:
            listed = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except OSError as cannot:
            raise self.error("%s cannot be read (%s)", path, cannot, code=FILE_REFUSED) from None
        except ValueError as broken:
            raise self.error("%s is not JSON (%s)", path, broken, code=RECORD_FILE_BROKEN, fix=self.relist_fix(path)) from None
        if not isinstance(listed, dict) or not all(isinstance(folder, str) for folder in listed.values()):
            raise self.error("%s is not an object of project folders", path, code=RECORD_FILE_BROKEN, fix=self.relist_fix(path))
        return {name: Path(folder) for name, folder in listed.items()}

    def relist_fix(self, path):
        """The fix of a broken list: mend it by hand, or, when the app says how, delete it and list each project again."""
        if self.how_to_list is None:
            return None
        return "fix %s by hand, or delete it and list each project again: %s" % (path, self.how_to_list)

    def find_listed_name(self, folder):
        """The name `folder` has on the person's list, however its path is spelled, or None when it is not on it."""
        folder = Path(folder).resolve()
        return next((name for name, where in self.projects().items() if where.resolve() == folder), None)

    def plan_listed_name(self, folder):
        """The name `folder` has on the list, or will have once `add_project` lists it: its own, or `name-2` when another folder that
        exists has it. It writes nothing."""
        folder = Path(folder).resolve()
        named, listed = self.find_listed_name(folder), self.projects()
        name, number = folder.name, 2
        while not named and name in listed and listed[name].is_dir():
            name, number = "%s-%d" % (folder.name, number), number + 1
        return named or name

    def add_project(self, folder):
        """Put `folder` on the list under the name `plan_listed_name` gives, and return that name. One on the list is not written again."""
        folder = Path(folder).resolve()
        with self.locked():
            name, listed = self.plan_listed_name(folder), self.projects()
            if name not in listed or listed[name].resolve() != folder:
                listed[name] = folder
                said = json.dumps({each: str(where) for each, where in listed.items()}, indent=2, ensure_ascii=False) + "\n"
                self.write_own(self.folder() / PROJECTS_FILE, said.encode("utf-8"))
        return name


class MemoryStore(Store):
    """Strategy: the store port's `folder` adapter: each value is a file of the folder `home`, one file per key (0600, its
    folders 0700), never inside a git work tree. The contract is `Store`'s."""

    name, cost, where = "folder", "free", "both"
    summary = "a private folder of files, one file per key, on the machine that runs the app"

    def path(self, key):
        """The file of the app's key `key`, such as to name it to the person; refused for what is no key, and for a key that
        goes through a link. It is this folder store's own, no part of the contract: read and write by key."""
        path = self.home
        for part in self.checked(key).split("/"):
            path = path / part
            try:
                linked = path.is_symlink()
            except OSError as cannot:
                raise self.error("%s cannot be read (%s)", path, cannot, code=FILE_REFUSED) from None
            if linked:
                raise self.error("%r goes through a link, which the store does not follow", key, code=KEY_NOT_PLAIN)
        return path

    def read(self, key):
        """The bytes last written to `key`, or None for a key that the store does not hold."""
        path = self.path(key)
        try:
            descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))  # a FIFO never waits
            with open(descriptor, "rb") as held:
                if not stat.S_ISREG(os.fstat(held.fileno()).st_mode):  # a FIFO, a folder or a device is no value
                    raise self.error("%s cannot be read (not a regular file)", path, code=FILE_REFUSED)
                return held.read()
        except FileNotFoundError:
            return None
        except OSError as cannot:
            raise self.error("%s cannot be read (%s)", path, cannot, code=FILE_REFUSED) from None

    def keys(self, prefix=""):
        """The keys that start with `prefix`, sorted; `prefix` is text, not a folder (`facts` finds `facts-old.md` too), and only the
        folder it names is walked (`facts/w` walks `facts`), so an app's other folders cost nothing. What is no key is left out: the
        platform's own files, links, and a write in progress (a name with a leading '.' or ending in `.part`)."""
        def fail(cannot):
            if not isinstance(cannot, FileNotFoundError):  # a store that is not made yet holds no key
                raise cannot

        folder = prefix.rpartition("/")[0]
        if folder and not (KEY.fullmatch(folder) and folder.split("/")[0] not in OWN):  # a folder may end in `.part`
            return []  # no key starts with it
        top, found = self.home, []
        try:
            for part in folder.split("/") if folder else ():
                top = top / part
                if top.is_symlink() or not top.is_dir():
                    return []  # a folder that is not there, a file, or a link holds no key
            for here, _, names in os.walk(top, onerror=fail):
                for path in (Path(here, name) for name in names):
                    key = path.relative_to(self.home).as_posix()
                    if key.startswith(prefix) and _is_key(key) and not path.is_symlink():
                        found.append(key)
        except OSError as cannot:
            raise self.error("%s cannot be listed (%s)", top, cannot, code=FILE_REFUSED) from None
        return sorted(found)

    def delete(self, key):
        """Remove `key` and its value; a key that the store does not hold is no error."""
        path = self.path(key)
        with self.locked():
            try:
                path.unlink(missing_ok=True)
            except OSError as cannot:
                raise self.error("%s cannot be removed (%s)", path, cannot, code=FILE_REFUSED) from None

    def write(self, key, data, was=ANY):
        """`data` (bytes) as the whole value of `key`, new or replaced: a write that fails halfway leaves the old value.
        `was` is the bytes the caller read, or None for no such key yet: when the store holds something else, a SparkError
        `store_changed`, and nothing is changed. Here the value is a file, 0600, compared and replaced under the store's
        lock; a program that writes the file itself, such as an editor, does not take that lock."""
        path = self.path(key)
        self.folder()  # before the lock, so a store inside a git work tree is refused before anything is made
        with self.locked():
            if was is not ANY and self.read(key) != was:
                raise self.error("%s is not what was read", key, code=STORE_CHANGED)
            self.folder(*key.split("/")[:-1])  # only now, so a refused write leaves no folder behind
            self.write_own(path, data)


# The second adapter subclasses `Store` above; the package imports this module first (`memory/__init__.py`, through feedback).
from spark.base.memory.sqlite_store import SqliteStore  # noqa: E402

#: The store port's built-in table, and its default adapter.
STORES = {MemoryStore.name: MemoryStore, SqliteStore.name: SqliteStore}
DEFAULT = MemoryStore.name


def store_for(app, settings, home=None):
    """The store of `app` that `settings` (the store port's PortSettings) picks, made with the app's name and its private
    folder: `home`, else `home_of(app)`. A ValueError of one sentence for a store in no table."""
    return pick("store", settings, made_with=(app, home_of(app) if home is None else home))
