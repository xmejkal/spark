"""
The drawn breadboard as a picture (P268, #302): `SvgBreadboardDiagram`, the Renderer of a breadboard's scene as
`breadboard.svg`, the breadboard under the parts in the old wiring page's look (`BoardBackground`, which draws
the terminal holes from the surface, and the gap band, the rail holes and the marks that `board_marks` made, P969, in
the colours of a `BoardPalette`, P953), and each jumper's pill. `breadboard_scene` makes the scene (P969): it routes
each jumper (`wire_routing`), places each pill (`wire_pills`), each part's caption (`part_captions`) and each pad's
label, gives each board's USB end, picks each wire's colour, says each pad's state, writes each part's line of the
note and bounds the extent, so this module places nothing and decides no state or warning: it draws the scene in px,
at the sizes of its marks and in its own palette's colours, on a canvas MARGIN_PX round the scene's extent with the
note under it. Two drawing details stay here (P969 revision 20): each note line's baseline and
the inside of a pill. `sheet` makes the scene once, for this picture and the Wokwi diagram, and writes the file.
"""

import collections
import textwrap
import xml.etree.ElementTree as ElementTree

from spark.breadboard import part_pictures
from spark.breadboard.board_marks import BoardPalette
from spark.breadboard.label_measure import PxLabelMeasure
from spark.breadboard.breadboard_scene import PAD_FREE, PAD_HELD, PAD_USED
from spark.breadboard.pixels import round_px
from spark.breadboard.part_captions import PartCaption
from spark.breadboard.svg_part import DASHES, GradientDefinitions, SvgPartPicture, svg_element, svg_tag
from spark.breadboard.wire_pills import WIRE_SIZES_PX

#: Value: what the dot on a part's pin says, its fill and the legend's words (P949, the praised page's colours), by the
#: pad's state (`breadboard_scene`), in the legend's order.
PadMark = collections.namedtuple("PadMark", "fill words")
PAD_MARKS = {PAD_USED: PadMark("#ffd34d", "pad in use"), PAD_FREE: PadMark("#c9a24b", "pad free"),
             PAD_HELD: PadMark("#5bc0eb", "pad held: do not use")}


class BoardBackground:
    """
    Renderer helper: the breadboard under the parts, as the old wiring page draws it (P953): the board's body with its
    edge, the gap's band between the two halves, the terminal holes and the rail holes as small squares, each rail's
    line and its + or - sign at its left end, the row letters at the left edge, and the column numbers (1 and every
    `numbers_every`) above the top rails and below the bottom rails. A rail's line lies on the side of its holes away
    from the other rail of its pair, so the two lines frame the pair as on a real board: red outside the + rail, blue
    outside the - rail.
    """

    #: The signs at the left end of a + and a - rail.
    PLUS, MINUS = "+", "−"

    def __init__(self, palette):
        self.palette = palette

    def draw(self, root, marks):
        """The board of `marks` (a BoardMarks): its body, its gap band, the terminal holes of its surface and its rail
        holes, then the marks at their baselines, each at the marks' sizes, in the palette's colours."""
        colors, sizes = self.palette.colors, marks.sizes
        surface, box = marks.surface, marks.box()
        width, height = str(round_px(box.right - box.left)), str(round_px(box.bottom - box.top))
        svg_element(root, "rect", x=box.left, y=box.top, width=width, height=height, rx=sizes["board_rx"],
                 fill=colors["board"], stroke=colors["edge"], **{"stroke-width": sizes["edge_width"]})
        band = marks.gap_band()
        svg_element(root, "rect", x=band.left, y=band.top, width=band.right - band.left, height=band.bottom - band.top,
                 fill=colors["gap"])
        for holes, color, size in ((surface.terminal, colors["hole"], sizes["hole"]),
                                   (marks.rail_holes(), colors["rail_hole"], sizes["rail_hole"])):
            if holes:
                svg_element(root, "path", d="".join("M%s %sh0" % (round_px(hole.x), round_px(hole.y)) for hole in holes),
                         stroke=color, **{"stroke-width": size, "stroke-linecap": "square"})
        self._rails(root, marks)
        for text, x, y, size in marks.texts():
            svg_element(root, "text", text, x=x, y=marks.baseline(y, size), fill=colors["grid_text"], **{"font-size": size,
                                                                                            "text-anchor": "middle"})

    def _rails(self, root, marks):
        colors, sizes = self.palette.colors, marks.sizes
        for (rail, _, y, left, right), (_, x, baseline) in zip(marks.rail_lines(), marks.signs()):
            plus = marks.plus(rail)
            color = colors["plus" if plus else "minus"]
            svg_element(root, "line", x1=left, y1=y, x2=right, y2=y,
                     stroke=color, **{"stroke-width": sizes["rail_line"], "stroke-opacity": sizes["rail_line_opacity"]})
            svg_element(root, "text", self.PLUS if plus else self.MINUS, x=x, y=baseline, fill=color,
                     **{"font-size": sizes["rail_sign"], "font-weight": "700", "text-anchor": "middle"})


