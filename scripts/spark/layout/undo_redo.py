"""
`undo-layout-edit` and `redo-layout-edit` (P1485): step one kept layout edit back, or forward again, through the history that
`edit-layout` keeps in `.spark/layout-edits.json` (`edit_history.EditHistory`). The one mixin holds the run and the two
Operations differ only by the direction: which side of the history gives the row, and their words. The row's state goes back
into the record, planned with and without it as edit-layout plans (`show_layout.plan_and_scene`), and it is written only when
every part and join edit it brings back still places: a plan that changed since the edit refuses it with the place check's
finding, and the history is unchanged. `--dry-run` reads only. `layout.py undo` and `layout.py redo` are their CLI.

    UndoLayoutEdit().run(project, surface, dry_run)  ->  data: scene, edit, changed, tell, written, history
    RedoLayoutEdit().run(...)                         the same, the other way
"""

from pathlib import Path

from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation
from spark.core.outcomes import OK, PROBLEMS
from spark.core.result import Finding, Headline, NextStep, OperationResult
from spark.core.text_guards import printable
from spark.flow.offer_steps import build_step, whole
from spark.layout import kind_for as kind_for_module
from spark.layout import layout_codes as words
from spark.layout import show_layout
from spark.layout.edit_history import EditHistory
from spark.layout.edit_layout import changed_between, save, why_not_standing
from spark.layout.show_layout import REFUSED_HEADLINE, View, plan_and_scene, read_edits
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
#: The keys of edit-layout's `edit`, which `data.edit` of both Operations has too, for the edit that was undone or redone.
EDIT_KEYS = ("surface", "part", "pin", "hole", "turn", "clear", "join", "holes")
EMPTY_CHANGED = {"parts": [], "joins": []}


def edit_of(surface, label):
    """edit-layout's `edit` of a history `label`: the keys it names, the others None, `turn` 0 and `clear` false."""
    return dict({key: None for key in EDIT_KEYS}, surface=surface, turn=0, clear=False) | label


def restored_not_standing(kind, edits, restored, surface, before, after):
    """The Finding that says why `restored` (the record with a history row's state back) does not stand, else None: for each part
    or join edit it brings back, the check of edit-layout's `why_not_standing` with that edit's subject, so a --clear that is undone
    is refused by the first edit that no longer places; the plan's own change when none is new."""
    held = set(edits.parts_of(surface)) | set(edits.joins_of(surface))
    brought = [one.subject for one in restored.parts_of(surface) + restored.joins_of(surface) if one not in held]
    joins = {one.subject for one in restored.joins_of(surface)}
    return next((found for found in (why_not_standing(kind, subject, before, after, joins) for subject in brought or [surface]) if found), None)


class StepEditHistory:
    """
    Mixin of the two Operations, which have it first (it is no Operation itself, so the catalogue lists the two and no base): move one row of the layout record's history for a surface, to its state or back, through the one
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
        return (READS,) if values.get("dry_run") else (READS, WRITES)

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
            before = plan_and_scene(kind, project, read, edits, view)
            after = plan_and_scene(kind, project, read, restored, view)
        except SparkError as refused:
            found = Finding.of(refused.status, None, refused.code, str(refused), refused.fix)
            return OperationResult(None, [found], headline=Headline(REFUSED_HEADLINE, Headline.of_status(refused.status)))
        edit = edit_of(surface, row["label"])
        refusal = restored_not_standing(kind, edits, restored, surface, before, after)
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
            step = NextStep(self.name, ["--project", str(whole(project)), "--surface", surface] + kind_for_module.setting_flags(chosen),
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
