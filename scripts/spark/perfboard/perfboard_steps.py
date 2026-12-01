"""The steps of a perfboard (P1500): one, lay the board on the bench. `PerfboardSteps.numbered()` gives them as the
breadboard's steps are given, so the layout area's `JsonScene` reads both the same way."""

from spark.breadboard.wiring_steps import NumberedStep
from spark.perfboard import perfboard_codes as words

# --- MVP ---
class PerfboardSteps:
    """Value: the steps of a bare perfboard `surface` (a PerfboardSurface): `numbered()` gives [NumberedStep], from 1."""

    def __init__(self, surface):
        self.surface = surface

    def numbered(self):
        last_row = chr(ord("a") + self.surface.rows - 1)
        return [NumberedStep(1, words.STEP_ONE % (self.surface.name, self.surface.record, last_row, self.surface.columns), None)]
# --- end MVP ---
