"""
`edit-layout` (P1237 L3, design row 12, the write half): move or turn one part on a project's surface, or put it back in
spark's place, through the one place check. It plans twice, without and with the proposal (`show_layout.plan_and_scene`),
and a move stands when the plan keeps it, adds no difference and adds no move not kept; `--clear` always stands. Only a
standing proposal is written, to `.spark/layout-edits.json` through `store.write_file`; `--dry-run` reads only.
`layout.py edit` is its CLI.

    EditLayout().run(project, part, pin, hole, turn, dry_run)  ->  data: scene, edit, changed, tell, written
"""

import re
from pathlib import Path

from spark.core.codes import BAD_ARGUMENT
from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation
from spark.core.outcomes import OK, PROBLEMS
from spark.core.result import Finding, Headline, NextStep, OperationResult
from spark.core.text_guards import printable
from spark.flow.offer_steps import build_step, whole
from spark.layout import kind_for as kind_for_module
from spark.layout import layout_codes as words
from spark.layout.footprint import TURNS
from spark.layout.layout_codes import HOLE_UNKNOWN, NO_KEPT_EDIT, turn_words
from spark.layout.layout_edits import RECORD_FILE, PartEdit
from spark.layout import show_layout
from spark.layout.show_layout import REFUSED_HEADLINE, View, plan_and_scene, read_edits
from spark.records import store
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
#: The one fix of a bad mix of the arguments (the core's bad_argument): its two forms.
MIX_FIX = "move a part with --part, --pin, --hole and --turn, or put it back with --clear (with --part for one part)"
#: A terminal hole's name (12t.e), and the most holes that edit-layout tries, nearest the named one first, to name a hole
#: that stands in the fix of a hole the surface does not hold (P1507).
TERMINAL_HOLE, MOST_TRIES = re.compile(r"(\d+)[a-z]+\.[a-z]$"), 6
#: The status line of a proposal that does not stand: the finding under it says why.
REFUSED_EDIT_HEADLINE = "nothing is kept: the place check refuses this edit"
#: The status lines of a standing proposal: a dry run's, whose Next is the write, and a write's, whose Next is show-layout and then the build.
STANDS_HEADLINE = "the edit stands: the next line keeps it in .spark/layout-edits.json"
WRITTEN_HEADLINE = "the edit is kept in .spark/layout-edits.json: show-layout draws it now"
#: What a written edit's status line adds for a kind whose next build still draws it (`SurfaceKind.rebuild_notes`).
REBUILD_HEADLINE = ", the next build draws the sheet"


def save(project, edits):
    """Write the layout record `edits` in `project`: `.spark` made when it is new, then the whole file (`store.write_file`)."""
    path = Path(project) / RECORD_FILE
    path.parent.mkdir(exist_ok=True)
    store.write_file(path, edits.text())


def changed_between(before, after):
    """{parts, joins}: each part and each join (by its step) of scene `after` whose holes differ from scene `before`,
    with both lists of hole names, in the scene's order."""
    def holes(scene, key, name, of):
        return {one[name]: of(one) for one in scene[key] or ()}
    parts_before = holes(before, "parts", "id", lambda part: [pin["hole"] for pin in part["pins"]])
    joins_before = holes(before, "joins", "step", lambda join: list(join["holes"]))
    parts = [{"id": part["id"], "before": parts_before.get(part["id"]), "after": [pin["hole"] for pin in part["pins"]]}
             for part in after["parts"] or () if parts_before.get(part["id"]) != [pin["hole"] for pin in part["pins"]]]
    joins = [{"step": join["step"], "ends": join["ends"], "before": joins_before.get(join["step"]), "after": list(join["holes"])}
             for join in after["joins"] or () if joins_before.get(join["step"]) != list(join["holes"])]
    return {"parts": parts, "joins": joins}


def tell_of(edit, written):
    """The one sentence for Claude of a proposal that stands, ids only, each through `printable`."""
    if edit["clear"] and edit["part"] is None:
        return printable((words.ALL_BACK_DONE_TELL if written else words.ALL_BACK_TELL) % edit["surface"])
    if edit["clear"]:
        return printable((words.BACK_DONE_TELL if written else words.BACK_TELL) % (edit["part"], edit["surface"]))
    return printable((words.KEPT_TELL if written else words.KEEP_TELL) % (
        edit["part"], edit["pin"], edit["hole"], edit["surface"], turn_words(edit["turn"])))


def argv_of(project, edit, chosen=None):
    """The argv of the write of `edit`, the same values with no --dry-run, and the settings `chosen` of this run."""
    argv = ["--project", str(whole(project)), "--surface", edit["surface"]] + kind_for_module.setting_flags(chosen or {})
    if edit["clear"]:
        return argv + ["--clear"] + (["--part", edit["part"]] if edit["part"] else [])
    return argv + ["--part", edit["part"], "--pin", edit["pin"], "--hole", edit["hole"], "--turn", str(edit["turn"])]


