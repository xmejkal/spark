"""
The feedback Operations on the core by the `op` each prints, for the frontends (P2135): `add-feedback` (`feedback.py add`),
`list-feedback` (`feedback.py list`) and `close-feedback` (`feedback.py close`). They are platform-base's, in the copy
`spark.base.memory.feedback`, bound here to spark's store and its checkout. A note keeps spark's version and commit under
`spark`, as spark kept them before, so an older spark reads the new notes. The table is a module, because the area's
`__init__` imports nothing.
"""

from spark.base.memory import feedback
from spark.base.memory.store import MemoryStore
from spark.core import spark_version
from spark.records import store


# --- MVP ---
class SparkStore(MemoryStore):
    """Store: spark's store as the feedback notes reach it. Its folder is read on every use, as spark's store reads
    SPARK_HOME, and a close holds spark's own lock, which every spark writer of the store holds."""

    app = "spark"
    home = property(lambda self: store.home().resolve())
    version = property(lambda self: spark_version.version())

    def __init__(self):
        pass  # the folder and the version are read on each use

    def locked(self):
        return store.locked()


class Bound:
    """Value: what each feedback Operation takes from spark: its store, its checkout, whose commit a note keeps, and its key."""

    store, checkout, note_key = SparkStore(), spark_version.SPARK_ROOT, "spark"


class AddFeedback(Bound, feedback.AddFeedback):
    """Operation: platform-base's `add-feedback` on spark's store."""


class ListFeedback(Bound, feedback.ListFeedback):
    """Operation: platform-base's `list-feedback` on spark's store."""


class CloseFeedback(Bound, feedback.CloseFeedback):
    """Operation: platform-base's `close-feedback` on spark's store."""


OPERATIONS = {AddFeedback.name: AddFeedback, ListFeedback.name: ListFeedback, CloseFeedback.name: CloseFeedback}
# --- end MVP ---
