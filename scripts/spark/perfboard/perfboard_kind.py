"""
The perfboard's member of the layout library's `SurfaceKind` (P1500, P1359 S2): it reads the board's part record, then the
project's build, makes the surface, plans each part on its pads and each point's solder trails (`PerfboardPlanner`), checks the trails with the
same-pins check (`DrawnNets`) and gives the scene through the layout area's `JsonScene`. `layout.kind_for` holds it in `SURFACE_KINDS`, so `show-layout` and `edit-layout` reach it from
a surface id.
"""

import collections

from pathlib import Path

from spark.breadboard import drawing, drawing_match, part_pictures, picture_makers, planned_layout, sheet
from spark.breadboard.label_measure import PxLabelMeasure
from spark.breadboard.part_captions import PartCaption
from spark.breadboard.spacing import BodyBox
from spark.breadboard.pixels import round_px
from platform_base.core.codes import BAD_ARGUMENT
from platform_base.core.errors import SparkError
from platform_base.core.outcomes import COULD_NOT_RUN, PROBLEMS
from platform_base.core.result import Finding
from spark.layout.json_scene import JsonScene
from spark.layout.layout_codes import UNKNOWN_SURFACE, LayoutError
from spark.layout.layout_edits import EditKeepingJoinRouter, read_layout_edits, refused_findings
from spark.layout.joins import JUMPER
from spark.layout.label_placer import LightBox
from spark.layout.surface_kind import Setting, SurfaceKind
from spark.perfboard import perfboard_codes as words
from spark.perfboard.kept_trails import PerfboardJoinEditRules
from spark.perfboard.join_weights import DEFAULT_TRAIL_SPACING, TRAIL_SPACINGS
from spark.perfboard.part_labels import PartLabels, label_data
from spark.perfboard.part_links import PartLinks, link_data
from spark.perfboard.perfboard_planner import KeptEditsPlacementFor, PerfboardPlanner, lattice_router
from spark.perfboard.perfboard_steps import PerfboardSteps, name_numbers, resistor_values
from spark.perfboard.perfboard_surface import PerfboardSurfaceMaker
from spark.perfboard.svg_perfboard import COLORS, SvgPerfboardDiagram, colour_assumption
from spark.perfboard.tight_pads import TightPads
from spark.sourcing import part_records
from spark.sourcing.part_facts import PERFBOARD
from spark.sourcing.part_records import marks_of, marks_unverified

# --- MVP ---
#: Value: what `read` gives: the surface's `ref` (a SurfaceRef), its `board` (a PerfboardSurface) and the project's `build`
#: (`planned_layout.Read`).
BoardRead = collections.namedtuple("BoardRead", "ref board build")
#: Value: a perfboard's plan: the `read`, the part edits of the surface, the `layout` (a SceneLayout, None when the plan stopped),
#: what `stopped` it (a LayoutError, else None), the `geometry` the parts were laid on, `differs`, each end the trails join differently
#: from the points ([DrawingDiffersResult], P1501; () when none), `refused`, {part: NotHereResult} of each part edit it did not keep,
#: and `joins`, the join edits of the surface, each held through its pad or refused (P1552), none when the plan stopped.
PerfboardPlan = collections.namedtuple("PerfboardPlan", "read edits layout stopped geometry differs refused joins", defaults=((), {}, ()))
NAME = PERFBOARD
#: The name of the setting `perfboard-trail-spacing` as the flag `--trail-spacing` and `chosen` give it.
TRAIL_SPACING = "trail-spacing"


