"""
Pictures of parts (P268, #302): what a drawing shows for one part. A part's picture is looked up by its record id first,
then by its Wokwi type (P946): the FireBeetle's type is a stand-in that other boards share.

    PictogramPartPictures().picture(part)  ->  Picture(markup, view_box, credit, note, pins)

`part` is the PlacedPart the picture is for: its Wokwi type, its record and its holes (P1450 L1). `pins` is None for a
picture that fills Wokwi's box, or {pin: (x, y)} in the picture's mm for one that is placed by its pins at true scale
(`picture_transform`).

A pictogram is a plain SVG in data/pictograms/, named by the record's id or by the part's Wokwi type, with a viewBox and
plain shapes only (`PLAIN_SHAPES`): no id, defs, style, use or url(, so one file can be pasted many times into one
drawing. Its first `<title>` is its credit. A part with no pictogram gets module.svg, a labeled box. `MadePartPictures`
puts a picture that a chain of makers gives (`picture_makers`) before the pictograms. `svg_file` writes the one root that every
drawing of spark's own shares (the three family drawings, the features drawing and the frame, each with its own number writer),
and `escaped` is the one text escape.

No pictogram holds a gradient. A picture of another kind can hold gradients, by `GRADIENT_ELEMENTS` (P1450 L2): the one
rule of them is here, and `PictureCheck` and the page's inliner both read it. A drawing's own gradient (the perfboard's
solder, P1530) goes through the same `GradientDefinitions`, so it stands under a drawn id too.
"""

import collections
import hashlib
import re
import xml.etree.ElementTree as ElementTree
from pathlib import Path

PICTOGRAMS = Path(__file__).resolve().parents[3] / "data" / "pictograms"
#: The pictogram of a part type spark has no picture for.
FALLBACK = "module"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"
#: The plain shapes: the only elements a picture that stands in a page may hold (P949). None runs a script, loads a
#: file or holds a style; the pictograms use svg, g, path, rect and circle.
PLAIN_SHAPES = ("svg", "g", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "text", "tspan", "title")
#: The breadboard's keys, as data attributes (never an `id`): a jumper's group holds its step, and a part's body
#: group, caption, pad labels and pin dots each hold the part's id, so a player finds each (P949, P1404). A pin dot's pad
#: key holds the pad's state, and its pin key the pin (P1464).
DATA_STEP, DATA_PART, DATA_PAD = "data-step", "data-part", "data-pad"
#: A pin dot's fourth key (P1464): the pin it marks, as `parts[].pins[].pin` of the scene, so a player shows it from its pin's step.
DATA_PIN = "data-pin"
#: The only attributes such a picture may hold, by lowercase name: the geometry and the presentation that spark's
#: breadboard and its pictograms draw with, and the breadboard's keys. No `style`, no `href`, no handler.
PLAIN_ATTRIBUTES = ("x", "y", "width", "height", "viewbox", "cx", "cy", "r", "rx", "ry", "d", "points", "x1", "y1", "x2",
                    "y2", "transform", "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin",
                    "stroke-dasharray", "opacity", "fill-opacity", "stroke-opacity", "paint-order", "font-size",
                    "font-family", "font-weight", "text-anchor", "dominant-baseline", "class", DATA_STEP, DATA_PART,
                    DATA_PAD, DATA_PIN)
#: The only attributes an embedded photo's <image> may hold (P946), by lowercase name: its place and size, and its href,
#: which must be a JPEG embedded as base64 (`picture_check.is_embedded_jpeg`).
IMAGE_ATTRIBUTES = ("x", "y", "width", "height", "preserveaspectratio", "transform", "opacity", "href")
#: Words that make a kept attribute's value load or run something in CSS, lowercase, and the backslash of a CSS escape.
UNPLAIN_VALUES = ("url(", "image-set", "javascript:", "expression", "\\")

#: The two gradients a picture may hold (P1450 L2).
GRADIENTS = ("linearGradient", "radialGradient")
#: The elements allowed beside `PLAIN_SHAPES`, each with the attributes it may hold beside `PLAIN_ATTRIBUTES`. A gradient's
#: `id` is in no list: it passes only through `is_gradient_id`.
GRADIENT_ELEMENTS = {"defs": (), "linearGradient": (), "radialGradient": (),
                     "stop": ("offset", "stop-color", "stop-opacity")}
#: The attributes whose value may be a gradient's `url(#id)`.
PAINT_ATTRIBUTES = ("fill", "stroke")
GRADIENT_URL = re.compile(r"url\(#([A-Za-z][A-Za-z0-9_-]*)\)")
#: A gradient's own id, as its picture's file writes it.
OWN_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
#: Its drawn id, as the renderer writes it (`drawn_id`): the only id the page lets stand.
DRAWN_ID = re.compile(r"picture-[0-9a-f]{12}-[A-Za-z][A-Za-z0-9_-]*")


