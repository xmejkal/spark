"""The base of an app's Operations on its private store, by its keys alone."""
import json
import os

from platform_base.core import outcomes
from platform_base.core.language import t
from platform_base.core.operation import Operation
from platform_base.core.project_lock import WAIT
from platform_base.core.result import Raised
from platform_base.memory.store import RECORD_FILE_BROKEN


#: How often a run that only reads is made while another program keeps changing the store, before it holds the store for one more.
TRIES = 3


class StoreOperation(Operation):
    """An Operation on an app's store. The app binds `store` (a MemoryStore, or any member of its four methods) on each
    class of its catalogue.

    The contract, which tests/test_memory.py's StoreOperationTest checks:
    - Every write goes through `store.write`, which holds the store's lock while it compares and replaces. No lock is
      held over a whole run, so a slow run blocks nobody. The store's own work is the exception: `store copy`, `store
      save`, `store bring-back --apply` and `store go-back --apply` hold the store from their first read to their last write.
    - A change that depends on a value writes with `was`: a value that changed in between stays, and the write is refused
      (`store_changed`).
    - `replace` keeps the old value as the next numbered copy, `<folder>/copies/<name>/<number><suffix>`, before it
      writes the new one.
    - A run that only reads answers as the store was at one moment, whatever another program writes meanwhile (`consistent_read`).
    - It names no project, so a frontend fills no path in.
    - A run that a damaged file of the store stops says which file it is and when the last good save was (`crash_cause`)."""

    store = None
    project_places = ()

    def consistent_read(self, read):
        """`read()`, made again when the store changed under it. After TRIES it holds the store, so that writers which never rest cannot change it
        once more. When it cannot get the store in WAIT seconds, because a change is still open or many writers wait for it too, the run is refused
        (`store_held`). What has no `change_token` is read once."""
        token = getattr(self.store, "change_token", None)
        if token is None:
            return read()
        for _ in range(TRIES):
            before = token()
            if before is None:  # a change is going on: wait for its end
                with self.store.locked(WAIT):
                    before = token()
                    if before is None:  # the disk could not keep the number of the end, so nothing would say that a change came
                        return read()
            result = read()
            if token() == before:
                return result
        with self.store.locked(WAIT):
            return read()

    def crash_cause(self, crashed):
        """The Finding of a value of the store that is not JSON, or not text: the error holds what it could not read. Only a `.json` value is
        blamed for bad JSON, because a text of an outside answer can stand in a note too. shortcut: JSON of another shape than the app's stays
        the core's crash; a check for each kind of value when that happens"""
        if isinstance(crashed, json.JSONDecodeError):
            same, kind = lambda text: text.replace("\r\n", "\n") == crashed.doc.replace("\r\n", "\n"), ".json"
            held = lambda data: any(same(data.decode(code, errors="replace")) for code in ("utf-8", json.detect_encoding(data)))
        elif isinstance(crashed, UnicodeDecodeError):
            held, kind = lambda data: data == crashed.object, ""
        else:
            return None
        damaged = [key for key in self.store.keys() if key.endswith(kind) and held(self.store.read(key) or b"")]
        if not damaged:
            return None
        from platform_base.memory.store_save import last_good_save  # it imports this file
        good = last_good_save(self.store) if hasattr(self.store, "home") else None
        save = t("The last good save is from %s.") % good.astimezone().strftime("%Y-%m-%d %H:%M %Z") if good else t("No good save is known.")
        return Raised.of(outcomes.COULD_NOT_RUN, None, RECORD_FILE_BROKEN, t("A file of your data is damaged: %s. %s") % (", ".join(damaged[:3]), save),
                          "mend it by hand, or put all the data back to a save from before the damage with `store go-back`, on the computer that holds it" if good
                          else "mend it by hand, on the computer that holds it")

    def text(self, key):
        """The value of `key` as text with \\n line ends, or None when there is none."""
        data = self.store.read(key)
        return None if data is None else data.decode("utf-8", errors="replace").replace("\r\n", "\n")

    def copies(self, key):
        """The start of the keys of the earlier copies of `key`: `copies/<its stem>/` beside it."""
        folder, slash, name = key.rpartition("/")
        return "%s%scopies/%s/" % (folder, slash, os.path.splitext(name)[0])

    def numbers(self, key):
        """The numbers of the earlier copies of `key`, in order."""
        start, suffix = self.copies(key), os.path.splitext(key)[1]
        names = (each[len(start):] for each in self.store.keys(start) if each.endswith(suffix))
        stems = (name[:len(name) - len(suffix)] for name in names)
        return sorted(int(stem) for stem in stems if stem.isdigit())

    def replace(self, key, data):
        """`data` (bytes) under `key`, after the old value is kept as its next copy."""
        old = self.store.read(key)
        if old is not None:
            number = max(self.numbers(key), default=0) + 1
            self.store.write("%s%d%s" % (self.copies(key), number, os.path.splitext(key)[1]), old, was=None)
        self.store.write(key, data, was=old)
