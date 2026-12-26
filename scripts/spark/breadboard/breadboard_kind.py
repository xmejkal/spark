"""
The breadboard's member of the layout library's `SurfaceKind` (P1237): it reads a project built with --keep, plans
its layout in the project folder as the next build does (`planned_layout.plan_in`, which keeps the person's moves in
Wokwi), and gives the scene through `BreadboardJsonScene`. `show-layout` reaches it through `layout.kind_for`.
"""

import re
from pathlib import Path

from spark.breadboard import drawing
from spark.breadboard import planned_layout, sheet
from spark.breadboard.breadboard_json_scene import BREADBOARD, BreadboardJsonScene
from spark.breadboard import wire_routing
from spark.breadboard.breadboard_codes import JOIN_NO_WAY, join_no_way_words
from spark.breadboard.spacing import BodyBox
from platform_base.core.codes import BAD_ARGUMENT
from spark.design import design_codes
from platform_base.core.errors import SparkError
from platform_base.core.outcomes import COULD_NOT_RUN, PROBLEMS
from platform_base.core.result import Finding
from spark.breadboard import sheet_reading
from spark.records.next_steps import build_step
from spark.layout.layout_codes import join_subject
from spark.layout.label_placer import LightBox
from spark.layout.surface_kind import Rebuild, Setting, SurfaceKind

# --- MVP ---
#: The name of the setting `breadboard-track-routing` as the flag `--track-routing` and `chosen` give it.
TRACK_ROUTING = "track-routing"
#: The setting `breadboard-track-routing` (P1559), for the flag's help: what it means, and the fix of a member that is none. The
#: sheet's files and the Wokwi diagram follow the default member only, so the flag changes show-layout's picture alone.
TRACK_ROUTING_MEANS = ("How a wire runs on the drawn board: one-pass never passes over a rail's hole, rail-crossing lets a "
                       "wire to a rail pass straight over the other rail's hole in its column, with fewer bends, and "
                       "bus-together is rail-crossing and also draws the signal wires between the same two parts side by side, "
                       "with power and ground out of their way. The sheet follows the default, so this flag changes "
                       "show-layout's picture for one run.")
TRACK_ROUTING_FIX = "give --track-routing one of: %s"
#: The stops of a plan that are the board's problems: it has no room. Any other stop is what spark could not draw.
PROBLEM_STOPS = (drawing.NO_HOLE_LEFT, drawing.ROW_FULL)
#: The fix of a plan that stopped on a code that holds none: the steps stand without a drawing.
PLAN_STOPPED_FIX = "wire from the steps in breadboard.md: spark draws no layout of this circuit"
#: The note of a kept edit (P1508): show-layout's picture reads the record, so it is current; the sheet's files wait for
#: the build. And what the status line of the write adds.
NOT_REBUILT = ("show-layout draws this edit already; the sheet's files (breadboard.md, breadboard.svg and the Wokwi "
               "diagram) are not rebuilt until the build runs")
REBUILD_HEADLINE = ", the next build draws the sheet"
#: The note of a kept sheet that is out of date (P1966), in the chat's words and the --web page's.
SHEET_STALE_CODE = "sheet_stale"
SHEET_STALE = "The wiring sheet is out of date. Build the board again."
SHEET_STALE_ON_PAGE = "The wiring sheet is out of date. Press Build the board."
BUILD_AGAIN_ON_PAGE = "Press Build the board."



#: A terminal hole's name (12t.e), and the most holes that the breadboard gives, nearest the named one first, to name a hole
#: that stands in the fix of a hole the sheet does not hold (P1507).
TERMINAL_HOLE, MOST_TRIES = re.compile(r"(\d+)[a-z]+\.[a-z]$"), 6


class NoWayJumpers:
    """Service: one Finding per jumper of a scene whose path is NO_WAY (P1513), naming the parts whose bodies lie across its way: the
    box that its two ends span, with half a pitch to spare (`spacing.BodyBox.meets`). One part across is enough here, where `LegsClear.walled`
    needs a body over both legs; none is named when the router gave up with no part across."""

    def __init__(self, scene):
        self.scene = scene

    def findings(self):
        margin = self.scene.layout.geometry.surface.pitch / 2
        found = []
        for one in self.scene.jumpers:
            if one.path.fallback != wire_routing.NO_WAY:
                continue
            xs, ys = [hole.x for hole in one.jumper.holes], [hole.y for hole in one.jumper.holes]
            way = BodyBox(min(xs), min(ys), max(xs), max(ys))
            ends = join_subject(one.jumper.ends)
            said, fix = join_no_way_words(one.jumper.step, ends, [part.part.id for part in self.scene.parts if part.body.meets(way, margin)])
            found.append(Finding.of(PROBLEMS, ends, JOIN_NO_WAY, said, fix))
        return found


