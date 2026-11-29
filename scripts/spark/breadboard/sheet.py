"""
The breadboard sheet from a built design (P191): the parts, each resistor they ask for, the numbered wiring steps, the
drawings and the changes on the bench, written beside the requirements file. The CLI `breadboard.py` calls `write`.
Its refusals carry the codes of `breadboard_codes`. The sheet plans the layout once and makes its scene once
(`SCENE_MAKER`, P969), so it chooses the router, and each drawing in `DRAWING_RENDERERS` draws that one scene.
"""

import collections
import errno
import json
import os
import re
from pathlib import Path

from spark.design import pin_assigner
from spark.records import board_pads
from spark.design import loader
from spark.design import board_components
from spark.breadboard import part_shape
from spark.sourcing import drawer
from spark.records import store
from spark.breadboard import bench_changes
from spark.breadboard import before_power
from spark.breadboard import breadboard_codes
from spark.breadboard import breadboard_scene
from spark.breadboard import drawing
from spark.breadboard import drawing_catalog
from spark.breadboard import drawing_match
from spark.breadboard import part_pictures
from spark.breadboard import picture_makers
from spark.breadboard import svg_diagram
from spark.breadboard import kept_moves
from spark.breadboard import wiring_steps
from spark.breadboard import wokwi_diagram

#: Where the build keeps what it built, relative to the project (`check_spine.py … --keep .`).
CIRCUIT = Path("dist") / "board" / "circuit.json"
#: What a build that finished was built from, written beside its circuit by `check_spine --keep` (the refuter, P191).
BUILT_FROM = CIRCUIT.parent / "built-from.json"
SHEET = "breadboard.md"
#: The component every generated design calls its dev board (emit_board, the converter's BOARD mapping).
BOARD_COMPONENT = "Mcu"
#: What each kind of passive a part asks for does, said the way a person reads it.
PURPOSE = {"pullup": "pull-up on", "pulldown": "pull-down on", "series": "in series with", "divider": "divider on"}
LEGEND = ("*have*: yours = your drawer holds it for this project · in your drawer = you own it, not held here · "
          "to get = not in your drawer · blank = this project is not on your list (`/spark:init` puts it there)")

#: The views of the wiring steps the sheet shows, in order: (heading, one line that says how to read it, renderer).
WIRING_VIEWS = (
    ("Steps", "One connection per step. The board's pins take the rows beside them, so a board pin always gets a jumper.",
     wiring_steps.NumberedList()),
    ("Diagram", "Each line is one step, with its number.", wiring_steps.MermaidDiagram()),
)

#: The one palette of jumper colors, by what each carries: the scene picks each jumper's color with it, once, and the
#: sheet's color line, the record and both drawings say the scene's words.
JUMPER_COLORS = wiring_steps.JumperColors()
#: What the sheet says of the colors, filled with each jumper's number and color.
COLORS_MESSAGE = ("Each jumper has the color of what it carries, red for power, black for ground and another color for "
                  "each signal: %s.")
#: What a jumper's color adds on the sheet when no record says what it carries.
ROLE_NOT_KNOWN = " (role not known)"
#: What makes the scene of the planned layout, once, before any drawing (P969): the colors above, the track router and
#: the build's part pictures. Another router is another maker here, and no renderer changes.
SCENE_MAKER = breadboard_scene.BreadboardSceneMaker(JUMPER_COLORS, pictures=picture_makers.MadePartPictures(
    picture_makers.PictureMakerChain(picture_makers.MAKERS[name]() for name in picture_makers.BUILD_MAKERS),
    part_pictures.PictogramPartPictures()))
#: The drawings written beside the sheet, in order: each a renderer of the one scene of the planned layout (P270,
#: P969). A new drawing is a new entry here, and nothing else changes.
DRAWING_RENDERERS = (wokwi_diagram.WokwiBreadboardDiagram(), svg_diagram.SvgBreadboardDiagram())
#: What the sheet says once when a part sits closer to the part before it than the free columns the planner keeps (P953).
CROWDED_MESSAGE = "The parts are closer than %d columns because the breadboard is full."
#: What the sheet says before power is applied, from `wiring_data`'s before_power.
BEFORE_POWER_LIST = before_power.BeforePowerList()
#: What the sheet says of the bench: one line per change since the last sheet for another design, in these words.
CHANGE_LIST = bench_changes.ChangeList()
#: The heading of the section when there is no base: a design with no earlier sheet for another design, or a record that cannot be read (P300).
LAST_BUILD_HEADING = "Changes since the last build"
#: The drawing a person edits in Wokwi, whose moves a rebuild keeps (P273).
EDITABLE_DRAWING = next(renderer for renderer in DRAWING_RENDERERS
                        if isinstance(renderer, wokwi_diagram.WokwiBreadboardDiagram))


