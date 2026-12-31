"""
`parts.py --needs-set`: a project's needs set from a JSON list, as an Operation on the core (P726 PR 3). It was
`parts._op_needs_set`. Every write sets, never adds. The CLI reads the file and hands the list in (`Argument.payload`).
"""

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument
from spark.records.answer_operation import ANSWER_ARGUMENTS, AnswerOperation
from spark.records.record_kind import Answer
from spark.sourcing.write_answers import write_lines
from spark.design import needs, needs_basis


# --- MVP ---
class SetNeeds(AnswerOperation):
    """Operation: `needs-set` as parts.py answers it: each change made or refused, and whether the file was written."""

    name = "needs-set"
    serves = ("story-idea-to-needs",)
    data_keys = ('changes', 'written', 'basis_noted', 'fingerprint')
    arguments = (Argument(("--needs-set",), "project_and_items", str,
                          "set a project's needs from a JSON list in FILE (- for stdin): every write sets, never adds. "
                          "A write that defines a need, or [], also notes the goal and the must lines",
                          nargs=2, metavar=("PROJECT", "FILE"), payload=1, path_token=0),
                 ANSWER_ARGUMENTS["dry_run"], ANSWER_ARGUMENTS["seen"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES)
    project_places = ("project_and_items",)
    previewed_from = (".spark/needs.json", ".spark/project.json", ".spark/needs-basis.json")  # project.json: the due stamp (P1696); needs-basis.json: what `due_stamp` reads
    previewed_subject = "The needs"

    def effects_of(self, values):
        return (READS,) if values["dry_run"] else self.effects

    def build_answer(self, project_and_items, dry_run):
        target, items = project_and_items
        after, changes, problems = needs.plan_set(target, items)
        written = not (problems or dry_run)
        if written and changes:
            needs.write(target, after)
        stamp = None if problems else needs_basis.due_stamp(target, items, after)
        if written and stamp:  # P1027: after needs.json, so a failed write leaves the needs out of date
            needs_basis.NeedsBasisStore(target).save(stamp)
        said = [needs_basis.NOTED_LINE % ("would note" if dry_run else "noted")] if stamp else []
        return Answer({"changes": changes, "written": written, "basis_noted": bool(written and stamp)},
                      write_lines(changes, problems, dry_run, said), problems=problems)
# --- end MVP ---
