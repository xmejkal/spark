"""
`add-surface` (P1500, design row 12): put a board of holes in a project's layout record as one more surface, so that
`show-layout --surface ID` can draw it. It loads the board's part record, asks each surface kind of `kind_for` whether
the record is a board of its kind, checks that kind can read it, and writes one entry `{kind, record, parts: []}` to
`.spark/layout-edits.json` through `edit_layout.save`; `--dry-run` reads only. `layout.py add` is its CLI.

    AddSurface().run(project, record, surface, dry_run)  ->  data: surface, tell, written
"""

from pathlib import Path

from platform_base.core.codes import BAD_ARGUMENT
from platform_base.core.errors import SparkError
from platform_base.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation
from platform_base.core.outcomes import OK, PROBLEMS
from platform_base.core.result import Headline, NextStep, OperationResult
from platform_base.core.text_guards import printable
from spark.records.next_steps import layout_step, whole
from spark.layout import kind_for as kind_for_module
from spark.layout import layout_codes as words
from spark.layout.edit_layout import save
from spark.layout.layout_edits import RECORD_FILE
from spark.layout import show_layout
from spark.layout.surface_kind import SurfaceRef
from spark.records import record_kind, records_codes, store
from spark.records.answer_operation import ANSWER_ARGUMENTS, PAGE_FIX, STALE_SENTENCE
from spark.records.check_record import inputs_fingerprint, stale_refusal
from spark.records import spark_store
from spark.sourcing import part_records

# --- MVP ---
#: The fix of a --surface that is no plain key.
SURFACE_FIX = "give --surface lower-case letters, digits and - only (perfboard-2): the id names an entry of the layout record"
#: The subject of the stale refusal's sentence (P1791, the PO, 2026-12-09): what the preview was of.
STALE_SUBJECT = "Your layout"


def surface_kind_of(record):
    """The first of `kind_for.SURFACE_KINDS` that accepts the part `record`, or None."""
    return next((one for one in kind_for_module.SURFACE_KINDS.values() if isinstance(record, dict) and one.accepts(record)), None)


def nearest_surface_record(project):
    """P1791: the id of the nearest part record that a surface kind accepts: the project's own, then the shelf's, then the
    library's (a layer's records by id), or None. A record that cannot be read or loaded (`part_records.load_or_refuse`: no JSON, or one that
    breaks the part contract, such as an id that is not its file's) is skipped, so a nearer bad record never hides a good one; a draft is never offered."""
    layer_names = [layer for layer, _ in store.layers("parts", record_kind.LIBRARY, project)]
    found = store.records("parts", record_kind.LIBRARY, project)
    for record_id, _ in sorted(found.items(), key=lambda item: (layer_names.index(item[1][0]), item[0])):
        try:
            record = part_records.load_or_refuse(record_id, project)
        except (SparkError, OSError):
            continue
        if surface_kind_of(record) is not None:
            return record_id
    return None


def _shown(result, record, fingerprint, svg=None):
    """`result` with `data.name` (the record's `name`, else its id) and `data.fingerprint` (a dry run's, else None) and `data.svg` (the board a dry run adds, if asked, else None): what the page's add screen reads."""
    name = record.get("name") if isinstance(record.get("name"), str) and record["name"] else result.data["surface"]["record"]
    return result._replace(data=dict(result.data, name=name, fingerprint=fingerprint, svg=svg))