class NotBuiltError(Exception):
    """Error: there is no built circuit to read, or it is not this design's. `code` (breadboard_codes) says which."""

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


# --- MVP ---
#: Each error from outside that stops the sheet, with its code: the errors `main` catches, after a NotBuiltError.
OUTSIDE_CODES = {loader.DesignError: breadboard_codes.REQUIREMENTS_UNUSABLE, store.StoreError: breadboard_codes.STORE_PROBLEM,
                 OSError: breadboard_codes.FILE_UNUSABLE}
REFUSALS = (NotBuiltError, *OUTSIDE_CODES)


def refusal_code(stopped):
    """Value: the code (breadboard_codes) of one of REFUSALS: a NotBuiltError's own, else its outside error's. It never reads
    the message."""
    if isinstance(stopped, NotBuiltError):
        return stopped.code
    return next(code for kind, code in OUTSIDE_CODES.items() if isinstance(stopped, kind))
# --- end MVP ---


def _passives(design_parts):
    """{component name of a passive a part asks for: what it is for, the part said by its short name}, from the parts'
    records."""
    found, shorts = {}, board_components.short_names(design_parts)
    for part in design_parts:
        for host_part in part.get("host_parts") or []:
            phrase = PURPOSE.get(host_part["kind"], host_part["kind"] + " on")
            for name in board_components.host_part_names(part, host_part):
                found[name] = "%s %s %s" % (phrase, shorts[board_components.component_name(part)], host_part["pin"])
    return found


def record_built_from(requirements_path, out):
    """Write what a build that finished was built from; `check_spine --keep` calls it, and the sheet compares it."""
    Path(out).write_text(json.dumps({"requirements": json.loads(Path(requirements_path).read_text())}, indent=1) + "\n")


def _check_fresh(circuit, design_parts, circuit_path, requirements_path):
    """Refuse a circuit that is not a finished build of this design: not a circuit, a failed build, a build of other
    requirements (the board swapped, a part added), or one that never recorded what it was built from."""
    again = "build again: `check_spine.py %s --keep .`" % requirements_path.name
    built_from = circuit_path.parent / BUILT_FROM.name
    if not built_from.is_file():
        raise NotBuiltError("%s records no finished build (no %s beside it): %s" % (circuit_path, BUILT_FROM.name, again),
                       breadboard_codes.NOT_BUILT)
    try:
        recorded = json.loads(built_from.read_text()).get("requirements")
        current = json.loads(requirements_path.read_text())
    except (ValueError, AttributeError) as broken:
        raise NotBuiltError("%s cannot be read (%s): %s" % (built_from, broken, again),
                       breadboard_codes.BUILD_UNREADABLE) from broken
    if recorded != current:
        raise NotBuiltError("%s was built from other requirements than %s: %s" % (circuit_path, requirements_path.name, again),
                       breadboard_codes.BUILT_FROM_OTHER_REQUIREMENTS)
    if not isinstance(circuit, list) or not all(isinstance(element, dict) for element in circuit):
        raise NotBuiltError("%s is not a built circuit: %s" % (circuit_path, again), breadboard_codes.BUILD_UNREADABLE)
    failed = sorted({e["type"] for e in circuit if re.fullmatch(r"source_\w+_error", e.get("type") or "")})
    if failed:
        raise NotBuiltError("the last build failed (%s): %s" % (", ".join(failed), again), breadboard_codes.BUILD_FAILED)
    wanted = ({BOARD_COMPONENT} | {board_components.component_name(part) for part in design_parts}
              | set(_passives(design_parts)))
    built = {e["name"] for e in circuit if e.get("type") == "source_component"
             and e.get("ftype") in ("simple_chip", "simple_resistor")}
    if wanted != built:
        raise NotBuiltError("%s was built from other requirements (in the build only: %s; in the file only: %s): %s"
                       % (circuit_path, ", ".join(sorted(built - wanted)) or "nothing",
                          ", ".join(sorted(wanted - built)) or "nothing", again),
                       breadboard_codes.BUILT_FROM_OTHER_REQUIREMENTS)