def proposal_of(edits, kind, edit):
    """The layout record with `edit` in it: the move last in its surface's entry, or the part's edit, or every part edit
    of the surface, taken out. A SparkError (no_kept_edit, a problem) when --clear --part names no kept edit."""
    surface, part = edit["surface"], edit["part"]
    if not edit["clear"]:
        return edits.with_part(surface, kind.name, PartEdit(part, edit["pin"], edit["hole"], edit["turn"]))
    if part is not None and part not in [one.part for one in edits.parts_of(surface)]:
        raise SparkError("%s has no kept edit on %s", part, surface, code=NO_KEPT_EDIT, status=PROBLEMS,
                         fix=NO_KEPT_EDIT.fix % {"part": part, "surface": surface})
    return edits.without(surface, part)


def why_not_standing(kind, part, before, after):
    """The Finding that says why a move does not stand, else None: the plan refused the edit, or stopped, or the plan
    with it adds a difference or a move not kept that the plan without it lacks, each compared by code and subject."""
    after_refused = kind.refused_edits(after[0])
    if part in after_refused:
        refused = after_refused[part]
        return Finding.of(PROBLEMS, refused.subject, refused.code, words.EDIT_REFUSED % refused.fix, refused.fix)
    if after[1]["parts"] is None:
        stop = kind.findings(after[0])[0]
        if before[1]["parts"] is None:
            return stop
        fix = words.NO_ROOM_FIX % part  # the plan stood without this move, so this move left no room
        return Finding.of(PROBLEMS, stop.subject, stop.code, words.EDIT_REFUSED % fix, fix)
    found = {(one.code, one.subject): one for one in kind.findings(after[0])}
    before_problems = {(one.code, one.subject) for one in kind.findings(before[0])}
    after_problems = set(found)
    added = after_problems - before_problems
    if added:
        return found[sorted(added)[0]]
    notes = {(note["code"], note["subject"]): note for note in kind.moves_not_kept(after[0])}
    before_not_kept = {(note["code"], note["subject"]) for note in kind.moves_not_kept(before[0])}
    after_not_kept = set(notes)
    not_kept = after_not_kept - before_not_kept
    if not_kept:
        note = notes[sorted(not_kept)[0]]
        return Finding.of(PROBLEMS, note["subject"], note["code"], note["sentence"], words.ADDS_NOT_KEPT_FIX % part)
    return None


