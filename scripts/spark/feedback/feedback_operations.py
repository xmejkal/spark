"""
The feedback Operations on the core by the `op` each prints, for the frontends (P2135): `add-feedback` (`feedback.py add`),
`list-feedback` (`feedback.py list`), `take-feedback` (`feedback.py take`), `close-feedback` (`feedback.py close`) and
`answer-feedback` (`feedback.py answer`). They are platform-base's, in the copy
`platform_base.memory.feedback`, bound here to spark's store and its checkout. A note keeps spark's version and commit under
`spark`, as spark kept them before, so an older spark reads the new notes. The table is a module, because the area's
`__init__` imports nothing.
"""

from platform_base.memory import feedback
from spark.records.spark_app import ROOT
from spark.records.spark_store import SPARK_STORE


# --- MVP ---
class Bound:
    """Value: what each feedback Operation takes from spark: its store, its checkout, whose commit a note keeps, and its key."""

    store, checkout, note_key = SPARK_STORE, ROOT, "spark"


class AddFeedback(Bound, feedback.AddFeedback):
    """Operation: platform-base's `add-feedback` on spark's store."""

    examples = ({"text": "The LED label sits on the jumper", "kind": "failure"},)


class ListFeedback(Bound, feedback.ListFeedback):
    """Operation: platform-base's `list-feedback` on spark's store."""


class CloseFeedback(Bound, feedback.CloseFeedback):
    """Operation: platform-base's `close-feedback` on spark's store."""


class TakeFeedback(Bound, feedback.TakeFeedback):
    """Operation: platform-base's `take-feedback` on spark's store."""


class AnswerFeedback(Bound, feedback.AnswerFeedback):
    """Operation: platform-base's `answer-feedback` on spark's store."""


OPERATIONS = {cls.name: cls for cls in (AddFeedback, ListFeedback, TakeFeedback, CloseFeedback, AnswerFeedback)}
# --- end MVP ---
