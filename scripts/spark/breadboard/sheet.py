"""
The breadboard sheet from a built design (P191): the parts, each resistor they ask for, the numbered wiring steps, the
drawings and the changes on the bench, written beside the requirements file. The CLI `breadboard.py` calls `write`.
Its refusals carry a code of `breadboard_codes`, or of `design_codes` for a build it cannot read
(`built_circuit.NotBuiltError`). The sheet plans the layout once, through `planned_layout.plan_in` (P1237), and makes
its scene once (`SCENE_MAKER`, P969), so it chooses the router, and each drawing in `DRAWING_RENDERERS` draws that one
scene.
"""

import collections
import contextlib
import errno
import json
import os
from pathlib import Path

from spark.design import built_circuit
from spark.design import circuit_ends
from spark.design import pin_assigner
from spark.records import board_pads
from spark.design import loader  # noqa: F401, the tests read sheet.loader since the plan moved to planned_layout (P1237)
from spark.design import board_components
from spark.layout.layout_edits import LayoutRecordError
from spark.sourcing import drawer
from spark.records import store
from spark.breadboard import bench_changes
from spark.breadboard import before_power
from spark.breadboard import drawing
from spark.breadboard import drawing_catalog
from spark.breadboard import kept_moves
from spark.breadboard import planned_layout
from spark.breadboard import wiring_steps
from spark.breadboard import wokwi_diagram

SHEET = "breadboard.md"
# The same objects, until N-K (P1386) renames their callers: the read of a build moved to spark.design (P1380).
CIRCUIT, BUILT_FROM, BOARD_COMPONENT = built_circuit.CIRCUIT, built_circuit.BUILT_FROM, built_circuit.BOARD_COMPONENT
NotBuiltError = built_circuit.NotBuiltError
LEGEND = ("*have*: yours = your drawer holds it for this project · in your drawer = you own it, not held here · "
          "to get = not in your drawer · blank = this project is not on your list (`/spark:init` puts it there)")

#: The views of the wiring steps the sheet shows, in order: (heading, one line that says how to read it, renderer).
WIRING_VIEWS = (
    ("Steps", "One connection per step (a resistor's two legs go in together). The board's pins take the rows beside them, so a board pin always gets a jumper.",
     wiring_steps.NumberedList()),
    ("Diagram", "Each line is one step, with its number.", wiring_steps.MermaidDiagram()),
)

#: What the sheet says of the colors, filled with each jumper's number and color.
COLORS_MESSAGE = ("Each jumper has the color of what it carries, red for power, black for ground and another color for "
                  "each signal: %s.")
#: What a jumper's color adds on the sheet when no record says what it carries.
ROLE_NOT_KNOWN = " (role not known)"
#: What the sheet says once when a part sits closer to the part before it than the free columns the planner keeps (P953).
CROWDED_MESSAGE = "The parts are closer than %d columns because the breadboard is full."
#: What the sheet says before power is applied, from `wiring_data`'s before_power.
BEFORE_POWER_LIST = before_power.BeforePowerList()
#: What the sheet says of the bench: one line per change since the sheet the board last had on the bench, in these words.
CHANGE_LIST = bench_changes.ChangeList()
#: The heading of the section when there is no base: a design with no earlier sheet, or a record that cannot be read (P300).
LAST_BUILD_HEADING = "Changes since the last build"
# The same objects, until their callers read planned_layout (P1237): the read and the plan of a build moved there, so
# that the sheet and show-layout plan in one way.
JUMPER_COLORS, SCENE_MAKER = planned_layout.JUMPER_COLORS, planned_layout.SCENE_MAKER
DRAWING_RENDERERS, EDITABLE_DRAWING = planned_layout.DRAWING_RENDERERS, planned_layout.EDITABLE_DRAWING
OUTSIDE_CODES, REFUSALS, refusal_code = planned_layout.OUTSIDE_CODES, planned_layout.REFUSALS, planned_layout.refusal_code
Read, _read_build, _drawing_inputs = planned_layout.Read, planned_layout.read_build, planned_layout.load_drawing_inputs
_plan_layout, PlannedLayout, _plan_once = planned_layout.plan_layout, planned_layout.PlannedLayout, planned_layout.plan_once


