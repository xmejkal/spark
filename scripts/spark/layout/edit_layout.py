"""
`edit-layout` (P1237 L3 and L4, design row 12, the write half): move or turn one part on a project's surface, move one join
(a jumper, on a breadboard) to two other holes, or put either back in spark's place, through the one place check. It plans twice, without
and with the proposal (`show_layout.plan_and_scene`), and a move stands when the plan keeps it, adds no difference and adds
no move not kept; `--clear` always stands. Only a
standing proposal is written, to `.spark/layout-edits.json` through `store.write_file`; `--dry-run` reads only.
`layout.py edit` is its CLI.

`undo-layout-edit` and `redo-layout-edit` (P1485) are here too: they step the history that a kept edit pushes (`layout_edits.EditHistory`), through
the same plans and the same check. `layout.py undo` and `layout.py redo` are their CLI.

    EditLayout().run(project, part, pin, hole, turn, join, holes, dry_run)  ->  data: scene, edit, changed, tell, written, history
    UndoLayoutEdit().run(project, surface, dry_run) / RedoLayoutEdit()  ->  data: scene, edit, changed, tell, written, history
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
from spark.layout.layout_codes import HOLE_UNKNOWN, NO_KEPT_EDIT, join_subject, turn_words
from spark.layout.layout_edits import RECORD_FILE, EditHistory, JoinEdit, PartEdit
from spark.layout.move_preview import MovePreview, join_keys
from spark.layout import show_layout
from spark.layout.show_layout import REFUSED_HEADLINE, View, plan_and_scene, read_edits
from spark.records import store
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
#: The one fix of a bad mix of the arguments (the core's bad_argument): its three forms. A join has one or two ends.
MIX_FIX = ("move a part with --part, --pin, --hole and --turn, move a join with --join (one or two ends) and --holes, or put one back "
           "with --clear (with --part or --join for one, and with neither for every part and join)")
JOIN_ENDS = (1, 2)
#: What a row of `changed.joins` says `moved`: its holes, or its way alone (the holes the same, the route another, P1573).
HOLES, WAY = "holes", "way"
#: A terminal hole's name (12t.e), and the most holes that edit-layout tries, nearest the named one first, to name a hole
#: that stands in the fix of a hole the surface does not hold (P1507).
TERMINAL_HOLE, MOST_TRIES = re.compile(r"(\d+)[a-z]+\.[a-z]$"), 6
#: The status line of a proposal that does not stand: the finding under it says why.
REFUSED_EDIT_HEADLINE = "nothing is kept: the place check refuses this edit"
#: The status lines of a standing proposal: a dry run's, whose Next is the write, and a write's, whose Next is show-layout and then the build.
STANDS_HEADLINE = "the edit stands: the next line keeps it in .spark/layout-edits.json"
WRITTEN_HEADLINE = "the edit is kept in .spark/layout-edits.json: show-layout draws it now"


def save(project, edits):
    """Write the layout record `edits` in `project`: `.spark` made when it is new, then the whole file (`store.write_file`)."""
    path = Path(project) / RECORD_FILE
    path.parent.mkdir(exist_ok=True)
    store.write_file(path, edits.text())


def changed_between(before, after, ways=({}, {})):
    """{parts, joins}: each part and each join (by its ends) of scene `after` whose holes differ from scene `before`, or whose way
    does (`ways`, the two sides' {step: points} of `SurfaceKind.join_ways`; a join that a side's ways lack is compared by its holes
    alone), with both lists of hole names, in the scene's order. A join's row keeps its `step` and says what `moved` (HOLES or WAY):
    a way-only row has equal `before` and `after`. Each side's way is read by that side's own step."""
    parts_before = {one["id"]: [pin["hole"] for pin in one["pins"]] for one in before["parts"] or ()}
    joins_before = join_keys(before)
    parts = [{"id": part["id"], "before": parts_before.get(part["id"]), "after": [pin["hole"] for pin in part["pins"]]}
             for part in after["parts"] or () if parts_before.get(part["id"]) != [pin["hole"] for pin in part["pins"]]]
    joins = []
    for key, join in join_keys(after).items():
        earlier = joins_before.get(key)
        held = list(earlier["holes"]) if earlier else None
        if held != list(join["holes"]):
            moved = HOLES
        elif earlier and rerouted(ways[0].get(earlier["step"]), ways[1].get(join["step"])):
            moved = WAY
        else:
            continue
        joins.append({"step": join["step"], "ends": join["ends"], "before": held, "after": list(join["holes"]), "moved": moved})
    return {"parts": parts, "joins": joins}


def rerouted(before, after):
    """True when both sides hold a way and the two differ."""
    return before is not None and after is not None and before != after


def tell_of(edit, written):
    """The one sentence for Claude of a proposal that stands, ids only, each through `printable`."""
    if edit["clear"] and edit["part"] is None and edit["join"] is None:
        return printable((words.ALL_BACK_DONE_TELL if written else words.ALL_BACK_TELL) % edit["surface"])
    if edit["clear"] and edit["join"]:
        return printable((words.BACK_JOIN_DONE_TELL if written else words.BACK_JOIN_TELL) % (join_subject(edit["join"]), edit["surface"]))
    if edit["clear"]:
        return printable((words.BACK_DONE_TELL if written else words.BACK_TELL) % (edit["part"], edit["surface"]))
    if edit["join"]:
        return printable((words.KEPT_JOIN_TELL if written else words.KEEP_JOIN_TELL) % (
            join_subject(edit["join"]), " and ".join(edit["holes"]), edit["surface"]))
    return printable((words.KEPT_TELL if written else words.KEEP_TELL) % (
        edit["part"], edit["pin"], edit["hole"], edit["surface"], turn_words(edit["turn"])))


def argv_of(project, edit, chosen=None):
    """The argv of the write of `edit`, the same values with no --dry-run, and the settings `chosen` of this run."""
    argv = ["--project", str(whole(project)), "--surface", edit["surface"]] + kind_for_module.setting_flags(chosen or {})
    if edit["clear"]:
        return argv + ["--clear"] + (["--part", edit["part"]] if edit["part"] else []) + (["--join", *edit["join"]] if edit["join"] else [])
    if edit["join"]:
        return argv + ["--join", *edit["join"], "--holes", *edit["holes"]]
    return argv + ["--part", edit["part"], "--pin", edit["pin"], "--hole", edit["hole"], "--turn", str(edit["turn"])]


def proposal_of(edits, kind, edit):
    """The layout record with `edit` in it: the move last in its surface's entry, or the part's or join's edit, or every part
    and join edit of the surface, taken out. A SparkError (no_kept_edit, a problem) when --clear --part or --clear --join
    names no kept edit."""
    surface, part, join = edit["surface"], edit["part"], edit["join"]
    if not edit["clear"] and join:
        return edits.with_join(surface, kind.name, JoinEdit(tuple(join), tuple(edit["holes"])))
    if not edit["clear"]:
        return edits.with_part(surface, kind.name, PartEdit(part, edit["pin"], edit["hole"], edit["turn"]))
    if join is not None and not any(one.is_of(join) for one in edits.joins_of(surface)):
        raise SparkError("%s has no kept edit on %s", join_subject(join), surface, code=NO_KEPT_EDIT, status=PROBLEMS,
                         fix=NO_KEPT_EDIT.fix % {"part": join_subject(join), "surface": surface})
    if part is not None and part not in [one.part for one in edits.parts_of(surface)]:
        raise SparkError("%s has no kept edit on %s", part, surface, code=NO_KEPT_EDIT, status=PROBLEMS,
                         fix=NO_KEPT_EDIT.fix % {"part": part, "surface": surface})
    return edits.without(surface, part, join)


def why_not_standing(kind, part, before, after, joins=()):
    """The Finding that says why a move does not stand, else None: the plan refused the edit, or stopped, or the plan
    with it adds a difference or a move not kept that the plan without it lacks, each compared by code and subject.
    `part` is the edit's subject, a part's id or a join's ends, and `joins` the subjects of the kept join edits: a part
    move that leaves one of them not kept says to put that join back first (R-4)."""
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
        fix = words.JOIN_BACK_FIX % (note["subject"], part) if note["subject"] in joins else words.ADDS_NOT_KEPT_FIX % part
        return Finding.of(PROBLEMS, note["subject"], note["code"], note["sentence"], fix)
    return None


class EditLayout(Operation):
    """
    Operation: keep one part where the person puts it on a surface, or put it back in spark's place, in the layout
    record, through the one place check. `kind_for` gives the SurfaceKind of a kind name (`surface_of` reads it from the record): the real one unless a test
    gives another.
    """

    name = "edit-layout"
    summary = ("move or turn one part, or move one join to two other holes, on the project's breadboard or a perfboard, "
               "or put a part or join back in spark's place, through the one place check: run with --dry-run first, its next is "
               "the exact write (P1237)")
    details = """A part move needs --part, --pin and --hole, and --turn (default 0). A join move needs --join, the one or two ends
