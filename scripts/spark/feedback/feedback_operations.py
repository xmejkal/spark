"""
The feedback Operations on the core by the `op` each prints, for the frontends (P2135): `add-feedback` (`feedback.py add`),
`list-feedback` (`feedback.py list`) and `close-feedback` (`feedback.py close`). They are platform-base's, in the copy
`spark.base.memory.feedback`, bound here to spark's store and its checkout. A note keeps spark's version and commit under
`spark`, as spark kept them before, so an older spark reads the new notes. The table is a module, because the area's
`__init__` imports nothing.
"""

from spark.base.memory import feedback
from spark.core import spark_version
from spark.records.spark_store import SPARK_STORE


# --- MVP ---
class Bound:
    """Value: what each feedback Operation takes from spark: its store, its checkout, whose commit a note keeps, and its key."""

    store, checkout, note_key = SPARK_STORE, spark_version.SPARK_ROOT, "spark"


class AddFeedback(Bound, feedback.AddFeedback):
    """Operation: platform-base's `add-feedback` on spark's store."""


class ListFeedback(Bound, feedback.ListFeedback):
    """Operation: platform-base's `list-feedback` on spark's store."""


class CloseFeedback(Bound, feedback.CloseFeedback):
    """Operation: platform-base's `close-feedback` on spark's store."""


OPERATIONS = {AddFeedback.name: AddFeedback, ListFeedback.name: ListFeedback, CloseFeedback.name: CloseFeedback}
# --- end MVP ---
