"""
`edit-layout` (P1237 L3 and L4, design row 12, the write half): move or turn one part on a project's surface, move one join
(a jumper, on a breadboard) to two other holes, or put either back in spark's place, through the one place check. It plans twice, without
and with the proposal (`show_layout.plan_and_scene`), and a move stands when the plan keeps it, adds no difference and adds
no move not kept; `--clear` always stands. Only a
standing proposal is written, to `.spark/layout-edits.json` through `store.write_file`; `--dry-run` reads only.
`layout.py edit` is its CLI.

A kept edit also pushes a row of the history (`layout_edits.EditHistory`, P1485), which `undo_redo.py` steps.

    EditLayout().run(project, part, pin, hole, turn, join, holes, dry_run)  ->  data: scene, edit, changed, tell, written, history, fingerprint
"""

import fcntl
import os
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
from spark.layout.layout_codes import HOLE_UNKNOWN, LAYOUT_RECORD_CHANGED, NO_KEPT_EDIT, join_subject, turn_words
from spark.layout.layout_edits import NOT_READ, RECORD_FILE, EditHistory, JoinEdit, LayoutRecordError, PartEdit
from spark.layout.move_preview import MovePreview, SurfaceFacts, followers, join_keys
from spark.layout import show_layout
from spark.layout.scene_fingerprint import SceneFingerprint
from spark.layout.show_layout import REFUSED_HEADLINE, View, plan_and_scene, read_edits
from spark.records import store
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
#: The one fix of a bad mix of the arguments (the core's bad_argument): its three forms. A join has one or two ends.
MIX_FIX = ("move a part with --part, --pin, --hole and --turn, move a join with --join (one or two ends) and --holes (on a perfboard --through PAD), or put one back "
           "with --clear (with --part or --join for one, and with neither for every part and join)")
JOIN_ENDS = (1, 2)
#: What a row of `changed.joins` says `moved`: its holes, or its way alone (the holes the same, the route another, P1573).
HOLES, WAY = "holes", "way"
#: The status line of a proposal that does not stand: the finding under it says why.
REFUSED_EDIT_HEADLINE = "nothing is kept: the place check refuses this edit"
#: The status lines of a standing proposal: a dry run's, whose Next is the write, and a write's, whose Next is show-layout and then the build.
STANDS_HEADLINE = "the edit stands: the next line keeps it in .spark/layout-edits.json"
WRITTEN_HEADLINE = "the edit is kept in .spark/layout-edits.json: show-layout draws it now"
#: Most part ids the tell names after "It also moves"; the rest are counted.
MOST_NAMED = 6


def save(project, edits):
    """Write the layout record `edits` in `project`: `.spark` made when it is new, then the whole file (`store.write_file`). The one save
    of edit-layout, undo, redo and add-surface: a record read by `read_edits` is written only when the file still holds the text it read
    (a LayoutRecordError with LAYOUT_RECORD_CHANGED, nothing written), so another session's edit is never lost (P1608). The check and
    the write are one step under an exclusive flock on `.spark/layout-edits.lock`, which is never deleted: a second save waits for the first."""
    path = Path(project) / RECORD_FILE
    path.parent.mkdir(exist_ok=True)
    lock = os.open(path.with_suffix(".lock"), os.O_CREAT | os.O_RDWR)  # holds no byte: only the lock
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if edits.source is not NOT_READ and (path.read_text(encoding="utf-8") if path.is_file() else None) != edits.source:
            raise LayoutRecordError(".spark/layout-edits.json changed since this run read it", code=LAYOUT_RECORD_CHANGED)
        store.write_file(path, edits.text())
    finally:
        os.close(lock)  # releases the lock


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


def also_moved(edit, changed, join_noun):
    """The words that name what else moves with `edit`, or "" when nothing does: the other parts of `changed` by id (the
    first MOST_NAMED, then "N more") and how many other joins by the surface's `join_noun` (a breadboard's jumper, a perfboard's trail): `changed`'s joins whose holes
    moved, less the edited join and those with an end on the edited part (their move is the edit's own): `followers`, which the strip counts too. Clearing every part and join names none: all of them move."""
    if edit["clear"] and edit["part"] is None and edit["join"] is None:
        return ""
    names = [one["id"] for one in changed["parts"] if one["id"] != edit["part"]]
    joins = followers(edit, changed)
    items = names[:MOST_NAMED] + (["%d more" % (len(names) - MOST_NAMED)] if len(names) > MOST_NAMED else [])
    items += ["%d %s%s" % (len(joins), join_noun, "" if len(joins) == 1 else "s")] if joins else []
    return " and ".join([", ".join(items[:-1]), items[-1]] if len(items) > 1 else items)


