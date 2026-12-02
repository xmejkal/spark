"""The steps of a perfboard (P1500, P1359 S2, P1501): one, lay the perfboard on the bench, then one for each part placed on it,
then one for each solder trail and each jumper.
`PerfboardSteps.numbered()` gives them as the breadboard's steps are given, so the layout area's `JsonScene` reads both the
same way."""

from spark.breadboard.wiring_steps import NumberedStep
from spark.layout.joins import BARE_WIRE, JUMPER
from spark.perfboard import perfboard_codes as words

# --- MVP ---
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
        steps = [NumberedStep(1, words.STEP_ONE % (self.surface.name, self.surface.record, last_row, self.surface.columns), None)]
        for number, part in enumerate(self.parts, 2):
            pads = sorted(part.holes.values(), key=lambda hole: (hole.cell[1], hole.cell[0]))
            steps.append(NumberedStep(number, words.PART_STEP % (part.id, ", ".join(hole.name for hole in pads)), None))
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
                                   words.TRAIL_TURNS % ", ".join(turns) if turns else "")
        return text + (words.BARE_WIRE_STEP if join.kind == BARE_WIRE else "")

    def put_in(self):
        return {(part.id, None): number for number, part in enumerate(self.parts, 2)}
# --- end MVP ---
