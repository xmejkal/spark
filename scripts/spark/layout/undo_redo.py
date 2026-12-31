"""
`undo-layout-edit` and `redo-layout-edit` (P1485): step one kept layout edit back, or forward again, through the history that
`edit-layout` keeps in `.spark/layout-edits.json` (`layout_edits.EditHistory`). The two Operations differ only by their direction
and their words, so one Service holds the run. The row's state goes back into the record, planned with and without it as
edit-layout plans (`show_layout.plan_and_scene`), and it is written only when every part and join edit it brings back still
places: a plan that changed since the edit refuses it with the place check's finding, and the history is unchanged. `--dry-run`
reads only. `--seen` is the fingerprint of the layout the caller holds (P1629): when what the layout is drawn from changed since, nothing is stepped
(scene_changed), so an App's Undo never takes back an edit that the person did not see. `layout.py undo` and `layout.py redo` are their CLI.

    UndoLayoutEdit().run(project, surface, dry_run)  ->  data: scene, edit, changed, tell, written, history, preview, fingerprint
    RedoLayoutEdit().run(...)                         the same, the other way
"""

from pathlib import Path

from platform_base.core.errors import SparkError
from platform_base.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation
from platform_base.core.outcomes import OK, PROBLEMS
from platform_base.core.result import Finding, Headline, NextStep, OperationResult
from platform_base.core.text_guards import printable
from spark.records.next_steps import whole
from spark.layout import kind_for as kind_for_module
from spark.layout import layout_codes as words
from spark.layout.edit_layout import changed_between, refused_result, save, still_holds, why_not_standing, written_result
from spark.layout.layout_edits import EditHistory
from spark.layout.move_preview import HistoryStepPreview, SurfaceFacts
from spark.layout.scene_fingerprint import SceneFingerprint
from spark.layout.show_layout import View, plan_and_scene, read_edits
from spark.records.answer_operation import ANSWER_ARGUMENTS
from spark.records.check_record import stale_refusal
from spark.records import spark_store

# --- MVP ---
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


