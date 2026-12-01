"""
The perfboard as a picture (P1500, P1359 S2): `SvgPerfboardDiagram`, the Renderer of a `PerfboardSurface` as the front face of the
board, with the parts on its pads when it is given any: its body, one circle for each of its holes (the pads a1 to z36 and the rail holes), the row letters a to z at its
left, every fifth column number above and below, and a + and a - at each rail's ends. It draws at the surface's px, 9.6 px
per 2.54 mm, as the breadboard does, and it puts no `data-step` on anything, because the viewer takes each `g[data-step]` for a join. Each part is a `g.part[data-part]`
(`SvgPartPicture`, the breadboard's) and each pin has a dot with `data-part` and `data-pin`, which the viewer shows from its step.
"""

import xml.etree.ElementTree as ElementTree

from spark.breadboard.part_pictures import SVG_NAMESPACE
from spark.breadboard.pixels import round_px
from spark.breadboard.part_pictures import DATA_PART, DATA_PIN
from spark.breadboard.svg_part import SvgPartPicture, svg_element, svg_tag

# --- MVP ---
#: Value: the picture's colours: the `label` of the letters and numbers on the page, the `mark` of a rail's sign on the board.
COLORS = {"page": "#f4f1ea", "board": "#2b7a4b", "edge": "#1d5a37", "hole": "#14301f", "copper": "#d6b25e", "mark": "#e8e4d4", "label": "#5b5a4c", "pin": "#f2c94c", "pin_edge": "#20262b"}


class SvgPerfboardDiagram:
    """Renderer: a PerfboardSurface and its parts as the front face of the board (`text`), on a canvas MARGIN_PX round the body
    (`view_box`), which holds the letters and the numbers."""

    MARGIN_PX = 14
    HOLE_PX, RING_PX, CORNER_PX, PIN_PX = 2.4, 1.8, 7.5, 2.5
    FONT_PX, FONT = 6, "Helvetica,Arial,sans-serif"
    #: The column numbers drawn: 1 and every fifth.
    NUMBERS_EVERY = 5

    def view_box(self, surface):
        """(left, top, width, height) of the canvas, in px: the body from 0, 0 with MARGIN_PX round it."""
        width, height = surface.body
        return (-self.MARGIN_PX, -self.MARGIN_PX, round_px(width + 2 * self.MARGIN_PX), round_px(height + 2 * self.MARGIN_PX))

    def text(self, surface, parts=()):
        """The SVG of `surface` with `parts`, each (PlacedPart, its part_px, its Picture): each part through `SvgPartPicture`
        over the board, then a dot on each of its pins, keyed by `data-part` and `data-pin`. The same bytes for the same
        input."""
        ElementTree.register_namespace("", SVG_NAMESPACE)
        left, top, width, height = self.view_box(surface)
        root = ElementTree.Element(svg_tag("svg"), {"width": str(width), "height": str(height), "font-family": self.FONT,
                                                   "viewBox": "%s %s %s %s" % (left, top, width, height)})
        svg_element(root, "rect", x=left, y=top, width=width, height=height, fill=COLORS["page"])
        svg_element(root, "rect", x=0, y=0, width=surface.body.width, height=surface.body.height, rx=self.CORNER_PX,
                 fill=COLORS["board"], stroke=COLORS["edge"], **{"stroke-width": 1, "data-board": "body"})
        holes = svg_element(root, "g", fill=COLORS["hole"], stroke=COLORS["copper"], **{"stroke-width": self.RING_PX})
        for hole in surface.holes:
            svg_element(holes, "circle", cx=hole.x, cy=hole.y, r=self.HOLE_PX)
        self._marks(root, surface)
        for part, part_px, picture in parts:
            SvgPartPicture().draw(root, part, part_px, picture)
        for part, _, _ in parts:  # last, so no picture covers a pin
            for pin, hole in part.holes.items():
                svg_element(root, "circle", cx=hole.x, cy=hole.y, r=self.PIN_PX, fill=COLORS["pin"], stroke=COLORS["pin_edge"],
                            **{"stroke-width": 0.6, DATA_PART: part.id, DATA_PIN: pin})
        return ElementTree.tostring(root, encoding="unicode")

    def _marks(self, root, surface):
        """The row letters at the left, the column numbers above the first row and below the last, and each rail's sign at both ends (the rail's first and last hole)."""
        marks = svg_element(root, "g", fill=COLORS["label"], **{"font-size": self.FONT_PX, "text-anchor": "middle"})
        pads = [hole for hole in surface.holes if hole.column]
        for hole in (hole for hole in pads if hole.column == 1):
            svg_element(marks, "text", hole.group[0], x=-self.MARGIN_PX / 2, y=hole.y + self.FONT_PX / 3)
        last_row = chr(ord("a") + surface.rows - 1)
        numbered = [hole for hole in pads if hole.group[0] == "a" and self._numbered(hole.column)]
        low = [hole for hole in pads if hole.group[0] == last_row and self._numbered(hole.column)]
        for edge, y in ((numbered, -self.MARGIN_PX / 4), (low, surface.body.height + self.MARGIN_PX / 2)):
            for hole in edge:
                svg_element(marks, "text", str(hole.column), x=hole.x, y=y)
        rails = {}
        for hole in surface.holes:
            if not hole.column:
                rails.setdefault(hole.name.rstrip("0123456789"), []).append(hole)
        for sign, holes in rails.items():
            for hole, side in ((holes[0], -1), (holes[-1], 1)):
                svg_element(marks, "text", sign, x=hole.x + side * surface.pitch, y=hole.y + self.FONT_PX / 3, fill=COLORS["mark"])

    def _numbered(self, column):
        return column == 1 or column % self.NUMBERS_EVERY == 0
# --- end MVP ---