def tell_of(edit, written, changed, join_noun, remaining=()):
    """The sentence for Claude of a proposal that stands, ids only, each through `printable`, with what else moves with it
    (`also_moved`) in a second one, and one for each of the `remaining` findings that the plan after still holds (P1662)."""
    also = also_moved(edit, changed, join_noun)
    return printable(tell_words(edit, written) + (" " + (words.ALSO_MOVED if written else words.ALSO_MOVES) % also if also else "") + still_holds(remaining))


def still_holds(remaining):
    """One sentence for each finding that the plan after still holds, each with a space before it (P1662); undo and redo say them too (P1680)."""
    return "".join(" " + words.STILL_HOLDS % (one.sentence, one.fix) for one in remaining)


def tell_words(edit, written):
    """The first sentence of the tell: what is kept or put back, by the edit alone."""
    if edit["clear"] and edit["part"] is None and edit["join"] is None:
        return (words.ALL_BACK_DONE_TELL if written else words.ALL_BACK_TELL) % edit["surface"]
    if edit["clear"] and edit["join"]:
        return (words.BACK_JOIN_DONE_TELL if written else words.BACK_JOIN_TELL) % (join_subject(edit["join"]), edit["surface"])
    if edit["clear"]:
        return (words.BACK_DONE_TELL if written else words.BACK_TELL) % (edit["part"], edit["surface"])
    if edit["join"] and edit.get("through"):
        return (words.KEPT_THROUGH_TELL if written else words.KEEP_THROUGH_TELL) % (join_subject(edit["join"]), edit["through"], edit["surface"])
    if edit["join"]:
        return (words.KEPT_JOIN_TELL if written else words.KEEP_JOIN_TELL) % (
            join_subject(edit["join"]), " and ".join(edit["holes"]), edit["surface"])
    return (words.KEPT_TELL if written else words.KEEP_TELL) % (
        edit["part"], edit["pin"], edit["hole"], edit["surface"], turn_words(edit["turn"]))


#: `--seen` of every write that a frontend guards (edit-layout, undo-layout-edit, redo-layout-edit): one Argument, one help.
SEEN_ARGUMENT = Argument(("--seen",), "seen", str, "the fingerprint of the layout you hold (data.fingerprint of an earlier run with the same flags): "
                         "when anything it is drawn from changed since, nothing is written (scene_changed)", None, metavar="FINGERPRINT")


def refused_result(refused):
    """The OperationResult of a run that could not read the project, its record or its surface: one finding of the error's, no data.
    edit-layout and the undo and redo of it answer so."""
    found = Finding.of(refused.status, None, refused.code, str(refused), refused.fix)
    return OperationResult(None, [found], headline=Headline(REFUSED_HEADLINE, Headline.of_status(refused.status)))


#: The status line of a write whose `--seen` is not the fingerprint now: the finding under it says why.
CHANGED_HEADLINE = "nothing is kept: the layout changed since the preview you hold"


def refusal_if_stale(seen, fingerprint, headline=CHANGED_HEADLINE, fix=None, sentence=None):
    """The one guard of a write that carries `--seen` (edit-layout; P1629's undo and redo reuse it with their own `headline`, `sentence` and `fix`; the code is always scene_changed):
    None when `seen` is not given or is the `fingerprint` of the inputs now or, when `fingerprint` is a tuple, one of them (the held board's and the dry run's of this very step, P1662), else a problems
    answer with no data. A `fingerprint` of None (a file cannot be read) cannot prove the inputs the same, so it refuses too."""
    if seen is None or seen in (fingerprint if isinstance(fingerprint, tuple) else (fingerprint,)):
        return None
    return OperationResult(None, [Finding.of(PROBLEMS, None, words.SCENE_CHANGED, sentence or words.SCENE_CHANGED.meaning, fix or words.SCENE_CHANGED.fix)], headline=Headline(headline, Headline.of_status(PROBLEMS), blocker=words.SCENE_CHANGED))


