"""
The perfboard as a picture (P1500, P1359 S2, P1385 S4): `SvgPerfboardDiagram`, the Renderer of a `PerfboardSurface` as two faces
side by side, each a `g[data-face]` (`BoardFace` places an x on its face): the front face, and the back face turned over like a page, mirrored
left to right. Each face has its body, one circle for each of its holes (the pads a1 to z36 and the rail holes), the row letters a to z, every
fifth column number above and below, and a + and a - at each rail's ends, under a title. It draws at the surface's px, 9.6 px per 2.54 mm, as
the breadboard does. The front face has the parts on its pads when it is given any, each a `g.part[data-part]` (`SvgPartPicture`, the
breadboard's; its gradients stand in the root's one `<defs>`, `GradientDefinitions`, P1450 L2), and each pin has a dot with `data-part` and `data-pin`, which the viewer shows from its step. A solder trail is on the back face and is
drawn dashed and grey through the front face, under the parts, as a `g.trail[data-step]` of one polyline over its pads (P1501), which the viewer takes for
a join and shows at its step. A jumper (P1502, the PO's choice B) is drawn the same way on the front face, faint and dashed, in its own colour, as a
`g.jumper[data-step]` of one line from joint to joint, after the trails. The back face draws each join itself, with the same step: a trail as a silver solder
trail with a bead on each pad (P1530: an edge, a body, a highlight or the tinned wire's line, and the beads), a domed joint on each pin (the two painted by one radial
gradient in the root's `<defs>`), then each jumper whole, a blue arc with a silver tip on each joint, so nothing covers it. Nothing else carries a
`data-step` but a link inside a part (P1540), drawn on the back face only as a `g.part-link[data-step]` at the step of the later trail that reaches it, and no face group does. Each face group carries its own box as `data-box` and its name as `aria-label` (P1524), the front first and the back last, so a
viewer shows one face by setting the picture's `viewBox` to that box.
"""

import collections
import string
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass

from spark.breadboard import wiring_steps
from spark.breadboard.board_marks import BoardPalette
from spark.breadboard.drawing_catalog import MODULE_TYPE
from spark.breadboard.part_captions import PartCaption
from spark.breadboard.part_pictures import DATA_ENDS, DATA_PART, DATA_PIN, DATA_STEP, SVG_NAMESPACE
from spark.breadboard.pixels import round_px
from spark.breadboard.svg_part import GradientDefinitions, SvgPartPicture, svg_element, svg_tag
from spark.layout.joins import BRIDGE, JUMPER
from spark.layout.label_placer import Box, Label
from spark.layout.layout_codes import join_subject
from spark.layout.surface_record import PX_PER_MM
from spark.perfboard import perfboard_codes as words
from spark.perfboard.part_labels import PartLabels

# --- MVP ---
#: Value: the picture's colours: the `letters` of the letters and numbers on the page, the `mark` of a rail's sign on the board.
COLORS = {"page": "#f4f1ea", "copper": "#d6b25e", "mark": "#e8e4d4", "letters": "#5b5a4c", "pin": "#f2c94c", "pin_edge": "#20262b", "solder": "#c9c9c9", "tip": "#e6e9ec",
          "part_link": "#f2c94c", "solder_edge": "#8e969e", "solder_body": "#c7cdd3", "solder_highlight": "#f4f6f8", "joint_rim": "#2a3036", "title": "#20262b"}
#: Value: the outline of a part on a black board: its `color`, its `width_mm` and its `opacity` (the canvas's, PbMvp).
Outline = collections.namedtuple("Outline", "color width_mm opacity")
#: Value: spark's palette for one colour of mask (P1522): the body's `board` fill and `edge` stroke, the holes' fill `hole`, and the `outline` of the parts (None for none).
BoardLook = collections.namedtuple("BoardLook", "board edge hole outline")
#: The looks by the name that a record's `board_colour` starts with. `green` is today's colours and the default; `black` is the canvas's (PbMvp).
LOOKS = {"green": BoardLook("#2b7a4b", "#1d5a37", "#14301f", None),
         "black": BoardLook("#17181a", "#5c5646", "#0b0c0e", Outline("#8E969E", 0.3, 0.85))}
DEFAULT_LOOK = "green"


def look_name(colour):
    """(the name of a look in LOOKS, whether it was assumed) for the words of a record's `board_colour`: the first word, its punctuation stripped, in lower case.
    Anything that is no string, is empty, or whose first word has no look, is the default look, assumed. The one reading of the words: the renderer and the
    surface kind both use it."""
    words_of = colour.split() if isinstance(colour, str) else []
    name = words_of[0].strip(string.punctuation).lower() if words_of else ""
    return (name, False) if name in LOOKS else (DEFAULT_LOOK, True)