class BreadboardSurfaceKind(SurfaceKind):
    """Strategy: the breadboard, as show-layout reads it (`SurfaceKind`). `json_scene` writes its scene."""

    name = BREADBOARD
    settings = (Setting(TRACK_ROUTING, planned_layout.TRACK_ROUTINGS, planned_layout.DEFAULT_TRACK_ROUTING,
                        TRACK_ROUTING_MEANS),)

    def __init__(self, json_scene=None):
        self.json_scene = json_scene or BreadboardJsonScene()

    def with_settings(self, chosen):
        """This kind with the track routing `chosen` names (`--track-routing`, for one run), its scene made by the maker of that
        member (`planned_layout.scene_maker_for`); this kind itself when it names none."""
        if TRACK_ROUTING not in chosen:
            return self
        member = chosen[TRACK_ROUTING]
        if member not in planned_layout.TRACK_ROUTINGS:
            raise SparkError("%s is no track routing", member, code=BAD_ARGUMENT,
                             fix=TRACK_ROUTING_FIX % ", ".join(planned_layout.TRACK_ROUTINGS))
        return BreadboardSurfaceKind(BreadboardJsonScene(maker=planned_layout.scene_maker_for(member)))

    def read(self, project, surface):
        try:
            return planned_layout.read_build(Path(project) / "requirements.json")
        except planned_layout.REFUSALS as stopped:
            raise planned_layout.refused(stopped) from stopped

    def before_power(self, read):
        return sheet.before_power_of(read).as_data()

    def input_files(self, surface):
        return planned_layout.PLAN_INPUTS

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

    def holes_that_may_stand(self, read, plan, asked):
        """The free terminal holes of the plan, nearest in column to the hole `asked`, at most MOST_TRIES (P1507)."""
        found_asked = TERMINAL_HOLE.match(asked)
        wanted = int(found_asked.group(1)) if found_asked else 0
        free = [(abs(int(found.group(1)) - wanted), hole["name"]) for hole in self.scene(read, plan, True, False)["holes"] or ()
                if hole["taken_by"] is None and (found := TERMINAL_HOLE.match(hole["name"]))]
        return [name for _, name in sorted(free)[:MOST_TRIES]]

    def join_ways(self, plan):
        """{step: the points of the jumper's path} of the scene this kind's maker makes of the plan, the one the picture draws
        (made once per plan, P1573); {} when the plan stopped."""
        return self.json_scene.ways(plan.layout)

    def join_colors(self, plan):
        """{step: the hex of the jumper's wire} as the picture draws it (the scene `join_ways` shares); {} when the plan stopped."""
        if not plan.layout:
            return {}
        hexes = self.json_scene.picture.palette.colors["wires"]
        return {one.jumper.step: hexes[one.color] for one in self.json_scene.made(plan.layout).jumpers}

    def obstacles(self, plan):
        """The bodies of the plan's parts, their captions, the pill of each wire and the board's own letters, numbers and rail signs, as the picture places them (the scene
        `join_ways` shares); none when the plan stopped (P1668)."""
        if not plan.layout:
            return []
        made = self.json_scene.made(plan.layout)
        return ([part.body for part in made.parts] + [part.caption.box() for part in made.parts] + [one.pill.box() for one in made.jumpers]
                + [LightBox(*box) for box in list(made.marks.obstacles(()).marks) + list(made.marks.sign_boxes()) + list(made.marks.number_boxes())])

    def pitch(self, plan):
        """The breadboard's own gap between two holes, None when the plan stopped."""
        return plan.layout.geometry.surface.pitch if plan.layout else None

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
        return ([Finding.of(PROBLEMS, differs.subject, differs.code, differs.why) for differs in plan.differs]
                + NoWayJumpers(self.json_scene.made(plan.layout)).findings())

    def refused_edits(self, plan):
        """{part: Finding} of each layout edit the plan did not keep (`kept_edits.edit_findings`)."""
        return dict(plan.edit_findings or {})

    def notes(self, plan):
        """One note per earlier move and per layout edit the plan could not keep as the person left it, with its code
        (C2)."""
        return [{"subject": named.subject, "code": named.code, "sentence": named.line} for named in plan.not_kept]

    def rebuild_notes(self, project):
        """The sheet's files are drawn by the next build, not by show-layout. With a kept sheet it is the sheet's own rule (`stale`): a note
        and the build while it differs, nothing when it is current. With none kept, the build is what draws it (NOT_REBUILT)."""
        if (Path(project) / sheet.SHEET).is_file():
            stale, _ = self.stale(project)
            return Rebuild(stale, REBUILD_HEADLINE if stale else "")
        return Rebuild([{"subject": "breadboard.md", "sentence": NOT_REBUILT}], REBUILD_HEADLINE)

    def build_again(self, refused, project):
        """A build that is not current (`design_codes.BUILD_AGAIN_CODES`) is mended by the build: its step, and the page's words."""
        return ([build_step(project)], BUILD_AGAIN_ON_PAGE) if refused.code in design_codes.BUILD_AGAIN_CODES else None

    def stale(self, project):
        if not sheet_reading.why_sheet_stale(project):
            return [], []
        return ([{"subject": sheet.SHEET, "code": SHEET_STALE_CODE, "sentence": SHEET_STALE, "sentence_on_page": SHEET_STALE_ON_PAGE}],
                [build_step(project)])

    def moves_not_kept(self, plan):
        """Each of its notes is a move or an edit that a rebuild did not keep."""
        return self.notes(plan)
# --- end MVP ---