the scene's join names (board D3 and TactileButton A), and --holes, its two holes, one in each group the join joins (on a breadboard a join is a jumper, and a group is a row): the rest is
routed round them. --clear --part or --clear --join puts one back in spark's place, and --clear alone every part and join of the
surface. A perfboard keeps no join edit yet: it refuses one by join_edit_not_kept. Run with --dry-run first: it reads only, and its next is
the exact write, the same line with no --dry-run. The write is .spark/layout-edits.json, the layout record, with a history row that layout.py undo puts back; the next
build draws the sheet from it (a perfboard has no sheet: show-layout is all that draws it). After a write, its next is layout.py show
(the picture is current now) and then, on a breadboard, that build.

With --json, data holds scene (show-layout's, with the edit when it stands), edit, changed (each part and join whose
holes move, each join by its ends, and with --svg each join whose way differs; a join row says moved: holes or way), tell (one sentence for Claude, or null when nothing stands), written, ways_compared (true with --svg), history (what layout.py undo and redo hold after this run: last, undo, redo) and preview (the facts and words the viewer marks the move with on the finished board, or null: it needs --svg and a move that stands). Without --svg a rerouted wire with the same holes is not listed. A move stands when the
place check keeps it, it adds no difference and it moves no other kept part or join; --clear always stands. --svg adds the picture to
data.scene (20 to 124 KB), drawn from the plan after the edit, or as it stands when the place check refuses the edit (an edit refused before any plan has no picture); spark's MCP server sets it on the preview tool, never a model. To see the layout, run
layout.py show."""
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder, built with check_spine.py --keep (default: here)"),
                 Argument(("--surface",), "surface", str, "the surface id (default: %s, the one a project has)"
                          % kind_for_module.DEFAULT_SURFACE, kind_for_module.DEFAULT_SURFACE, metavar="ID"),
                 Argument(("--part",), "part", str, "the part's id, as show-layout names it (TactileButton)", metavar="ID"),
                 Argument(("--pin",), "pin", str, "the part's pin that goes in --hole, as its record names it (K, A)", metavar="PIN"),
                 Argument(("--hole",), "hole", str, "the hole the pin goes in (50t.e on a breadboard, k20 on a perfboard)", metavar="HOLE"),
                 Argument(("--turn",), "turn", int, "the part's turn in degrees: 0, 90, 180 or 270", 0, choices=TURNS),
                 Argument(("--join",), "join", str, "the join's ends, one or two names as the scene's join has them (board D3 TactileButton A)",
                          nargs="+", metavar="END"),
                 Argument(("--holes",), "holes", str, "the two holes that --join is held in, one in each group it joins (20b.j 32t.c)",
                          nargs="+", metavar="HOLE"),
                 Argument(("--clear",), "clear", bool, "put --part or --join, or every part and join, back in spark's place"),
                 Argument(("--dry-run",), "dry_run", bool, "check the edit and write nothing; its next is the write"),
                 Argument(("--svg",), "svg", bool, "add the picture of the surface after the edit (of the plan as it stands, when the place check refuses the edit) to data.scene, with its view_box"),
                 *kind_for_module.setting_arguments(),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("scene", "edit", "changed", "tell", "written", "ways_compared", "preview", "history")
    privacy_for = staticmethod(paths_privacy)

    def __init__(self, kind_for=None):
        self.kind_for = kind_for or kind_for_module.kind_for

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else (READS, WRITES)

    def run(self, *, outside, **values):
        edit = {key: values.get(key) for key in ("surface", "part", "pin", "hole", "turn", "clear", "join", "holes")}
        edit["surface"], edit["turn"] = edit["surface"] or kind_for_module.DEFAULT_SURFACE, edit["turn"] or 0
        project, dry_run, clear = values.get("project", Path(".")), values.get("dry_run"), edit["clear"]
        view = View(edit["surface"], svg=bool(values.get("svg")))
        self._refuse_a_bad_mix(edit)
        subject = join_subject(edit["join"]) if edit["join"] else edit["part"]
        try:
            edits = read_edits(project)
            ref = kind_for_module.surface_of(edits, edit["surface"])
            chosen = kind_for_module.chosen_settings(values)
            kind = kind_for_module.kind_with(self.kind_for(ref.kind), chosen, edit["surface"])
            read = kind.read(project, ref)
            proposal = proposal_of(edits, kind, edit)
            before = plan_and_scene(kind, project, read, edits, view)
            after = plan_and_scene(kind, project, read, proposal, view)
        except SparkError as refused:
            found = Finding.of(refused.status, None, refused.code, str(refused), refused.fix)
            return OperationResult(None, [found], headline=Headline(REFUSED_HEADLINE, Headline.of_status(refused.status)))
        joins = {one.subject for one in edits.joins_of(edit["surface"])}
        refusal = None if clear else why_not_standing(kind, subject, before, after, joins)
        if refusal is not None and refusal.code == HOLE_UNKNOWN and not edit["join"]:
            refusal = self._with_hole_that_stands(kind, (project, read, edits), edit, before, refusal)
        kept = proposal.with_history(edits.history.kept(edit["surface"], EditHistory.label_of(edit), edits.state_of(edit["surface"]),
                                                        proposal.state_of(edit["surface"])))  # P1485: a write pushes this row, the redo side dropped
        return self._answer(project, edit, (kept, before, after, chosen, kind, view.svg, edits.history), refusal, dry_run)

    @staticmethod
    def _refuse_a_bad_mix(edit):
        """A SparkError (bad_argument, could-not-run) unless `edit` is one of the three forms: a part move (--part, --pin,
        --hole), a join move (--join of one or two ends, --holes) or --clear, alone or with --part or --join."""
        part_args = [edit[key] for key in ("part", "pin", "hole")]
        if edit["clear"]:
            if edit["pin"] or edit["hole"] or edit["holes"]:
                raise SparkError("--clear takes no --pin, --hole or --holes", code=BAD_ARGUMENT, fix=MIX_FIX)
            if edit["part"] and edit["join"]:
                raise SparkError("--clear takes --part or --join, not both", code=BAD_ARGUMENT, fix=MIX_FIX)
        elif edit["join"]:
            if any(part_args) or edit["turn"]:
                raise SparkError("a join move takes --join and --holes, no --part, --pin, --hole or --turn", code=BAD_ARGUMENT, fix=MIX_FIX)
            if not edit["holes"]:
                raise SparkError("a join move needs --holes", code=BAD_ARGUMENT, fix=MIX_FIX)
        elif edit["holes"] or not all(part_args):
            raise SparkError("a move needs --part, --pin and --hole, or --join and --holes", code=BAD_ARGUMENT, fix=MIX_FIX)
        if edit["join"] and len(edit["join"]) not in JOIN_ENDS:
            raise SparkError("--join takes one or two ends, not %d", len(edit["join"]), code=BAD_ARGUMENT, fix=MIX_FIX)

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
        """The answer of a run. `planned` ends with `svg`, whether the picture was asked for, and `held`, the history the file holds now (P1485): only then are the ways of the joins compared, because each
        plan's scene is made once for the picture and the ways share it, while a way on its own costs 4 s more on walk-c6 (P1573)."""
        proposal, before, after, chosen, kind, svg, held = planned
        stands = refusal is None
        if stands and not dry_run:
            save(project, proposal)
        history = (held if dry_run or not stands else proposal.history).counts(edit["surface"])  # the file's, as this run leaves it
        if not stands:
            data = {"scene": before[1], "edit": edit, "changed": {"parts": [], "joins": []}, "tell": None, "written": False,
                    "ways_compared": False, "preview": None, "history": history}
            return OperationResult(data, [refusal], headline=Headline(REFUSED_EDIT_HEADLINE, Headline.of_status(PROBLEMS),
                                                                      blocker=refusal.code))
        tell = tell_of(edit, not dry_run)
        ways = (kind.join_ways(before[0]), kind.join_ways(after[0])) if svg else ({}, {})
        changed = changed_between(before[1], after[1], ways)
        data = {"scene": after[1], "edit": edit, "changed": changed, "tell": tell, "written": not dry_run, "ways_compared": svg,
                "preview": MovePreview(edit, not dry_run).of(before[1], after[1], changed, ways, tell),  # None with no picture
                "history": history}
        if dry_run:
            step = NextStep(self.name, argv_of(project, edit, chosen), words.KEEP_WHY, (READS, WRITES), False)
            return OperationResult(data, [], next=[step], lines=[tell], headline=Headline(STANDS_HEADLINE, Headline.of_status(OK)))
        rebuild = kind.rebuild_notes()
        notes = rebuild.notes
        show = NextStep(show_layout.ShowLayout.name, ["--project", str(whole(project)), "--surface", edit["surface"]]
                        + kind_for_module.setting_flags(chosen), words.SHOW_WHY, (READS,), False)
        return OperationResult(data, [], next=[show] + ([build_step(project)] if notes else []), lines=[tell], notes=notes,
                               headline=Headline(WRITTEN_HEADLINE + rebuild.headline, Headline.of_status(OK)))