def written_result(project, kind, surface, chosen, answer):
    """The OperationResult of a write that stands: `answer` is (data, tell, headline, why). Its next steps are show-layout, with `why`
    (the picture is current now), and the build when the kind says a rebuild is owed."""
    data, tell, headline, why = answer
    rebuild = kind.rebuild_notes()
    show = NextStep(show_layout.ShowLayout.name, ["--project", str(whole(project)), "--surface", surface] + kind_for_module.setting_flags(chosen),
                    why, (READS,), False)
    return OperationResult(data, [], next=[show] + ([build_step(project)] if rebuild.notes else []), lines=[tell], notes=rebuild.notes,
                           headline=Headline(headline + rebuild.headline, Headline.of_status(OK)))


def argv_of(project, edit, chosen=None):
    """The argv of the write of `edit`, the same values with no --dry-run, and the settings `chosen` of this run."""
    argv = ["--project", str(whole(project)), "--surface", edit["surface"]] + kind_for_module.setting_flags(chosen or {})
    if edit["clear"]:
        return argv + ["--clear"] + (["--part", edit["part"]] if edit["part"] else []) + (["--join", *edit["join"]] if edit["join"] else [])
    if edit["join"]:
        return argv + ["--join", *edit["join"]] + (["--through", edit["through"]] if edit.get("through") else ["--holes", *edit["holes"]])
    return argv + ["--part", edit["part"], "--pin", edit["pin"], "--hole", edit["hole"], "--turn", str(edit["turn"])]


def turn_now(scene, edit):
    """The turn a part move keeps when it names none: its part's turn in `scene` (show-layout's, after the kept edits; a
    kept edit that is refused gives the turn it is drawn at, spark's, because the part stands there). 0 for a join or a
    clear, and for a part the scene lacks (a plan that stopped, an unknown part)."""
    if edit["clear"] or edit["join"]:
        return 0
    return next((one["turn"] for one in scene["parts"] or () if one["id"] == edit["part"]), 0)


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


def named_edit(edit):
    """The edit as a refusal names it: the History line's words of its label, after \"the edit\" unless they start with \"the\"."""
    said = EditHistory.words_of(EditHistory.label_of(edit))
    return said if said.startswith(words.DEFINITE) else words.EDIT_NAMED % said  # a join's words start with "the join"


def named_refusal(refusal, edit):
    """`refusal` (a Finding or None) with the refused edit named in its sentence where why_not_standing said \"this edit\"."""
    if refusal is not None and refusal.sentence == words.EDIT_REFUSED % words.THIS_EDIT:
        return refusal._replace(sentence=words.EDIT_REFUSED % named_edit(edit))
    return refusal