#: The key of built-from.json that holds the breadboard's layout edits the sheet drew (P1413): `planned_layout.breadboard_edits`.
BUILT_FROM_EDITS = "layout_edits"


def record_built_from(requirements_path, out):
    """Write what a build that finished was built from; `check_spine --keep` calls it, and the sheet compares it."""
    requirements = json.loads(Path(requirements_path).read_text())  # first: a broken file is still a ValueError
    try:
        edits = planned_layout.breadboard_edits(Path(requirements_path).resolve().parent)
    except LayoutRecordError:
        edits = None  # the sheet refuses the same record a moment later, so it draws none
    records = built_circuit.hash_records(loader.project_for(requirements_path), requirements)  # P2111
    Path(out).write_text(json.dumps({"requirements": requirements, BUILT_FROM_EDITS: edits, built_circuit.RECORDS_SHA256: records},
                                    indent=1) + "\n")


#: What the parts table's `have` column says of a part: the words the sheet prints, and the codes `_have` decides on.
HAVE_YOURS, HAVE_IN_DRAWER, HAVE_TO_GET = "yours", "in your drawer", "to get"


def _have(requirements_path, record_ids):
    """{record id: yours | in your drawer | to get}, from the drawer; None when the project is not on the list. The flow's
    pick offers say the same words of a candidate (`have_of`, P1135)."""
    name = store.find_listed_name(requirements_path.resolve().parent)
    if not name:
        return None
    held, owned = set(), set()
    for entry in drawer.entries().values():
        target = entry.get("is") if isinstance(entry.get("is"), dict) else {}
        if entry.get("skip"):
            continue
        for record_id in (value for value in target.values() if value in record_ids):
            if (entry.get("used_in") or {}).get(name):
                held.add(record_id)
            if entry.get("count", 1):  # P1869: a hold on a count of 0 is to get; the record's entries count together, as `have_of`
                owned.add(record_id)
    return {record_id: (HAVE_YOURS if record_id in held else HAVE_IN_DRAWER) if record_id in owned else HAVE_TO_GET
            for record_id in record_ids}


def have_of(candidate):
    """What the person has of a part a need may pick (a row of `needs.match`: its `owned` count and `held_here`), in these
    have words, as `_have` decides them from the drawer (P1135): yours when this project holds a piece and they own some, to get when they
    own none, else in your drawer, a count of many or unknown too."""
    if candidate.get("held_here") and candidate["owned"]:  # P1869: as `_have`, a hold on none is to get
        return HAVE_YOURS
    return HAVE_IN_DRAWER if candidate["owned"] else HAVE_TO_GET


#: Value: one row of the parts to buy or take from the drawer: its quantity (None for a row with none), the part's name, what it is for
#: and what the person has of it (None where the cell stays blank). The sheet prints it as a table row, the page as a list item (P1267).
PartsRow = collections.namedtuple("PartsRow", "qty part for_ have")
#: The part of the list that no record names, which the page lists first.
BREADBOARD_AND_WIRES = "a breadboard and jumper wires"


def parts_rows(board, design_parts, resistors, supplies, have):
    """The parts to buy or take from the drawer, as PartsRows: equal parts and equal resistors totalled, then a row for
    each supply from off the board, then the breadboard and the jumper wires."""
    status = (lambda record_id: have.get(record_id, HAVE_TO_GET)) if have is not None else (lambda record_id: "")
    rows = [PartsRow(1, board.get("name"), "the board", status(board.get("id")))]
    by_record, shorts = collections.OrderedDict(), board_components.short_names(design_parts)
    for part in design_parts:
        by_record.setdefault(part["id"], (part, []))[1].append(shorts[board_components.component_name(part)])
    rows += [PartsRow(len(names), part.get("name"), ", ".join(sorted(names)), status(record_id))
             for record_id, (part, names) in by_record.items()]
    by_value = collections.OrderedDict()
    for tag, value, purpose in resistors.values():
        by_value.setdefault(value, []).append("%s %s" % (tag, purpose))
    rows += [PartsRow(len(uses), "%s resistor, through-hole" % value, "; ".join(uses), status(None)) for value, uses in by_value.items()]
    rows += [PartsRow(None, "what feeds %s: a supply from off the board, not part of this list" % net, ", ".join(sorted(users)), None)
             for net, users in supplies.items()]
    return rows + [PartsRow(None, BREADBOARD_AND_WIRES, None, status(None))]


