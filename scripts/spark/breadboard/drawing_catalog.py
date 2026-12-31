"""
What the drawn breadboard draws each component as: the catalog of a build, from the records, as `DrawnPart`s keyed by the
name the steps use, and what a planned layout says of its board. It writes no file. `sheet` plans with it (P267).
"""

import re

from spark.design import board_components
from spark.breadboard import part_shape
from spark.breadboard import drawing
from spark.breadboard import wiring_steps

#: Ohms by a resistance's suffix, for the value Wokwi's resistor takes.
OHMS = {"": 1, "k": 1000, "M": 1000000}


def to_ohms(resistance):
    """'330Ω' or '10kΩ' as Wokwi's resistor value, in ohms."""
    found = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([kM]?)\s*Ω?", resistance or "")
    if not found:
        return ""
    ohms = float(found.group(1)) * OHMS[found.group(2)]
    return str(int(ohms)) if ohms == int(ohms) else str(ohms)


def resistor_part(ohms):
    """The `DrawnPart` of a circuit's resistor: Wokwi's resistor of `ohms`, its pins `1` and `2`."""
    return drawing.DrawnPart("wokwi-resistor", {"value": ohms}, {"1": "1", "2": "2"})


#: The source that draws a module with no Wokwi part from its record's physical block (P945).
MODULE_SOURCE = part_shape.ModuleShapeSource()
#: The drawn type of a module drawn from its record, filled with the record's id.
MODULE_TYPE = "spark-module-%s"


def describe_parts(read, geometry, modules=MODULE_SOURCE):
    """A drawing.Catalog: {component as the steps name it: how Wokwi draws it}, from the records. The board's pins come
    from the first shape source that places it (`part_shape`), or NotDrawnError with a code says why none does. A board
    whose Wokwi pins are not its printed labels names no pins, so the drawing says which pin it cannot find. A part with
    no Wokwi part is drawn from its record by `modules`, each pin mapped to its printed pad; one that `modules` declines
    goes into the catalog's `undrawn` with its record id. `geometry` must be Wokwi's own."""
    board = read.built.board
    source = part_shape.find_source(board, part_shape.sources_for(geometry.data["parts"]))
    catalog = drawing.Catalog({wiring_steps.THE_BOARD: drawing.DrawnPart(
        board.get("wokwi_part_type") or board.get("id"), {}, source.find_pin_names(board), board)})
    for part in read.built.parts:
        component = board_components.component_name(part)
        if drawing.drawn_part_of(part):
            catalog[component] = drawing.drawn_part_of(part)
        elif modules.describe_part(part) is not None:
            catalog[component] = drawing.DrawnPart(MODULE_TYPE % part["id"], {}, modules.find_pin_names(part), part)
        else:
            catalog.undrawn[component] = part["id"]
    for tag, value, _ in read.resistors.values():
        catalog[tag] = resistor_part(to_ohms(value))
    return catalog


def record_parts(read, modules=MODULE_SOURCE):
    """{drawn type: part_px} of each part with no Wokwi part that `modules` draws from its record: what the geometry
    must also know before the planner places them. Raises NotDrawnError for a record that lacks a fact or disagrees."""
    found = {}
    for part in read.built.parts:
        if not drawing.wokwi_of(part).get("part"):
            part_px = modules.describe_part(part)
            if part_px is not None:
                found[MODULE_TYPE % part["id"]] = part_px
    return found


def ground_choices(board, geometry, catalog):
    """[(geometry, catalog)], one per ground pin that a step to the board's GND may use, the drawn one first: each pad of the board's record on
    the ground rail that has a pin in the drawing (a doubtful pad has none). A board with one ground pin has one choice, itself."""
    drawn, power = catalog[wiring_steps.THE_BOARD], board.get("power_pads") or {}
    part_px, first = geometry.part(drawn.type), drawn.pins.get("GND")
    pads = [pad for pad in drawn.pins if pad not in ("GND", first) and (power.get(pad) or {}).get("rail") == "ground"]
    found = [(geometry, catalog)]
    for pad in pads:
        other = drawing.Catalog({**catalog, wiring_steps.THE_BOARD: drawn._replace(pins=dict(drawn.pins, GND=pad))}, catalog.undrawn)
        found.append((geometry.with_part(drawn.type, dict(part_px, ground=pad)), other))
    return found


def find_board_px(layout):
    """The part_px the layout drew its board from, {} when it drew none."""
    return next((layout.geometry.part(part.type) for part in layout.parts if part.id == wiring_steps.THE_BOARD), {})


def board_lines(layout):
    """What the sheet says of a board drawn from its own record, as lines: which pad GND is, why the doubtful pads are not
    used, and that the picture is not verified. [] for any other board."""
    part_px = find_board_px(layout)
    lines = []
    if part_px.get("ground"):
        doubtful = " and ".join(part_px["doubtful"])
        lines.append("On the board, GND is the pad %s.%s" % (part_px["ground"], " The pads %s are not used (the record says "
                                                                "they may have no net)." % doubtful if doubtful else ""))
    if part_px.get("notes"):
        lines.append("Hold your board to the picture. If the pins sit on the other side, tell spark.")
    return lines
