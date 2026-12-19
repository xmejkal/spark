"""
Spark's store as the copied memory module reaches it (`spark.base.memory.store`): the feedback notes and the one mask
of the paths of a run on a project (P1237, C4), which every Operation that names a project gives as its
`privacy_for`. The bench gives it its account tokens and its pasted places (`bench.bench_privacy`).
"""

from spark.base.memory.store import PROJECTS_FILE, MemoryStore
from spark.core import spark_version
from spark.records import records_codes, store
from spark.records.spark_app import ROOT


# --- MVP ---
class StoreRefusalError(store.StoreError):
    """Error: a refusal of the platform's store on spark's list of projects (the store swap), as spark's StoreError, which its
    callers catch and give their own fix: records_codes' code of the same word, and the fix said in the text after a dash, the
    platform's own of the case (a broken list names init_project.py), else the spark code's, which names SPARK_HOME."""

    def __init__(self, template, *values, code, fix=None, status=None):
        own = getattr(records_codes, str(code).upper(), code)
        super().__init__(template + " — %s", *values, fix or getattr(own, "fix", ""), code=own)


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


class SparkProjectList(SparkStore):
    """Store: spark's store as `store.projects`, `find_listed_name`, `plan_listed_name` and `add_project` reach it: its refusals are
    StoreErrors, which their callers catch. The feedback notes keep SPARK_STORE's SparkErrors, which the runner answers."""

    error = StoreRefusalError

    def projects(self):
        """An empty list when no projects file is there to read, as spark's list has always been: a SPARK_HOME that names a
        file, or a folder in the file's place, lists nothing, and a write there is refused with the way out."""
        if not (self.home / PROJECTS_FILE).is_file():
            return {}
        return super().projects()


PROJECT_LIST = SparkProjectList()
#: The Privacy of a run on `project`: its path, the store's and the home folder's masked (P677), each value of `secrets`
#: as `***`, and the places a person pastes (`pasted`) as they are. One object, so each Operation names the same mask.
privacy_for = SPARK_STORE.privacy_for
# --- end MVP ---
