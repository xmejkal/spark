"""
Each drawn part's words on the breadboard picture outside its body (P953, #1359): its caption, the human name from its
record (`PartCaption`, placing a `Label`), and its line of the note under the picture (`PartNotes`). The scene maker
(`breadboard_scene`) places the captions after the wires and their pills and writes each part's line of the note, and
`svg_diagram` draws them; nothing here draws.
"""

import collections

from spark.layout.label_placer import Label, LabelPlacer, LightBox


#: Value: the rail boxes a caption keeps off (P1955): `holes`, those of every rail hole, and `lines`, those of every rail line.
RailBoxes = collections.namedtuple("RailBoxes", "holes lines")


class PartCaption:
    """
    Service: places each part's caption (P953), its human name outside its body, for the scene maker: the record's `name` up to its first
    comma, else the record's id, else the part's own id. It lies GAP px above the body, left-aligned with it; below the
    body when anything it must keep clear of is in that box: a body, a printed letter, number or rail sign, a wire, an
    end dot, a pill or a caption placed before it, by CLEAR px. When both are taken, it moves out a pitch at a time
    above and below, still at the body's left edge, up to FARTHEST pitches, so it stays by its own body and is never
    read as a pill's words (the review of PR #1379); only then do the same tries slide right a pitch at a time along
    the body. Then, with no such place free, the nearest free place within FARTHEST pitches of the body, first clear
    of everything, then over a printed letter, number or rail sign (`LabelPlacer.place_near`, P1512). With no free
    place at all, the caption sits above its body, left-aligned. The canvas holds it wherever it lies. Given the board's
    outline as `bounds` (P2039), every try and near place must lie inside it; with none inside, clear or over a printed
    mark, a clear near place outside it comes before the place above the body.
    A caption keeps off every rail hole (`rails.holes`) and lies on a rail line (`rails.lines`) only when no clear place is left (P1955); it is `free` when it meets neither.
    """

    #: The space between a caption and its body, and the space it keeps from everything else, in px; its font weight.
    GAP, CLEAR, WEIGHT = 4.8, 1.0, "600"
    #: The most pitches a caption moves out from its body's edge: 9 lifts the walk's board caption over the top rails
    #: and the wires that leave its pads.
    FARTHEST = 9

    def __init__(self, measure, pitch):
        """`measure` (a LabelMeasure) gives each caption's size and width; `pitch` is the board's, in px."""
        self.measure, self.pitch = measure, pitch

    @staticmethod
    def words(part):
        """(the caption's words, True when they are the record's name)."""
        record = part.record if isinstance(part.record, dict) else {}
        name = record.get("name").split(",")[0].strip() if isinstance(record.get("name"), str) else ""
        return (name, True) if name else (record.get("id") or part.id, False)

    def place(self, parts, bodies, taken, bounds=None, rails=RailBoxes((), ())):
        """{part id: Label} of `parts`, in order, their BodyBoxes `bodies`; `taken` lists the BodyBoxes a caption keeps
        clear of, each placed caption's added. With `bounds`, the board's outline (P2039): if a place inside it exists,
        a caption takes it, a clear one first, then one over a printed mark. With none, it takes a clear place near its body outside the outline, or else sits above its body as before (the canvas holds it).
        `rails` are the boxes of the rail holes (`BoardMarks.rail_hole_boxes`), hard, as a body is, and of the rail lines (`rail_line_boxes`),
        light, so a caption lies on a line only when no clear place is left (P1955). A caption that meets either is not `free`."""
        holes, lines = rails
        placer, captions = LabelPlacer(list(taken) + list(holes) + [LightBox(*box) for box in lines], self.CLEAR, bounds), {}
        for part, body in zip(parts, bodies):
            words, named = self.words(part)
            size, width = self.measure.caption(words)
            caption = Label(words, body.left, body.top - self.GAP - Label.DESCENT * size, size, width, named)
            below = body.bottom + self.GAP + Label.ASCENT * size
            tries = [caption._replace(x=body.left + step * self.pitch, y=y + side * away * self.pitch)
                     for step in range(int((body.right - body.left) // self.pitch) + 1) for away in range(self.FARTHEST + 1)
                     for side, y in ((-1, caption.y), (1, below))]
            found = placer.place_near(tries, lambda: placer.near(caption, [body], self.FARTHEST * self.pitch, self.pitch / 2), caption, outside=True)
            captions[part.id] = found._replace(free=not any(found.box().meets(box, 0) for box in list(holes) + list(lines)))
        return captions


class PartNotes:
    """Service: a part's line of the note under the drawing (P953), for the scene maker: its caption's words, then the
    `words` of each group of its part_px that is not verified, "DFRobot FireBeetle 2 ESP32-C6: pads, row side and USB
    end not verified.", then its picture's own note (P946); "" for a part with neither. It follows the caption's rule:
    a record id only where the record has no name."""

    @staticmethod
    def line(part, part_px, picture):
        words = [note["words"] for note in part_px.get("notes", [])]
        said = ["%s: %s not verified." % (PartCaption.words(part)[0], listed(words))] if words else []
        said += [picture.note] if picture.note else []
        return " ".join(said)


def listed(words):
    """"a", "a and b", "a, b and c"."""
    return ", ".join(words[:-1]) + " and " + words[-1] if len(words) > 1 else words[0]
