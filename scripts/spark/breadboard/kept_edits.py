"""
The layout record's part edits on a breadboard (P1237 L3, D6): a Decorator of a part placement that claims each edit
first, in the record's order, through the one place check (`layout_edits.claim_part_edits`), and hands every other part
to the placement it wraps (first fit, or kept moves' placement). The bound spark keeps parts right of is column 0 for an
edit, so a person may put a part anywhere spark's rules allow; the body bound, the tall row and a free hole for a jumper
stay. A resistor is not editable: its id is its order in the circuit, and its row is known only at its place.

    EditKeepingPartPlacement(placement, edits, geometry, catalog)   a Strategy for BreadboardPlanner
"""

from collections.abc import Mapping

from spark.breadboard import drawing
from spark.breadboard import place_rules
from spark.breadboard.breadboard_codes import RESISTOR_NOT_EDITABLE
from spark.breadboard.kept_moves import RESISTOR_TYPE
from spark.breadboard.part_footprint import BreadboardFootprints
from spark.layout.layout_edits import claim_part_edits
from spark.layout.placement import NotHereResult


class _PlanFootprints(Mapping):
    """Value: {part id: Footprint} of the parts a plan holds but its resistors, each made when it is first read."""

    def __init__(self, catalog, footprints):
        self.catalog, self.footprints = catalog, footprints
        self.ids = [part for part, drawn in catalog.items() if drawn.type != RESISTOR_TYPE]

    def __getitem__(self, part):
        if part not in self.ids:
            raise KeyError(part)
        return self.footprints.of(self.catalog[part].type)

    def __iter__(self):
        return iter(self.ids)

    def __len__(self):
        return len(self.ids)


class EditKeepingPartPlacement(drawing.PartPlacement):
    """
    Strategy: each part with a layout edit at its edited place when the place check passes, else what `placement` gives.
    Built for one plan: `reserve_first` claims the edits, then calls the wrapped placement's. `refused` is {part id:
    NotHereResult} for each edit the plan did not keep, with its Code and facts.
    """

    def __init__(self, placement, edits, geometry, catalog):
        self.placement, self.edits, self.geometry, self.catalog = placement, tuple(edits), geometry, catalog
        self.reserved, self.refused = {}, {}

    def reserve_first(self, ledger):
        editable = []
        for edit in self.edits:
            drawn = self.catalog.get(edit.part)
            if drawn is None:
                editable.append(edit)
            elif drawn.type == RESISTOR_TYPE:
                self.refused[edit.part] = NotHereResult(RESISTOR_NOT_EDITABLE, {"part": edit.part})
            else:
                editable.append(edit)
        footprints = _PlanFootprints(self.catalog, BreadboardFootprints(self.geometry))
        claimed, refused = claim_part_edits(editable, ledger, footprints, self._check)
        self.refused.update(refused)
        for part, holes in claimed.items():
            drawn = self.catalog[part]
            self.reserved[part] = drawing.placed_part(part, drawn, self.geometry.part(drawn.type), holes)
        self.placement.reserve_first(ledger)

    def _check(self, part):
        """The breadboard's rules of an edited place, with spark's bound at column 0."""
        part_px = self.geometry.part(self.catalog[part].type)
        return place_rules.breadboard_check(self.geometry, part_px, 0)

    def place(self, part_id, drawn, ledger, after=0, pinned=None):
        kept = self.reserved.pop(part_id, None)
        return kept if kept is not None else self.placement.place(part_id, drawn, ledger, after, pinned)