class PerfboardSurfaceKind(SurfaceKind):
    """Strategy: the perfboard, as show-layout reads it (`SurfaceKind`). `maker` makes its surface from the part record."""

    name = NAME
    join_edit_argument = "through"
    join_noun = "trail"  # a perfboard's join is a solder trail, not a jumper (P1593)
    settings = (Setting(TRAIL_SPACING, tuple(TRAIL_SPACINGS), DEFAULT_TRAIL_SPACING, words.TRAIL_SPACING_MEANS),)

    def __init__(self, maker=None, picture=None, planner=None, spacing=DEFAULT_TRAIL_SPACING):
        self.maker, self.spacing = maker or PerfboardSurfaceMaker(), spacing
        self.planner = planner or PerfboardPlanner()
        self.picture = picture or SvgPerfboardDiagram()
        self.labels = PartLabels(PxLabelMeasure)
        self.json_scene = JsonScene(lambda hole: [round_px(hole.x), round_px(hole.y)], spotlight=True, family=picture_makers.scene_family_of)

    @classmethod
    def accepts(cls, record):
        return record.get("kind") == cls.name

    def with_settings(self, chosen):
        """This kind with the trail spacing `chosen` names (`--trail-spacing`, for one run), its planner routing by a weighted
        search of that spacing (a planner given to this kind is replaced by it); this kind itself when it names none."""
        if TRAIL_SPACING not in chosen:
            return self
        spacing = chosen[TRAIL_SPACING]
        if spacing not in TRAIL_SPACINGS:
            raise SparkError("%s is no trail spacing", spacing, code=BAD_ARGUMENT, fix=words.SPACING_FIX % ", ".join(TRAIL_SPACINGS))
        return PerfboardSurfaceKind(self.maker, self.picture, PerfboardPlanner(lattice_router(spacing)), spacing)

    def read(self, project, surface):
        """The board of `surface`: its record loaded from the project's parts/, the shelf or the library, then the project's
        build. A surface with no record is unknown (UNKNOWN_SURFACE) and a record that cannot be loaded is a SparkError with
        its own code, so show-layout refuses it and never crashes. The record is read first, so a missing record is named
        before a project that is not built. A project not built with --keep is refused as the breadboard refuses it."""
        if surface.record is None:
            raise SparkError("the surface %s holds no perfboard record: add one", surface.id, code=UNKNOWN_SURFACE, fix=words.NO_BOARD_RECORD_FIX % surface.id)
        board = self.maker.make(part_records.load_or_refuse(surface.record, project))
        try:
            build = planned_layout.read_build(Path(project) / "requirements.json")
        except planned_layout.REFUSALS as stopped:
            raise planned_layout.refused(stopped) from stopped
        return BoardRead(surface, board, build)

    def before_power(self, read):
        return sheet.before_power_of(read.build).as_data()

    def input_files(self, surface):
        """The plan's files: the build and every layer of part and board records, which holds the board's own record too."""
        return planned_layout.PLAN_INPUTS

    def plan(self, project, read, edits=None):
        """Each part of the build on the pads, or what stopped it (a LayoutError: its code and subject)."""
        edits = read_layout_edits(project) if edits is None else edits
        kept, joins = edits.parts_of(read.ref.id), edits.joins_of(read.ref.id)
        placement_for = router = None
        try:
            geometry, catalog = planned_layout.load_part_inputs(read.build)
            points = read.build.steps.points
            placement_for = KeptEditsPlacementFor(kept, catalog)
            router = EditKeepingJoinRouter(self.planner.router, joins, PerfboardJoinEditRules(self.planner.router.search)) if joins else None
            layout = (PerfboardPlanner(router) if router else self.planner).plan(read.board, geometry, catalog, points, placement_for)
            differs = drawing_match.DrawnNets(layout.parts, layout.joins, geometry).differences(points, catalog)
        except LayoutError as stopped:
            return PerfboardPlan(read, kept, None, stopped, None, refused=self._refused(placement_for, router), joins=joins)
        return PerfboardPlan(read, kept, layout, None, geometry, tuple(differs), self._refused(placement_for, router), joins)

    @staticmethod
    def _refused(placement_for, router):
        """{subject: NotHereResult} of each part edit and join edit that the plan did not keep: a part id and a join subject never clash."""
        return {**(placement_for.refused if placement_for else {}), **(router.refused if router else {})}

    def scene(self, read, plan, all_holes, svg):
        surface = {"id": read.ref.id, "kind": read.ref.kind, "record": read.ref.record, "title": read.board.title}
        contacts = drawing_match.contacts_of(plan.layout.parts, plan.geometry) if plan.layout else ()
        links = PartLinks(contacts, plan.layout.joins).found() if plan.layout else ()
        steps = PerfboardSteps(read.board, plan.layout, contacts, resistor_values(read.build.steps.points), links)
        data = self.json_scene.render(surface, plan.layout, steps, steps.put_in(), all_holes)
        for link in links:  # P1540: the part that a trail's link runs through says it; the layout area knows no link
            next(one for one in data["parts"] if one["id"] == link.part).setdefault("links", []).append(link_data(link))
        if svg:
            parts = [(part, plan.geometry.part(part.type), planned_layout.PART_PICTURES.picture(part)) for part in plan.layout.parts] if plan.layout else []
            for part, _, picture in parts:
                next(one for one in data["parts"] if one["id"] == part.id)["picture"] = part_pictures.picture_key(picture)
            joins = plan.layout.joins if plan.layout else ()
            labels = self._labels(plan)
            for part_id, label in labels.items():  # P1537: the label's words and place are the scene's, so the App draws no sentence of its own
                next(one for one in data["parts"] if one["id"] == part_id)["label"] = label_data(label)
            data["view_box"], data["svg"] = list(self.picture.view_box(read.board)), self.picture.text(read.board, parts, joins, links, labels)
            data["undrawn"] = None  # P1717: a perfboard's trail that finds no way is its own finding; no line under its picture
            data["picture_note"] = None  # P2037: the 3D view's, and that is a breadboard's
            data["body_notes"] = None  # P2037: the 3D bodies are the breadboard's; a perfboard part has no `body`
            data["flat_note"] = None  # P2037: nor a model that is not shown
        return data

    def _labels(self, plan):
        """{part id: PartLabel} of the plan's parts, on the front face among its trails and jumpers; {} when the plan stopped."""
        if not plan.layout:
            return {}
        return self.labels.place(plan.read.board, [(part, plan.geometry.part(part.type)) for part in plan.layout.parts], plan.layout.joins)

    def obstacles(self, plan):
        """The true bodies of the parts, the pills of their labels and the board's letters, numbers and signs of both faces, as Boxes in the picture's units: what a preview's tag
        keeps clear of (P1668)."""
        if not plan.layout:
            return []
        return ([BodyBox.of(part, plan.geometry.part(part.type)) for part in plan.layout.parts] + [label.pill for label in self._labels(plan).values()]
                + [LightBox(*box) for box in self.picture.mark_boxes(plan.read.board)])

    def join_ways(self, plan):
        """{step: the points of that join's holes} on the back face, where a trail is soldered and dragged (P1636) and the picture draws it
        mirrored (P1642); {} when the plan stopped. A trail's way is its holes, so `changed_between` finds a change of the holes first."""
        back = self.picture.faces(plan.read.board)[1]
        return {join.step: [[back.x(hole.x), round_px(hole.y)] for hole in join.holes] for join in plan.layout.joins} if plan.layout else {}

    def join_colors(self, plan):
        """{step: the hex of the jumper} of each jumper join of the plan, as the front face draws it (`svg_perfboard.COLORS`); a trail has none, the App draws it by its kind (P1697)."""
        return {join.step: COLORS["jumper"] for join in plan.layout.joins if join.kind == JUMPER} if plan.layout else {}

    def pitch(self, plan):
        """The perfboard's own gap between two holes."""
        return plan.read.board.pitch

    def findings(self, plan):
        """A plan that stopped: a problem when a part has no place (the board has no room), else could-not-run. Else one problem
        for each end the trails and jumpers join differently from the points, each with its own code. A connection with no way is a
        jumper, so no end is left apart (P1502)."""
        if not plan.stopped:
            return [Finding.of(PROBLEMS, found.subject, found.code, found.why) for found in plan.differs]
        stopped = plan.stopped
        fix = words.PLAN_STOPPED_FIX
        if stopped.code == drawing.NO_DRAWING_FACT and stopped.record:
            fix = drawing.NO_DRAWING_FACT.fix % stopped.record
        elif stopped.code == words.PART_DOES_NOT_FIT:
            kept = [edit.part for edit in plan.edits if edit.part not in plan.refused]
            fix = words.PART_DOES_NOT_FIT.fix + (words.PUT_KEPT_BACK % ", ".join(kept) if kept else "")
        severity = PROBLEMS if stopped.code == words.PART_DOES_NOT_FIT else COULD_NOT_RUN
        return [Finding.of(severity, stopped.subject, stopped.code, str(stopped), fix)]

    def refused_edits(self, plan):
        """{subject: Finding} of each part edit and join edit of the surface that the plan did not keep, by its Code and fix. A plan that
        stopped never ran its router, so a join edit has none then: the stop is the answer (P1552)."""
        return refused_findings(plan.edits + plan.joins, plan.refused)

    def notes(self, plan):
        """`tight_pads`, when the trails leave a tight pad: how many, and the steps whose words name them; and `trail_spacing`,
        when a strict spacing leaves a connection to a jumper: how many, and how long the trails are (P1523); and one note for each
        part edit that the plan did not keep, with its code and sentence, as the breadboard names its edits not kept."""
        refused = [{"subject": found.subject, "code": found.code, "sentence": found.sentence} for found in self.refused_edits(plan).values()]
        if not plan.layout:
            return refused
        return self._tight_note(plan) + self._strict_note(plan) + refused

    @staticmethod
    def _tight_note(plan):
        tight = TightPads(plan.layout.joins)
        if not tight.count:
            return []
        kind, listed = name_numbers(tight.steps_of([join.step for join in plan.layout.joins]))
        noun = words.PAD_WORD if tight.count == 1 else words.PADS_WORD
        return [{"subject": plan.read.ref.id, "code": words.TIGHT_PADS_CODE, "sentence": words.TIGHT_PADS_NOTE % (tight.count, noun, kind, listed)}]

    def _strict_note(self, plan):
        """What strict spacing took, from its own plan only: the connections it left to a jumper and the length of its trails."""
        joins = plan.layout.joins
        wires = sum(1 for join in joins if join.kind == JUMPER)
        if not (TRAIL_SPACINGS[self.spacing].keeps_apart and wires):
            return []
        noun = words.CONNECTION_WORD if wires == 1 else words.CONNECTIONS_WORD
        length = sum(len(join.holes) - 1 for join in joins if join.kind != JUMPER)
        return [{"subject": plan.read.ref.id, "code": words.TRAIL_SPACING_CODE, "sentence": words.STRICT_NOTE % (wires, noun, length)}]

    def assumptions(self, plan):
        """The area's fixed assumptions, and one more when the board is drawn in the default look (`colour_assumption`)."""
        more = colour_assumption(plan.read.board.board_colour)
        return list(words.ASSUMPTIONS) + ([more] if more else []) + self._mark_assumptions(plan)

    @staticmethod
    def _mark_assumptions(plan):
        """One line for each mark of a placed part that its record does not call verified (P1538)."""
        return [words.MARK_UNCHECKED % (said, PartCaption.words(part)[0], pin)
                for part in (plan.layout.parts if plan.layout else ()) if marks_unverified(part.record)
                for pin, said in marks_of(part.record).items() if pin in {part.name_of(one) for one in part.holes}]
# --- end MVP ---
