"""
`parts.py --find-passages WORD...`: the passages of the records that hold any of the words, each with its record, field
and source, as an Operation on the core (P1415, #2032). It reads the passage index and writes nothing. A passage index
that is missing or older is could-not-run, with `index-passages` as the next step. No hit is "nothing in what was
searched", never "nothing exists".
"""

from platform_base.core import codes, outcomes
from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument
from spark.records import store
from spark.records.answer_operation import ANSWER_ARGUMENTS, BAD_ARGUMENT_FIX
from spark.records import spark_store
from spark.records.record_kind import Answer, _cannot
from spark.sourcing import sourcing_codes
from spark.sourcing.part_operation import PartOperation
from spark.sourcing.passage_index import PassageIndexStore, PassageIndexError
from spark.sourcing.passages import origin_line
from spark.sourcing.retriever import RETRIEVERS, query_words

# --- MVP ---
#: The help, which names the step before it.
HELP = ("find the passages of the records that hold any of the words, each with its record, field and source. It needs "
        "the passage index first: run parts.py --index-passages")
#: The refusals a rebuild settles, and why their next step rebuilds the passage index. No FTS5 has no next step, since
#: a rebuild refuses it too.
REBUILT = (sourcing_codes.NO_PASSAGE_INDEX, sourcing_codes.PASSAGE_INDEX_OLDER)
REBUILD_WHY = "rebuild the passage index from the records, then search again"
#: How many characters of a file's sha256 the text answer shows; the JSON holds it whole.
SHA256_SHOWN = 12
#: How many characters of an origin the text answer shows before "..."; the JSON holds it whole.
ORIGIN_SHOWN = 200
#: The note of a project with records of its own.
PROJECT_NOTE = "the project has records of its own (parts/ or boards/), and its own records are not in the passage index"


class FindPassages(PartOperation):
    """Operation: `find-passages`, a search of the passage index by one Retriever, each hit cited."""

    name = "find-passages"
    serves = ("story-research-a-missing-part",)
    data_keys = ("words", "retriever", "passages", "searched")
    arguments = (Argument(("--find-passages",), "words", str, HELP, nargs="+", metavar="WORD"),
                 Argument(("--limit",), "limit", int, "with --find-passages: show at most N passages", 10, metavar="N"),
                 Argument(("--retriever",), "retriever", str, "with --find-passages: the way to search (keywords)", "keywords",
                          metavar="NAME", choices=tuple(RETRIEVERS)),
                 ANSWER_ARGUMENTS["project"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS,)
    privacy_for = staticmethod(spark_store.privacy_for)

    def build_answer(self, words, limit, retriever, project):
        words = words or []  # a frontend that is not the CLI may leave the flag out
        if not query_words(words):
            return Answer(unchecked=[_cannot("--find-passages %s: no word is left once the filler words go" % " ".join(words),
                                             BAD_ARGUMENT_FIX, code=codes.BAD_ARGUMENT)])
        if limit < 1:  # SQLite reads a negative LIMIT as none
            return Answer(unchecked=[_cannot("--limit %d: a search shows one passage or more" % limit, BAD_ARGUMENT_FIX, code=codes.BAD_ARGUMENT)])
        try:
            connection, searched = PassageIndexStore().open_current(retriever)
        except PassageIndexError as refused:
            steps = [outcomes.add_env(outcomes.step("index-passages", ["--index-passages"], REBUILD_WHY, [READS, WRITES], needs_yes=True),
                                      store.read_given_env())] if refused.code in REBUILT else []
            return Answer(unchecked=[_cannot(str(refused), refused.fix, code=refused.code)], next=steps)
        try:
            found = RETRIEVERS[retriever]().search(connection, words, limit)
        finally:
            connection.close()
        notes = [{"subject": None, "sentence": PROJECT_NOTE}] if project and any((project / kind).is_dir() for kind in ("parts", "boards")) else []
        lines = [line for hit in found for line in ("%s %s: %s" % (hit["record"], hit["field"], hit["snippet"]), "  %s sha256 %s, %s; %s" % (
            hit["file"], hit["sha256"][:SHA256_SHOWN], "no page" if hit["page"] is None else "page %s" % hit["page"], shown(origin_line(hit["origin"]))))]
        lines = lines or ["no passage holds any of the words, in the %d record files searched" % searched]
        return Answer({"words": words, "retriever": retriever, "passages": found, "searched": searched}, lines, notes=notes)


def shown(origin):
    """`origin` as the text answer shows it: cut at ORIGIN_SHOWN characters, with "..." where it was cut."""
    return origin if len(origin) <= ORIGIN_SHOWN else origin[:ORIGIN_SHOWN].rstrip() + "..."
# --- end MVP ---