def _parts_table(board, design_parts, resistors, supplies, have):
    """The parts rows as Markdown table rows, with the legend."""
    cell = lambda text: " |" if text is None else " %s |" % text  # noqa: E731  a blank cell is one space between its bars
    return ["| qty | part | for | have |", "| --- | --- | --- | --- |"] + [
        "|%s %s |%s%s" % (cell(row.qty), row.part, cell(row.for_), cell(row.have))  # a part with no name prints as `None`, as it always did
        for row in parts_rows(board, design_parts, resistors, supplies, have)] + ["", LEGEND]


def page_parts(rows):
    """The parts to get as the page lists them (P1267): the breadboard and wires first, then each part and resistor as
    `qty × name`; no supply row, no `for` column, and no part that has no name."""
    return [BREADBOARD_AND_WIRES] + ["%d × %s" % (row.qty, row.part) for row in rows if row.qty and row.part]


def _supplies(circuit, parts):
    """{net name: the parts on it} for each point with a named net and no board pin: a supply from off the board,
    unless a part makes that net on the board (`circuit_ends.off_board_supplies`, P860)."""
    found = {}
    for point in circuit_ends.points(circuit):
        if point.nets and not any(component["name"] == BOARD_COMPONENT for component, _ in point.members):
            for net in circuit_ends.off_board_supplies(point.nets, parts):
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


#: The wiring of one build as data, for a page (P826): its steps ([wiring_steps.NumberedStep]) and what must be true before
#: power is applied (before_power.BeforePower), and the parts to get as display lines (`page_parts`, P1267). The sheet prints the same values.
WiringData = collections.namedtuple("WiringData", "steps before_power parts_lines")


def wiring_data(requirements_path, circuit_path=None, read=None):
    """WiringData for a requirements file whose project has been built with --keep (or its circuit). With no `read`, it
    reads the build and refuses as the sheet does (NotBuiltError)."""
    read = read or _read_build(requirements_path, circuit_path)
    parts = read.built.parts
    supplies = _supplies(read.circuit, parts)
    return WiringData(read.steps.numbered(), before_power_of(read),
                      page_parts(parts_rows(read.built.board, parts, read.resistors, supplies, None)))


def before_power_of(read):
    """The before_power.BeforePower of one build (`Read`): what the sheet, the page and show-layout (P888) say to check before power."""
    return before_power.BeforePower.of(read.built.parts, _supplies(read.circuit, read.built.parts))


def step_holes(requirements_path, read):
    """The `drawing.StepHoles` of `read` planned as the next build in the project plans it (`planned_layout.plan_in`: the
    person's moves, edits and wiring record), which is what the sheet, show-layout, `--web` and the MCP server give (P1267);
    None when the plan stopped or cannot be made, so that a page is written with its steps and no holes. It writes nothing."""
    try:
        planned = planned_layout.plan_in(read, Path(requirements_path).resolve().parent).planned
    except Exception:  # noqa: BLE001  a broken breadboard.json or layout record: the steps stand, with no holes
        return None
    return drawing.StepHoles.of(planned.layout, read.steps) if planned.layout else None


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
#: earlier parts not kept, the [WiringChange] since the sheet the board last had on the bench (none on a first design), `since`, its time (None when unknown), each end the drawing joins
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
    maker that fails removes the drawings beside the sheet, unless one holds parts (`_remove_earlier`), and raises."""
    try:
        scene = maker.make(planned.layout) if drawn else None
        return scene, [renderer.text(scene) for _, renderer in drawn]
    except Exception:
        for path, renderer in paths:
            _remove_earlier(path, renderer)
        raise


def _remove_earlier(path, renderer, keep_moves=True):
    """Remove the drawing `path` from an earlier build, which describes another one, except a breadboard.json that holds
    parts, which may hold the person's moves (P273), when `keep_moves`; a file that cannot be removed is left (P1725)."""
    if not (keep_moves and renderer is EDITABLE_DRAWING and holds_parts(path)):
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)  # the earlier drawing is removed