#: What the parts table's `have` column says of a part: the words the sheet prints, and the codes `_have` decides on.
HAVE_YOURS, HAVE_IN_DRAWER, HAVE_TO_GET = "yours", "in your drawer", "to get"


def _have(requirements_path, record_ids):
    """{record id: yours | in your drawer | to get}, from the drawer; None when the project is not on the list. The flow's
    pick offers say the same words of a candidate (`have_of`, P1135)."""
    name = store.find_listed_name(requirements_path.resolve().parent)
    if not name:
        return None
    said = {record_id: HAVE_TO_GET for record_id in record_ids}
    for entry in drawer.entries().values():
        target = entry.get("is") if isinstance(entry.get("is"), dict) else {}
        if entry.get("skip"):
            continue
        for record_id in (value for value in target.values() if value in said):
            if (entry.get("used_in") or {}).get(name):
                said[record_id] = HAVE_YOURS
            elif said[record_id] == HAVE_TO_GET and entry.get("count", 1):
                said[record_id] = HAVE_IN_DRAWER
    return said


def have_of(candidate):
    """What the person has of a part a need may pick (a row of `needs.match`: its `owned` count and `held_here`), in these
    have words, as `_have` decides them from the drawer (P1135): yours when this project holds a piece, to get when they
    own none, else in your drawer, a count of many or unknown too."""
    if candidate.get("held_here"):
        return HAVE_YOURS
    return HAVE_IN_DRAWER if candidate["owned"] else HAVE_TO_GET


def _parts_table(board, design_parts, resistors, supplies, have):
    """The parts to buy or take from the drawer, as Markdown rows: equal parts and equal resistors totalled."""
    status = (lambda record_id: have.get(record_id, HAVE_TO_GET)) if have is not None else (lambda record_id: "")
    rows = ["| qty | part | for | have |", "| --- | --- | --- | --- |",
            "| 1 | %s | the board | %s |" % (board.get("name"), status(board.get("id")))]
    by_record, shorts = collections.OrderedDict(), board_components.short_names(design_parts)
    for part in design_parts:
        by_record.setdefault(part["id"], (part, []))[1].append(shorts[board_components.component_name(part)])
    rows += ["| %d | %s | %s | %s |" % (len(names), part.get("name"), ", ".join(sorted(names)), status(record_id))
             for record_id, (part, names) in by_record.items()]
    by_value = collections.OrderedDict()
    for tag, value, purpose in resistors.values():
        by_value.setdefault(value, []).append("%s %s" % (tag, purpose))
    rows += ["| %d | %s resistor, through-hole | %s | %s |" % (len(uses), value, "; ".join(uses), status(None))
             for value, uses in by_value.items()]
    rows += ["| | what feeds %s: a supply from off the board, not part of this list | %s | |"
             % (net, ", ".join(sorted(users))) for net, users in supplies.items()]
    return rows + ["| | a breadboard and jumper wires | | %s |" % status(None), "", LEGEND]


def _supplies(circuit, parts):
    """{net name: the parts on it} for each point with a named net and no board pin: a supply from off the board,
    unless a part makes that net on the board (`wiring_steps.off_board_supplies`, P860)."""
    found = {}
    for point in wiring_steps.points(circuit):
        if point.nets and not any(component["name"] == BOARD_COMPONENT for component, _ in point.members):
            for net in wiring_steps.off_board_supplies(point.nets, parts):
                found.setdefault(net, set()).update(component["name"] for component, _ in point.members)
    return found


