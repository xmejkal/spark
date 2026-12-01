"""
`add-surface` (P1500, design row 12): put a board of holes in a project's layout record as one more surface, so that
`show-layout --surface ID` can draw it. It loads the board's part record, asks each surface kind of `kind_for` whether
the record is a board of its kind, checks that kind can read it, and writes one entry `{kind, record, parts: []}` to
`.spark/layout-edits.json` through `edit_layout.save`; `--dry-run` reads only. `layout.py add` is its CLI.

    AddSurface().run(project, record, surface, dry_run)  ->  data: surface, tell, written
"""

from pathlib import Path

from spark.core.codes import BAD_ARGUMENT
from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation
from spark.core.outcomes import OK, PROBLEMS
from spark.core.result import Headline, NextStep, OperationResult
from spark.core.text_guards import printable
from spark.flow.offer_steps import whole
from spark.layout import kind_for as kind_for_module
from spark.layout import layout_codes as words
from spark.layout.edit_layout import save
from spark.layout import show_layout
from spark.layout.surface_kind import SurfaceRef
from spark.records import store
from spark.records.paths_privacy import paths_privacy
from spark.sourcing import part_records

# --- MVP ---
#: The fix of a --surface that is no plain key.
SURFACE_FIX = "give --surface lower-case letters, digits and - only (perfboard-2): the id names an entry of the layout record"
#: The fix of a call with no --record.
RECORD_FIX = "give --record the id of the board's part record (the project's parts/ folder holds it, or your shelf)"


class AddSurface(Operation):
    """
    Operation: add one board of holes to the project's layout record as a surface, from the id of its part record. The
    kind that takes the record (`SurfaceKind.accepts`) is the first of `kind_for.SURFACE_KINDS`; it must be able to read
    the record before anything is written.
    """

    name = "add-surface"
    summary = ("add a board of holes to the project's layout record as a surface, from the id of its part record: run with "
               "--dry-run first, its next is the exact write (P1500)")
    details = """--record is the id of the board's part record (the project's parts/ folder, then your shelf, then spark's library).
Today a perfboard can be added (its record has kind perfboard and the facts hole_pitch_mm and holes). The surface id is
--surface, or the kind's name (perfboard); an id that another surface or another kind's name holds is refused. Run with
--dry-run first: it reads only, and its next is the exact write, the same line with no --dry-run. The write is
.spark/layout-edits.json, the layout record. A second run with the same board and id is ok and writes nothing. After a
write, its next is layout.py show --surface ID.

With --json, data holds surface ({id, kind, record}), tell (one sentence for Claude) and written."""
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder (default: here)"),
                 Argument(("--record",), "record", str, "the id of the board's part record (dfrobot-fit0193)", required=True, metavar="ID"),
                 Argument(("--surface",), "surface", str, "the new surface's id (default: the kind's name, perfboard)", metavar="ID"),
                 Argument(("--dry-run",), "dry_run", bool, "check the surface and write nothing; its next is the write"),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("surface", "tell", "written")
    privacy_for = staticmethod(paths_privacy)

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else (READS, WRITES)

    def run(self, *, outside, **values):
        project, record_id, dry_run = values.get("project", Path(".")), values.get("record"), values.get("dry_run")
        if not record_id:  # the CLI's parser requires it; a frontend that does not gets the same answer
            raise SparkError("add-surface needs --record", code=BAD_ARGUMENT, fix=RECORD_FIX)
        edits = show_layout.read_edits(project)
        record = part_records.load_or_refuse(record_id, project)
        kind = next((one for one in kind_for_module.SURFACE_KINDS.values() if one.accepts(record)), None)
        if kind is None:
            kinds = ", ".join(one.name for one in kind_for_module.SURFACE_KINDS.values() if one.name != kind_for_module.DEFAULT_SURFACE)
            raise SparkError("the record %s is no board that spark can add as a surface", record_id, code=words.RECORD_NOT_A_SURFACE,
                             fix=words.RECORD_NOT_A_SURFACE.fix % kinds)
        surface = values.get("surface") or kind.name
        if not store.PLAIN.fullmatch(surface):
            raise SparkError("the surface id %r is no plain key", surface, code=BAD_ARGUMENT, fix=SURFACE_FIX)
        ref = SurfaceRef(surface, kind.name, record_id)
        kind().read(project, ref)  # the check: this kind can make the surface of this record
        held = edits.surfaces.get(surface)
        if held is not None and (held.kind, held.record) == (ref.kind, ref.record):
            return self._answer(project, ref, False, dry_run, held=True)
        if held is not None or (surface in kind_for_module.SURFACE_KINDS and surface != kind.name):
            raise SparkError("the surface id %s is held by another surface", surface, code=words.SURFACE_TAKEN, status=PROBLEMS,
                             fix=words.SURFACE_TAKEN.fix % surface)
        if not dry_run:
            save(project, edits.with_surface(surface, kind.name, record_id))
        return self._answer(project, ref, not dry_run, dry_run)

    def _answer(self, project, ref, written, dry_run, held=False):
        shown = NextStep(show_layout.ShowLayout.name, ["--project", str(whole(project)), "--surface", ref.id], words.ADD_SHOW_WHY, (READS,), False)
        if held:
            tell, headline, steps = words.ALREADY_TELL % (ref.id, ref.record), words.ALREADY_HEADLINE, [shown]
        elif dry_run:
            argv = ["--project", str(whole(project)), "--record", ref.record, "--surface", ref.id]
            tell, headline = words.ADD_TELL % (ref.record, ref.id), words.ADD_STANDS_HEADLINE
            steps = [NextStep(self.name, argv, words.ADD_WHY, (READS, WRITES), False)]
        else:
            tell, headline, steps = words.ADDED_TELL % (ref.record, ref.id), words.ADDED_HEADLINE, [shown]
        data = {"surface": ref._asdict(), "tell": printable(tell), "written": written}
        return OperationResult(data, [], next=steps, lines=[data["tell"]], headline=Headline(headline, Headline.of_status(OK)))
# --- end MVP ---
