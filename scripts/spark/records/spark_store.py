"""
Spark's store as the copied memory module reaches it (`spark.base.memory.store`): the feedback notes and the one mask
of the paths of a run on a project (P1237, C4), which every Operation that names a project gives as its
`privacy_for`. The bench gives it its account tokens and its pasted places (`bench.bench_privacy`).
"""

from spark.base.memory.store import MemoryStore
from spark.core import outcomes, spark_version
from spark.core.errors import SparkError
from spark.records import records_codes, store
from spark.records.spark_app import ROOT


# --- MVP ---
class StoreRefusalError(store.StoreError, SparkError):
    """Error: a refusal of the platform's store over spark's folder (the store swap): a StoreError for spark's callers, a SparkError
    for the platform's. Its code is records_codes' of the same word, and its text ends with its fix, as every StoreError does: the
    platform's own fix of the case (a broken list names init_project.py), else the spark code's, which names SPARK_HOME."""

    def __init__(self, template, *values, code, fix=None, status=outcomes.COULD_NOT_RUN):
        own = getattr(records_codes, str(code).upper(), None)
        super().__init__(template, *values, code=own or code, fix=fix, status=status)

    def __str__(self):
        return "%s — %s" % (super().__str__(), self.fix) if self.fix else super().__str__()


class SparkStore(MemoryStore):
    """Store: spark's store as the copied memory module reaches it. Its folder is read on every use, as spark's store reads
    SPARK_HOME, as written and not resolved, so the mask finds the store in both forms. A close holds spark's own lock,
    which every spark writer of the store holds."""

    app = "spark"
    error = StoreRefusalError
    how_to_list = "init_project.py --project FOLDER"  # the line of an empty list and the fix of a broken one name it
    home = property(lambda self: store.home().absolute())
    version = property(lambda self: spark_version.version(ROOT))

    def __init__(self):
        pass  # the folder and the version are read on each use

    def locked(self):
        return store.locked()


SPARK_STORE = SparkStore()
#: The Privacy of a run on `project`: its path, the store's and the home folder's masked (P677), each value of `secrets`
#: as `***`, and the places a person pastes (`pasted`) as they are. One object, so each Operation names the same mask.
privacy_for = SPARK_STORE.privacy_for
# --- end MVP ---
