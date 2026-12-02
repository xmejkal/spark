"""
spark's drawing of a part from its family (P1467 F1 #2093, F2): `AxialResistorDrawing().svg(family, parameters)` and
`RoundLedDrawing().svg(...)` (a 5 mm LED with its flat and a gradient lens) give an SVG in
mm, true to the family's cited dimensions (`sourcing/part_families.py`), and the `part_shape.PartShape` it is drawn in, as
plain shapes (`part_pictures.PLAIN_SHAPES`) with no text, so that the same parameters give the same bytes and the drawing
passes `picture_check.PictureCheck` (a lens's gradient is the one gradient it allows). The viewBox is `0 0 W H`: the lead
spacing and the body diameter, each with a margin.
`picture_makers.FamilyPictureMaker` asks it. It writes no file.
"""

import math

from spark.breadboard import part_shape
from spark.sourcing import part_families

#: The margin round the leads and the body in the drawing's frame, in mm: a convention of the frame, not of a datasheet.
MARGIN_MM = 0.4
#: The anvil of an LED's inside, from its cathode lead (dx, dy, then the outline's steps), and the post's half-height at its
#: anode lead, in mm: conventions of the drawing, as the colours are.
ANVIL_FROM_CATHODE = (-0.33, -0.9)
ANVIL_OUTLINE = "h0.75 l0.35 0.5 v0.8 l-0.35 0.5 h-0.75 Z"
POST_HALF_HEIGHT_MM = 0.5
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


class RoundLedDrawing(FamilyDrawing):
    """Strategy: a 5 mm round LED from above (P1467 F2): the flange with its flat on the cathode's side, the lens with a radial
    gradient of its colour (`lens_color`), the inside's anvil on the cathode's side and its post on the anode's, the two
    square leads and a highlight. The pins "K" (left) and "A" (right) are the leads, `lead_spacing_mm` apart on one line."""

    def svg(self, family, parameters):
        color = (parameters or {}).get("lens_color")
        colors = family.conventions["lens_colors"]
        if not isinstance(color, str) or color not in colors:
            raise ValueError("the family draws no %s lens, only %s" % (color, ", ".join(sorted(colors))))
        shade, facts, conventions = colors[color], family.fact, family.conventions
        lens, flange = facts("lens_diameter_mm"), facts("flange_diameter_mm")
        spacing, lead = facts("lead_spacing_mm"), facts("lead_size_mm")
        width = round(flange + 2 * MARGIN_MM, 3)
        center = width / 2
        cathode, anode = center - spacing / 2, center + spacing / 2
        flat = center - conventions["flat_from_center_mm"]
        half_chord = math.sqrt((flange / 2) ** 2 - conventions["flat_from_center_mm"] ** 2)
        stops = "".join('<stop offset="%s" stop-color="%s" />' % (_n(offset), hex_) for offset, hex_ in shade["stops"])
        parts = ['<defs><radialGradient id="lens" cx="%s" cy="%s" r="%s">%s</radialGradient></defs>'
                 % (_n(shade["center"][0]), _n(shade["center"][1]), _n(shade["radius"]), stops),
                 '<path d="M%s %s A%s %s 0 1 1 %s %s Z" fill="%s" stroke="%s" stroke-width="0.1" />'
                 % (_n(flat), _n(center - half_chord), _n(flange / 2), _n(flange / 2), _n(flat), _n(center + half_chord),
                    shade["flange"], shade["flange_edge"]),
                 '<circle cx="%s" cy="%s" r="%s" fill="url(#lens)" stroke="%s" stroke-width="0.08" />'
                 % (_n(center), _n(center), _n(lens / 2), shade["lens_edge"]),
                 '<g fill="%s" opacity="%s">' % (shade["inside"], _n(conventions["inside_opacity"])),
                 '<path d="M%s %s %s" />' % (_n(cathode + ANVIL_FROM_CATHODE[0]), _n(center + ANVIL_FROM_CATHODE[1]), ANVIL_OUTLINE),
                 '<rect x="%s" y="%s" width="%s" height="%s" />'
                 % (_n(anode - lead / 2), _n(center - POST_HALF_HEIGHT_MM), _n(lead), _n(2 * POST_HALF_HEIGHT_MM)),
                 '</g>']
        for x in (cathode, anode):
            parts.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" opacity="%s" />'
                         % (_n(x - lead / 2), _n(center - lead / 2), _n(lead), _n(lead), conventions["lead_color"],
                            _n(conventions["lead_opacity"])))
        parts.append('<ellipse cx="%s" cy="%s" rx="0.85" ry="0.5" fill="#ffffff" opacity="%s" />'
                     % (_n(center - 0.8), _n(center - 1.05), _n(conventions["highlight_opacity"])))
        text = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" width="%smm" height="%smm">\n%s\n</svg>\n'
                % (_n(width), _n(width), _n(width), _n(width), "\n".join(parts)))
        pins = {"A": (anode, center), "K": (cathode, center)}
        return text, part_shape.PartShape((width, width), pins, None, {})


#: Every drawing by the name a family's `drawing` gives.
DRAWINGS = {"axial-resistor": AxialResistorDrawing, "round-led": RoundLedDrawing}