class EditLayout(Operation):
    """
    Operation: keep one part where the person puts it on a surface, or put it back in spark's place, in the layout
    record, through the one place check. `kind_for` gives the SurfaceKind of a kind name (`surface_of` reads it from the record): the real one unless a test
    gives another.
    """

    name = "edit-layout"
    summary = ("move or turn one part on the project's breadboard or a perfboard, or put it back in spark's place, through "
               "the one place check: run with --dry-run first, its next is the exact write (P1237)")
    details = """A move needs --part, --pin and --hole, and --turn (default 0). --clear --part puts one part back in
spark's place, and --clear alone every part of the surface. Run with --dry-run first: it reads only, and its next is
the exact write, the same line with no --dry-run. The write is .spark/layout-edits.json, the layout record; the next
build draws the sheet from it (a perfboard has no sheet: show-layout is all that draws it). After a write, its next is layout.py show
(the picture is current now) and then, on a breadboard, that build.

With --json, data holds scene (show-layout's, with the edit when it stands), edit, changed (each part and join whose
holes move), tell (one sentence for Claude, or null when nothing stands) and written. A move stands when the place check
keeps it, it adds no difference and it moves no other kept part; --clear always stands. To see the layout, run
layout.py show."""
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder, built with check_spine.py --keep (default: here)"),
                 Argument(("--surface",), "surface", str, "the surface id (default: %s, the one a project has)"
                          % kind_for_module.DEFAULT_SURFACE, kind_for_module.DEFAULT_SURFACE, metavar="ID"),
                 Argument(("--part",), "part", str, "the part's id, as show-layout names it (TactileButton)", metavar="ID"),
                 Argument(("--pin",), "pin", str, "the part's pin that goes in --hole (1.l)", metavar="PIN"),
                 Argument(("--hole",), "hole", str, "the hole the pin goes in (50t.e on a breadboard, k20 on a perfboard)", metavar="HOLE"),
                 Argument(("--turn",), "turn", int, "the part's turn in degrees: 0, 90, 180 or 270", 0, choices=TURNS),
                 Argument(("--clear",), "clear", bool, "put --part, or every part, back in spark's place"),
                 Argument(("--dry-run",), "dry_run", bool, "check the edit and write nothing; its next is the write"),
                 *kind_for_module.setting_arguments(),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("scene", "edit", "changed", "tell", "written")
    privacy_for = staticmethod(paths_privacy)

    def __init__(self, kind_for=None):
        self.kind_for = kind_for or kind_for_module.kind_for

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else (READS, WRITES)

    def run(self, *, outside, **values):
        edit = {key: values.get(key) for key in ("surface", "part", "pin", "hole", "turn", "clear")}
        edit["surface"], edit["turn"] = edit["surface"] or kind_for_module.DEFAULT_SURFACE, edit["turn"] or 0
        project, dry_run, clear, pin, hole = values.get("project", Path(".")), values.get("dry_run"), edit["clear"], edit["pin"], edit["hole"]
        if clear and (pin or hole):
            raise SparkError("--clear takes no --pin and no --hole", code=BAD_ARGUMENT, fix=MIX_FIX)
        if not clear and not (edit["part"] and pin and hole):
            raise SparkError("a move needs --part, --pin and --hole", code=BAD_ARGUMENT, fix=MIX_FIX)
        try:
            edits = read_edits(project)
            ref = kind_for_module.surface_of(edits, edit["surface"])
            chosen = kind_for_module.chosen_settings(values)
            kind = kind_for_module.kind_with(self.kind_for(ref.kind), chosen, edit["surface"])
            read = kind.read(project, ref)
            proposal = proposal_of(edits, kind, edit)
            before = plan_and_scene(kind, project, read, edits, View(edit["surface"]))
            after = plan_and_scene(kind, project, read, proposal, View(edit["surface"]))
        except SparkError as refused:
            found = Finding.of(refused.status, None, refused.code, str(refused), refused.fix)
            return OperationResult(None, [found], headline=Headline(REFUSED_HEADLINE, Headline.of_status(refused.status)))
        refusal = None if clear else why_not_standing(kind, edit["part"], before, after)
        if refusal is not None and refusal.code == HOLE_UNKNOWN:
            refusal = self._with_hole_that_stands(kind, (project, read, edits), edit, before, refusal)
        return self._answer(project, edit, (proposal, before, after, chosen, kind), refusal, dry_run)

    @staticmethod
    def _with_hole_that_stands(kind, planned, edit, before, refusal):
        """`refusal` (hole_unknown) with a hole in its fix that the plan keeps for this edit: the free terminal holes of the
        plan without the edit, nearest in column to the hole named, each planned as the edit's, the first that stands (at
        most MOST_TRIES). The refusal as it is when none stands."""
        project, read, edits = planned
        asked = TERMINAL_HOLE.match(edit["hole"])
        wanted = int(asked.group(1)) if asked else 0
        free = [(abs(int(found.group(1)) - wanted), hole["name"]) for hole in kind.scene(read, before[0], True, False)["holes"] or ()
                if hole["taken_by"] is None and (found := TERMINAL_HOLE.match(hole["name"]))]
        for _, name in sorted(free)[:MOST_TRIES]:
            moved = dict(edit, hole=name)
            proposal = proposal_of(edits, kind, moved)
            after = plan_and_scene(kind, project, read, proposal, View(edit["surface"]))
            if why_not_standing(kind, edit["part"], before, after) is None:
                fix = words.HOLE_THAT_STANDS % (refusal.fix, name, edit["pin"])
                return Finding.of(PROBLEMS, refusal.subject, refusal.code, words.EDIT_REFUSED % fix, fix)
        return refusal

    def _answer(self, project, edit, planned, refusal, dry_run):
        proposal, before, after, chosen, kind = planned
        stands = refusal is None
        if stands and not dry_run:
            save(project, proposal)
        if not stands:
            data = {"scene": before[1], "edit": edit, "changed": {"parts": [], "joins": []}, "tell": None, "written": False}
            return OperationResult(data, [refusal], headline=Headline(REFUSED_EDIT_HEADLINE, Headline.of_status(PROBLEMS),
                                                                      blocker=refusal.code))
        tell = tell_of(edit, not dry_run)
        data = {"scene": after[1], "edit": edit, "changed": changed_between(before[1], after[1]), "tell": tell,
                "written": not dry_run}
        if dry_run:
            step = NextStep(self.name, argv_of(project, edit, chosen), words.KEEP_WHY, (READS, WRITES), False)
            return OperationResult(data, [], next=[step], lines=[tell], headline=Headline(STANDS_HEADLINE, Headline.of_status(OK)))
        notes = kind.rebuild_notes()
        show = NextStep(show_layout.ShowLayout.name, ["--project", str(whole(project)), "--surface", edit["surface"]]
                        + kind_for_module.setting_flags(chosen), words.SHOW_WHY, (READS,), False)
        return OperationResult(data, [], next=[show] + ([build_step(project)] if notes else []), lines=[tell], notes=notes,
                               headline=Headline(WRITTEN_HEADLINE + (REBUILD_HEADLINE if notes else ""), Headline.of_status(OK)))
# --- end MVP ---