def _written_or_not(drawn, texts):
    """([(path, renderer)] written, [NotWritten]) for the drawings in `drawn`, each through `store.replace_file`, so a
    refused write leaves no half file (P1725). A refused drawing's earlier file is removed unless it holds parts;
    one written before it stays, since the new breadboard.json holds the person's moves."""
    written, refused = [], []
    for (path, renderer), text in zip(drawn, texts):
        try:
            store.replace_file(path, text)
            written.append((path, renderer))
        except OSError as stopped:
            _remove_earlier(path, renderer)
            refused.append(drawing.NotWritten(path, renderer, refusal_code(stopped), None, str(stopped)))
    return written, refused


def write(requirements_path, out, circuit_path=None, acted_at=None):
    """Write the sheet to `out`, and each drawing beside it when the layout can be planned; what `check_spine --keep`
    calls beside the kept board. The layout is planned once, and its scene made once, which both drawings, the sheet's
    color line and the record's colors read (P969). A drawing left from an earlier build is removed, since it
    describes another one. `acted_at` is the time the person last acted on a sheet (P1745): the later of the newest board log and the check-firmware record, None with neither. It moves the base of the list of changes. The record beside the sheet is staged, the sheet is written, then the record is put in place."""
    read = _read_build(requirements_path, circuit_path)
    paths = [(Path(out).parent / renderer.FILE_NAME, renderer) for renderer in DRAWING_RENDERERS]
    log_store = bench_changes.WiringLogStore(Path(out).parent)
    # the earlier breadboard.json and record are read here, before the new ones overwrite them
    # the layout record is the project's, beside the requirements file, wherever the sheet goes (P1237 L3)
    edits = planned_layout.read_edits(Path(requirements_path).resolve().parent)
    planned, earlier_path, record = planned_layout.plan_in(read, Path(out).parent, edits)
    drawn, not_written = _drawn_or_not(paths, planned)
    scene, texts = _texts(drawn, paths, planned, SCENE_MAKER)
    planned, seated, colors = planned._replace(scene=scene), read.steps.anchored(), scene.colors() if scene else {}
    new_record = bench_changes.WiringLog.from_build(seated, colors, record, _spark_jumpers(
        planned, earlier_path, record), bench_changes.SheetTimes(log_store.now(), acted_at))
    changes = bench_changes.changes_between(new_record.base, seated, colors) if new_record.base else []
    if not Path(out).parent.is_dir():
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), str(out))
    staged = log_store.stage(new_record)
    try:
        store.replace_file(out, sheet(requirements_path, read=read, planned=planned, change_lines=_change_lines(record, new_record, changes)))
        log_store.commit(staged)
    finally:
        staged.remove()
    for refused in not_written:
        # a board Wokwi has no part for describes no earlier board's moves (P412); a plan that stopped keeps them (P273)
        _remove_earlier(refused.path, refused.renderer, refused.code != drawing.NO_WOKWI_PART)  # a drawing left from an earlier build describes another one
    drawn, failed = _written_or_not(drawn, texts)
    not_written += failed
    since = new_record.base.at if new_record.base else None
    if not planned.layout:
        return WriteResult(Path(out), [], not_written, [], changes, since=since)
    return WriteResult(Path(out), drawn, not_written, planned.not_kept, changes, planned.differs,
                       drawing_catalog.find_board_px(planned.layout).get("source"), since)