def why_not_standing(kind, part, before, after, joins=()):
    """The Finding that says why a move does not stand, else None: the plan refused the edit, or stopped, or the plan
    with it adds a difference or a move not kept that the plan without it lacks, each compared by code and subject.
    `part` is the edit's subject, a part's id or a join's ends, and `joins` the subjects of the kept join edits: a part
    move that leaves one of them not kept says to put that join back first (R-4)."""
    after_refused = kind.refused_edits(after[0])
    if part in after_refused:
        refused = after_refused[part]
        return Finding.of(PROBLEMS, refused.subject, refused.code, words.EDIT_REFUSED % words.THIS_EDIT, refused.fix)._replace(on_page=refused.on_page)
    if after[1]["parts"] is None:
        stop = kind.findings(after[0])[0]
        if before[1]["parts"] is None:
            return stop
        fix = words.NO_ROOM_FIX % part  # the plan stood without this move, so this move left no room
        return Finding.of(PROBLEMS, stop.subject, stop.code, words.EDIT_REFUSED % words.THIS_EDIT, fix)
    found = {(one.code, one.subject): one for one in kind.findings(after[0])}
    after_problems = set(found)
    # the plan before is asked only when the plan after has a problem: a kind may route a plan to find one (a breadboard's join_no_way)
    before_problems = {(one.code, one.subject) for one in kind.findings(before[0])} if after_problems else set()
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
    summary = ("move or turn one part, or move one join to two other holes (a perfboard's solder trail through one pad), on the project's breadboard or a perfboard, "
               "or put a part or join back in spark's place, through the one place check: run with --dry-run first, its next is "
               "the exact write (P1237)")
    details = """A part move needs --part, --pin and --hole, and --turn (default: the turn the part has now, after any
kept edit; --turn 0 turns it to 0). A join move needs --join, the one or two ends
the scene's join names (board D3 and TactileButton A), and --holes, its two holes, one in each group the join joins (on a breadboard a join is a jumper, and a group is a row): the rest is
routed round them. --clear --part or --clear --join puts one back in spark's place, and --clear alone every part and join of the
surface. On a perfboard a join is a solder trail: --join names its two ends and --through PAD the one pad it runs through (no --holes), and the rest is routed round it.
One point takes one edit: a second on the same point is join_not_in_plan. A move that adds a jumper with no way around the parts is refused with join_no_way: pick another hole. A move over a jumper that was already undrawn stands, and its tell and the strip say that the plan still holds the problem; its dry run has no fingerprint then (data.fingerprint is the held board's fingerprint hashed with the edit's values, and null over a finding of the plan after). Run with --dry-run first: it reads only, and its next is
the exact write, the same line with no --dry-run. The write is .spark/layout-edits.json, the layout record, with a history row that layout.py undo puts back; the next
build draws the sheet from it (a perfboard has no sheet: show-layout is all that draws it). After a write, its next is layout.py show
(the picture is current now) and then, on a breadboard, that build.

With --json, data holds scene (show-layout's, with the edit when it stands), edit, changed (each part and join whose
holes move, each join by its ends, and with --svg each join whose way differs; a join row says moved: holes or way), tell (a sentence for Claude, with a second that names the other parts that move and counts the other joins, or null when nothing stands), written, ways_compared (true with --svg), history (what layout.py undo and redo hold after this run: last, undo, redo) and preview (the facts and words the viewer marks the move with on the finished board, or null: it needs --svg and a move that stands). Without --svg a rerouted wire with the same holes is not listed. A move stands when the
place check keeps it, it adds no difference and it moves no other kept part or join; --clear always stands. --svg adds the picture to
data.scene (20 to 124 KB), drawn from the plan after the edit, or as it stands when the place check refuses the edit (an edit refused before any plan has no picture); spark's MCP server sets it on the preview tool, never a model. To see the layout, run
layout.py show."""
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder, built with check_spine.py --keep (default: here)"),
                 Argument(("--surface",), "surface", str, "the surface id (default: %s, the one a project has)"
                          % kind_for_module.DEFAULT_SURFACE, kind_for_module.DEFAULT_SURFACE, metavar="ID"),
                 Argument(("--part",), "part", str, "the part's id, as show-layout names it (TactileButton)", metavar="ID"),
                 Argument(("--pin",), "pin", str, "the part's pin that goes in --hole, as its record names it (K, A)", metavar="PIN"),
                 Argument(("--hole",), "hole", str, "the hole the pin goes in (50t.e on a breadboard, k20 on a perfboard)", metavar="HOLE"),
                 Argument(("--turn",), "turn", int, "the part's turn in degrees: 0, 90, 180 or 270 (default: the turn it has now)", choices=TURNS),
                 Argument(("--join",), "join", str, "the join's ends, one or two names as the scene's join has them (board D3 TactileButton A)",
                          nargs="+", metavar="END"),
                 Argument(("--holes",), "holes", str, "the two holes that --join is held in, one in each group it joins (20b.j 32t.c)",
                          nargs="+", metavar="HOLE"),
                 Argument(("--through",), "through", str, "a perfboard's join is a solder trail: the one pad --join runs through (k12), instead of --holes",
                          metavar="PAD"),
                 Argument(("--clear",), "clear", bool, "put --part or --join, or every part and join, back in spark's place"),
                 Argument(("--dry-run",), "dry_run", bool, "check the edit and write nothing; its next is the write"),
                 Argument(("--svg",), "svg", bool, "add the picture of the surface after the edit (of the plan as it stands, when the place check refuses the edit) to data.scene, with its view_box"),
                 SEEN_ARGUMENT,
                 *kind_for_module.setting_arguments(),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("scene", "edit", "changed", "tell", "written", "ways_compared", "preview", "history", "fingerprint")
    privacy_for = staticmethod(paths_privacy)

    def __init__(self, kind_for=None):
        self.kind_for = kind_for or kind_for_module.kind_for

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else (READS, WRITES)

    def run(self, *, outside, **values):
        edit = {key: values.get(key) for key in ("surface", "part", "pin", "hole", "turn", "clear", "join", "holes", "through")}
        edit["surface"] = edit["surface"] or kind_for_module.DEFAULT_SURFACE
        project, dry_run, clear = values.get("project", Path(".")), values.get("dry_run"), edit["clear"]
        view = View(edit["surface"], svg=bool(values.get("svg")))
        self._refuse_a_bad_mix(edit)
        if edit["through"]:
            edit["holes"] = [edit["through"]]  # the record keeps the pad as the join edit's one hole (P1552)
        asked = dict(edit)  # the values of the run as given: a dry run's fingerprint hashes them, and the write's --seen is checked the same way (P1662)
        subject = join_subject(edit["join"]) if edit["join"] else edit["part"]
        try:
            edits = read_edits(project)
            ref = kind_for_module.surface_of(edits, edit["surface"])
            chosen = kind_for_module.chosen_settings(values)
            kind = kind_for_module.kind_with(self.kind_for(ref.kind), chosen, edit["surface"])
            given = "through" if edit["through"] else "holes"
            if edit["join"] and not clear and given != kind.join_edit_argument:  # each kind takes one argument, a perfboard's trail --through
                wrong = words.THROUGH_ONE_PAD if given == "holes" else words.JOIN_HOLES_NOT_THROUGH
                raise SparkError("a join of %s takes --%s, not --%s", edit["surface"], kind.join_edit_argument, given, code=wrong, status=PROBLEMS, fix=wrong.fix)
            read = kind.read(project, ref)
            fingerprint = SceneFingerprint.of(project, kind, ref, view, chosen)  # after the read: a record changed since is not in what was planned
            previewed = SceneFingerprint.previewed(fingerprint, asked)
            if stale := refusal_if_stale(values.get("seen"), (fingerprint, previewed)):
                return stale
            before = plan_and_scene(kind, project, read, edits, view)
            if edit["turn"] is None:
                edit["turn"] = turn_now(before[1], edit)
            proposal = proposal_of(edits, kind, edit)
            after = plan_and_scene(kind, project, read, proposal, view)
        except SparkError as refused:
            return refused_result(refused)
        refusal = None if clear else self._refusal(kind, (project, read, edits), (edit, subject), (before, after))
        kept = proposal.with_history(edits.history.kept(edit["surface"], EditHistory.label_of(edit), edits.state_of(edit["surface"]),
                                                        proposal.state_of(edit["surface"])))  # P1485: a write pushes this row, the redo side dropped
        shown, remaining, late = self._preview_fingerprint(kind, (before, after), refusal, (fingerprint, previewed), values.get("seen"))
        if late:
            return late
        # a write answers with the fingerprint of the board it kept (asked after the save), which show-layout gives the same
        now = lambda: SceneFingerprint.after_write(project, kind, ref, (view, chosen), (kept.text(), kind.findings(after[0])))  # noqa: E731
        return self._answer(project, edit, (kept, before, after, (chosen, kind, view.svg, edits.history), (shown, now, remaining)), refusal, dry_run)

    def _refusal(self, kind, planned, edited, plans):
        """The Finding that says why the edit does not stand, or None: `why_not_standing`, and for an unknown hole a hole that the plan keeps (`_with_hole_that_stands`)."""
        (project, read, edits), (edit, subject), (before, after) = planned, edited, plans
        joins = {one.subject for one in edits.joins_of(edit["surface"])}
        refusal = named_refusal(why_not_standing(kind, subject, before, after, joins), edit)
        if refusal is not None and refusal.code == HOLE_UNKNOWN and not edit["join"]:
            refusal = self._with_hole_that_stands(kind, (project, read, edits), edit, before, refusal)
        return refusal

    @staticmethod
    def _preview_fingerprint(kind, plans, refusal, fingerprints, seen):
        """(the fingerprint a dry run shows, the findings that the plan after still holds, the stale refusal or None). One rule for every answer: no fingerprint over a
        finding of the scene it draws. A refusal draws the plan before; a dry run that stands, the plan after (a clear asks too: it may hold a finding it did not make, P1662),
        and its fingerprint is the preview's (the board held and this edit's values), never the held board's, so show-layout --seen cannot hide that board's finding.
        A write's `--seen` is the preview's only over a plan with no finding."""
        (before, after), (fingerprint, previewed) = plans, fingerprints
        remaining = kind.findings(after[0])
        shown = SceneFingerprint.unless_finding(fingerprint, kind.findings(before[0])) if refusal else SceneFingerprint.unless_finding(previewed, remaining)
        return shown, remaining, refusal is None and refusal_if_stale(seen, (fingerprint, shown))

    @staticmethod
    def _refuse_a_bad_mix(edit):
        """A SparkError (bad_argument, could-not-run) unless `edit` is one of the three forms: a part move (--part, --pin,
        --hole), a join move (--join of one or two ends, --holes) or --clear, alone or with --part or --join."""
        part_args = [edit[key] for key in ("part", "pin", "hole")]
        if edit["clear"]:
            if edit["pin"] or edit["hole"] or edit["holes"] or edit["through"]:
                raise SparkError("--clear takes no --pin, --hole, --holes or --through", code=BAD_ARGUMENT, fix=MIX_FIX)
            if edit["part"] and edit["join"]:
                raise SparkError("--clear takes --part or --join, not both", code=BAD_ARGUMENT, fix=MIX_FIX)
        elif edit["join"]:
            if any(part_args) or edit["turn"]:
                raise SparkError("a join move takes --join and --holes, no --part, --pin, --hole or --turn", code=BAD_ARGUMENT, fix=MIX_FIX)
            if bool(edit["holes"]) == bool(edit["through"]):
                raise SparkError("a join move needs --holes or --through, one of them", code=BAD_ARGUMENT, fix=MIX_FIX)
        elif edit["holes"] or edit["through"] or not all(part_args):
            raise SparkError("a move needs --part, --pin and --hole, or --join and --holes or --through", code=BAD_ARGUMENT, fix=MIX_FIX)
        if edit["join"] and len(edit["join"]) not in JOIN_ENDS:
            raise SparkError("--join takes one or two ends, not %d", len(edit["join"]), code=BAD_ARGUMENT, fix=MIX_FIX)

    @staticmethod
    def _with_hole_that_stands(kind, planned, edit, before, refusal):
        """`refusal` (hole_unknown) with a hole in its fix that the plan keeps for this edit: the holes that the kind gives
        (`holes_that_may_stand`, none for a kind with no search), each planned as the edit's, the first that stands. The refusal
        as it is when none stands."""
        project, read, edits = planned
        named = named_edit(edit)
        for name in kind.holes_that_may_stand(read, before[0], edit["hole"]):
            moved = dict(edit, hole=name)
            proposal = proposal_of(edits, kind, moved)
            after = plan_and_scene(kind, project, read, proposal, View(edit["surface"]))
            if why_not_standing(kind, edit["part"], before, after) is None:
                fix = words.HOLE_THAT_STANDS % (refusal.fix, name, edit["pin"])
                return refusal._replace(sentence=words.EDIT_REFUSED % named, fix=fix)  # keeps its on_page (the P1746 review)
        return refusal

    def _answer(self, project, edit, planned, refusal, dry_run):
        """The answer of a run. `planned` is the proposal, the two plans, (the settings, the kind, `svg`, whether the picture was asked for, and `held`, the history the file holds now, P1485) and (the fingerprint to show, and a function for the kept board's): only then are the ways of the joins compared, because each
        plan's scene is made once for the picture and the ways share it, while a way on its own costs 4 s more on walk-c6 (P1573)."""
        proposal, before, after, (chosen, kind, svg, held), (fingerprint, kept_fingerprint, remaining) = planned
        stands = refusal is None
        if stands and not dry_run:
            save(project, proposal)
        history = (held if dry_run or not stands else proposal.history).counts(edit["surface"])  # the file's, as this run leaves it
        if not stands:
            data = {"scene": before[1], "edit": edit, "changed": {"parts": [], "joins": []}, "tell": None, "written": False,
                    "ways_compared": False, "preview": None, "history": history, "fingerprint": fingerprint}
            return OperationResult(data, [refusal], headline=Headline(REFUSED_EDIT_HEADLINE, Headline.of_status(PROBLEMS),
                                                                      blocker=refusal.code))
        ways = (kind.join_ways(before[0]), kind.join_ways(after[0])) if svg else ({}, {})
        changed = changed_between(before[1], after[1], ways)
        tell = tell_of(edit, not dry_run, changed, kind.join_noun, remaining)
        data = {"scene": after[1], "edit": edit, "changed": changed, "tell": tell, "written": not dry_run, "ways_compared": svg,
                "preview": MovePreview(edit, not dry_run, kind.join_noun).of(before[1], after[1], changed, ways, SurfaceFacts(kind.pitch(after[0]), kind.obstacles(after[0]) if svg else (), kind.join_colors(after[0]) if svg else {})),  # None with no picture
                "history": history, "fingerprint": fingerprint if dry_run else kept_fingerprint()}  # a write changed what the fingerprint hashes: the kept board's
        if dry_run:
            step = NextStep(self.name, argv_of(project, edit, chosen), words.KEEP_WHY, (READS, WRITES), False)
            return OperationResult(data, [], next=[step], lines=[tell], headline=Headline(STANDS_HEADLINE, Headline.of_status(OK)))
        return written_result(project, kind, edit["surface"], chosen, (data, tell, WRITTEN_HEADLINE, words.SHOW_WHY))
# --- end MVP ---
