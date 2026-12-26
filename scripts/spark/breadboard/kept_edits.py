"""
The layout record's part edits on a breadboard (P1237 L3, D6): a Decorator of a part placement that claims each edit
first, in the record's order, through the one place check (`layout_edits.EditKeepingPartPlacement`, with the breadboard's
rules), and hands every other part to the placement it wraps (first fit, or kept moves' placement). The bound spark keeps parts right of is column 0 for an
edit, so a person may put a part anywhere spark's rules allow; the body bound, the tall row and a free hole for a jumper
stay. A resistor is not editable: its id is its order in the circuit, and its row is known only at its place.

    BreadboardPartEditRules(geometry, catalog)                      the rules that `EditKeepingPartPlacement` asks of the breadboard
    BreadboardJoinEditRules()                                       the rules that `EditKeepingJoinRouter` asks of the breadboard (P1237 L4)
    edit_findings(edits, refused, default_code)                     {part: Finding} of each edit not kept
    name_edits_not_kept(findings)                                   [NotKeptResult], each in the layout record
"""

from spark.breadboard import drawing
from spark.breadboard import place_rules
from spark.breadboard.breadboard_codes import JUMPER_HOLES, RESISTOR_NOT_EDITABLE
from spark.breadboard.kept_moves import MESSAGES, RESISTOR_TYPE, NotKeptResult
from spark.breadboard.part_footprint import BreadboardFootprints
from platform_base.core.outcomes import PROBLEMS
from platform_base.core.result import Finding
from spark.layout.layout_codes import HOLE_TAKEN, JOIN_OFF_GROUP, WHERE_HOLE, WHERE_HOLES, WHERE_LIST, join_subject
from spark.layout.layout_edits import RECORD_FILE, JoinEditRules, PartEditRules, PlanFootprints, NamedFootprints, refused_findings
from spark.layout.placement import NotHereResult


#: The fix of an edit kept in a plan that had no room.
EDIT_NO_ROOM_FIX = "pick another place, or put a part back in spark's place: the breadboard has no room with your edits"


class BreadboardPartEditRules(PartEditRules):
    """Strategy: the breadboard's part edit rules: a resistor is not editable, a part's rules are the breadboard's with spark's
    bound at column 0, and a claim is `drawing.placed_part`."""

    def __init__(self, geometry, catalog):
        self.geometry, self.catalog = geometry, catalog
        self.footprints = NamedFootprints(PlanFootprints(catalog, BreadboardFootprints(geometry), RESISTOR_TYPE), catalog)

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


class BreadboardJoinEditRules(JoinEditRules):
    """Strategy (P1237 L4): the breadboard's join edit rules. A join is a jumper, held through two holes, one in each of the
    groups the planned jumper joins, both free; a jumper that ends in a held hole takes the nearest free hole of its row."""

    def hold(self, edit, join, ledger):
        groups = sorted((join.one.group, join.other.group))
        if len(edit.holes) != 2 or len(set(edit.holes)) != 2:
            return NotHereResult(JUMPER_HOLES, {"groups": " and ".join(groups)})
        holes = {hole.name: hole for hole in ledger.surface.holes}
        found = [holes[name] for name in edit.holes]
        if sorted(hole.group for hole in found) != groups:
            return NotHereResult(JOIN_OFF_GROUP, {"groups": " and ".join(groups), "free": self._free_of(groups, ledger),
                                                  **self._page_facts(groups, found, join, ledger)})
        taken = next((hole for hole in found if not ledger.is_free(hole)), None)
        if taken:
            return NotHereResult(HOLE_TAKEN, {"hole": taken.name, "by": ledger.taken[taken.name]})
        for hole in found:
            ledger.claim(hole, join_subject(join.ends))
        return join.with_holes(found)

    @staticmethod
    def allowed_holes(end, holes, is_free):
        """The names of the holes `end` (a Hole of a jumper) may take (P1746): its own, and each hole of its group that `is_free` says is free.
        The rule of `hold`, which asks the ledger the same; the scene lists it for the view, and the page words of a refusal name its letters."""
        return [hole.name for hole in holes if hole.group == end.group and (hole.name == end.name or is_free(hole))]

    def _page_facts(self, groups, found, join, ledger):
        """The facts of the page words of join_off_group (`layout_codes.ON_PAGE`): the `row` the new hole belongs in, and `where` in it. The drag sends the
        new hole first, so the hole that stays is the second: its group is one of the join's, and the new hole belongs in the other. {} when the second
        hole is in neither group, or the group is a rail (which has no row)."""
        if found[1].group not in groups:
            return {}
        stay = next(group for group in groups if group != found[1].group)
        end = join.one if join.one.group == stay else join.other
        if not end.column:
            return {}
        letters = [name.rsplit(".", 1)[-1] for name in self.allowed_holes(end, ledger.surface.holes, ledger.is_free)]
        return {"row": end.column, "where": self.where(letters)}

    @staticmethod
    def where(letters):
        """The page words of the holes `letters` (in the row's order): "hole a", "one of holes a to d" for a run of three or more, else
        "one of holes a, c and e" (the P1746 review: a row with taken holes between is no run)."""
        if len(letters) == 1:
            return WHERE_HOLE % letters[0]
        run = len(letters) > 2 and all(ord(b) - ord(a) == 1 for a, b in zip(letters, letters[1:]))
        return WHERE_HOLES % (letters[0], letters[-1]) if run else WHERE_LIST % (", ".join(letters[:-1]), letters[-1])

    def reroute(self, join, held, ledger):
        by = "jumper %d" % join.step
        one, other = (ledger.claim_free_hole(hole.group, by, hole.x) if hole.name in held else hole for hole in join.holes)
        return join._replace(one=one, other=other, route=()) if (one, other) != join.holes else join

    @staticmethod
    def _free_of(groups, ledger):
        """A free hole of each of `groups`, a hole a wire can leave first, as the words of a fix: `20b.j and 32t.a`."""
        found = []
        for group in groups:
            free = [hole for hole in ledger.surface.holes if hole.group == group and ledger.is_free(hole)]
            free = [hole for hole in free if not ledger.walled(hole)] or free
            found.append(free[0].name if free else "no free hole in " + group)
        return " and ".join(found)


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
