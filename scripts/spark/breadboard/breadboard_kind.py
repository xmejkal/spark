"""
The breadboard's member of the layout library's `SurfaceKind` (P1237): it reads a project built with --keep, plans
its layout in the project folder as the next build does (`planned_layout.plan_in`, which keeps the person's moves in
Wokwi), and gives the scene through `BreadboardJsonScene`. `show-layout` reaches it through `layout.kind_for`.
"""

from pathlib import Path

from spark.breadboard import drawing
from spark.breadboard import planned_layout
from spark.breadboard.breadboard_json_scene import BREADBOARD, BreadboardJsonScene
from spark.core.outcomes import COULD_NOT_RUN, PROBLEMS
from spark.core.result import Finding
from spark.layout.surface_kind import Rebuild, SurfaceKind

# --- MVP ---
#: The stops of a plan that are the board's problems: it has no room. Any other stop is what spark could not draw.
PROBLEM_STOPS = (drawing.NO_HOLE_LEFT, drawing.ROW_FULL)
#: The fix of a plan that stopped on a code that holds none: the steps stand without a drawing.
PLAN_STOPPED_FIX = "wire from the steps in breadboard.md: spark draws no layout of this circuit"
#: The note of a kept edit (P1508): show-layout's picture reads the record, so it is current; the sheet's files wait for
#: the build. And what the status line of the write adds.
NOT_REBUILT = ("show-layout draws this edit already; the sheet's files (breadboard.md, breadboard.svg and the Wokwi "
               "diagram) are not rebuilt until the build runs")
REBUILD_HEADLINE = ", the next build draws the sheet"



class BreadboardSurfaceKind(SurfaceKind):
    """Strategy: the breadboard, as show-layout reads it (`SurfaceKind`). `json_scene` writes its scene."""

    name = BREADBOARD

    def __init__(self, json_scene=None):
        self.json_scene = json_scene or BreadboardJsonScene()

    def read(self, project, surface):
        try:
            return planned_layout.read_build(Path(project) / "requirements.json")
        except planned_layout.REFUSALS as stopped:
            raise planned_layout.refused(stopped) from stopped

    def plan(self, project, read, edits=None):
        try:
            return planned_layout.plan_in(read, project, edits).planned
        except planned_layout.REFUSALS as stopped:
            found = planned_layout.refused(stopped)
            if found is stopped:
                raise
            raise found from stopped

    def scene(self, read, plan, all_holes, svg):
        return self.json_scene.render(plan.layout, read.steps, all_holes, svg)

    def findings(self, plan):
        """A plan that stopped: a problem when the board has no room, else could-not-run. Else one problem per end the
        layout joins differently from the points, with its Code."""
        if plan.stopped:
            stopped = plan.stopped
            severity = PROBLEMS if stopped.code in PROBLEM_STOPS else COULD_NOT_RUN
            fix = PLAN_STOPPED_FIX
            if stopped.code == drawing.NO_DRAWING_FACT and stopped.record:
                fix = drawing.NO_DRAWING_FACT.fix % stopped.record
            return [Finding.of(severity, stopped.subject, stopped.code, str(stopped), fix)]
        return [Finding.of(PROBLEMS, differs.subject, differs.code, differs.why) for differs in plan.differs]

    def refused_edits(self, plan):
        """{part: Finding} of each layout edit the plan did not keep (`kept_edits.edit_findings`)."""
        return dict(plan.edit_findings or {})

    def notes(self, plan):
        """One note per earlier move and per layout edit the plan could not keep as the person left it, with its code
        (C2)."""
        return [{"subject": named.subject, "code": named.code, "sentence": named.line} for named in plan.not_kept]

    def rebuild_notes(self):
        """The sheet's files are drawn by the next build, not by show-layout."""
        return Rebuild([{"subject": "breadboard.md", "sentence": NOT_REBUILT}], REBUILD_HEADLINE)

    def moves_not_kept(self, plan):
        """Each of its notes is a move or an edit that a rebuild did not keep."""
        return self.notes(plan)
# --- end MVP ---
