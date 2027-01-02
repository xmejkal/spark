"""
The planned layout of one build (P1237, moved from `sheet.py`): the read of the build, the plan of its layout and the
one scene maker and drawings of it. `plan_in(read, folder, edits)` reads the earlier `breadboard.json` and wiring record in
`folder`, keeps the layout record's part edits (P1237 L3) and join edits (L4, `kept_edits`) and plans as the next build does, so the sheet (`sheet.write`) and `show-layout` (the breadboard's
`SurfaceKind`) plan in one way. Its refusals carry a code of `breadboard_codes`, or of `design_codes` for a build it
cannot read (`built_circuit.NotBuiltError`); any SparkError raised under the sheet is one (a layout record, P1237 L3; a point that joins ground and power, P1610, or two power rails, P1897). `sheet.py` keeps the old names as the same objects.
"""

import collections
import copy
import json
from pathlib import Path

from platform_base.core.errors import SparkError
from platform_base.core.outcomes import COULD_NOT_RUN
from spark.design import built_circuit
from spark.design import loader
from spark.layout import layout_edits, surface_record
from spark.records import store
from spark.sourcing import breadboard_relief, part_facts, part_records
from spark.breadboard import bench_changes
from spark.breadboard import breadboard_codes
from spark.breadboard import breadboard_scene
from spark.breadboard import drawing
from spark.breadboard import drawing_catalog
from spark.breadboard import drawing_match
from spark.breadboard import kept_edits
from spark.breadboard import kept_moves
from spark.breadboard import part_shape
from spark.breadboard import picture_makers
from spark.breadboard import short_wires
from spark.breadboard import svg_diagram
from spark.breadboard import wire_routing
from spark.breadboard import wiring_steps
from spark.breadboard import wokwi_diagram

#: The one palette of jumper colors, by what each carries: the scene picks each jumper's color with it, once, and the
#: sheet's color line, the record and both drawings say the scene's words.
JUMPER_COLORS = wiring_steps.JumperColors()
#: The part pictures of a build, the one object that every surface draws its parts from (P1359 S2): the maker chain of
#: `picture_makers.BUILD_MAKERS`, and `NoPicture` for a part none of them draws.
PART_PICTURES = picture_makers.MadePartPictures(
    picture_makers.PictureMakerChain(picture_makers.MAKERS[name]() for name in picture_makers.BUILD_MAKERS))
#: The members of the setting `breadboard-track-routing` (P1559, P1587), the flag `--track-routing`: how the track router runs a
#: wire. `one-pass` never passes over a rail's hole; `rail-crossing` lets a wire to a rail pass straight over the other rail's
#: hole in its column; `bus-together` is rail-crossing, and a bus (the signal wires between the same two parts) runs side by side
#: while power and ground keep out of its box. The default is `rail-crossing` (the PO, 2026-12-03); `one-pass` stays as the way
#: back. The sheet follows the default, and the flag changes show-layout's picture for one run.
ONE_PASS, RAIL_CROSSING, BUS_TOGETHER = "one-pass", "rail-crossing", "bus-together"
#: Each member's router, the Strategy: the member is the setting's value, and the router holds its facts (the rail crossing,
#: the weights, the bus finder). A new member is one more entry.
TRACK_ROUTER_OF = {
    ONE_PASS: wire_routing.TrackJumperRouter(),
    RAIL_CROSSING: wire_routing.TrackJumperRouter(rail_crossing=True),
    BUS_TOGETHER: wire_routing.TrackJumperRouter(rail_crossing=True, weights=wire_routing.BUS_TOGETHER_WEIGHTS,
                                                 buses=wire_routing.SamePartsBusFinder()),
}
TRACK_ROUTINGS = tuple(TRACK_ROUTER_OF)
DEFAULT_TRACK_ROUTING = RAIL_CROSSING


def scene_maker_for(track_routing):
    """The one maker of the scene for a member of `breadboard-track-routing`: the sheet's `SCENE_MAKER` is the default's, and
    show-layout's kind makes the other the same way, so no two builds of a maker differ."""
    return breadboard_scene.BreadboardSceneMaker(JUMPER_COLORS, router=TRACK_ROUTER_OF[track_routing], pictures=PART_PICTURES)


