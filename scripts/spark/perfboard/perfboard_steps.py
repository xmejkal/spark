"""The steps of a perfboard (P1500, P1359 S2): one, lay the perfboard on the bench, then one for each part placed on it.
`PerfboardSteps.numbered()` gives them as the breadboard's steps are given, so the layout area's `JsonScene` reads both the
same way."""

from spark.breadboard.wiring_steps import NumberedStep
from spark.perfboard import perfboard_codes as words

# --- MVP ---
class PerfboardSteps:
    """Value: the steps of a perfboard `surface` (a PerfboardSurface) with the parts of `layout` (a SceneLayout, or None for
    a plan that stopped, which holds the board's step only): `numbered()` gives [NumberedStep], from 1, and `put_in()` gives
    {(part id, None): the number of the step that puts the part in}, which `JsonScene` gives each pin."""

    def __init__(self, surface, layout):
        self.surface = surface
        self.parts = layout.parts if layout else ()

    def numbered(self):
        last_row = chr(ord("a") + self.surface.rows - 1)
        steps = [NumberedStep(1, words.STEP_ONE % (self.surface.name, self.surface.record, last_row, self.surface.columns), None)]
        for number, part in enumerate(self.parts, 2):
            pads = sorted(part.holes.values(), key=lambda hole: (hole.cell[1], hole.cell[0]))
            steps.append(NumberedStep(number, words.PART_STEP % (part.id, ", ".join(hole.name for hole in pads)), None))
        return steps

    def put_in(self):
        return {(part.id, None): number for number, part in enumerate(self.parts, 2)}
# --- end MVP ---