class HistoryStepService:
    """
    Service: the one run of undo-layout-edit and redo-layout-edit, which each name themselves, their `direction` (a method of
    `EditHistory`: "undone" or "redone"), their words and their `kind_for`. It is no Operation, so the catalogue lists the two only.
    """

    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder, built with check_spine.py --keep (default: here)"),
                 Argument(("--surface",), "surface", str, "the surface id (default: %s, the one a project has)"
                          % kind_for_module.DEFAULT_SURFACE, kind_for_module.DEFAULT_SURFACE, metavar="ID"),
                 Argument(("--dry-run",), "dry_run", bool, "check the step and write nothing; its next is the write"),
                 Argument(("--svg",), "svg", bool, "add the picture of the surface after the step (of the plan as it stands, when the place check refuses it) to data.scene, with its view_box"),
                 ANSWER_ARGUMENTS["seen"],
                 *kind_for_module.setting_arguments(),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("scene", "edit", "changed", "tell", "written", "history", "preview", "fingerprint")
    privacy_for = staticmethod(spark_store.privacy_for)
    #: What each of the two says: the history's method, the code for no row, the tells (a dry run's, then a write's), the why of a dry
    #: run's next step, the headlines, the strip (its word, and a function from the label to its sentence) and the finding of a stale `--seen`
    #: (its sentence and the status line).
    direction = nothing_code = tells = why = headlines = strip = stale = None

    def __init__(self, kind_for=None):
        self.kind_for = kind_for or kind_for_module.kind_for

    def effects_of(self, values):
        return (READS,) if values.get("dry_run") else self.effects

    def run(self, *, outside, **values):
        project, surface, dry_run = values.get("project", Path(".")), values.get("surface") or kind_for_module.DEFAULT_SURFACE, values.get("dry_run")
        view = View(surface, svg=bool(values.get("svg")))
        try:
            edits = read_edits(project)
            ref = kind_for_module.surface_of(edits, surface)
            chosen = kind_for_module.chosen_settings(values)
            kind = kind_for_module.kind_with(self.kind_for(ref.kind), chosen, surface)
            read = kind.read(project, ref)
            fingerprint = SceneFingerprint.of(project, kind, ref, view, chosen)  # after the read, as edit-layout: a file changed since is not in what was planned
            previewed = SceneFingerprint.previewed(fingerprint, self.name)  # a dry run's: of the board held and this step (P1662)
            if stale := stale_refusal(values.get("seen"), (fingerprint, previewed), words.SCENE_CHANGED, (self.stale[1], self.stale[0], words.HISTORY_CHANGED_FIX)):
                return stale  # before the history is looked at: a stale view is told it is stale, not that there is nothing
            moved = getattr(edits.history, self.direction)(surface, edits.state_of(surface))
            if moved is None:
                return self._nothing(edits, surface)
            row, history = moved
            restored = edits.with_state(surface, kind.name, row["state"]).with_history(history)
            before, after = (plan_and_scene(kind, project, read, one, view) for one in (edits, restored))
        except SparkError as refused:
            return refused_result(refused)
        edit = edit_of(surface, row["label"])
        refusal = restored_not_standing(kind, edits, restored, surface, (before, after))
        if refusal is not None:
            return self._refused(refusal, edit, before[1], edits.history.counts(surface))
        previewed = SceneFingerprint.unless_finding(previewed, remaining := kind.findings(after[0]))  # a preview's is taken only over a plan with no finding
        if late := stale_refusal(values.get("seen"), (fingerprint, previewed), words.SCENE_CHANGED, (self.stale[1], self.stale[0], words.HISTORY_CHANGED_FIX)):
            return late
        if not dry_run:
            save(project, restored)
        tell, (changed, preview) = printable(self.tells[not dry_run] % (surface, EditHistory.words_of(row["label"])) + still_holds(remaining)), self._marks(kind, (before, after), (edit, row), (view, dry_run))
        shown = (previewed if dry_run  # a write: the kept board's, by the text just saved
                 else SceneFingerprint.after_write(project, kind, ref, (view, chosen), (restored.text(), remaining)))
        data = {"scene": after[1], "edit": edit, "changed": changed, "tell": tell, "written": not dry_run,
                "history": (edits if dry_run else restored).history.counts(surface), "preview": preview, "fingerprint": shown}
        if not dry_run:
            return written_result(project, kind, surface, chosen, (data, tell, self.headlines["written"], words.UNDO_SHOW_WHY))
        argv = ["--project", str(whole(project)), "--surface", surface] + kind_for_module.setting_flags(chosen)
        return OperationResult(data, [], next=[NextStep(type(self).name, argv, self.why, (READS, WRITES), False)], lines=[tell],
                               headline=Headline(self.headlines["stands"], Headline.of_status(OK)))

    def _marks(self, kind, plans, step, shown):
        """(`changed`, the preview) of the step: the rows that differ between the two plans, and the strip and marks of a written one (None on a dry run)."""
        (before, after), (edit, row), (view, dry_run) = plans, step, shown
        ways = (kind.join_ways(before[0]), kind.join_ways(after[0])) if view.svg else ({}, {})
        changed = changed_between(before[1], after[1], ways)
        facts = SurfaceFacts(kind.pitch(after[0]), kind.obstacles(after[0]) if view.svg else (), kind.join_colors(after[0]) if view.svg else {})
        preview = None if dry_run else HistoryStepPreview(edit, self.strip, self.sentence_of(row["label"]), kind.join_noun).of(before[1], after[1], changed, ways, facts)
        return changed, preview

    def _refused(self, refusal, edit, scene, history):
        """The answer when the place check refuses the restored layout: its finding, the scene before, nothing written and no fingerprint."""
        data = {"scene": scene, "edit": edit, "changed": EMPTY_CHANGED, "tell": None, "written": False, "history": history, "preview": None, "fingerprint": None}
        return OperationResult(data, [refusal], headline=Headline(self.headlines["refused"], Headline.of_status(PROBLEMS), blocker=refusal.code))

    def _nothing(self, edits, surface):
        """The answer when the history has no row: a problem with nothing written, and the history block, so a button can grey out."""
        fix = self.nothing_code.fix % {"surface": surface}
        found = Finding.of(PROBLEMS, surface, self.nothing_code, self.nothing_code.meaning, fix)
        data = {"scene": None, "edit": None, "changed": EMPTY_CHANGED, "tell": None, "written": False, "history": edits.history.counts(surface),
                "preview": None, "fingerprint": None}
        return OperationResult(data, [found], headline=Headline(self.headlines["nothing"], Headline.of_status(PROBLEMS), blocker=self.nothing_code))


