"""The store port's `sqlite` adapter: every value of the app as a row of one SQLite file, `.store.sqlite3`, in the app's
private folder. Free, with no account, on the person's computer or on a host with a disk. Stdlib only (`sqlite3`)."""
import contextlib
import os
import sqlite3

from spark.base.memory.store import ANY, FILE_REFUSED, STORE_CHANGED, STORE_NOT_WRITABLE, Store, _is_key

#: The file of the values in the app's private folder. A dot name, so no key reaches it or SQLite's side files beside it
#: (`.store.sqlite3-journal`, `.store.sqlite3-wal`), and the folder store's `keys` never lists them.
FILE = ".store.sqlite3"
SCHEMA = "CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value BLOB NOT NULL) WITHOUT ROWID"


class SqliteStore(Store):
    """Strategy: the store port's `sqlite` adapter. Each value is a row of the file `FILE` (0600) in the app's private
    folder (0700), never inside a git work tree. A write compares `was` and changes the row inside one `BEGIN IMMEDIATE`
    transaction, under the store's lock, so a failed write leaves the old value and a program that opens the file itself
    waits too. A key is never also the folder of another key, as in the folder store, so a copy between the two always
    fits. The contract is `Store`'s."""

    name, cost, where = "sqlite", "free", "both"
    summary = "one private SQLite file in the app's folder, on the machine that runs the app"

    @contextlib.contextmanager
    def _opened(self, making=False):
        """A connection to the file, closed after; None when the file is not there and `making` is false. With `making`
        the folder and the file are made private first, and a folder inside a git work tree is refused."""
        path = self.home / FILE
        if making:
            self.folder()
            try:
                made = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
                try:
                    os.fchmod(made, 0o600)  # a file made before, or by another program, is made private too
                finally:
                    os.close(made)
            except OSError as cannot:
                raise self.error("cannot make %s for the store (%s)", path, cannot, code=STORE_NOT_WRITABLE) from None
        elif path.is_symlink():
            raise self.error("%s is a link, and the store follows no link", path, code=FILE_REFUSED)
        elif not path.is_file():
            yield None
            return
        try:
            held = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, isolation_level=None)
        except sqlite3.Error as cannot:
            raise self.error("%s cannot be opened (%s)", path, cannot, code=FILE_REFUSED) from None
        try:
            held.execute(SCHEMA)
            yield held
        except sqlite3.Error as cannot:
            raise self.error("%s cannot be read or written (%s)", path, cannot, code=FILE_REFUSED) from None
        finally:
            held.close()

    def read(self, key):
        """The bytes last written to `key`, or None for a key that the store does not hold."""
        self.checked(key)
        with self._opened() as held:
            row = None if held is None else held.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return None if row is None else bytes(row[0])

    def keys(self, prefix=""):
        """The keys that start with `prefix`, sorted; `prefix` is text, not a folder (`facts` finds `facts-old.md` too)."""
        with self._opened() as held:
            rows = [] if held is None else held.execute("SELECT key FROM kv WHERE substr(key, 1, ?) = ?", (len(prefix), prefix))
            return sorted(row[0] for row in rows if _is_key(row[0]))  # a row under a name that became the machine's own is no key

    def delete(self, key):
        """Remove `key` and its value; a key that the store does not hold is no error."""
        self.checked(key)
        with self.locked(), self._opened() as held:
            if held is not None:
                held.execute("DELETE FROM kv WHERE key = ?", (key,))

    def write(self, key, data, was=ANY):
        """`data` (bytes) as the whole value of `key`, new or replaced, as the contract says: here in one transaction."""
        self.checked(key)
        self.folder()  # before the lock, so a store inside a git work tree is refused before anything is made
        with self.locked(), self._opened(making=True) as held:
            held.execute("BEGIN IMMEDIATE")
            try:
                self._compared(held, key, was)
                held.execute("INSERT OR REPLACE INTO kv (key, value) VALUES (?, ?)", (key, bytes(data)))
                held.execute("COMMIT")
            finally:
                if held.in_transaction:
                    held.execute("ROLLBACK")

    def _compared(self, held, key, was):
        """Refuse a write of `key` inside the open transaction `held`: a value that is not `was`, or a key that is also
        the folder of another key, or under one."""
        row = held.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        if was is not ANY and (None if row is None else bytes(row[0])) != was:
            raise self.error("%s is not what was read", key, code=STORE_CHANGED)
        parts = key.split("/")
        above = ["/".join(parts[:depth]) for depth in range(1, len(parts))]
        clash = held.execute("SELECT key FROM kv WHERE key IN (%s) OR (key > ? AND key < ?) LIMIT 1" % ",".join("?" * len(above)),
                             (*above, key + "/", key + "0")).fetchone()  # '0' follows '/': the keys under `key/`
        if clash is not None:
            raise self.error("%s cannot be written: the store holds %s, and a key is never the folder of another", key, clash[0],
                             code=FILE_REFUSED)
