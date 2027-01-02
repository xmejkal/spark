"""An app's store, the port `store` of `ports.PORTS`: where the person's data lives. `Store` is the base of its adapters:
the app's private folder, its lock and its list of projects, which stay on this machine whatever store is picked. The
first adapter, `folder`, is `MemoryStore`, a private folder of the person's (0700, its files 0600), never inside a git
work tree; `sqlite` is `sqlite_store.SqliteStore`. `stores.STORES` is the port's built-in table with all of them and `store_for` makes the store
that the app's settings pick, with the app's name and its private folder. Cut from spark's
`scripts/spark/records/store.py` and `paths_privacy.py` at its commit 53734a5e3."""

import contextlib
import errno
import json
import os
import re
import stat
import threading
import time
from pathlib import Path

from platform_base.core import app_home
from platform_base.core.codes import Code
from platform_base.core.errors import CodedMessageError, SparkError
from platform_base.core.part_name import PART_SUFFIX, past_a_reader, write_file
from platform_base.core.privacy import Pasted, Privacy
from platform_base.core.probe import store_probe
from platform_base.core.project_lock import locked_file
from platform_base.core.stored_form import StoredForm
from platform_base.ports import Adapter, pick

STORE_IN_REPOSITORY = Code("store_in_repository", "the store would be inside a git work tree, and the store itself stays out of every repository",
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
STORE_NEWER = Code("store_newer", "the store's data was written by a newer version of the app, and this version cannot read it, so nothing is read or written",
                   "start the newer version of the app; to stay on this one, let the newer version run store go-back to a save from before it, or bring that save back into a new, empty store")
STORE_STAMP_BROKEN = Code("store_stamp_broken", "the store's stamp, which says how new the code must be that reads the data, is no number, so no version reads or writes",
                          "bring back a save into a new, empty store, or write into the stamp the `back_to` of the newest release that ran on this store")
STORE_MOVED = Code("store_moved", "the home of the data moved to another computer, so nothing is read or written here",
                   "open the app from its new home; a save of all of it is in the folder .saves here; to make this computer the home again, run store move --back --apply, and know that what was changed at the new home since is not here")
STORE_HELD = Code("store_held", "another program still holds the store after the set time, so this run wrote nothing and gives no answer",
                  "wait until the other program is done, such as a save, or stop it; then run again")
#: The seconds that an update and a go-back wait for the store (`Store.locked`): they hold the app's release lock meanwhile.
WAIT = 60
#: The file of the store's lock. It holds the number of the sequence lock: one more when a change begins, one more when it ends.
LOCK = ".store.lock"
#: A name of one file or folder of the store: lower-case letters, digits and '-'.
PLAIN = re.compile(r"[a-z0-9][a-z0-9-]*")
PROJECTS_FILE = "projects.json"
#: The owner's list of the apps that may call from another computer (`server.callers`).
CALLERS_FILE = "agent-callers.json"
#: An app's key: plain names joined by '/'.
KEY = re.compile(r"[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*")
#: The machine's own names at the top of a store (the projects, the far callers, the online run and its log, the spend cap, its log and the run ledger
#: with its PAUSE file, which a Mac also opens as `pause`): no key names one of them or anything under it. The machine's
#: newer files have dot names (`.settings.json`, `.store.lock`, `.store.sqlite3` and its side files), which no key has.
#: The feedback notes are the person's data, so they are keys under `feedback/`.
#: The stamp (specs/releases/design.md, section 5) lies among the data, so it goes where the data goes, and no app reaches it: the highest
#: `back_to` of all code that wrote to the store, as a decimal number. A store with no stamp is at 1.
DATA_STAMP = "platform.data"
OWN = (CALLERS_FILE, "caps.json", "mcp-online.json", "mcp-online.log", "pause", DATA_STAMP, PROJECTS_FILE, "runs.jsonl", "spend.jsonl", "spend.lock")
#: How the keys start that let somebody in: a token of another app, open codes and paired phones, the phones that get messages. They never go to git, and going
#: back to an older save leaves them as they are now.
WAYS_IN = ("agents/", "links/", "notify/")
#: `write`'s `was` when the caller read nothing: replace whatever is there.
ANY = object()
#: Where the app's private folder is (`core.app_home`, which the settings read too), named here for the store's callers.
expanded, home_of, data_home_of = app_home.expanded, app_home.home_of, app_home.data_home_of


#: What the file of a folder says that a program makes again: a Python environment, and a cache with the usual tag (bford.info/cachedir).
MADE_AGAIN = (("pyvenv.cfg", re.compile(rb"^home *=", re.M)), ("CACHEDIR.TAG", re.compile(rb"\ASignature: 8a477f597d28d172789f06886806bc55")))


def is_made_again(folder):
    """Whether a program makes the files of `folder` again. What its mark says counts, never the name alone: `pyvenv.cfg` can be a key of an app."""
    for name, says in MADE_AGAIN:
        path = os.path.join(folder, name)
        if os.path.isfile(path):  # a pipe would wait for ever
            with contextlib.suppress(OSError), open(path, "rb") as mark:
                if says.search(mark.read(4096)):
                    return True
    return False


def _is_key(key):
    """A key: plain names, none of the platform's own at the top, and none that ends in `.part`, which a write in progress has."""
    return (isinstance(key, str) and KEY.fullmatch(key) is not None and key.split("/")[0] not in OWN
            and not key.endswith(PART_SUFFIX))


def stamp_bytes(number):
    """The stamp `number` as a store and a save file hold it."""
    return b"%d\n" % number


def stamp_number(held):
    """The number of the stamp `held`: bytes, or None for no stamp, which is 1. A ValueError for any other bytes: it is never guessed."""
    if held is not None and not re.fullmatch(rb"[1-9][0-9]{0,99}\n?", held):
        raise ValueError("a stamp is a whole number from 1")
    return 1 if held is None else int(held)


#: The stamp of a store whose data moved out: the day, and the number that it had. It is no number, so a platform from before this shuts the store too.
MOVED = re.compile(rb"moved (\d{4}-\d\d-\d\d) ([1-9][0-9]{0,99})\n?")


def _number(held):
    """The number in the open lock file `held`, odd while a change is going on. What is no number counts as a change that was cut."""
    try:
        os.lseek(held, 0, os.SEEK_SET)
        return int(os.read(held, 32) or b"0")
    except (ValueError, OSError):
        return 1


def _count(held, odd):
    """Write the next number into the lock file `held`, if the number is `odd` now. shortcut: on a full disk the first number cannot be kept,
    so a read beside a removal is not made again there; write it when the store is made, if a full disk ever does harm"""
    number = _number(held)
    if number % 2 == odd:
        with contextlib.suppress(OSError):  # a full disk must not stop the change itself, such as a removal that makes room
            os.lseek(held, 0, os.SEEK_SET)
            os.ftruncate(held, os.write(held, b"%d\n" % (number + 1)))


class Store(Adapter):
    """Strategy: the person's memory of the app `app`, whatever holds its values: the base of every adapter of the store
    port. The app's private folder `home`, which the app chooses, stays on this machine whatever store is picked: the
    base holds it, its lock, its list of projects and the mask of its paths, and a subclass gives where the values live.
    `version` is the app's, kept on each feedback note.

    The contract of `read`, `write`, `keys`, `delete`, `locked`, `change_token` and `stamp`, which `platform_base.contracts.store.StoreContractTest`
    checks for every store:
    - A key is plain lower-case names joined by '/', such as `facts/work.md`: `[a-z0-9][a-z0-9._-]*` each. Any other
      key, one of the platform's own names (`OWN`) and one that ends in `.part` is a SparkError `key_not_plain`, and nothing is read or
      changed. A key is never also the folder of another key. The store follows no link: a key through one is refused.
    - A value is bytes, private to the person. A failure to read, write, remove or list is a SparkError `file_refused`.
    - `write` with `was` changes a value only if the store still holds what the caller read: of two writers with one
      `was`, one wins and the other is a SparkError `store_changed`.
    - `locked()` holds the store for this thread from a change's plan to its last write: any other holder waits. Inside it,
      `write` and `delete` take it again without waiting, and only the outermost lets go. A read never waits.
    - `change_token()` is equal twice only when no value changed in between, and None from the first change under a lock to the end of that lock. So a
      reader of several values finds out that they are not of one moment. An adapter calls `change_begins` before anybody can see a change.
    - A store that cannot be made or written where the app points it is a SparkError `store_not_writable`.
    - Code whose `form.version` is below the stamp neither reads, lists, writes nor deletes: a SparkError `store_newer`. A stamp that is
      no number shuts every version out (`store_stamp_broken`). Each adapter gives the bytes of its stamp to `admitted`: in a change under the
      lock, and in a read or a list after the value, because a newer program raises the stamp before its first value. A store whose value and
      stamp are two files looks before the value too, because `store go-back` can change the folder between them.
    - `move_out(day)` shuts the store for every version, in one step under the lock: from then on each call is a SparkError `store_moved`, and so is
      `stamp`. `move_back()` opens it again with the stamp that it had. Both change no value.
    - A change (a write, or a delete of a key that is there) raises the stamp to `form.back_to`, before the value or in one step
      with it. A read never raises it, and neither does a change that the store refuses. Nothing lowers it. Known limit: a store that
      cannot do both in one step can keep a raised stamp when the disk fails at the very change of the value."""

    #: The error each refusal of the store is: a SparkError, or an app's own subclass that its callers catch (spark's StoreError).
    error = SparkError
    #: {(thread, home) of each store this process holds: its open lock file, or None when its changes are not counted}: what lets
    #: `locked()` pass through for the thread that holds it, so two stores of one folder (a copy from one to the other) are one holder.
    _held = {}
    #: The folder as the app gave it, for the mask. None in a subclass that does not call this `__init__`: the mask then has `home` alone.
    given = None
    #: The two numbers of the running code (`core.stored_form`); `store_for` sets the app's own.
    form = StoredForm()
    #: True when the values lie on another computer (`far_store.FarStore`).
    far = False
    #: The settings of the store port that picked this store, without `use`.
    values = {}
    #: The app's own: a call that gives its things as text, {"letters/ann.md": "Dear Ann, ..."}, for `store save-text`. None: the app has no text files.
    texts = None
    #: The app's own: how its keys start that let somebody in, such as ("devices",). They never go to git with the text files, going back to an older save leaves them as they are now, and a bring-back leaves them out.
    ways_in = ()
    #: True for made-up data (`memory.demo.fill_once` sets it): its text files and the real ones never share a repository.
    made_up = False

    def __init__(self, app, home, version=None, how_to_list=None):
        """`how_to_list` is the app's words for putting a folder on the list, such as `init_project.py --project FOLDER`:
        the line of an empty list and the fix of a broken one name it. None names nothing."""
        self.given = expanded(home).absolute()  # a line can print the path as the app wrote it, through a link
        self.app, self.home, self.version = app, self.given.resolve(), version
        self.how_to_list = how_to_list

    def lets_in(self, key):
        """Whether `key` holds who may come in, or a key to somewhere else."""
        return key.startswith((*WAYS_IN, *self.ways_in))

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

    def read_all(self, prefix=""):
        """{key: bytes} of the keys that start with `prefix`, sorted. An adapter on another computer asks once for all of them."""
        found = ((key, self.read(key)) for key in self.keys(prefix))
        return {key: data for key, data in found if data is not None}  # None: removed since the list

    def delete(self, key):
        """Remove `key` and its value; a key that the store does not hold is no error."""
        raise NotImplementedError

    def beside(self, folder):
        """An empty store in `folder` for a test of a save: of the same kind, or a folder store for one whose values are far away."""
        return type(self)(self.app, folder)

    def stamp(self):
        """The lowest version whose code can read what the store holds, 1 when no code raised it. It refuses no version, so a look before
        an update can ask it; a stamp that is no number is a SparkError `store_stamp_broken`."""
        raise NotImplementedError

    def held_stamp(self):
        """The bytes of the stamp as the store holds them, or None. An adapter's own, for this base."""
        raise NotImplementedError

    def keep_stamp(self, data):
        """`data` as the bytes of the stamp, on the disk when this returns. An adapter's own, called under the lock."""
        raise NotImplementedError

    def move_out(self, day):
        """The home of the data is another computer since `day` (text, `2026-12-27`): from now on nothing here is read or written."""
        with self.locked():
            stamp = self.admitted(self.held_stamp())
            self.change_begins()
            self.keep_stamp(b"moved %s %d\n" % (day.encode("ascii"), stamp))

    def move_back(self):
        """This is the home of the data again. False when it is already."""
        with self.locked():
            held = self.held_stamp()
            moved = MOVED.fullmatch(held or b"")
            if moved is None:
                self.numbered(held)
                return False
            self.change_begins()
            self.keep_stamp(stamp_bytes(int(moved[2])))
            return True

    def numbered(self, held):
        """The number of the stamp `held` (bytes, None for no stamp), or the refusal `store_stamp_broken` or `store_moved`."""
        moved = MOVED.fullmatch(held or b"")
        if moved:
            raise self.error("the data of %s moved to another computer on %s, and this is no longer its home", self.app, moved[1].decode("ascii"), code=STORE_MOVED)
        try:
            return stamp_number(held)
        except ValueError:
            raise self.error("the stamp %s of the store of %s is no number, so nobody can say which version may read the data", DATA_STAMP, self.app,
                             code=STORE_STAMP_BROKEN) from None

    def admitted(self, held):
        """The number of the stamp `held`, or a refusal when this code cannot read what the store holds (the contract above)."""
        stamp = self.numbered(held)
        if self.form.version < stamp:
            raise self.error("the data of %s was written by a newer version: it needs code that reads form %d, and this code reads form %d",
                             self.app, stamp, self.form.version, code=STORE_NEWER)
        return stamp

    def checked(self, key):
        """`key`, or a refusal `key_not_plain` for what is no key of the store (the contract above)."""
        if not _is_key(key):
            raise self.error("%r is not a key of the store", str(key), code=KEY_NOT_PLAIN)
        return key

    def probe(self):
        """(status, observed): whether the store's folder can be written and this code can read its data. It writes nothing and names no path."""
        status, observed = store_probe(self)()
        if status == "pass":
            try:
                if self.form.version < self.stamp():
                    return "fail", "written by a newer version"
            except SparkError as moved:
                if moved.code != STORE_MOVED:
                    raise
                return "fail", "moved to another computer"
        return status, observed

    def counts(self):
        """How many things the store holds, and the bytes of their values. {} when it cannot be read."""
        try:
            keys = self.keys()
            return {"things": len(keys), "bytes": self._size(keys)}
        except (CodedMessageError, OSError):
            return {}

    def _size(self, keys):
        return sum(len(self.read(key) or b"") for key in keys)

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

    def write_own(self, path, data, replace=None):
        """For the platform's own files, which have no key: `data` as the whole private file `path` in a folder that is made. `replace` and
        the answer, whether the file changed, are `write_file`'s."""
        try:
            return write_file(path, data, private=True, replace=replace)
        except OSError as cannot:
            raise self.error("%s cannot be written (%s)", path, cannot, code=FILE_REFUSED) from None

    @contextlib.contextmanager
    def locked(self, most=None, counted=True):
        """Hold the store for this thread (the contract above): here the file `LOCK` in the store's folder, which is made, and
        never the folder itself, which a run's ProjectWriteLock holds. One holder at a time on this machine. The lock is no record, so a
        store inside a git work tree is held too (its private writes are refused there, as `folder` says), and the store is known by
        where it really is: two spellings of one folder are one holder. It waits for another holder, with `most` at most so many
        seconds: then STORE_HELD. With `counted` false its changes leave the change token as it is: for a note that no other answer is
        made of, such as that an Operation ran."""
        try:
            holder = (threading.get_ident(), self.home.resolve())
        except (OSError, RuntimeError) as cannot:  # a link that loops: RuntimeError before Python 3.13
            raise self.error("cannot make %s for the store (%s)", self.home, cannot, code=STORE_NOT_WRITABLE) from None
        if holder in self._held:
            yield
            return
        try:
            self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
            held, end = locked_file(self.home / LOCK, wait=most is None), time.monotonic() + (most or 0)
            while held is None:
                if time.monotonic() >= end:
                    raise self.error("another program held the store for %s seconds", most, code=STORE_HELD)
                time.sleep(0.005)  # a read waits here for a write of a few milliseconds
                held = locked_file(self.home / LOCK, wait=False)
        except OSError as cannot:  # a file in the store's place or in the lock's, or a folder the app may not write
            raise self.error("cannot make %s for the store (%s)", self.home / LOCK, cannot, code=STORE_NOT_WRITABLE) from None
        _count(held, odd=True)  # a program that was cut in a change left it open
        self._held[holder] = held if counted else None
        try:
            yield
        finally:
            del self._held[holder]
            _count(held, odd=True)
            os.close(held)

    def change_begins(self):
        """For an adapter, under the lock and before anybody can see its change: from here to the end of the lock there is no change token."""
        held = self._held.get((threading.get_ident(), self.home.resolve()))
        if held is not None:
            _count(held, odd=False)

    def change_token(self):
        """What stands for the values as they are now, or None while a change is going on (the contract above). It takes no lock and makes
        nothing. The lock file itself is a part of it, because `store go-back` puts another folder in the store's place."""
        try:
            with open(self.home / LOCK, "rb") as held:
                number = _number(held.fileno())
                return None if number % 2 else (os.fstat(held.fileno()).st_ino, number)
        except OSError:  # no lock file, or none that can be opened: then no change was made or can be
            return (0, 0)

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
    folders 0700), never inside a git work tree. The stamp is the file `platform.data`. The contract is `Store`'s."""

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
        self.admitted(self._bytes(self.home / DATA_STAMP))  # before the value: a go-back can put an older folder here after it
        value = self._bytes(path)
        self.admitted(self._bytes(self.home / DATA_STAMP))  # after the value: a newer program's value never comes without its stamp
        return value

    def _size(self, keys):
        return sum(self.path(key).stat().st_size for key in keys)

    def stamp(self):
        """The lowest version whose code can read what the store holds."""
        return self.numbered(self._bytes(self.home / DATA_STAMP))

    def held_stamp(self):
        return self._bytes(self.home / DATA_STAMP)

    def _raise_stamp(self, stamp):
        """Before a change of a value, under the lock: the stamp, now `stamp`, to this code's `back_to`. A cut after it leaves the old value
        under a stamp that may be too high, never a new value under one that is too low."""
        self.change_begins()
        if self.form.back_to <= stamp:
            return
        self.keep_stamp(stamp_bytes(self.form.back_to))

    def keep_stamp(self, data):
        self.write_own(self.home / DATA_STAMP, data)
        with contextlib.suppress(OSError):  # some disks cannot sync a folder
            folder = os.open(self.home, os.O_RDONLY)
            try:
                os.fsync(folder)  # else a power cut can keep the value's new name and lose the stamp's
            finally:
                os.close(folder)

    def _bytes(self, path):
        """The bytes of the file `path` of the store, or None when there is none."""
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
        platform's own files, links, a folder that a program makes again (`is_made_again`), and a write in progress (a name with a
        leading '.' or ending in `.part`)."""
        self.admitted(self._bytes(self.home / DATA_STAMP))  # before and after the walk, as in `read`, and also when it found nothing
        found = self._found(prefix)
        self.admitted(self._bytes(self.home / DATA_STAMP))
        return found

    def _found(self, prefix):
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
                if top.is_symlink() or not top.is_dir() or is_made_again(top):
                    return []  # a folder that is not there, a file, or a link holds no key
            for here, folders, names in os.walk(top, onerror=fail):
                folders[:] = [name for name in folders if not is_made_again(os.path.join(here, name))]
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
            stamp = self.admitted(self._bytes(self.home / DATA_STAMP))
            try:
                if stat.S_ISDIR(os.lstat(path).st_mode):  # refused before the stamp rises
                    raise IsADirectoryError(errno.EISDIR, os.strerror(errno.EISDIR))
                if not os.access(path.parent, os.W_OK):
                    raise PermissionError(errno.EACCES, os.strerror(errno.EACCES))
                self._raise_stamp(stamp)
                past_a_reader(Path.unlink, path)
            except FileNotFoundError:  # no such key, so nothing changes and the stamp stays
                pass
            except OSError as cannot:
                raise self.error("%s cannot be removed (%s)", path, cannot, code=FILE_REFUSED) from None

    def write(self, key, data, was=ANY):
        """`data` (bytes) as the whole value of `key`, new or replaced: a write that fails halfway leaves the old value.
        `was` is the bytes the caller read, or None for no such key yet: when the store holds something else, a SparkError
        `store_changed`, and nothing is changed. Here the value is a file, 0600, compared and replaced under the store's
        lock; a program that writes the file itself, such as an editor, does not take that lock."""
        path = self.path(key)
        self.folder()  # before the lock, so a store inside a git work tree is refused before anything is made

        def replace(part, target):  # the new value is whole on the disk by now, so a full disk never raises the stamp
            self._raise_stamp(stamp)
            past_a_reader(os.replace, part, target)
        with self.locked():
            stamp = self.admitted(self._bytes(self.home / DATA_STAMP))
            if was is not ANY and self._bytes(path) != was:
                raise self.error("%s is not what was read", key, code=STORE_CHANGED)
            self.folder(*key.split("/")[:-1])  # only now, so a refused write leaves no folder behind
            if os.path.isdir(path):
                raise self.error("%s cannot be written (a folder is there)", path, code=FILE_REFUSED)
            if not self.write_own(path, data, replace):  # the same bytes: nothing was replaced, and it is a write of this code all the same
                self._raise_stamp(stamp)


def store_for(app, settings, home=None, form=StoredForm()):
    """The store of `app` that `settings` (the store port's PortSettings) picks, made with the app's name and its private
    folder: `home`, else `home_of(app)`. `form` is the two numbers of the form in which the app's code keeps its data, the same as
    `metadata.data` of its `run.json`; an app that never changed the form leaves it out. A ValueError of one sentence for a store in no table."""
    store = pick("store", settings, made_with=(app, home_of(app) if home is None else home))
    store.form, store.values = form, settings.values
    if said := store.refusal(settings):
        raise ValueError(said)
    return store