def _unwired(board, design):
    """A line for each signal the requirements add that no part takes: its pin is spent, and nothing is on it yet."""
    own = [signal for signal in design.signals if not signal.get("from")]
    if not own:
        return []
    assignments, _ = pin_assigner.assign(design.board, design.signals)
    pads = board_pads.BoardPads.from_record(board)  # --- MVP --- (P512)
    return ["- %s: board %s, nothing wired to it yet (the requirements add this signal)"
            % (a["signal"], pads.pad_of(a["pin"])) for a in assignments if a["signal"] in {s["name"] for s in own}]


#: What one build gives the sheet and the drawing: the design, its circuit, its resistors and its steps.
Read = collections.namedtuple("Read", "built circuit resistors point_lines steps")


def _read_build(requirements_path, circuit_path=None):
    """The built design and its steps, for a requirements file whose project has been built with --keep."""
    requirements_path = Path(requirements_path)
    circuit_path = Path(circuit_path) if circuit_path else requirements_path.resolve().parent / CIRCUIT
    if not circuit_path.is_file():
        raise NotBuiltError("nothing is built at %s yet: run `check_spine.py %s --keep .` first"
                       % (circuit_path, requirements_path.name), breadboard_codes.NOT_BUILT)
    built = loader.load(requirements_path)
    try:
        circuit = json.loads(circuit_path.read_text())
    except ValueError as broken:
        raise NotBuiltError("%s is not JSON (%s): build again" % (circuit_path, broken), breadboard_codes.BUILD_UNREADABLE) from broken
    _check_fresh(circuit, built.parts, circuit_path, requirements_path)
    passives = _passives(built.parts)
    resistors = collections.OrderedDict(
        (c["name"], ("R%d" % number, c.get("display_resistance") or "", passives.get(c["name"], "")))
        for number, c in enumerate((c for c in circuit if c.get("type") == "source_component"
                                    and c.get("ftype") == "simple_resistor"), 1))
    point_lines, steps = wiring_steps.wiring(built.board, circuit, built.parts, resistors, BOARD_COMPONENT)
    return Read(built, circuit, resistors, point_lines, steps)


#: The wiring of one build as data, for a page (P826): its steps ([wiring_steps.NumberedStep]) and what must be true before
#: power is applied (before_power.BeforePower). The sheet prints the same values.
WiringData = collections.namedtuple("WiringData", "steps before_power")


def wiring_data(requirements_path, circuit_path=None, read=None):
    """WiringData for a requirements file whose project has been built with --keep (or its circuit). With no `read`, it
    reads the build and refuses as the sheet does (NotBuiltError)."""
    read = read or _read_build(requirements_path, circuit_path)
    parts = read.built.parts
    return WiringData(read.steps.numbered(), before_power.BeforePower.of(parts, _supplies(read.circuit, parts)))


def _drawing_inputs(read):
    """(geometry, catalog) the layout is planned on. Wokwi's own geometry for a board it measured; for a board drawn
    from its own record, a copy that holds its part_px and spark's 63-column breadboard (P412). A module drawn from its
    record adds its part_px to either (P945)."""
    wokwi = drawing.WokwiGeometry.load()
    catalog = drawing_catalog.describe_parts(read, wokwi)
    geometry = wokwi
    for drawn_type, module_px in drawing_catalog.record_parts(read).items():
        geometry = geometry.with_part(drawn_type, module_px)
    board = read.built.board
    part_px, _ = part_shape.find_part_px(board, part_shape.sources_for(wokwi.data["parts"]))
    if not part_px.get("full_surface"):
        return geometry, catalog
    geometry = geometry.with_part(catalog[wiring_steps.THE_BOARD].type, part_px)
    return geometry.with_surface(drawing.BreadboardSurface.load_full()), catalog


def _plan_layout(read):
    geometry, catalog = _drawing_inputs(read)
    return drawing.BreadboardPlanner(geometry, catalog).plan(read.steps)


#: One plan of the layout for a sheet and its drawings: the layout, or what stopped it (a NotDrawnError, with its code and
#: subject), and the earlier parts it could not keep as the person left them ([NotKeptResult]), the fresh layout, each
#: end the layout joins differently from the points ([DrawingDiffersResult], P279), and the scene the drawings were
#: drawn from (P969; None until `write` made it, or when no drawing is drawn).
PlannedLayout = collections.namedtuple("PlannedLayout", "layout stopped not_kept fresh differs scene",
                                       defaults=(None, (), None))


