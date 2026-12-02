"""
The perfboard as a picture (P1500, P1359 S2, P1385 S4): `SvgPerfboardDiagram`, the Renderer of a `PerfboardSurface` as two faces
side by side, each a `g[data-face]` (`BoardFace` places an x on its face): the front face, and the back face turned over like a page, mirrored
left to right. Each face has its body, one circle for each of its holes (the pads a1 to z36 and the rail holes), the row letters a to z, every
fifth column number above and below, and a + and a - at each rail's ends, under a label. It draws at the surface's px, 9.6 px per 2.54 mm, as
the breadboard does. The front face has the parts on its pads when it is given any, each a `g.part[data-part]` (`SvgPartPicture`, the
breadboard's; its gradients stand in the root's one `<defs>`, `GradientDefinitions`, P1450 L2), and each pin has a dot with `data-part` and `data-pin`, which the viewer shows from its step. A solder trail is on the back face and is
drawn dashed and grey through the front face, under the parts, as a `g.trail[data-step]` of one polyline over its pads (P1501), which the viewer takes for
a join and shows at its step. A jumper (P1502, the PO's choice B) is drawn the same way on the front face, faint and dashed, in its own colour, as a
`g.jumper[data-step]` of one line from joint to joint, after the trails. The back face draws each join itself, with the same step: a trail as a silver solder
trail with a bead on each pad (P1530: an edge, a body, a highlight or the tinned wire's line, and the beads), a domed joint on each pin (the two painted by one radial
gradient in the root's `<defs>`), then each jumper whole, a blue arc with a silver tip on each joint, so nothing covers it. Nothing else carries a
`data-step`, and no face group does.
"""

import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass

from spark.breadboard.board_marks import BoardPalette
from spark.breadboard.part_pictures import DATA_PART, DATA_PIN, DATA_STEP, SVG_NAMESPACE
from spark.breadboard.pixels import round_px
from spark.breadboard.svg_part import GradientDefinitions, SvgPartPicture, svg_element, svg_tag
from spark.layout.joins import BRIDGE, JUMPER
from spark.perfboard import perfboard_codes as words

# --- MVP ---
#: Value: the picture's colours: the `label` of the letters and numbers on the page, the `mark` of a rail's sign on the board.
COLORS = {"page": "#f4f1ea", "board": "#2b7a4b", "edge": "#1d5a37", "hole": "#14301f", "copper": "#d6b25e", "mark": "#e8e4d4", "label": "#5b5a4c", "pin": "#f2c94c", "pin_edge": "#20262b", "solder": "#c9c9c9", "tip": "#e6e9ec",
          "solder_edge": "#8e969e", "solder_body": "#c7cdd3", "solder_highlight": "#f4f6f8", "joint_rim": "#2a3036"}
#: The jumper's colour is the breadboard palette's blue wire (data/breadboards.json), the canvas's back-face jumper.
COLORS["jumper"] = BoardPalette.load().colors["wires"]["blue"]
#: The solder of the back face (P1530): the canvas's radial gradient of a joint and of a bead, `paint`ed once into the root's one `<defs>` (`GradientDefinitions`).
SOLDER_GRADIENT = ('<radialGradient id="solder" cx="0.42" cy="0.38" r="0.62"><stop offset="0" stop-color="#FBFCFD"/><stop offset="0.22" stop-color="#E2E6EA"/>'
                   '<stop offset="0.58" stop-color="#AEB5BC"/><stop offset="0.86" stop-color="#7E868E"/><stop offset="1" stop-color="#9AA1A8"/></radialGradient>')
#: The attribute that tells a face's group (P1385): `front` or `back`. No face carries a `data-step` or a `data-part`.
DATA_FACE = "data-face"
FRONT, BACK = "front", "back"
#: The words above each face.
LABELS = {FRONT: words.FRONT_FACE, BACK: words.BACK_FACE}
#: The colour of each kind of join, by its key in COLORS: a trail is solder, a jumper has its own blue.
COLOR_KEY_OF_KIND = {"trail": "solder", "jumper": "jumper"}
#: The size of the labels of the faces: the breadboard palette's caption size, the one of a part's label.
LABEL_PX = BoardPalette.load().sizes["caption"]