#: What makes the scene of the planned layout, once, before any drawing (P969): the colors above, the track router and
#: the build's part pictures. Another router is another maker here, and no renderer changes.
SCENE_MAKER = scene_maker_for(DEFAULT_TRACK_ROUTING)
#: The drawings written beside the sheet, in order: each a renderer of the one scene of the planned layout (P270,
#: P969). A new drawing is a new entry here, and nothing else changes.
DRAWING_RENDERERS = (wokwi_diagram.WokwiBreadboardDiagram(), svg_diagram.SvgBreadboardDiagram())
#: The drawing a person edits in Wokwi, whose moves a rebuild keeps (P273).
EDITABLE_DRAWING = next(renderer for renderer in DRAWING_RENDERERS
                        if isinstance(renderer, wokwi_diagram.WokwiBreadboardDiagram))

#: What a plan reads, as names the scene's `fingerprint` hashes (P1579; a folder by its files, a root's by `<root>:`): the requirements, the build,
#: the Wokwi diagram whose moves the plan keeps, the wiring record, and every layer of part and board records the design loader reads (the
#: project's own, the store's shelf with its boards, spark's library), and the three files of spark's data/ that the scene reads (the
#: families' sizes, the breadboards, the Wokwi geometry, P1893). Written by hand from what the loader reads (a raised row).
PLAN_INPUTS = (
    "requirements.json",
    built_circuit.CIRCUIT.as_posix(),
    built_circuit.BUILT_FROM.as_posix(),
    EDITABLE_DRAWING.FILE_NAME,
    bench_changes.WiringLog.FILE_NAME,
    "parts",
    "boards",
    "spark:parts",
    "spark:boards",
    "spark:data/part-families.json",
    "spark:data/breadboards.json",
    "spark:data/wokwi-geometry.json",
    "store:" + store.PLACES["shelf"],
)


# --- MVP ---
#: The id and the kind of the one surface a breadboard build plans (the scene's `surface`).
BREADBOARD = part_facts.BREADBOARD
#: Each error from outside that stops the sheet, with its code: the errors `main` catches, after a NotBuiltError.
OUTSIDE_CODES = {loader.DesignError: breadboard_codes.REQUIREMENTS_UNUSABLE, store.StoreError: breadboard_codes.STORE_PROBLEM,
                 OSError: breadboard_codes.FILE_UNUSABLE}
REFUSALS = (built_circuit.NotBuiltError, *OUTSIDE_CODES) + (SparkError,)


def refusal_code(stopped):
    """Value: the code of one of REFUSALS (breadboard_codes, design_codes for a NotBuiltError, layout_codes for a layout
    record that cannot be used, P1237 L3; breadboard_codes for a point that joins ground and power, P1610, or two power rails, P1897): a NotBuiltError's or a SparkError's own, else its outside error's. It
    never reads the message."""
    if isinstance(stopped, (built_circuit.NotBuiltError, SparkError)):
        return stopped.code
    return next(code for kind, code in OUTSIDE_CODES.items() if isinstance(stopped, kind))


def refused(stopped):
    """The SparkError of one of REFUSALS, with its Code: could-not-run. A SparkError (the layout record's, a point that joins ground and power, or two power rails) is given back as
    it is, so its filled fix stays. Every surface's kind refuses a build it cannot read with this one."""
    if isinstance(stopped, SparkError):
        return stopped
    return SparkError("%s", str(stopped), code=refusal_code(stopped), status=COULD_NOT_RUN)
# --- end MVP ---


#: What one build gives the sheet and the drawing: the design, its circuit, its resistors and its steps.
Read = collections.namedtuple("Read", "built circuit resistors point_lines steps")


def read_build(requirements_path, circuit_path=None):
    """The built design and its steps, for a requirements file whose project has been built with --keep."""
    read = built_circuit.read_built(requirements_path, circuit_path)
    point_lines, steps = wiring_steps.wiring(read.design.board, read.circuit, read.design.parts, read.resistors,
                                             built_circuit.BOARD_COMPONENT)
    return Read(read.design, read.circuit, read.resistors, point_lines, steps)