def _plan_once(read, earlier_path=None, record=None):
    """The layout planned fresh; then, when `earlier_path` is a diagram the person may have edited, planned again
    keeping the parts they moved. The fresh plan's error stands. When the kept plan has no room, the fresh layout is
    used and the moved parts are named. `record` is the earlier wiring record (None when there is none or it cannot be
    read): it says which jumpers of the earlier file spark drew itself. The layout it returns is checked against the
    points (P279)."""
    try:
        fresh = _plan_layout(read)
    except drawing.NotDrawnError as stopped:
        return PlannedLayout(None, stopped, [])
    geometry, catalog = _drawing_inputs(read)

    def checked(layout, not_kept):
        differs = drawing_match.DrawnNets(layout, layout.geometry).differences(read.steps.points, catalog)
        return PlannedLayout(layout, None, not_kept, fresh, differs)

    if earlier_path is None or EDITABLE_DRAWING.why_not_written(fresh):
        return checked(fresh, [])  # no Wokwi diagram is written, so no earlier one is kept
    earlier = kept_moves.EarlierDiagram.read(earlier_path, geometry.surface.type)
    if earlier is None:
        return checked(fresh, [])
    if earlier.why_unread:
        return checked(fresh, [kept_moves.NotKeptResult(
            Path(earlier_path).name, kept_moves.UNREADABLE,
            kept_moves.MESSAGES[kept_moves.UNREADABLE] % earlier.why_unread)])
    placement = kept_moves.KeepMovesFirstFitPartPlacement(geometry, earlier, catalog)
    jumpers = kept_moves.KeepMovesJumperPlacement(geometry, earlier)
    try:
        layout = drawing.BreadboardPlanner(geometry, catalog, placement, jumpers).plan(read.steps)
        default = None
    except drawing.NotDrawnError:
        layout, default = fresh, kept_moves.NO_ROOM
    drawn = record.drawn_jumpers if record and not record.why_unread else None
    named = kept_moves.name_parts_not_kept(earlier, layout, fresh, placement.reasons, default)
    named += kept_moves.name_jumpers_not_kept(earlier, layout, fresh, jumpers.reasons, geometry, drawn, default)
    return checked(layout, named)


def holds_parts(path):
    """True when `path` is a breadboard.json of spark's kind with at least one part on it: a diagram that may hold a
    person's moves (P273), which a build that did not finish leaves alone."""
    earlier = kept_moves.EarlierDiagram.read(path, drawing.WokwiGeometry.load().surface.type)
    return bool(earlier and earlier.parts)


def _drawing_lines(planned):
    """The sheet's lines on the drawings beside it: the jumper colors, the scene's words, each drawing, the board it was
    drawn from and any point it joins differently; or why none is written."""
    if not planned.layout:
        return ["", "%s not written: %s." % (" and ".join(renderer.FILE_NAME for renderer in DRAWING_RENDERERS),
                                              planned.stopped)]
    roles = {jumper.step: jumper.role for jumper in planned.layout.jumpers}
    colors = COLORS_MESSAGE % ", ".join("%d %s%s" % (number, color, ROLE_NOT_KNOWN if roles[number] == wiring_steps.UNKNOWN
                                                      else "") for number, color in planned.scene.colors().items())
    drawn = [renderer for renderer in DRAWING_RENDERERS if not renderer.why_not_written(planned.layout)]
    first, *others = drawn
    lines = ["", "%s %s" % (first.SHEET_MESSAGE, colors)]
    lines += [line for renderer in others for line in ("", renderer.SHEET_MESSAGE)]
    declined = EDITABLE_DRAWING.why_not_written(planned.layout)
    if declined:
        lines += ["", wokwi_diagram.WokwiBreadboardDiagram.SHEET_DECLINED_MESSAGE % declined.why]
    lines += [line for one in drawing_catalog.board_lines(planned.layout) for line in ("", one)]
    if planned.layout.crowded:
        lines += ["", CROWDED_MESSAGE % planned.layout.geometry.surface.body_gap_columns]
    if planned.differs:
        more = len(planned.differs) - 1
        lines += ["", "The drawing does not join the points the same way: %s%s. Wire from the steps above."
                  % (planned.differs[0].why, ", and %d more" % more if more else "")]
    return lines


