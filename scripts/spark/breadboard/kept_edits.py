"""
The layout record's part edits on a breadboard (P1237 L3, D6): a Decorator of a part placement that claims each edit
first, in the record's order, through the one place check (`layout_edits.EditKeepingPartPlacement`, with the breadboard's
rules), and hands every other part to the placement it wraps (first fit, or kept moves' placement). The bound spark keeps parts right of is column 0 for an
edit, so a person may put a part anywhere spark's rules allow; the body bound, the tall row and a free hole for a jumper
stay. A resistor is not editable: its id is its order in the circuit, and its row is known only at its place.

    BreadboardPartEditRules(geometry, catalog)                      the rules that `EditKeepingPartPlacement` asks of the breadboard
    edit_findings(edits, refused, default_code)                     {part: Finding} of each edit not kept
    name_edits_not_kept(findings)                                   [NotKeptResult], each in the layout record
"""

from spark.breadboard import drawing
from spark.breadboard import place_rules
from spark.breadboard.breadboard_codes import RESISTOR_NOT_EDITABLE
from spark.breadboard.kept_moves import MESSAGES, RESISTOR_TYPE, NotKeptResult
from spark.breadboard.part_footprint import BreadboardFootprints
from spark.core.outcomes import PROBLEMS
from spark.core.result import Finding
from spark.layout.layout_edits import RECORD_FILE, PartEditRules, PlanFootprints, refused_findings
from spark.layout.placement import NotHereResult


#: The fix of an edit kept in a plan that had no room.
EDIT_NO_ROOM_FIX = "pick another place, or put a part back in spark's place: the breadboard has no room with your edits"


class BreadboardPartEditRules(PartEditRules):
    """Strategy: the breadboard's part edit rules: a resistor is not editable, a part's rules are the breadboard's with spark's
    bound at column 0, and a claim is `drawing.placed_part`."""

    def __init__(self, geometry, catalog):
        self.geometry, self.catalog = geometry, catalog
        self.footprints = PlanFootprints(catalog, BreadboardFootprints(geometry), RESISTOR_TYPE)

    def refusal(self, part):
        drawn = self.catalog.get(part)
        if drawn is not None and drawn.type == RESISTOR_TYPE:
            return NotHereResult(RESISTOR_NOT_EDITABLE, {"part": part})
        return None

    def check(self, part):
        """The breadboard's rules of an edited place, with spark's bound at column 0."""
        part_px = self.geometry.part(self.catalog[part].type)
        return place_rules.breadboard_check(self.geometry, part_px, 0)

    def placed(self, part, holes):
        drawn = self.catalog[part]
        return drawing.placed_part(part, drawn, self.geometry.part(drawn.type), holes)


def edit_findings(edits, refused, default_code=None):
    """{part: Finding}, a problem, in the record's order, for each of `edits` the plan did not keep: one in `refused`
    ({part: NotHereResult}) with its Code and filled fix, every other with `default_code` (kept_moves.NO_ROOM, a plan
    with no room), or none when it is None."""
    found = refused_findings(edits, refused)
    if not default_code:
        return found
    return {edit.subject: found.get(edit.subject) or Finding.of(PROBLEMS, edit.subject, default_code, MESSAGES[default_code], EDIT_NO_ROOM_FIX)
            for edit in edits}


def name_edits_not_kept(findings):
    """[NotKeptResult] of `edit_findings`, each in the layout record, as a rebuild names a move not kept."""
    return [NotKeptResult(found.subject, found.code, found.sentence, str(RECORD_FILE)) for found in findings.values()]