def load_part_inputs(read):
    """(geometry, catalog) the parts are drawn on, whatever the surface (P1359 S2): Wokwi's own geometry, with the part_px
    of each module drawn from its record (P945), and of the board when it is drawn from its record on the whole breadboard
    (`full_surface`, P412). It chooses no surface: the breadboard's is `load_drawing_inputs`'s."""
    wokwi = drawing.WokwiGeometry.load()
    catalog = drawing_catalog.describe_parts(read, wokwi)
    geometry = wokwi
    for drawn_type, module_px in drawing_catalog.record_parts(read).items():
        geometry = geometry.with_part(drawn_type, module_px)
    part_px, _ = part_shape.find_part_px(read.built.board, part_shape.sources_for(wokwi.data["parts"]))
    if part_px.get("full_surface"):
        geometry = geometry.with_part(catalog[wiring_steps.THE_BOARD].type, part_px)
    return geometry, catalog


def load_drawing_inputs(read):
    """(geometry, catalog) the layout is planned on: the part inputs, and for a board drawn from its own record, spark's
    63-column breadboard (P412), else Wokwi's half board. The surface is a copy that carries the record it stands for
    (P1892, `record_of`), loaded with the project, so the project's own copy or the shelf's wins. A body narrower or
    shorter than the span of the surface's holes is `surface_record_broken`."""
    geometry, catalog = load_part_inputs(read)
    if geometry.part(catalog[wiring_steps.THE_BOARD].type).get("full_surface"):
        geometry = geometry.with_surface(drawing.BreadboardSurface.load_full())
    surface = copy.copy(geometry.surface)
    surface.record = record = record_of(surface.type, read.built.project)
    xs, ys = [hole.x for hole in surface.holes], [hole.y for hole in surface.holes]
    if record and (record.width_mm * surface_record.PX_PER_MM < max(xs) - min(xs)
                   or record.height_mm * surface_record.PX_PER_MM < max(ys) - min(ys)):
        raise surface_record.broken(record.id, "its body_mm is smaller than the span of the holes it is drawn round")
    return geometry.with_surface(surface), catalog


class ShortWiresPlanner(drawing.BreadboardPlanner):
    """Strategy: the same plan with the rules for short wires."""

    short = True


#: One way to lay a board: its geometry and catalog, and the planner that lays it.
Way = collections.namedtuple("Way", "geometry catalog planner")


def ways(read):
    """[Way] to lay the board of `read`: first fit with the first ground pin, as boards were laid before the rules for short wires, then
    those rules with each ground pin. `plan_once` picks one."""
    geometry, catalog = load_drawing_inputs(read)
    return [Way(geometry, catalog, drawing.BreadboardPlanner)] + [Way(*choice, ShortWiresPlanner) for choice in drawing_catalog.ground_choices(read.built.board, geometry, catalog)]


def record_of(surface_type, project):
    """The SurfaceRecord that a breadboard surface of `surface_type` stands for (data/breadboards.json's `records`), loaded
    from the project's parts/, the shelf or the library; None for a type with no entry. A record that cannot be loaded or
    read stops the plan with `surface_record_broken`, its message naming the record and the cause."""
    records = json.loads(Path(drawing.BREADBOARDS_FILE).read_text()).get("records", {})
    record_id = records.get(surface_type)
    if record_id is None:
        return None
    try:
        record = part_records.load_or_refuse(record_id, project)
    except SparkError as stopped:
        raise surface_record.broken(record_id, str(stopped)) from stopped
    return surface_record.SurfaceRecord.of(record)._replace(relief=breadboard_relief.BreadboardRelief.of(record))


def plan_layout(read):
    """The layout of a board that nobody has wired or changed; NotDrawnError when no way draws it."""
    planned = plan_once(read)
    if planned.stopped:
        raise planned.stopped
    return planned.layout