@dataclass(frozen=True)
class BoardFace:
    """Value: one face of the board on the canvas: its `name` (`front` or `back`), the `left` edge of its body and the `width` of its body, in px.
    `x` places an x of the front face on this face: as it is on the front, mirrored left to right on the back, the board turned over like a page."""

    name: str
    left: float
    width: float

    def x(self, px):
        return round_px(self.left + px if self.name == FRONT else self.left + self.width - px)


class SvgPerfboardDiagram:
    """Renderer: a PerfboardSurface and its parts as the two faces of the board side by side (`text`), on a canvas that holds each
    body with MARGIN_PX round it, the letters and the numbers, and a row for the labels (`view_box`)."""

    MARGIN_PX = 14
    HOLE_PX, RING_PX, CORNER_PX, PIN_PX = 2.4, 1.8, 7.5, 2.5
    #: A trail seen through the front face, in pitches of the surface, so that it scales with the board (about 2.4 px, and
    #: dashes of 4.8 and 3.84 px, at 9.6 px a pitch): its width, its dash and its gap, and its opacity.
    TRAIL_WIDTH_PITCHES, TRAIL_DASH_PITCHES, TRAIL_OPACITY = 0.25, (0.5, 0.4), 0.85
    #: The solder of the back face, in pitches of the surface (the canvas's PbMvp): a joint's radius, a bead's radius, a joint's rim, and the opacity of the rim.
    JOINT_PITCHES, BEAD_PITCHES, JOINT_RIM_PITCHES, JOINT_RIM_OPACITY = 0.31, 0.33, 0.04, 0.7
    #: A solder trail of the back face, in pitches: its darker edge and its body, the highlight of a trail of solder only (width, opacity, and the offset up and left
    #: that the light gives it) and the tinned wire's line under a longer one (width, opacity).
    EDGE_PITCHES, BODY_PITCHES = 0.625, 0.525
    HIGHLIGHT_PITCHES, HIGHLIGHT_OPACITY, HIGHLIGHT_OFFSET_PITCHES = 0.15, 0.55, (-0.06, -0.09)
    WIRE_PITCHES, WIRE_OPACITY = 0.12, 0.9
    FONT_PX, FONT = 6, "Helvetica,Arial,sans-serif"
    #: The outline of a body and of a pin's dot, and the opacity of a trail or a jumper seen on the back face, in px.
    BODY_EDGE_PX, PIN_EDGE_PX, SOLID_OPACITY = 1, 0.6, 1
    #: The gap between a label and the margin above the body, in px.
    LABEL_GAP_PX = 3
    #: Where the marks stand, in shares of the margin: the row letters (from the body), the column numbers above the first row and below the last.
    LETTERS_SHARE, NUMBERS_ABOVE_SHARE, NUMBERS_BELOW_SHARE = 0.5, 0.25, 0.5
    #: How far a letter's baseline lies below its middle, in shares of the font size.
    BASELINE_SHARE = 1 / 3
    #: A jumper of the back face: its width in pitches (the canvas's 0.3), the length of its silver tip (the bared end, as wide as the wire), and the share of its length that its
    #: arc bulges at the peak, tried from the first and smaller when the bulge would leave the face.
    JUMPER_WIDTH_PITCHES, TIP_LENGTH_PITCHES, ARC_SHARES = 0.3, 0.4, (0.2, 0.1, 0.05, 0.025, 0)
    #: The row above the faces that holds their labels, in px.
    LABEL_ROW_PX = 10
    #: The column numbers drawn: 1 and every fifth.
    NUMBERS_EVERY = 5

    def view_box(self, surface):
        """(left, top, width, height) of the canvas, in px: two faces side by side, each its body from 0, 0 with MARGIN_PX round
        it, and the row of the labels above them."""
        width, height = surface.body
        top = self.MARGIN_PX + self.LABEL_ROW_PX
        return (-self.MARGIN_PX, -top, round_px(2 * (width + 2 * self.MARGIN_PX)), round_px(height + self.MARGIN_PX + top))

    def faces(self, surface):
        """The two faces: the front at 0, the back (turned over) as far right as one face and its margins."""
        width = surface.body.width
        return BoardFace(FRONT, 0, width), BoardFace(BACK, width + 2 * self.MARGIN_PX, width)

    def text(self, surface, parts=(), joins=()):
        """The SVG of `surface` with `joins` (anything with `kind`, `holes` and `step`, such as `trail_router.Trail` and
        `JumperWire`), and `parts`, each (PlacedPart, its part_px, its Picture), as two faces side by side (P1385), each a `g[data-face]`.
        The front face draws each join as a dashed polyline over its pads, a trail grey and a jumper (kind `jumper`) in its own colour,
        then each part through `SvgPartPicture` over the board and the joins, then a dot on each of its pins, keyed by `data-part` and
        `data-pin`. The back face has the same body, holes and marks mirrored, each trail as a silver solder trail (`_solder_trail`), a domed joint on each pin, then each
        jumper whole (`_arc`), and no part picture. The same bytes for the same input."""
        ElementTree.register_namespace("", SVG_NAMESPACE)
        left, top, width, height = self.view_box(surface)
        root = ElementTree.Element(svg_tag("svg"), {"width": str(width), "height": str(height), "font-family": self.FONT,
                                                   "viewBox": "%s %s %s %s" % (left, top, width, height)})
        svg_element(root, "rect", x=left, y=top, width=width, height=height, fill=COLORS["page"])
        front, back = self.faces(surface)
        gradients = GradientDefinitions(root)
        group = self._face(root, surface, front)
        self._joins(group, surface, joins, front)
        for part, part_px, picture in parts:
            SvgPartPicture().draw(group, part, part_px, picture, gradients)
        self._pins(group, parts, front, r=self.PIN_PX, fill=COLORS["pin"], stroke=COLORS["pin_edge"], **{"stroke-width": self.PIN_EDGE_PX})  # last, so no picture covers a pin
        group = self._face(root, surface, back)
        paint = gradients.paint(SOLDER_GRADIENT, "solder") if parts or joins else None  # a bare board has no solder, so no `<defs>`
        self._joins(group, surface, joins, back, (paint, lambda: self._pins(group, parts, back, r=self.JOINT_PITCHES * surface.pitch, fill=paint, stroke=COLORS["joint_rim"],
                                                                     **{"stroke-width": self.JOINT_RIM_PITCHES * surface.pitch, "stroke-opacity": self.JOINT_RIM_OPACITY})))
        return ElementTree.tostring(root, encoding="unicode")

    def _face(self, root, surface, face):
        """The group of one face, with its label, its body, its holes and its marks, each at `face.x`. The caller adds the rest."""
        group = svg_element(root, "g", **{DATA_FACE: face.name})
        svg_element(group, "text", LABELS[face.name], x=face.x(face.width / 2), y=-(self.MARGIN_PX + self.LABEL_GAP_PX), fill=COLORS["label"],
                    **{"font-size": LABEL_PX, "text-anchor": "middle"})
        svg_element(group, "rect", x=face.left, y=0, width=face.width, height=surface.body.height, rx=self.CORNER_PX,
                 fill=COLORS["board"], stroke=COLORS["edge"], **{"stroke-width": self.BODY_EDGE_PX, "data-board": "body"})
        holes = svg_element(group, "g", fill=COLORS["hole"], stroke=COLORS["copper"], **{"stroke-width": self.RING_PX})
        for hole in surface.holes:
            svg_element(holes, "circle", cx=face.x(hole.x), cy=hole.y, r=self.HOLE_PX)
        self._marks(group, surface, face)
        return group

    def _joins(self, group, surface, joins, face, solder=(None, None)):
        """Each of `joins` as a `g.trail|g.jumper[data-step]` in `group`: the trails first and the jumpers last (a stable sort, once, for
        both faces). The front face draws a faint dashed polyline over its pads. The back face draws a trail as a silver solder trail (`_solder_trail`) and a jumper whole
        (`_arc`). `solder` is the back face's (`paint` of its beads, `before_jumpers`): `before_jumpers`, when given, runs once between the last trail and the first jumper (or after the last join when there is
        no jumper): the back face draws its joints there, over the trails and under the jumpers."""
        on_front = face.name == FRONT
        opacity = self.TRAIL_OPACITY if on_front else self.SOLID_OPACITY
        dashes = {"stroke-dasharray": " ".join(str(round_px(one * surface.pitch)) for one in self.TRAIL_DASH_PITCHES)} if on_front else {}
        paint, pending = solder
        for join in sorted(joins, key=lambda one: one.kind == JUMPER):  # the jumpers last, a stable sort
            if join.kind == JUMPER and pending:
                pending()
                pending = None
            name = "jumper" if join.kind == JUMPER else "trail"
            group_of = svg_element(group, "g", **{"class": name, DATA_STEP: str(join.step), "opacity": opacity})
            if name == "jumper" and not on_front:
                self._arc(group_of, surface, join, face)
                continue
            if not on_front:
                self._solder_trail(group_of, surface, join, face, paint)
                continue
            svg_element(group_of, "polyline", points=" ".join("%s,%s" % (face.x(hole.x), round_px(hole.y)) for hole in join.holes),
                        fill="none", stroke=COLORS[COLOR_KEY_OF_KIND[name]], **{"stroke-width": self.TRAIL_WIDTH_PITCHES * surface.pitch, "stroke-linejoin": "round"}, **dashes)
        if pending:
            pending()

    def _solder_trail(self, group, surface, join, face, paint):
        """A trail of the back face as solder (P1530): a darker edge, the body, then one light line by the trail's kind (a highlight, moved up and left on
        the screen as the lamp lights it, on solder only (`bridge`); the tinned wire's line down its middle on any other trail), then a bead on each pad
        of `join.holes` in one group painted `paint`, the ends too."""
        pitch = surface.pitch
        points = [(face.x(hole.x), hole.y) for hole in join.holes]

        def line(color, share, opacity=None, offset=(0, 0)):
            more = {"opacity": opacity} if opacity is not None else {}
            svg_element(group, "polyline", points=" ".join("%s,%s" % (round_px(x + offset[0] * pitch), round_px(y + offset[1] * pitch)) for x, y in points), fill="none",
                        stroke=COLORS[color], **{"stroke-width": share * pitch, "stroke-linecap": "round", "stroke-linejoin": "round"}, **more)

        line("solder_edge", self.EDGE_PITCHES)
        line("solder_body", self.BODY_PITCHES)
        if join.kind == BRIDGE:
            line("solder_highlight", self.HIGHLIGHT_PITCHES, self.HIGHLIGHT_OPACITY, self.HIGHLIGHT_OFFSET_PITCHES)
        else:
            line("solder_highlight", self.WIRE_PITCHES, self.WIRE_OPACITY)
        beads = svg_element(group, "g", fill=paint)
        for x, y in points:
            svg_element(beads, "circle", cx=x, cy=y, r=self.BEAD_PITCHES * pitch)

    def _arc(self, group, surface, join, face):
        """A jumper of the back face, whole: one blue arc `M a Q c b` from its first joint to its last, round at its ends, and a silver tip (a stripped end) on
        each joint. The arc bulges to the left of the line a to b as the screen shows it (the face's own points, so mirrored), by ARC_SHARES[0] of its
        length at its peak, or by less when the bulge would leave the body (the first share that stays in, else none)."""
        start, end = [(face.x(hole.x), hole.y) for hole in (join.holes[0], join.holes[-1])]
        dx, dy = end[0] - start[0], end[1] - start[1]
        for share in self.ARC_SHARES:
            control = ((start[0] + end[0]) / 2 + 2 * share * dy, (start[1] + end[1]) / 2 - 2 * share * dx)  # the peak is half way to the control point
            if self._inside(start, control, end, face, surface):
                break
        svg_element(group, "path", d="M%s,%s Q%s,%s %s,%s" % tuple(round_px(one) for one in (*start, *control, *end)), fill="none",
                    stroke=COLORS["jumper"], **{"stroke-width": self.JUMPER_WIDTH_PITCHES * surface.pitch, "stroke-linecap": "round"})
        length = self.TIP_LENGTH_PITCHES * surface.pitch
        for (x, y) in (start, end):  # a stripped end: as wide as the wire, from the joint a little way along the arc (its tangent, towards the control point)
            reach = ((control[0] - x) ** 2 + (control[1] - y) ** 2) ** 0.5 or 1
            svg_element(group, "line", x1=x, y1=y, x2=x + (control[0] - x) / reach * length, y2=y + (control[1] - y) / reach * length,
                        stroke=COLORS["tip"], **{"stroke-width": self.JUMPER_WIDTH_PITCHES * surface.pitch})

    def _inside(self, start, control, end, face, surface):
        """Whether the curve from `start` to `end` bent to `control` stays on the body, its stroke too (half the wire's width in from the
        body's edge), so it never reaches the margin, the numbers or the label: each axis's ends and its one turning point."""
        half = self.JUMPER_WIDTH_PITCHES * surface.pitch / 2
        low = (face.left + half, half)
        high = (face.left + face.width - half, surface.body.height - half)
        for axis in (0, 1):
            turn = start[axis] - 2 * control[axis] + end[axis]
            for t in (0, 1, (start[axis] - control[axis]) / turn if turn else 0):
                value = (1 - t) ** 2 * start[axis] + 2 * t * (1 - t) * control[axis] + t * t * end[axis] if 0 <= t <= 1 else start[axis]
                if not low[axis] <= value <= high[axis]:
                    return False
        return True

    def _pins(self, group, parts, face, **look):
        """A circle on each pin of each of `parts` at its pad, in `look`, keyed by `data-part` and `data-pin`."""
        for part, _, _ in parts:
            for pin, hole in part.holes.items():
                svg_element(group, "circle", cx=face.x(hole.x), cy=hole.y, **look, **{DATA_PART: part.id, DATA_PIN: pin})

    def _marks(self, group, surface, face):
        """The row letters at the left (the right on the back face), the column numbers above the first row and below the last, and each rail's sign at both ends (the rail's first and last hole)."""
        marks = svg_element(group, "g", fill=COLORS["label"], **{"font-size": self.FONT_PX, "text-anchor": "middle"})
        pads = [hole for hole in surface.holes if hole.column]
        for hole in (hole for hole in pads if hole.column == 1):
            svg_element(marks, "text", hole.group[0], x=face.x(-self.MARGIN_PX * self.LETTERS_SHARE), y=hole.y + self.FONT_PX * self.BASELINE_SHARE)
        last_row = chr(ord("a") + surface.rows - 1)
        numbered = [hole for hole in pads if hole.group[0] == "a" and self._numbered(hole.column)]
        low = [hole for hole in pads if hole.group[0] == last_row and self._numbered(hole.column)]
        for edge, y in ((numbered, -self.MARGIN_PX * self.NUMBERS_ABOVE_SHARE), (low, surface.body.height + self.MARGIN_PX * self.NUMBERS_BELOW_SHARE)):
            for hole in edge:
                svg_element(marks, "text", str(hole.column), x=face.x(hole.x), y=y)
        rails = {}
        for hole in surface.holes:
            if not hole.column:
                rails.setdefault(hole.name.rstrip("0123456789"), []).append(hole)
        for sign, holes in rails.items():
            for hole, side in ((holes[0], -1), (holes[-1], 1)):
                svg_element(marks, "text", sign, x=face.x(hole.x + side * surface.pitch), y=hole.y + self.FONT_PX * self.BASELINE_SHARE, fill=COLORS["mark"])

    def _numbered(self, column):
        return column == 1 or column % self.NUMBERS_EVERY == 0
# --- end MVP ---