#: The keys of edit-layout's `edit`, which `data.edit` of both Operations has too, for the edit that was undone or redone.
EDIT_KEYS = ("surface", "part", "pin", "hole", "turn", "clear", "join", "holes")
EMPTY_CHANGED = {"parts": [], "joins": []}


def edit_of(surface, label):
    """edit-layout's `edit` of a history `label`: the keys it names, the others None, `turn` 0 and `clear` false."""
    return dict({key: None for key in EDIT_KEYS}, surface=surface, turn=0, clear=False) | label


def restored_not_standing(kind, edits, restored, surface, plans):
    """The Finding that says why `restored` (the record with a history row's state back) does not stand, else None: for each part
    or join edit it brings back, the check of edit-layout's `why_not_standing` with that edit's subject, so a --clear that is undone
    is refused by the first edit that no longer places; the plan's own change when none is new."""
    before, after = plans
    held = set(edits.parts_of(surface)) | set(edits.joins_of(surface))
    brought = [one.subject for one in restored.parts_of(surface) + restored.joins_of(surface) if one not in held]
    joins = {one.subject for one in restored.joins_of(surface)}
    return next((found for found in (why_not_standing(kind, subject, before, after, joins) for subject in brought or [surface]) if found), None)


class StepEditHistory:
    """
    Operation (the shared run of the two, a mixin that has no `Operation` base, so the catalogue lists the two and no base): move one row of the layout record's history for a surface, to its state or back, through the one
    place check. A subclass names itself and says which way (`step` gives the row and the history after it from the history and
    the surface's state as it stands) and its words. `kind_for` gives the SurfaceKind of a kind name, as edit-layout's does.
    """

    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder, built with check_spine.py --keep (default: here)"),
                 Argument(("--surface",), "surface", str, "the surface id (default: %s, the one a project has)"
                          % kind_for_module.DEFAULT_SURFACE, kind_for_module.DEFAULT_SURFACE, metavar="ID"),
                 Argument(("--dry-run",), "dry_run", bool, "check the step and write nothing; its next is the write"),
                 Argument(("--svg",), "svg", bool, "add the picture of the surface after the step (of the plan as it stands, when the place check refuses it) to data.scene, with its view_box"),
                 *kind_for_module.setting_arguments(),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("scene", "edit", "changed", "tell", "written", "history")
    privacy_for = staticmethod(paths_privacy)
    #: What a subclass says: its code for no row, its tells (a dry run's and a write's), the why of a dry run's next and the headlines.
    nothing_code = tells = why = headlines = None

    def __init__(self, kind_for=None):
        self.kind_for = kind_for or kind_for_module.kind_for

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else self.effects

    @staticmethod
    def step(history, surface, now):
        """(the row to restore, the history after the step) or None when the history has none: a subclass's."""
        raise NotImplementedError

    def run(self, *, outside, **values):
        project, surface, dry_run = values.get("project", Path(".")), values.get("surface") or kind_for_module.DEFAULT_SURFACE, values.get("dry_run")
        view = View(surface, svg=bool(values.get("svg")))
        try:
            edits = read_edits(project)
            ref = kind_for_module.surface_of(edits, surface)
            chosen = kind_for_module.chosen_settings(values)
            kind = kind_for_module.kind_with(self.kind_for(ref.kind), chosen, surface)
            moved = self.step(edits.history, surface, edits.state_of(surface))
            if moved is None:
                return self._nothing(edits, surface)
            row, history = moved
            restored = edits.with_state(surface, kind.name, row["state"]).with_history(history)
            read = kind.read(project, ref)
            before, after = (plan_and_scene(kind, project, read, one, view) for one in (edits, restored))
        except SparkError as refused:
            found = Finding.of(refused.status, None, refused.code, str(refused), refused.fix)
            return OperationResult(None, [found], headline=Headline(REFUSED_HEADLINE, Headline.of_status(refused.status)))
        edit = edit_of(surface, row["label"])
        refusal = restored_not_standing(kind, edits, restored, surface, (before, after))
        if refusal is not None:
            data = {"scene": before[1], "edit": edit, "changed": EMPTY_CHANGED, "tell": None, "written": False, "history": edits.history.counts(surface)}
            return OperationResult(data, [refusal], headline=Headline(self.headlines["refused"], Headline.of_status(PROBLEMS), blocker=refusal.code))
        if not dry_run:
            save(project, restored)
        tell = printable(self.tells[not dry_run] % (surface, EditHistory.words_of(row["label"])))
        ways = (kind.join_ways(before[0]), kind.join_ways(after[0])) if view.svg else ({}, {})
        data = {"scene": after[1], "edit": edit, "changed": changed_between(before[1], after[1], ways), "tell": tell, "written": not dry_run,
                "history": (edits if dry_run else restored).history.counts(surface)}
        if dry_run:
            step = NextStep(type(self).name, ["--project", str(whole(project)), "--surface", surface] + kind_for_module.setting_flags(chosen),
                            self.why, (READS, WRITES), False)
            return OperationResult(data, [], next=[step], lines=[tell], headline=Headline(self.headlines["stands"], Headline.of_status(OK)))
        rebuild = kind.rebuild_notes()
        show = NextStep(show_layout.ShowLayout.name, ["--project", str(whole(project)), "--surface", surface] + kind_for_module.setting_flags(chosen),
                        words.UNDO_SHOW_WHY, (READS,), False)
        return OperationResult(data, [], next=[show] + ([build_step(project)] if rebuild.notes else []), lines=[tell], notes=rebuild.notes,
                               headline=Headline(self.headlines["written"] + rebuild.headline, Headline.of_status(OK)))

    def _nothing(self, edits, surface):
        """The answer when the history has no row: a problem with nothing written, the history block said so the App can grey the button."""
        fix = self.nothing_code.fix % {"surface": surface}
        found = Finding.of(PROBLEMS, surface, self.nothing_code, self.nothing_code.meaning, fix)
        data = {"scene": None, "edit": None, "changed": EMPTY_CHANGED, "tell": None, "written": False, "history": edits.history.counts(surface)}
        return OperationResult(data, [found], headline=Headline(self.headlines["nothing"], Headline.of_status(PROBLEMS), blocker=self.nothing_code))