#: One plan of the layout for a sheet and its drawings: the layout, or what stopped it (a NotDrawnError, with its code and
#: subject), and the earlier parts and the layout edits it could not keep as the person left them ([NotKeptResult]), the
#: fresh layout, each end the layout joins differently from the points ([DrawingDiffersResult], P279), the scene the
#: drawings were drawn from (P969; None until `write` made it, or when no drawing is drawn), the part edits of the
#: layout record it was planned with, and {subject: Finding} of each of its part edits and join edits (P1237 L4) it did not keep
#: (P1237 L3). Its join edits are in the record: nothing of the breadboard's plan reads them from here.
PlannedLayout = collections.namedtuple("PlannedLayout", "layout stopped not_kept fresh differs scene edits edit_findings",
                                       defaults=(None, (), None, (), None))


def plan_once(read, earlier_path=None, record=None, part_edits=(), join_edits=()):
    """The board laid in the one of its `ways` that keeps the most of what the person wired and changed (each jumper of `record`, each move
    and each edit), then the one whose fresh layout has the shortest wires. So on a board with no record yet, an edit that holds a jumper on the other rail can move
    the other jumpers with it. A way with no room is left out."""
    edits = tuple(part_edits), tuple(join_edits)
    try:
        plans = [_plan_way(way, read, earlier_path, record, edits) for way in ways(read)]
    except drawing.NotDrawnError as stopped:  # a part has no drawing at all
        plans = [PlannedLayout(None, stopped, [], edits=edits[0])]
    wired = record.drawn_jumpers if record else set()

    def cost(planned):
        lies = {frozenset((jumper.one.name, jumper.other.name)) for jumper in planned.layout.jumpers}
        return len(wired - lies) + len(planned.not_kept), short_wires.wire_px(planned.fresh)

    return min((one for one in plans if one.layout), key=cost, default=plans[0])


def _plan_way(way, read, earlier_path=None, record=None, edits=((), ())):
    """One of the `ways`: the layout planned fresh; then planned again keeping `edits`, the layout record's `part_edits` (PartEdits, first), its
    `join_edits` (JoinEdits, held before every other jumper) and, when `earlier_path` is a diagram the person may have
    edited, the parts and jumpers they moved there, but the edited ones. The fresh plan's error stands. When the kept plan
    has no room, the fresh layout is used and the moved parts and each edit are named. `record` is the earlier wiring record (None when there is none or it cannot be read): it says which
    jumpers of the earlier file spark drew itself. The layout it returns is checked against the points (P279)."""
    (part_edits, join_edits), geometry, catalog = edits, way.geometry, way.catalog
    try:
        fresh = way.planner(geometry, catalog).plan(read.steps)
    except drawing.NotDrawnError as stopped:
        return PlannedLayout(None, stopped, [], edits=part_edits)

    def checked(layout, not_kept):
        differs = drawing_match.DrawnNets(layout.parts, layout.jumpers, layout.geometry).differences(read.steps.points, catalog)
        return PlannedLayout(layout, None, not_kept, fresh, differs, edits=part_edits)

    earlier, notes = _earlier_diagram(earlier_path, fresh, geometry.surface.type, {edit.part for edit in part_edits}, join_edits)
    if earlier is None and not part_edits and not join_edits:
        return checked(fresh, notes)
    moves = kept_moves.KeepMovesFirstFitPartPlacement(geometry, earlier, catalog) if earlier else None
    placement = moves or drawing.FirstFitPartPlacement(geometry)
    if part_edits:
        placement = layout_edits.EditKeepingPartPlacement(placement, part_edits, kept_edits.BreadboardPartEditRules(geometry, catalog))
    jumpers = kept_moves.KeepMovesJoinRouter(earlier) if earlier else None
    router = _edit_keeping(jumpers, join_edits)
    try:
        layout = way.planner(geometry, catalog, placement, router).plan(read.steps)
        default = None
    except drawing.NotDrawnError:
        layout, default = fresh, kept_moves.NO_ROOM
    named = list(notes)
    if earlier:
        drawn = record.drawn_jumpers if record and not record.why_unread else None
        named += kept_moves.name_parts_not_kept(earlier, layout, fresh, moves.reasons, default)
        named += kept_moves.name_jumpers_not_kept(earlier, layout, fresh, jumpers.reasons, geometry, drawn, default)
    findings = _edit_findings(part_edits, join_edits, placement, router, default)
    named += kept_edits.name_edits_not_kept(findings)
    return checked(layout, named)._replace(edit_findings=findings)


