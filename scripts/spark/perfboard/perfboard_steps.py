"""The steps of a perfboard (P1500, P1359 S2, P1501): one, lay the perfboard on the bench, then one for each part placed on it,
then one for each solder trail and each jumper.
`PerfboardSteps.numbered()` gives them as the breadboard's steps are given, so the layout area's `JsonScene` reads both the
same way."""

from spark.breadboard.wiring_steps import NumberedStep
from spark.layout.hole_runs import fewest_runs
from spark.layout.joins import BARE_WIRE, JUMPER
from spark.layout.layout_codes import names_list
from spark.perfboard import perfboard_codes as words

# --- MVP ---
def listed(items):
    """Words in a list: "7", "7 and 9", "7, 8 and 9" (the layout's `names_list`, which takes strings)."""
    return names_list([str(item) for item in items])


def name_numbers(numbers):
    """A list of step numbers in words, with its noun: ("step", "7"), ("steps", "7 and 9")."""
    return (words.STEP_ONE_WORD if len(numbers) == 1 else words.STEPS_WORD), listed(numbers)


def name_pads(holes):
    """The pads of `holes` in words (P1529): a line of three or more neighbouring pads as "a1 to n1", the others by name,
    "pads" once, ", " between and " and " before the last, and "pad" for one: "pads a1 to n1 and a10 to r10". The direction,
    down the columns or along the rows, is the one with fewer pieces. No holes give "". A run never turns or skips a pad."""
    holes = list(holes)
    pieces = []
    for run in fewest_runs(holes, lambda hole: hole.cell, words.SHORTEST_RUN):
        if len(run) >= words.SHORTEST_RUN:
            pieces.append(words.PAD_RUN % (run[0].name, run[-1].name))
        else:
            pieces.extend(hole.name for hole in run)
    return pad_words(pieces, len(holes)) if pieces else ""


def pad_words(pieces, count):
    """`pieces` (pad names, or runs of them) as one noun phrase for `count` pads (P1539): "pad o12", "pads a11 and d11"."""
    return (words.PAD_ONE if count == 1 else words.PADS) % listed(pieces)


class PerfboardSteps:
    """Value: the steps of a perfboard `surface` (a PerfboardSurface) with the parts of `layout` (a SceneLayout, or None for
    a plan that stopped, which holds the board's step only): `numbered()` gives [NumberedStep], from 1, the trails after the
    parts in the layout's order, and `put_in()` gives {(part id, None): the number of the step that puts the part in}, which
    `JsonScene` gives each pin."""

    def __init__(self, surface, layout):
        self.surface = surface
        self.parts = layout.parts if layout else ()
        self.trails = layout.joins if layout else ()  # the joins: trails and jumpers

    def numbered(self):
        last_row = chr(ord("a") + self.surface.rows - 1)
        steps = [NumberedStep(1, words.STEP_ONE % (self.surface.title, last_row, self.surface.columns), None)]
        for number, part in enumerate(self.parts, 2):
            steps.append(NumberedStep(number, words.PART_STEP % (part.id, name_pads(part.holes.values())), None))
        for number, join in enumerate(self.trails, len(self.parts) + 2):
            steps.append(NumberedStep(number, self._join_words(join), None))
        return steps

    def _join_words(self, join):
        """The step of one join. A jumper: its two joints. A trail: where it starts and meets, the pads it turns at, and the
        tinned wire of a bare wire."""
        holes = join.holes
        if join.kind == JUMPER:
            return words.JUMPER_STEP % (holes[0].name, join.ends[0], holes[-1].name, join.ends[-1])
        turns = [here.name for before, here, after in zip(holes, holes[1:], holes[2:])
                 if (here.cell[0] - before.cell[0], here.cell[1] - before.cell[1]) != (after.cell[0] - here.cell[0], after.cell[1] - here.cell[1])]
        text = words.TRAIL_STEP % (holes[0].name, join.ends[0], holes[-1].name, join.ends[-1],
                                   words.TRAIL_TURNS % pad_words(turns, len(turns)) if turns else "")
        text += words.BARE_WIRE_STEP if join.kind == BARE_WIRE else ""
        text += words.UNDER_PART_STEP % listed(join.under) if join.under else ""
        return text + "".join(words.TIGHT_PAD_STEP % (hole.name, self._net_of(beside), beside.name) for hole, beside in join.tight)

    def _net_of(self, hole):
        """The name of the net of the trail through `hole` (P1563): its board pin, else the end it meets."""
        return next(join.net or join.ends[-1] for join in self.trails if hole in join.holes[1:-1])

    def put_in(self):
        return {(part.id, None): number for number, part in enumerate(self.parts, 2)}
# --- end MVP ---