class UndoLayoutEdit(StepEditHistory, Operation):
    """Operation: put the surface back as it was before its newest kept edit."""

    name = "undo-layout-edit"
    summary = ("undo the newest kept layout edit of a surface: put the part or join back where it was before, through the one place "
               "check; run with --dry-run first, its next is the exact write (P1485)")
    details = """Undoes the newest edit that edit-layout kept on --surface, which is any move, join move or --clear that changed the record:
the parts and joins of the surface go back to what they were before it, and a redo (layout.py redo) puts it forward again. The history is
kept in .spark/layout-edits.json beside the edits, 20 kept edits deep for each surface; a new kept edit drops what was undone. The restored
layout is planned as edit-layout plans, and it is refused with the place check's finding when a part or join it brings back no longer places
(the plan changed since the edit); nothing is written then and the history stays. With nothing to undo it is a problem, nothing_to_undo,
and writes nothing. Run with --dry-run first: it reads only, and its next is the exact write, the same line with no --dry-run. After a write,
its next is layout.py show.

With --json, data holds scene (show-layout's, as the undo leaves it), edit (edit-layout's keys, of the edit that was undone, or null with none),
changed (each part and join whose holes move, as edit-layout's), tell (one sentence for Claude, or null when nothing stands), written and
history (last: the words of the newest kept edit that can still be undone, or null; undo and redo: how many edits each holds). --svg adds the picture to data.scene."""
    nothing_code = words.NOTHING_TO_UNDO
    tells = {True: words.UNDONE_TELL, False: words.UNDO_TELL}
    why = words.UNDO_WHY
    headlines = {"stands": words.UNDO_STANDS_HEADLINE, "written": words.UNDONE_HEADLINE, "nothing": words.NOTHING_UNDO_HEADLINE,
                 "refused": words.REFUSED_UNDO_HEADLINE}

    @staticmethod
    def step(history, surface, now):
        return history.undone(surface, now)


