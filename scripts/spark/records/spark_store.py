"""
Spark's store as the copied memory module reaches it (`spark.base.memory.store`): the feedback notes and the one mask
of the paths of a run on a project (P1237, C4), which every Operation that names a project gives as its
`privacy_for`. The bench gives it its account tokens and its pasted places (`bench.bench_privacy`).
"""

from spark.base.memory.store import MemoryStore
from spark.core import spark_version
from spark.records import store
from spark.records.spark_app import ROOT


# --- MVP ---
class SparkStore(MemoryStore):
    """Store: spark's store as the copied memory module reaches it. Its folder is read on every use, as spark's store reads
    SPARK_HOME, as written and not resolved, so the mask finds the store in both forms. A close holds spark's own lock,
    which every spark writer of the store holds."""

    app = "spark"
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