def local_name(tag):
    """The tag of an element without its namespace."""
    return tag.rsplit("}", 1)[-1]


def gradient_ids(root):
    """The ids of every gradient under `root` (and `root` itself), with or without the namespace."""
    return {element.get("id") for element in root.iter() if local_name(element.tag) in GRADIENTS and element.get("id")}


def is_gradient_paint(name, value, ids):
    """True when the attribute `name`=`value` is a `fill` or `stroke` that is exactly `url(#id)` of a gradient in `ids`."""
    match = GRADIENT_URL.fullmatch(value) if isinstance(value, str) else None
    return name in PAINT_ATTRIBUTES and match is not None and match.group(1) in ids


def is_gradient_id(tag, name, value, form):
    """True when `name`=`value` is the `id` of a gradient (`tag`) in the `form` given: `OWN_ID` for a picture's file,
    `DRAWN_ID` for a page. No default: each caller names its form."""
    return name == "id" and tag in GRADIENTS and form.fullmatch(value) is not None


def drawn_id(markup, own_id):
    """The id a gradient has in a drawing: the first 12 hex of the sha256 of its picture's markup, then its own id."""
    return "picture-%s-%s" % (hashlib.sha256(markup.encode("utf-8")).hexdigest()[:12], own_id)

#: Value: one part's picture: its inner SVG markup, its viewBox as (x, y, width, height), the credit a drawing prints
#: for it ("" for spark's own pictograms), the note the drawing adds under it ("" for none, P946) and its `pins`, {pin: (x, y)}
#: in the viewBox's units (mm), keyed by the names of the part's holes, None for a picture with no pins (P1450 L1).
Picture = collections.namedtuple("Picture", "markup view_box credit note pins", defaults=("", None))


class PartPictures:
    """Strategy: where a part's picture comes from."""

    def picture(self, part):
        """Picture for a `drawing.PlacedPart`: its Wokwi type is `part.type` and its record `part.record` (None for a part
        with none)."""
        raise NotImplementedError


class PictogramPartPictures(PartPictures):
    """spark's own plain pictograms, from data/pictograms/: the one named by the record's id, else by the Wokwi type, else
    module.svg."""

    def __init__(self, folder=PICTOGRAMS):
        self.folder = Path(folder)
        self.pictures_by_name = {}

    def picture(self, part):
        wokwi_type, record = part.type, part.record
        record_id = record.get("id") if isinstance(record, dict) else None
        names = ([record_id] if isinstance(record_id, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]*", record_id) else []) + [
            wokwi_type, FALLBACK]
        name = next(name for name in names if (self.folder / ("%s.svg" % name)).is_file())
        if name not in self.pictures_by_name:
            self.pictures_by_name[name] = read_picture((self.folder / ("%s.svg" % name)).read_text(encoding="utf-8"))
        return self.pictures_by_name[name]


def read_picture(text):
    """Picture from one SVG's text: its root's children as markup, less its first `<title>`, which is its credit, and its
    viewBox. A pictogram and a kept picture (`picture_makers`) are read alike."""
    root = ElementTree.fromstring(text)
    view_box = tuple(float(number) for number in re.split(r"[\s,]+", root.get("viewBox").strip()))
    ElementTree.register_namespace("", SVG_NAMESPACE)
    title = root.find("{%s}title" % SVG_NAMESPACE)
    markup = "".join(ElementTree.tostring(child, encoding="unicode") for child in root if child is not title)
    return Picture(markup, view_box, (title.text or "").strip() if title is not None else "")


def escaped(text):
    """`text` as the content of an SVG element: `&`, `<` and `>` written as entities."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def bare_markup(markup):
    """`markup` (`read_picture`'s) without the namespace that it writes on each child of the root: a file holds it once, on its root."""
    return markup.replace(' xmlns="%s"' % SVG_NAMESPACE, "")


def _number(value):
    """A number as a spark drawing writes it by default: three decimals at most, with no trailing zero."""
    return "%g" % round(value, 3)


def svg_file(body, view_box, credit="", number=_number):
    """The text of one SVG file in mm: its root with `view_box` (x, y, width, height), then the credit as the first
    `<title>` when there is one (`read_picture` reads it back), then `body` (the inner markup) and the close. Each number
    goes through the caller's `number` writer, so each drawing keeps its own form and the same input gives the same bytes."""
    x, y, width, height = (number(value) for value in view_box)
    title = "<title>%s</title>\n" % escaped(credit) if credit else ""
    return ('<svg xmlns="%s" viewBox="%s %s %s %s" width="%smm" height="%smm">\n%s%s\n</svg>\n'
            % (SVG_NAMESPACE, x, y, width, height, width, height, title, body))