class UndoLayoutEdit(HistoryStepService, Operation):
    """Operation: put the surface back as it was before its newest kept edit."""

    name = "undo-layout-edit"
    serves = ("story-move-parts-on-the-board",)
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
changed (each part and join whose holes move, as edit-layout's), tell (one sentence for Claude, or null when nothing stands; it also says each problem that the plan after the step still holds, as edit-layout's), written,
history (last: the words of the newest kept edit that can still be undone, or null; redo_last: the words of the edit a redo brings back, or null;
undo and redo: how many edits each holds), preview (with --svg, after a write: the words and marks the viewer draws, as edit-layout's, or null) and
fingerprint (the sha256 of what the layout is drawn from, as show-layout's: of the layout now on a dry run, of the layout the write kept after one;
null over a finding or an answer with no plan). --seen FINGERPRINT (an earlier run's, with the same flags) refuses with scene_changed, and steps
nothing, when that has changed since. --svg adds the picture to data.scene."""
    nothing_code = words.NOTHING_TO_UNDO
    direction = "undone"
    tells = (words.UNDO_TELL, words.UNDONE_TELL)
    why = words.UNDO_WHY
    headlines = {"stands": words.UNDO_STANDS_HEADLINE, "written": words.UNDONE_HEADLINE, "nothing": words.NOTHING_UNDO_HEADLINE,
                 "refused": words.REFUSED_UNDO_HEADLINE}
    strip = words.UNDONE_STRIP
    stale = (words.UNDO_CHANGED, words.UNDO_CHANGED_HEADLINE)

    @staticmethod
    def sentence_of(label):
        """The strip's sentence: the part and pin, or the join, or the layout, that is back where it was before."""
        if label.get("part") and label.get("pin"):
            return printable(words.UNDONE_PART % (label["part"], label["pin"]))
        if label.get("join"):
            return printable(words.UNDONE_JOIN % words.join_subject(label["join"]))
        return words.UNDONE_ALL



class RedoLayoutEdit(HistoryStepService, Operation):
    """Operation: put an undone edit of the surface forward again."""

    name = "redo-layout-edit"
    serves = ("story-move-parts-on-the-board",)
    summary = ("redo the newest undone layout edit of a surface: put the part or join where the undone edit had it, through the one place "
               "check; run with --dry-run first, its next is the exact write (P1485)")
    details = """Redoes the edit that layout.py undo undid last on --surface, in the order it was undone. A new kept edit drops what was undone,
so there is nothing to redo after one. The restored layout is planned as edit-layout plans, and it is refused with the place check's finding when
a part or join it brings back no longer places; nothing is written then and the history stays. With nothing to redo it is a problem,
nothing_to_redo, and writes nothing. Run with --dry-run first: it reads only, and its next is the exact write. After a write, its next is layout.py show.

With --json, data holds the same keys as undo-layout-edit's: scene, edit (the edit that was redone), changed, tell, written, history, preview and fingerprint,
and --seen guards it the same way."""
    nothing_code = words.NOTHING_TO_REDO
    direction = "redone"
    tells = (words.REDO_TELL, words.REDONE_TELL)
    why = words.REDO_WHY
    headlines = {"stands": words.REDO_STANDS_HEADLINE, "written": words.REDONE_HEADLINE, "nothing": words.NOTHING_REDO_HEADLINE,
                 "refused": words.REFUSED_REDO_HEADLINE}
    strip = words.REDONE_STRIP
    stale = (words.REDO_CHANGED, words.REDO_CHANGED_HEADLINE)

    @staticmethod
    def sentence_of(label):
        return words.REDONE_SENTENCE
# --- end MVP ---