def _planned_alone(read):
    """The plan of a sheet written with no drawing beside it: the layout planned once and its scene made once."""
    planned = _plan_once(read)
    return planned._replace(scene=SCENE_MAKER.make(planned.layout)) if planned.layout else planned


def sheet(requirements_path, circuit_path=None, read=None, planned=None, change_lines=None):
    """The sheet, as Markdown, for a requirements file whose project has been built with --keep (or its circuit).
    `planned` is the layout `write()` already planned, with the scene it drew (a layout needs its scene), so the sheet
    says what the drawings show and makes no scene of its own; with no `planned`, a sheet written alone plans once and
    makes its scene once (`_planned_alone`). `change_lines` is the section of changes, its heading first (P300, P875),
    None on a first build."""
    requirements_path = Path(requirements_path)
    read = read or _read_build(requirements_path, circuit_path)
    planned = planned or _planned_alone(read)
    built, circuit, resistors, steps = read.built, read.circuit, read.resistors, read.steps
    supplies = _supplies(circuit, built.parts)
    have = _have(requirements_path, {part["id"] for part in built.parts} | {built.board.get("id")})
    lines = ["# Breadboard: %s, on a %s" % (requirements_path.resolve().parent.name, built.board.get("name")), "",
             "## Parts", ""]
    lines += _parts_table(built.board, built.parts, resistors, supplies, have)
    lines += ["", "## Wiring"]
    if change_lines is not None:
        lines += [""] + change_lines
    holes = drawing.StepHoles.of(planned.layout, steps) if planned.layout else None  # P945: each step names its holes
    for heading, intro, renderer in WIRING_VIEWS:
        lines += ["", "### " + heading, "", intro, ""] + renderer.render(steps, holes)
    lines += _drawing_lines(planned)
    lines += ["", "### Points", "", "After the steps, each line is one point: its ends must be joined, and nothing else.",
              ""]
    lines += read.point_lines
    unwired = _unwired(built.board, built)
    lines += (["", "Not wired:", ""] + unwired) if unwired else []
    lines += ["", "## " + before_power.HEADING, ""]
    lines += BEFORE_POWER_LIST.render(wiring_data(requirements_path, read=read).before_power)
    return "\n".join(lines) + "\n"


#: Result: what write() wrote: the sheet's path, [(path, renderer)] for each drawing written, a NotWritten for each one not
#: written (with its code and subject), the [NotKeptResult] of the
#: earlier parts not kept, the [WiringChange] since the last sheet for another design (none on a first design), `since`, its time (None when unknown), each end the drawing joins
#: differently from the points ([DrawingDiffersResult], P279), and what a board's drawing was made from (`record`, or
#: None for Wokwi's own geometry).
WriteResult = collections.namedtuple("WriteResult", "sheet drawings not_written not_kept changes differs drawn_from since",
                                     defaults=((), None, None))


def _spark_jumpers(planned, earlier_path, record):
    """The pairs of holes of the jumpers in the layout that spark drew itself: a jumper that is not in the earlier
    breadboard.json, or that is there and was spark's in the earlier record. A kept jumper of the person's is not.
    With no record (a project built before it), a jumper that equals one of the fresh plan counts as spark's."""
    layout = planned.layout
    if not layout:
        return []
    geometry = drawing.WokwiGeometry.load()
    earlier = kept_moves.EarlierDiagram.read(earlier_path, geometry.surface.type)
    person = {frozenset((wire.one, wire.other)) for wire in earlier.jumpers} if earlier else set()
    pairs = [frozenset((jumper.one.name, jumper.other.name)) for jumper in layout.jumpers]
    if record and not record.why_unread:
        sparks = record.drawn_jumpers
    else:
        sparks = {frozenset((jumper.one.name, jumper.other.name)) for jumper in planned.fresh.jumpers}
    return [pair for pair in pairs if pair not in person or pair in sparks]