def colour_assumption(colour):
    """The words of the assumption that a board is drawn in the default look, or None when its look is stated: no `board_colour` (None, blank words, or a value that is no string: the surface keeps none), or a colour with no look (named)."""
    if not look_name(colour)[1]:
        return None
    return words.COLOUR_UNKNOWN % colour if isinstance(colour, str) and colour.strip() else words.COLOUR_ASSUMED


#: The jumper's colour is the breadboard palette's blue wire (data/breadboards.json), the canvas's back-face jumper.
COLORS["jumper"] = BoardPalette.load().colors["wires"]["blue"]
#: The solder of the back face (P1530): the canvas's radial gradient of a joint and of a bead, `paint`ed once into the root's one `<defs>` (`GradientDefinitions`).
SOLDER_GRADIENT = ('<radialGradient id="solder" cx="0.42" cy="0.38" r="0.62"><stop offset="0" stop-color="#FBFCFD"/><stop offset="0.22" stop-color="#E2E6EA"/>'
                   '<stop offset="0.58" stop-color="#AEB5BC"/><stop offset="0.86" stop-color="#7E868E"/><stop offset="1" stop-color="#9AA1A8"/></radialGradient>')
#: The attribute that tells a face's group (P1385): `front` or `back`. No face carries a `data-step` or a `data-part`.
DATA_FACE = "data-face"
#: The attribute that names the hole a circle of the back face draws (P1636): the App finds each pad's place on the mirrored face from it, and does no geometry.
DATA_HOLE = "data-hole"
#: The attribute that holds a face's own box, `left top width height` in px, on its group (P1524); the viewer sets the picture's `viewBox` to it to show that face alone.
DATA_BOX = "data-box"
FRONT, BACK = "front", "back"
#: The title above each face.
FACE_TITLES = {FRONT: words.FRONT_FACE, BACK: words.BACK_FACE}
#: The colour of each kind of join, by its key in COLORS: a trail is solder, a jumper has its own blue.
COLOR_KEY_OF_KIND = {"trail": "solder", "jumper": "jumper"}
#: The size of the titles of the faces: the breadboard palette's caption size.
TITLE_PX = BoardPalette.load().sizes["caption"]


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
    body with MARGIN_PX round it, the letters and the numbers, a row for the titles and a lane for the labels of the parts that have no free pad (`view_box`)."""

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
    #: A link inside a part on the back face (P1540), in pitches: the width of its round dots, and the distance from one dot to the next.
    LINK_WIDTH_PITCHES, LINK_GAP_PITCHES = 0.25, 0.4
    #: A part's label (P1537, the canvas's dark pill): the width of its leader in px, the pill's fill and the colour of its words, and the corner of the pill, in shares of its height.
    LEADER_PX, PILL_FILL, PILL_INK, PILL_CORNER = 0.6, "#15181D", "#FFFFFF", 0.35
    FONT_PX, FONT = 6, "Helvetica,Arial,sans-serif"
    #: The outline of a body and of a pin's dot, and the opacity of a trail or a jumper seen on the back face, in px.
    BODY_EDGE_PX, PIN_EDGE_PX, SOLID_OPACITY = 1, 0.6, 1
    #: The gap between a face's title and the margin above the body, in px.
    TITLE_GAP_PX = 3
    #: Where the marks stand, in shares of the margin: the row letters (from the body), the column numbers above the first row and below the last.
    LETTERS_SHARE, NUMBERS_ABOVE_SHARE, NUMBERS_BELOW_SHARE = 0.5, 0.25, 0.5
    #: How far a letter's baseline lies below its middle, in shares of the font size.
    BASELINE_SHARE = 1 / 3
    #: A jumper of the back face: its width in pitches (the canvas's 0.3), the length of its silver tip (the bared end, as wide as the wire), and the share of its length that its
    #: arc bulges at the peak, tried from the first and smaller when the bulge would leave the face.
    JUMPER_WIDTH_PITCHES, TIP_LENGTH_PITCHES, ARC_SHARES = 0.3, 0.4, (0.2, 0.1, 0.05, 0.025, 0)
    #: The row above the faces that holds their titles, in px.
    TITLE_ROW_PX = 10
    #: The column numbers drawn: 1 and every fifth.
    NUMBERS_EVERY = 5

    def look(self, surface):
        """The BoardLook of `surface`: the look its `board_colour` names, else the default."""
        return LOOKS[look_name(surface.board_colour)[0]]

    def face_box(self, surface, face):
        """(left, top, width, height) of one face's box, in px (P1524): its body with MARGIN_PX round it and the row of the titles above, the part of the canvas
        that a viewer shows to show this face alone. The front's starts at -MARGIN_PX, and the back's where the front's ends."""
        width, height = surface.body
        top = self.MARGIN_PX + self.TITLE_ROW_PX
        return (round_px(face.left - self.MARGIN_PX), -top, round_px(width + 2 * self.MARGIN_PX), round_px(height + self.MARGIN_PX + top + PartLabels.lane_height(surface.pitch)))

    def view_box(self, surface):
        """(left, top, width, height) of the canvas, in px: the front face's box with twice its width, so the two faces lie side by side."""
        left, top, width, height = self.face_box(surface, self.faces(surface)[0])
        return (left, top, round_px(2 * width), height)

    def faces(self, surface):
        """The two faces: the front at 0, the back (turned over) as far right as one face and its margins."""
        width = surface.body.width
        return BoardFace(FRONT, 0, width), BoardFace(BACK, width + 2 * self.MARGIN_PX, width)

    def text(self, surface, parts=(), joins=(), links=(), labels=None):
        """The SVG of `surface` with `joins` (anything with `kind`, `holes` and `step`, such as `trail_router.Trail` and
        `JumperWire`), and `parts`, each (PlacedPart, its part_px, its Picture), as two faces side by side (P1385), each a `g[data-face]`.
        The front face draws each join as a dashed polyline over its pads, a trail grey and a jumper (kind `jumper`) in its own colour,
        then each part through `SvgPartPicture` over the board and the joins, then a dot on each of its pins, keyed by `data-part` and
        `data-pin`. The back face has the same body, holes and marks mirrored, each trail as a silver solder trail (`_solder_trail`), each of `links` (anything with `holes` and `step`,
        `part_links.PartLink`) as a line of round dots between its pads (`_link`), a domed joint on each pin, then each
        jumper whole (`_arc`), and no part picture. `labels` ({part id: `part_labels.PartLabel`}) are drawn on the front face over the parts (`_labels`).
        The same bytes for the same input."""
        ElementTree.register_namespace("", SVG_NAMESPACE)
        left, top, width, height = self.view_box(surface)
        root = ElementTree.Element(svg_tag("svg"), {"width": str(width), "height": str(height), "font-family": self.FONT,
                                                   "viewBox": "%s %s %s %s" % (left, top, width, height)})
        svg_element(root, "rect", x=left, y=top, width=width, height=height, fill=COLORS["page"])
        front, back = self.faces(surface)
        gradients = GradientDefinitions(root)
        look = self.look(surface)
        group = self._face(root, surface, front, look)
        self._joins(group, surface, joins, front)
        for part, part_px, picture in parts:
            drawn = SvgPartPicture(COLORS["page"]).draw(group, part, part_px, picture, gradients)
            if look.outline and self._is_outlined(part, picture):
                self._outline(drawn, part, part_px, look.outline)
        self._labels(group, labels or {})
        self._pins(group, parts, front, r=self.PIN_PX, fill=COLORS["pin"], stroke=COLORS["pin_edge"], **{"stroke-width": self.PIN_EDGE_PX})  # last, so no picture covers a pin
        group = self._face(root, surface, back, look)
        paint = gradients.paint(SOLDER_GRADIENT, "solder") if parts or joins else None  # a bare board has no solder, so no `<defs>`
        self._joins(group, surface, [one for one in joins if one.kind != JUMPER], back, paint)  # the trails, then the links and the joints over them, then the jumpers over all
        for link in links:
            self._link(group, surface, link, back)
        self._pins(group, parts, back, r=self.JOINT_PITCHES * surface.pitch, fill=paint, stroke=COLORS["joint_rim"],
                   **{"stroke-width": self.JOINT_RIM_PITCHES * surface.pitch, "stroke-opacity": self.JOINT_RIM_OPACITY})
        self._joins(group, surface, [one for one in joins if one.kind == JUMPER], back, paint)
        return ElementTree.tostring(root, encoding="unicode")

    def _labels(self, group, labels):
        """Each part's label on the front face (P1537): a dark pill (`rect.label`) with its words in white (`text.label`), and a hairline `line.leader` to its part when it stands in the
        lane. All are hidden until a viewer shows them (`part_names.ts`). Each carries `data-part` and no `g` does, so the viewer shows it with its part, at the part's step, and a click on it picks its part (P1665)."""
        for part_id, label in labels.items():
            pill, text = label.pill, label.label
            if label.leader:
                (x1, y1), (x2, y2) = label.leader
                svg_element(group, "line", x1=x1, y1=y1, x2=x2, y2=y2, stroke=COLORS["letters"], opacity=0, **{"class": "leader", "stroke-width": self.LEADER_PX, DATA_PART: part_id})
            svg_element(group, "rect", x=pill.left, y=pill.top, width=pill.right - pill.left, height=pill.bottom - pill.top, rx=self.PILL_CORNER * (pill.bottom - pill.top),
                        fill=self.PILL_FILL, opacity=0, **{"class": "label", DATA_PART: part_id})
            svg_element(group, "text", text.words, x=text.x, y=text.y, fill=self.PILL_INK if label.named else COLORS["mark"],
                        opacity=0, **{"class": "label", DATA_PART: part_id, "font-size": text.size, "font-weight": PartCaption.WEIGHT})

    def _face(self, root, surface, face, look):
        """The group of one face, with its box, its name for a screen reader, its title, its body, its holes and its marks, each at `face.x`, in `look`. The caller adds the rest."""
        group = svg_element(root, "g", **{DATA_FACE: face.name, DATA_BOX: " ".join(str(number) for number in self.face_box(surface, face)),
                                          "role": "group", "aria-label": FACE_TITLES[face.name]})
        svg_element(group, "text", FACE_TITLES[face.name], x=face.x(face.width / 2), y=-(self.MARGIN_PX + self.TITLE_GAP_PX), fill=COLORS["letters"],
                    **{"font-size": TITLE_PX, "text-anchor": "middle"})
        svg_element(group, "rect", x=face.left, y=0, width=face.width, height=surface.body.height, rx=self.CORNER_PX,
                 fill=look.board, stroke=look.edge, **{"stroke-width": self.BODY_EDGE_PX, "data-board": "body"})
        holes = svg_element(group, "g", fill=look.hole, stroke=COLORS["copper"], **{"stroke-width": self.RING_PX})
        for hole in surface.holes:
            svg_element(holes, "circle", cx=face.x(hole.x), cy=hole.y, r=self.HOLE_PX, **({DATA_HOLE: hole.name} if face.name == BACK else {}))
        self._marks(group, surface, face)
        return group

    @staticmethod
    def _is_outlined(part, picture):
        """Whether a part gets the outline of a black board: the board, or a part drawn from its record (`MODULE_TYPE`), and only when its picture is fitted to its
        box by its viewBox: a picture placed by its pins is not the shape of a board."""
        return (part.id == wiring_steps.THE_BOARD or part.type.startswith(MODULE_TYPE % "")) and not picture.pins

    @staticmethod
    def _outline(drawn, part, part_px, outline):
        """A rect over the part's box in `outline`, with the corner radius of its record's `physical.corner_radius_mm` (square when it states none), as the
        part's second child: after its picture, before its title."""
        radius = ((part.record or {}).get("physical") or {}).get("corner_radius_mm")
        corner = {"rx": radius * PX_PER_MM} if isinstance(radius, (int, float)) and not isinstance(radius, bool) and radius > 0 else {}
        width, height = part_px["size"]
        rect = svg_element(drawn, "rect", x=0, y=0, width=width, height=height, fill="none", stroke=outline.color, **corner,
                           **{"stroke-width": outline.width_mm * PX_PER_MM, "stroke-opacity": outline.opacity})
        drawn.remove(rect)
        drawn.insert(1, rect)

    def _joins(self, group, surface, joins, face, paint=None):
        """Each of `joins` as a `g.trail|g.jumper[data-step]` in `group`: the trails first and the jumpers last (a stable sort, once, for
        both faces). The front face draws a faint dashed polyline over its pads. The back face draws a trail as a silver solder trail (`_solder_trail`) and a jumper whole
        (`_arc`). `paint` is the solder gradient's url, for the beads. `text` calls it for the trails, then draws the joints, then calls it for the jumpers, so the joints lie over the trails and under the jumpers."""
        on_front = face.name == FRONT
        opacity = self.TRAIL_OPACITY if on_front else self.SOLID_OPACITY
        dashes = {"stroke-dasharray": " ".join(str(round_px(one * surface.pitch)) for one in self.TRAIL_DASH_PITCHES)} if on_front else {}
        for join in sorted(joins, key=lambda one: one.kind == JUMPER):  # the jumpers last, a stable sort
            name = "jumper" if join.kind == JUMPER else "trail"
            group_of = svg_element(group, "g", **{"class": name, DATA_STEP: str(join.step), DATA_ENDS: join_subject(join.ends), "opacity": opacity})
            if not on_front:
                self._arc(group_of, surface, join, face) if name == "jumper" else self._solder_trail(group_of, surface, join, face, paint)
                continue
            svg_element(group_of, "polyline", points=" ".join("%s,%s" % (face.x(hole.x), round_px(hole.y)) for hole in join.holes),
                        fill="none", stroke=COLORS[COLOR_KEY_OF_KIND[name]], **{"stroke-width": self.TRAIL_WIDTH_PITCHES * surface.pitch, "stroke-linejoin": "round"}, **dashes)

    def _link(self, group, surface, link, face):
        """A link inside a part (P1540) on the back face: one line of round dots through its pads, a `g.part-link[data-step]` that the viewer shows with its step:
        a dash of no length with round ends, so each dot is as wide as the line."""
        pitch = surface.pitch
        svg_element(svg_element(group, "g", **{"class": "part-link", DATA_STEP: str(link.step)}), "polyline",
                    points=" ".join("%s,%s" % (face.x(hole.x), round_px(hole.y)) for hole in link.holes), fill="none", stroke=COLORS["part_link"],
                    **{"stroke-width": round_px(self.LINK_WIDTH_PITCHES * pitch), "stroke-linecap": "round", "stroke-linejoin": "round",
                       "stroke-dasharray": "0 %s" % round_px(self.LINK_GAP_PITCHES * pitch)})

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
        body's edge), so it never reaches the margin, the numbers or the title: each axis's ends and its one turning point."""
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
                svg_element(group, "circle", cx=face.x(hole.x), cy=hole.y, **look, **{DATA_PART: part.id, DATA_PIN: part.name_of(pin)})

    def _marks(self, group, surface, face):
        """The row letters, the column numbers and each rail's sign of one face, as `mark_texts` gives them."""
        marks = svg_element(group, "g", fill=COLORS["letters"], **{"font-size": self.FONT_PX, "text-anchor": "middle"})
        for text, x, y, sign in self.mark_texts(surface, face):
            svg_element(marks, "text", text, x=x, y=y, **({"fill": COLORS["mark"]} if sign else {}))

    def mark_texts(self, surface, face):
        """(text, x, baseline y, whether it is a rail's sign) of each mark of one face: the row letters at the left (the right on the back face), the column numbers above the
        first row and below the last, and each rail's sign at both ends (the rail's first and last hole)."""
        pads = [hole for hole in surface.holes if hole.column]
        out = [(hole.group[0], face.x(-self.MARGIN_PX * self.LETTERS_SHARE), hole.y + self.FONT_PX * self.BASELINE_SHARE, False) for hole in pads if hole.column == 1]
        last_row = chr(ord("a") + surface.rows - 1)
        numbered = [hole for hole in pads if hole.group[0] == "a" and self._numbered(hole.column)]
        low = [hole for hole in pads if hole.group[0] == last_row and self._numbered(hole.column)]
        for edge, y in ((numbered, -self.MARGIN_PX * self.NUMBERS_ABOVE_SHARE), (low, surface.body.height + self.MARGIN_PX * self.NUMBERS_BELOW_SHARE)):
            out += [(str(hole.column), face.x(hole.x), y, False) for hole in edge]
        rails = {}
        for hole in surface.holes:
            if not hole.column:
                rails.setdefault(hole.name.rstrip("0123456789"), []).append(hole)
        for sign, holes in rails.items():
            out += [(sign, face.x(hole.x + side * surface.pitch), hole.y + self.FONT_PX * self.BASELINE_SHARE, True) for hole, side in ((holes[0], -1), (holes[-1], 1))]
        return out

    def mark_boxes(self, surface):
        """The Boxes of every letter, number and sign of both faces, in px (P1668): what a preview's tag keeps clear of. A character is 0.6 of the font size wide, centred on its x
        (the text's `middle` anchor), and a letter reaches `Label.ASCENT` of the size above its baseline and `Label.DESCENT` below."""
        wide, size = 0.6 * self.FONT_PX, self.FONT_PX
        return [Box(x - wide * len(text) / 2, y - Label.ASCENT * size, x + wide * len(text) / 2, y + Label.DESCENT * size)
                for face in self.faces(surface) for text, x, y, _ in self.mark_texts(surface, face)]

    def _numbered(self, column):
        return column == 1 or column % self.NUMBERS_EVERY == 0
# --- end MVP ---