class AddSurface(Operation):
    """
    Operation: add one board of holes to the project's layout record as a surface, from the id of its part record. The
    kind that takes the record (`SurfaceKind.accepts`) is the first of `kind_for.SURFACE_KINDS`; it must be able to read
    the record before anything is written.
    """

    name = "add-surface"
    serves = ("story-solder-on-a-perfboard",)
    summary = ("add a board of holes to the project's layout record as a surface, from the id of its part record: run with "
               "--dry-run first, its next is the exact write (P1500)")
    details = """--record is the id of the board's part record (the project's parts/ folder, then your shelf, then spark's library); with
none, the nearest record that a surface kind accepts is taken, searched in that order.
Today a perfboard can be added (its record has kind perfboard and the facts hole_pitch_mm and holes). The surface id is
--surface, or the kind's name (perfboard); an id that another surface or another kind's name holds is refused. Run with
--dry-run first: it reads only, and its next is the exact write, the same line with no --dry-run. The write is
.spark/layout-edits.json, the layout record. A second run with the same board and id is ok and writes nothing. After a
write, its next is layout.py show --surface ID. --seen is the dry run's data.fingerprint: when the layout record, the
project's parts/ or your shelf changed since, nothing is written (changed_since_preview).

With --json, data holds surface ({id, kind, record}), name (the record's name), tell (one sentence for Claude), written
fingerprint (a dry run's, else null) and svg (with --dry-run --svg, the picture of the board the write adds, up to about 141 KB and 1 to 6 s to plan, by project; else null: show-layout draws a kept or held board)."""
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder (default: here)"),
                 Argument(("--record",), "record", str, "the id of the board's part record (default: the nearest one a surface kind accepts: your project, your shelf, spark's library)", metavar="ID"),
                 Argument(("--surface",), "surface", str, "the new surface's id (default: the kind's name, perfboard)", metavar="ID"),
                 Argument(("--dry-run",), "dry_run", bool, "check the surface and write nothing; its next is the write"),
                 ANSWER_ARGUMENTS["seen"],
                 Argument(("--svg",), "svg", bool, "with --dry-run, add the picture of the board the write adds (the same one show-layout --svg draws after it) to data.svg"),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("surface", "name", "tell", "written", "fingerprint", "svg")
    privacy_for = staticmethod(spark_store.privacy_for)

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else (READS, WRITES)

    def run(self, *, outside, **values):
        project, record_id, dry_run = values.get("project", Path(".")), values.get("record"), values.get("dry_run")
        record_id = record_id or nearest_surface_record(project)
        if not record_id:
            raise SparkError("no part record is a board that spark can add as a surface", code=words.NO_SURFACE_RECORD, fix=words.NO_SURFACE_RECORD.fix)
        edits = show_layout.read_edits(project)
        record = part_records.load_or_refuse(record_id, project)
        kind = surface_kind_of(record)
        if kind is None:
            kinds = ", ".join(one.name for one in kind_for_module.SURFACE_KINDS.values() if one.name != kind_for_module.DEFAULT_SURFACE)
            raise SparkError("the record %s is no board that spark can add as a surface", record_id, code=words.RECORD_NOT_A_SURFACE,
                             fix=words.RECORD_NOT_A_SURFACE.fix % kinds)
        surface = values.get("surface") or kind.name
        if not store.PLAIN.fullmatch(surface):
            raise SparkError("the surface id %r is no plain key", surface, code=BAD_ARGUMENT, fix=SURFACE_FIX)
        ref = SurfaceRef(surface, kind.name, record_id)
        # shortcut: spark's library is not hashed, it changes only with a spark update; add "spark:parts" if a stale Keep is ever missed.
        fingerprint = inputs_fingerprint(project, (RECORD_FILE.as_posix(), "parts", "store:" + store.PLACES["shelf"]),
                                         {"record": record_id, "surface": surface})
        sentence = STALE_SENTENCE % STALE_SUBJECT
        if stale := stale_refusal(None if dry_run else values.get("seen"), fingerprint, records_codes.CHANGED_SINCE_PREVIEW,
                                  (sentence, sentence, records_codes.CHANGED_SINCE_PREVIEW.fix), on_page=(sentence, PAGE_FIX)):
            return stale
        made = kind()
        read = made.read(project, ref)  # the check: this kind can make the surface of this record
        held = edits.surfaces.get(surface)
        previewed = fingerprint if dry_run else None
        if held is not None and (held.kind, held.record) == (ref.kind, ref.record):
            return _shown(self._answer(project, ref, False, dry_run, held=True), record, previewed)
        if held is not None or (surface in kind_for_module.SURFACE_KINDS and surface != kind.name):
            raise SparkError("the surface id %s is held by another surface", surface, code=words.SURFACE_TAKEN, status=PROBLEMS,
                             fix=words.SURFACE_TAKEN.fix % surface)
        added = edits.with_surface(surface, kind.name, record_id)
        if not dry_run:
            save(project, added)
        # P1968: the picture of the board the Keep adds, planned as show-layout plans it after the Keep (the surface's settings are the defaults)
        svg = show_layout.plan_and_scene(made, project, read, added, show_layout.View(surface, svg=True))[1]["svg"] if dry_run and values.get("svg") else None
        return _shown(self._answer(project, ref, not dry_run, dry_run), record, previewed, svg)

    def _answer(self, project, ref, written, dry_run, held=False):
        shown = layout_step(project, ref.id, words.ADD_SHOW_WHY, env=None)  # add-surface's step has never named the store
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