def _change_lines(record, new_record, changes):
    """The section of changes, its heading first (P875): None on a first build. It counts from the base of the new record;
    a design built again for the first time has none, and says there is nothing to change."""
    if record is None:
        return None
    if record.why_unread:
        return ["### " + LAST_BUILD_HEADING, "", "- Changes cannot be compared with the last build: %s %s. The steps below are the whole wiring."
                % (bench_changes.WiringLog.FILE_NAME, record.why_unread)]
    lines = ["- " + line for line in CHANGE_LIST.render(changes)] or ["- " + bench_changes.NOTHING_TO_CHANGE]
    if not new_record.base:
        return ["### " + LAST_BUILD_HEADING, ""] + lines
    since = new_record.base.at
    return ["### " + CHANGE_LIST.heading(since), "", CHANGE_LIST.note(since), ""] + lines


def _drawn_or_not(paths, planned):
    """([(path, renderer)] to write, [NotWritten]) for each drawing beside the sheet: a renderer that declines the
    layout is not written, and with no layout none is, for what stopped the plan."""
    layout = planned.layout
    said = [(path, renderer, renderer.why_not_written(layout) if layout else None) for path, renderer in paths]
    drawn = [(path, renderer) for path, renderer, why in said if layout and not why]
    if layout:
        return drawn, [why._replace(path=path) for path, _, why in said if why]
    return drawn, [drawing.NotWritten(path, renderer, planned.stopped.code, planned.stopped.subject,
                                      str(planned.stopped), planned.stopped.record) for path, renderer, _ in said]


def _texts(drawn, paths, planned, maker):
    """(the scene, the text of each drawing in `drawn`), all made before any file is written: `maker` makes the scene of
    the layout once, and every drawing draws it; with no drawing drawn, no scene is made (None). A renderer or the
    maker that fails removes the drawings beside the sheet and raises."""
    try:
        scene = maker.make(planned.layout) if drawn else None
        return scene, [renderer.text(scene) for _, renderer in drawn]
    except Exception:
        for path, _ in paths:
            path.unlink(missing_ok=True)
        raise


def write(requirements_path, out, circuit_path=None):
    """Write the sheet to `out`, and each drawing beside it when the layout can be planned; what `check_spine --keep`
    calls beside the kept board. The layout is planned once, and its scene made once, which both drawings, the sheet's
    color line and the record's colors read (P969). A drawing left from an earlier build is removed, since it
    describes another one. The record beside the sheet is staged, the sheet is written, then the record is put in place."""
    read = _read_build(requirements_path, circuit_path)
    paths = [(Path(out).parent / renderer.FILE_NAME, renderer) for renderer in DRAWING_RENDERERS]
    store = bench_changes.WiringLogStore(Path(out).parent)
    # the earlier breadboard.json and record are read here, before the new ones overwrite them
    earlier_path = Path(out).parent / EDITABLE_DRAWING.FILE_NAME
    record = bench_changes.WiringLog.read(store.path)
    planned = _plan_once(read, earlier_path, record)
    drawn, not_written = _drawn_or_not(paths, planned)
    scene, texts = _texts(drawn, paths, planned, SCENE_MAKER)
    planned, seated, colors = planned._replace(scene=scene), read.steps.anchored(), scene.colors() if scene else {}
    new_record = bench_changes.WiringLog.from_build(seated, colors, record, _spark_jumpers(
        planned, earlier_path, record), store.now())
    changes = bench_changes.changes_between(new_record.base, seated, colors) if new_record.base else []
    if not Path(out).parent.is_dir():
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), str(out))
    staged = store.stage(new_record)
    try:
        Path(out).write_text(sheet(requirements_path, read=read, planned=planned, change_lines=_change_lines(record, new_record, changes)))
        store.commit(staged)
    finally:
        staged.remove()
    for refused in not_written:
        refused.path.unlink(missing_ok=True)  # a drawing left from an earlier build describes another one
    try:
        for (path, _), text in zip(drawn, texts):
            path.write_text(text)
    except Exception:
        for path, _ in paths:
            path.unlink(missing_ok=True)  # an old drawing describes another build: never leave it beside a new sheet
        raise
    since = new_record.base.at if new_record.base else None
    if not planned.layout:
        return WriteResult(Path(out), [], not_written, [], changes, since=since)
    return WriteResult(Path(out), drawn, not_written, planned.not_kept, changes, planned.differs,
                       drawing_catalog.find_board_px(planned.layout).get("source"), since)