def _edit_keeping(jumpers, join_edits):
    """`jumpers`, kept moves' join router or None, wrapped so that each of `join_edits` is held first (P1237 L4); `jumpers` itself
    when there is none."""
    if not join_edits:
        return jumpers
    return layout_edits.EditKeepingJoinRouter(jumpers or drawing.StepJumperJoinRouter(), join_edits, kept_edits.BreadboardJoinEditRules())


def _edit_findings(part_edits, join_edits, placement, router, default):
    """{subject: Finding} of each part and join edit the plan did not keep: the refusals of the `placement` and the `router` that
    held them, and with a `default` code (a plan with no room) every other edit too."""
    edits = part_edits + join_edits
    refused = {**(placement.refused if part_edits else {}), **(router.refused if join_edits else {})}
    return kept_edits.edit_findings(edits, refused, default) if edits else {}


def _earlier_diagram(earlier_path, fresh, surface_type, edited, join_edits=()):
    """(the earlier diagram whose moves a plan keeps, or None, [its note]): None with no path, when no Wokwi diagram is
    written or there is no file, and None with a note when it cannot be read. The parts in `edited`, the ids of the
    layout record's part edits, leave it, so an edited part is never named a move not kept, and so does each earlier
    jumper that joins the two rows of a join edit's planned join, so the edit wins the same way (P1237 L4)."""
    if earlier_path is None or EDITABLE_DRAWING.why_not_written(fresh):
        return None, []  # no Wokwi diagram is written, so no earlier one is kept
    earlier = kept_moves.EarlierDiagram.read(earlier_path, surface_type)
    if earlier is None:
        return None, []
    if earlier.why_unread:
        return None, [kept_moves.NotKeptResult(Path(earlier_path).name, kept_moves.UNREADABLE,
                                               kept_moves.MESSAGES[kept_moves.UNREADABLE] % earlier.why_unread)]
    rows = _rows_of_edited_joins(fresh, join_edits)
    group = {hole.name: hole.group for hole in fresh.geometry.surface.holes}
    return kept_moves.EarlierDiagram(parts={key: one for key, one in earlier.parts.items() if key not in edited},
                                     jumpers=[one for one in earlier.jumpers
                                              if frozenset((group.get(one.one), group.get(one.other))) not in rows]), []


def _rows_of_edited_joins(fresh, join_edits):
    """{frozenset of the two rows} of each planned jumper of `fresh` that a join edit holds."""
    return {frozenset((jumper.one.group, jumper.other.group)) for jumper in fresh.jumpers
            if any(edit.is_of(jumper.ends) for edit in join_edits)}


#: What `plan_in` gives: the PlannedLayout, the path of the earlier diagram it read, and the earlier wiring record (a
#: WiringLog, whose `why_unread` says when it could not be read).
PlannedInFolder = collections.namedtuple("PlannedInFolder", "planned earlier_path record")


def read_edits(folder):
    """The layout record of project `folder` (`layout_edits.read_layout_edits`), or its LayoutRecordError. The build keeps
    to the breadboard's entry, so an entry of another kind of surface does not stop it."""
    return layout_edits.read_layout_edits(folder)


def breadboard_edits(folder):
    """The breadboard's edits as a history row keeps them: what the next sheet draws of the layout record. The build
    records it and the flow compares it (P1413). It raises LayoutRecordError as `read_edits` does."""
    return read_edits(folder).state_of(BREADBOARD)


def plan_in(read, folder, edits=None):
    """PlannedInFolder: the layout of `read` planned as the next build in `folder` plans it, keeping the person's moves
    of the earlier `breadboard.json` there, reading its wiring record, and keeping the part edits of `edits` (a
    LayoutEdits; None reads the layout record in `folder`). It writes nothing."""
    edits = read_edits(folder) if edits is None else edits
    earlier_path = Path(folder) / EDITABLE_DRAWING.FILE_NAME
    record = bench_changes.WiringLog.read(bench_changes.WiringLogStore(Path(folder)).path)
    return PlannedInFolder(plan_once(read, earlier_path, record, edits.parts_of(BREADBOARD), edits.joins_of(BREADBOARD)),
                           earlier_path, record)