class SvgBreadboardDiagram:
    """
    Renderer: a BreadboardScene as an SVG picture in Wokwi's px, for the sheet to show (P268, #302; `text(scene)`, the
    scene the sheet made once, P969): a white page, the
    breadboard in its `palette`'s look (BoardBackground, P953), each part as the scene's picture at its holes, turned about its measured center as Wokwi turns it, with
    a dot on each pin in its state's colour (`PAD_MARKS`), and its caption outside its body, then each jumper on the way the scene maker's router gave it
    (P953: around the parts, on tracks between the holes) as the praised page draws a wire: a white under-stroke, the
    color of what it carries on top (its word in `palette`'s `wires`) and a dot at each end, with its pill where
    the scene puts it: its step's number and the two pads it joins (WirePill). A wire
    that needs more bends is drawn dashed, and the note says so, as it says of a wire with no way at all. A part drawn from its record also gets its pad labels where
    the scene placed them, in the part's own frame, and a board its USB end's mark. The note under the picture holds the
    scene's lines (`notes()`). Built with ElementTree, so every text is escaped, and rounded once, so the same layout gives the
    same bytes. The canvas holds the scene's extent (its grid's `extent`), with MARGIN_PX round it, in Wokwi's px, so
    its view box may start left of or above 0. The root sets the font once. Each jumper's group carries `data-step`, its step's
    number, and holds its pill; each part's group, its caption, its pad labels and its pin dots carry
    `data-part`, its id, so a player finds them (P949, P1404), and each pin dot also `data-pin`, its pin (P1464); a key is never an `id`. The caption, the labels and the
    dots are keyed one by one, not put in one group per part, because they are drawn after the wires so that no wire
    covers a pin: a group per part would change the draw order (P1404). A picture's gradients stand once in the root's one `<defs>`,
    under their drawn ids (`GradientDefinitions`, P1450 L2).
    """

    FILE_NAME = "breadboard.svg"
    NOUN = "breadboard picture"
    PURPOSE_MESSAGE = "a picture of the same layout, which breadboard.md shows"
    SHEET_MESSAGE = "![The layout on a breadboard](breadboard.svg)"
    #: The space round the board and every part's body, in px: two pitches, as on the old page.
    MARGIN_PX = 19.2
    #: The room under the holes for each line of the note, a pitch: the unverified facts of each part, then the wires',
    #: in px.
    NOTE_PX = 9.6
    #: The one font of every text spark writes, set on the root.
    FONT = "Helvetica,Arial,sans-serif"
    #: The dashes of a wire that needs more bends than a wire may have.
    DASHES = DASHES
    #: A pill's disc: its radius and its centre from the pill's left end, and the gap between the disc and the words,
    #: in px (the visual spec, section 7, P953).
    DISC_R, DISC_AT, WORDS_GAP = 3.4, 4.8, 1.6

    def __init__(self, palette=None):
        self.palette = palette or BoardPalette.load()
        self.part_picture = SvgPartPicture(self.palette.colors["page"])

    def why_not_written(self, layout):
        """None: the picture is written for any layout."""
        return None

    def text(self, scene):
        """The picture of a BreadboardScene, which places the wires, the pills, the captions and the pad labels, says
        each pad's state and holds each part's picture and the note's lines: this draws them."""
        ElementTree.register_namespace("", part_pictures.SVG_NAMESPACE)
        layout = scene.layout
        notes = self.note_lines(scene)
        left, top, width, height = self.view_box(scene)
        root = ElementTree.Element(svg_tag("svg"), {"width": str(width), "height": str(height),
                                                   "viewBox": "%s %s %s %s" % (left, top, width, height),
                                                   "font-family": self.FONT})
        svg_element(root, "rect", x=left, y=top, width=width, height=height, fill=self.palette.colors["page"])
        BoardBackground(self.palette).draw(root, scene.marks)
        gradients = GradientDefinitions(root)
        for part in scene.parts:
            self._part(root, part.part, layout.geometry, part.picture, gradients)
        self._wires(root, scene)
        for part in scene.parts:
            self._label(root, part, layout.geometry, scene.marks.sizes)  # last, so no wire or other part covers a pin
        self._words(root, scene, notes, (left + self.MARGIN_PX, top + height))
        return ElementTree.tostring(root, encoding="unicode") + "\n"

    def note_lines(self, scene):
        """The scene's note (`scene.notes()`) in lines that fit the width of the holes' extent: a long line is wrapped at a space
        (P1450 L4), at the character width of a caption's text at the note's size."""
        extent, size = scene.grid.extent, scene.marks.sizes["note"]
        room = int((extent.right - extent.left) / (PxLabelMeasure.CAPTION_PER_CHARACTER * size))
        return [one for line in scene.notes() for one in textwrap.wrap(line, room)]

    def view_box(self, scene):
        """(left, top, width, height) of the canvas, rounded, the picture's viewBox in the px of its holes: the scene's
        extent, with MARGIN_PX round it, and NOTE_PX a line of the scene's note (`scene.notes()`) under it, so it is
        taller than the holes. show-layout's `--svg` answers it as `view_box` (P1237)."""
        return self._box(scene, self.NOTE_PX * len(self.note_lines(scene)))

    def drawn_box(self, scene):
        """The `view_box` without the note's room: all that is drawn, with MARGIN_PX round it, what the 3D view frames (P2037)."""
        return self._box(scene, 0)

    def _box(self, scene, under):
        extent = scene.grid.extent
        left, top = extent.left - self.MARGIN_PX, extent.top - self.MARGIN_PX
        width = round_px(extent.right + self.MARGIN_PX - left)
        height = round_px(extent.bottom + self.MARGIN_PX - top + under)
        return round_px(left), round_px(top), width, height

    def _words(self, root, scene, notes, corner):
        """Each part's caption, its record's name in the title colour or an id muted, hidden until a viewer shows it (`part_names.ts`), then the note's lines up from the
        canvas's bottom left `corner`, its margin in: the parts' lines, then the wires', at the scene's sizes."""
        colors, sizes = self.palette.colors, scene.marks.sizes
        for part in scene.parts:
            caption = part.caption
            svg_element(root, "text", caption.words, x=caption.x, y=caption.y,
                     fill=colors["title" if caption.named else "grid_text"],
                     opacity=0, **{"class": "caption", part_pictures.DATA_PART: part.part.id, "font-size": caption.size,
                        "font-weight": PartCaption.WEIGHT})
        for index, line in enumerate(notes):
            svg_element(root, "text", line, x=corner[0], y=corner[1] - 4 - self.NOTE_PX * (len(notes) - 1 - index),
                     fill=colors["grid_text"], **{"class": "note", "font-size": sizes["note"]})

    def _part(self, root, part, geometry, picture, gradients):
        self.part_picture.draw(root, part, geometry.part(part.type), picture, gradients)

    def _pad_labels(self, root, part, part_px, sizes):
        """A ScenePart's pad labels (P412, P945), each where the scene placed it, with a dashed ring on a doubtful pad,
        then its USB end's mark when it has one. Drawn in the part's own frame, so it turns with the part. A label is
        bold yellow on a pad in use, muted on a pad with no net (NC), else dim, each with the palette's thin dark
        outline, at the scene's `sizes`."""
        colors = self.palette.colors
        group = ElementTree.SubElement(root, svg_tag("g"), {"transform": SvgPartPicture.turn(part.part, part_px), "class": "pad-labels",
                                                                part_pictures.DATA_PART: part.part.id})
        for label in part.labels:
            place = label.place
            if label.doubtful:
                x, y = part_px["pins"][label.pad]
                ElementTree.SubElement(group, svg_tag("circle"), {
                    "cx": str(round_px(x)), "cy": str(round_px(y)), "r": "4", "fill": "none", "stroke": "#e65100",
                    "stroke-width": "1", "stroke-dasharray": "2 1.5"})
            look = {"font-size": sizes["pad_label_used"], "font-weight": "700", "fill": colors["pad_used"]} if label.state == PAD_USED else {
                "font-size": sizes["pad_label"], "fill": colors["pad_none" if label.no_net() else "pad_free"]}
            text = svg_element(group, "text", label.word, x=place.x, y=place.y, stroke=colors["pad_halo"], **dict(
                look, **{"text-anchor": place.anchor, "stroke-width": sizes["pad_halo"], "paint-order": "stroke"}))
            if place.rotate:
                text.set("transform", "rotate(%s %s %s)" % (place.rotate, round_px(place.x), round_px(place.y)))
        if part.usb_end:
            mark = part.usb_end.box
            ElementTree.SubElement(group, svg_tag("rect"), {
                "x": str(round_px(mark.left)), "y": str(round_px(mark.top)), "width": str(round_px(mark.right - mark.left)),
                "height": str(round_px(mark.bottom - mark.top)), "rx": "3", "fill": "#cfd8dc", "stroke": "#455a64",
                "stroke-width": "1"})

    def _label(self, root, part, geometry, sizes):
        """A ScenePart's pad labels, when it has any, and the dot on each of its pins in its state's colour."""
        if part.labels:
            self._pad_labels(root, part, geometry.part(part.part.type), sizes)
        for pin, hole in part.part.holes.items():
            state = part.pads[pin]
            ElementTree.SubElement(root, svg_tag("circle"), {"cx": str(round_px(hole.x)), "cy": str(round_px(hole.y)),
                                                          "r": "2.5", "fill": PAD_MARKS[state].fill, "stroke": "#20262b",
                                                          "stroke-width": "0.6", part_pictures.DATA_PIN: part.part.name_of(pin),
                                                          part_pictures.DATA_PAD: state,
                                                          part_pictures.DATA_PART: part.part.id})

    def _wires(self, root, scene):
        """Each jumper of the scene on its way, its colour's word drawn in the palette's hex (`wires`), with its pill."""
        hexes = self.palette.colors["wires"]
        for one in scene.jumpers:
            self._jumper(root, one.jumper, one.path, hexes[one.color], one.pill)

    def _jumper(self, root, jumper, path, color, pill):
        """One jumper as one group: its way from its first hole to its other, drawn twice (white under, its color on top,
        dashed when it bends more than a wire may), with a dot at each end, then its pill. A jumper with no way gets its
        dots and its pill alone."""
        group = ElementTree.SubElement(root, svg_tag("g"), {"class": "wire", part_pictures.DATA_STEP: str(jumper.step)})
        route = "M" + "L".join("%s %s" % point for point in path.points)
        for stroke, width in (("#ffffff", WIRE_SIZES_PX.under_stroke), (color, WIRE_SIZES_PX.stroke)) if path.points else ():
            drawn = ElementTree.SubElement(group, svg_tag("path"), {
                "d": route, "fill": "none", "stroke": stroke, "stroke-width": str(round_px(width)),
                "stroke-linecap": "round", "stroke-linejoin": "round"})
            if path.fallback and stroke == color:
                drawn.set("stroke-dasharray", self.DASHES)
        for hole in (jumper.one, jumper.other):
            ElementTree.SubElement(group, svg_tag("circle"), {
                "cx": str(round_px(hole.x)), "cy": str(round_px(hole.y)), "r": str(round_px(WIRE_SIZES_PX.end_dot)),
                "fill": color, "stroke": "#ffffff", "stroke-width": str(WIRE_SIZES_PX.end_ring)})
        self._pill(group, pill, color)

    def _pill(self, group, pill, color):
        """A WirePill drawn across, in its wire's color with a white edge: the white disc with the step's number in the
        wire's color, then the words in white; turned a quarter back about its centre when it lies along a column."""
        left, top = pill.x - pill.width / 2, pill.y - pill.height / 2
        drawn = svg_element(group, "g", **{"class": "pill"})
        if pill.turned:
            drawn.set("transform", "rotate(-90 %s %s)" % (round_px(pill.x), round_px(pill.y)))
        svg_element(drawn, "rect", x=left, y=top, width=pill.width, height=pill.height, rx=pill.height / 2, fill=color,
                 stroke="#ffffff", **{"stroke-width": 0.53})
        svg_element(drawn, "circle", cx=left + self.DISC_AT, cy=pill.y, r=self.DISC_R, fill="#ffffff")
        svg_element(drawn, "text", str(pill.step), x=left + self.DISC_AT, y=pill.y + 1.9, fill=color,
                 **{"font-size": 5.3, "font-weight": "800", "text-anchor": "middle"})
        svg_element(drawn, "text", pill.words, x=left + self.DISC_AT + self.DISC_R + self.WORDS_GAP, y=top + 7.0,
                 fill="#ffffff", **{"font-size": 6.1, "font-weight": "700"})