class RedoLayoutEdit(StepEditHistory, Operation):
    """Operation: put an undone edit of the surface forward again."""

    name = "redo-layout-edit"
    summary = ("redo the newest undone layout edit of a surface: put the part or join where the undone edit had it, through the one place "
               "check; run with --dry-run first, its next is the exact write (P1485)")
    details = """Redoes the edit that layout.py undo undid last on --surface, in the order it was undone. A new kept edit drops what was undone,
so there is nothing to redo after one. The restored layout is planned as edit-layout plans, and it is refused with the place check's finding when
a part or join it brings back no longer places; nothing is written then and the history stays. With nothing to redo it is a problem,
nothing_to_redo, and writes nothing. Run with --dry-run first: it reads only, and its next is the exact write. After a write, its next is layout.py show.

With --json, data holds the same keys as undo-layout-edit's: scene, edit (the edit that was redone), changed, tell, written and history."""
    nothing_code = words.NOTHING_TO_REDO
    tells = {True: words.REDONE_TELL, False: words.REDO_TELL}
    why = words.REDO_WHY
    headlines = {"stands": words.REDO_STANDS_HEADLINE, "written": words.REDONE_HEADLINE, "nothing": words.NOTHING_REDO_HEADLINE,
                 "refused": words.REFUSED_REDO_HEADLINE}

    @staticmethod
    def step(history, surface, now):
        return history.redone(surface, now)
# --- end MVP ---
