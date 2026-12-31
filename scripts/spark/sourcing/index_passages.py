"""
`parts.py --index-passages`: rebuild the passage index from the records of the library, the shelf and the catalog, as an
Operation on the core (P1415, #2032). `--dry-run` reads every record and says the counts, and writes nothing. The search
is `parts.py --find-passages`.
"""

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument
from spark.records.answer_operation import ANSWER_ARGUMENTS
from spark.records import spark_store
from spark.records.record_kind import Answer, _cannot
from spark.sourcing.part_operation import PartOperation
from spark.sourcing.passage_index import PassageIndexStore, PassageIndexError

# --- MVP ---
#: The help, which names the next step.
HELP = ("rebuild the passage index from the records of the library, the shelf and the catalog. Then search it with "
        "parts.py --find-passages WORD...")
#: The note of a record file that does not parse.
NOT_INDEXED_NOTE = "does not parse, so it gives no passage; fix it and run --index-passages again"


class IndexPassages(PartOperation):
    """Operation: `index-passages`, the passage index rebuilt whole from the records (`PassageIndexStore.build`)."""

    name = "index-passages"
    serves = ("story-research-a-missing-part",)
    data_keys = ("retrievers", "sources", "passages", "not_indexed", "written")
    arguments = (Argument(("--index-passages",), "index_passages", bool, HELP), ANSWER_ARGUMENTS["project"],
                 ANSWER_ARGUMENTS["dry_run"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES)
    privacy_for = staticmethod(spark_store.privacy_for)

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else self.effects

    def build_answer(self, index_passages, project, dry_run):
        try:
            said = PassageIndexStore().build(dry_run)
        except PassageIndexError as refused:
            return Answer(unchecked=[_cannot(str(refused), refused.fix, code=refused.code)])
        line = "the passage index %s %d passages from %d record files (retrievers: %s)%s" % (
            "would hold" if dry_run else "holds", said["passages"], said["sources"], ", ".join(said["retrievers"]),
            "; a dry run writes nothing" if dry_run else "")
        return Answer(said, [line], notes=[{"subject": name, "sentence": NOT_INDEXED_NOTE} for name in said["not_indexed"]])
# --- end MVP ---
