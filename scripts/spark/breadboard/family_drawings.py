"""
spark's drawing of a part from its family (P1467 F1 #2093): `AxialResistorDrawing().svg(family, parameters)` gives an SVG in
mm, true to the family's cited dimensions (`sourcing/part_families.py`), and the `part_shape.PartShape` it is drawn in, as
plain shapes (`part_pictures.PLAIN_SHAPES`) with no text, so that the same parameters give the same bytes and the drawing
passes `picture_check.PictureCheck`. The viewBox is `0 0 W H`: the lead spacing and the body diameter, each with a margin.
`picture_makers.FamilyPictureMaker` asks it. It writes no file.
"""

from spark.breadboard import part_shape
from spark.sourcing import part_families

#: The margin round the leads and the body in the drawing's frame, in mm: a convention of the frame, not of a datasheet.
MARGIN_MM = 0.4
#: The corner of the body's rounded rect, as a fraction of its diameter: a convention, as the family's colours are.
BODY_ROUND = 0.2


def _n(value):
    """A number as the drawing writes it, so that the same family gives the same bytes."""
    return "%g" % round(value, 3)


class FamilyDrawing:
    """Strategy: how one family is drawn: `svg(family, parameters)` gives (the SVG text, its `part_shape.PartShape`), or
    raises ValueError with a sentence for a part it cannot draw."""

    def svg(self, family, parameters):
        raise NotImplementedError


class AxialResistorDrawing(FamilyDrawing):
    """Strategy: an axial resistor from above: the lead, the body, and the bands of the 4-band code of its ohms
    (`ResistorColorCode`), the first band nearest pin "1" and the tolerance band last. Pin "1" and "2" are the ends of the
    lead, `lead_spacing_mm` apart on the axis."""

    def svg(self, family, parameters):
        ohms = (parameters or {}).get("ohms")
        if ohms is None:
            raise ValueError("a resistor needs its ohms")
        code = part_families.ResistorColorCode(family.fact("color_code"))
        colors = code.bands(ohms) + (family.fact("tolerance_band"),)
        facts, conventions = family.fact, family.conventions
        length, diameter, lead = facts("body_length_mm"), facts("body_diameter_mm"), facts("lead_diameter_mm")
        spacing = conventions["lead_spacing_mm"]
        width, height = round(spacing + 2 * MARGIN_MM, 3), round(diameter + 2 * MARGIN_MM, 3)
        axis, middle = height / 2, width / 2
        body_left, body_top = middle - length / 2, axis - diameter / 2
        parts = ['<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round" />'
                 % (_n(MARGIN_MM), _n(axis), _n(MARGIN_MM + spacing), _n(axis), conventions["lead_color"], _n(lead)),
                 '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" />'
                 % (_n(body_left), _n(body_top), _n(length), _n(diameter), _n(BODY_ROUND * diameter), conventions["body_color"])]
        for center, color in zip(conventions["band_centers_mm"], colors):
            parts.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="%s" stroke-width="%s" />'
                         % (_n(middle + center - conventions["band_width_mm"] / 2), _n(body_top), _n(conventions["band_width_mm"]),
                            _n(diameter), code.hex(color), conventions["band_outline_color"], _n(conventions["band_outline_mm"])))
        text = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" width="%smm" height="%smm">\n%s\n</svg>\n'
                % (_n(width), _n(height), _n(width), _n(height), "\n".join(parts)))
        pins = {"1": (MARGIN_MM, axis), "2": (MARGIN_MM + spacing, axis)}
        return text, part_shape.PartShape((width, height), pins, None, {})


#: Every drawing by the name a family's `drawing` gives.
DRAWINGS = {"axial-resistor": AxialResistorDrawing}
