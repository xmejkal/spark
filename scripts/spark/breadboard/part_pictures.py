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
puts a picture that a chain of makers gives (`picture_makers`) before the pictograms.
"""

import collections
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
