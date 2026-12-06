"""The steps of a perfboard (P1500, P1359 S2, P1501): one, lay the perfboard on the bench, then one for each part placed on it,
then one for each solder trail and each jumper.
`PerfboardSteps.numbered()` gives them as the breadboard's steps are given, so the layout area's `JsonScene` reads both the
same way."""

from spark.breadboard.part_captions import PartCaption
from spark.breadboard.wiring_steps import RESISTOR, RESISTOR_END, THE_BOARD, NumberedStep
from spark.layout.hole_runs import fewest_runs
from spark.layout.joins import BARE_WIRE, JUMPER
from spark.layout.json_scene import PIN_WORDS
from spark.layout.layout_codes import article, names_list
from spark.sourcing.part_records import marks_of
from spark.perfboard import perfboard_codes as words

# --- MVP ---
def listed(items):
    """Words in a list: "7", "7 and 9", "7, 8 and 9" (the layout's `names_list`, which takes strings)."""
    return names_list([str(item) for item in items])


def name_numbers(numbers):
    """A list of step numbers in words, with its noun: ("step", "7"), ("steps", "7 and 9")."""
    return (words.STEP_ONE_WORD if len(numbers) == 1 else words.STEPS_WORD), listed(numbers)


def pad_runs(holes):
    """The runs of `holes` that `name_pads` writes, each a list of holes (P1538): down the columns or along the rows, the way with
    fewer pieces. A run shorter than SHORTEST_RUN is a piece of its own holes."""
    return fewest_runs(list(holes), lambda hole: hole.cell, words.SHORTEST_RUN)


def name_pads(holes):
    """The pads of `holes` in words (P1529): a line of three or more neighbouring pads as "a1 to n1", the others by name,
    "pads" once, ", " between and " and " before the last, and "pad" for one: "pads a1 to n1 and a10 to r10". The direction,
    down the columns or along the rows, is the one with fewer pieces. No holes give "". A run never turns or skips a pad."""
    holes = list(holes)
    pieces = []
    for run in pad_runs(holes):
        if len(run) >= words.SHORTEST_RUN:
            pieces.append(words.PAD_RUN % (run[0].name, run[-1].name))
        else:
            pieces.extend(hole.name for hole in run)
    return pad_words(pieces, len(holes)) if pieces else ""


def net_name(join):
    """The name of the net of a trail (P1563): its board pin, else the end it meets."""
    return join.net or join.ends[-1]


def resistor_values(points):
    """{resistor tag: its value ("330Ω", or "")} of the ends of `points` (P1538)."""
    return {end.component: end.value for point in points for end in point.ends if end.kind == RESISTOR}


def pad_words(pieces, count):
    """`pieces` (pad names, or runs of them) as one noun phrase for `count` pads (P1539): "pad o12", "pads a11 and d11"."""
    return (words.PAD_ONE if count == 1 else words.PADS) % listed(pieces)


class PartPlaceWords:
    """Value: the step that puts one part on the perfboard (P1538), from its `contacts` (drawing_match.contacts_of: [(part,
    joined pins)]) and `resistors` ({tag: value}). A part with a run of SHORTEST_RUN pads or more is a module: its pads, and its
    first pin of each run. Any other part: each of its pins in its pads, a joined pair once. Last each mark of its record by its pad."""

    def __init__(self, contacts, resistors):
        self.contacts, self.resistors = contacts, resistors

    def words(self, part):
        key = "the board" if part.id == THE_BOARD else part.id
        pads = name_pads(part.holes.values())
        runs = pad_runs(part.holes.values())
        if any(len(run) >= words.SHORTEST_RUN for run in runs):
            pin_of = {hole: pin for pin, hole in part.holes.items()}
            where = ", ".join(PIN_WORDS % (part.name_of(pin_of[run[0]]), name_pads(run[:1])) for run in runs)
            return words.MODULE_STEP % (key, self._title(part), pads, where)
        text = ", ".join(self._pins(part)) + "".join(", " + mark for mark in self._marks(part))
        return words.PART_STEP % (key, self._title(part), text)

    def _title(self, part):
        if part.id in self.resistors:
            noun = words.RESISTOR_NOUN % self.resistors[part.id] if self.resistors[part.id] else words.RESISTOR_BARE
        else:
            name, named = PartCaption.words(part)
            noun = name if named else ""
        return words.TITLE % (article(noun), noun) if noun else ""

    def _pins(self, part):
        """Each contact group once, in the order of the part's holes, as "label in pads": the pin the record names, else the first."""
        said, pieces = set(), []
        for pin in part.holes:
            group = next((pins for placed, pins in self.contacts if placed.id == part.id and pin in pins), [pin])
            group = [one for one in group if one in part.holes]
            if group[0] in said:
                continue
            said.update(group)
            label = next((one for one in group if one in dict(part.names)), group[0])
            label = RESISTOR_END % label if part.id in self.resistors else part.name_of(label)
            pieces.append(PIN_WORDS % (label, name_pads(part.holes[one] for one in group)))
        return pieces

    @staticmethod
    def _marks(part):
        names = {part.name_of(pin): pin for pin in part.holes}
        return [words.MARK_STEP % (said, name_pads([part.holes[names[pin]]])) for pin, said in marks_of(part.record).items() if pin in names]


class PerfboardSteps:
    """Value: the steps of a perfboard `surface` (a PerfboardSurface) with the parts of `layout` (a SceneLayout, or None for
    a plan that stopped, which holds the board's step only): `numbered()` gives [NumberedStep], from 1, the trails after the
    parts in the layout's order, and `put_in()` gives {(part id, None): the number of the step that puts the part in}, which
    `JsonScene` gives each pin."""

    def __init__(self, surface, layout, contacts=(), resistors=None, links=()):
        self.place = PartPlaceWords(contacts, resistors or {})
        self.links = links
        self.surface = surface
        self.parts = layout.parts if layout else ()
        self.trails = layout.joins if layout else ()  # the joins: trails and jumpers

    def numbered(self):
        last_row = chr(ord("a") + self.surface.rows - 1)
        steps = [NumberedStep(1, words.STEP_ONE % (self.surface.title, last_row, self.surface.columns), None)]
        for number, part in enumerate(self.parts, 2):
            steps.append(NumberedStep(number, self.place.words(part), None))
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
        text += "".join(words.LINK_STEP % (link.part, pad_words([hole.name for hole in link.holes], len(link.holes)), net_name(link.via), link.via.step, link.part)
                        for link in self.links if link.step == join.step)
        return text + "".join(words.TIGHT_PAD_STEP % (hole.name, self._net_of(beside), beside.name) for hole, beside in join.tight)

    def _net_of(self, hole):
        """The name of the net of the trail through `hole` (P1563): its board pin, else the end it meets."""
        return next(net_name(join) for join in self.trails if hole in join.holes[1:-1])

    def put_in(self):
        return {(part.id, None): number for number, part in enumerate(self.parts, 2)}
# --- end MVP ---
