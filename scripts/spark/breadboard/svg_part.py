"""
One part's picture on an SVG canvas (P1359 S2, moved from `svg_diagram`): `SvgPartPicture`, the Renderer of a placed part
as its `g.part[data-part]`, turned as Wokwi shows it and its picture fitted to Wokwi's box (or, with pins, at true scale on
its holes). Every surface's diagram draws its parts through it, the breadboard's sheet and the perfboard. The module also
holds the two helpers of SVG that those diagrams share, `svg_tag` and `svg_element`.
"""

import xml.etree.ElementTree as ElementTree

from spark.breadboard import part_pictures
from spark.breadboard.picture_transform import PictureTransform
from spark.breadboard.pixels import round_px


def svg_tag(tag):
    """The tag `tag` in the SVG namespace."""
    return "{%s}%s" % (part_pictures.SVG_NAMESPACE, tag)


def svg_element(parent, tag, text=None, **attributes):
    """One SVG element under `parent`, each number rounded once (`round_px`), with its text when it has one."""
    element = ElementTree.SubElement(parent, svg_tag(tag), {
        key: str(round_px(value)) if isinstance(value, (int, float)) else value for key, value in attributes.items()})
    if text is not None:
        element.text = text
    return element


class SvgPartPicture:
    """Renderer: one placed part, as one group under the canvas's root (`draw`)."""

    def draw(self, root, part, part_px, picture):
        """The group of `part` (a PlacedPart), whose `part_px` is its geometry and `picture` its picture: turned about its
        center to its corner, with the picture's markup in an inner group fitted to the part's box, and the picture's
        credit as its title."""
        group = ElementTree.SubElement(root, svg_tag("g"), {"transform": self.turn(part, part_px), "class": "part",
                                                          part_pictures.DATA_PART: part.id})
        inner = ElementTree.SubElement(group, svg_tag("g"), {"transform": self.fit(part, part_px, picture)})
        for child in ElementTree.fromstring('<g xmlns="%s">%s</g>' % (part_pictures.SVG_NAMESPACE, picture.markup)):
            inner.append(child)
        if picture.credit:
            ElementTree.SubElement(group, svg_tag("title")).text = picture.credit
        return group

    @staticmethod
    def turn(part, part_px):
        """The transform that puts a part's own frame where Wokwi shows it: moved to its corner, turned about its center."""
        cx, cy = part_px["center"]
        return "translate(%s %s) rotate(%s %s %s)" % (round_px(part.left), round_px(part.top), part.rotate,
                                                      round_px(cx), round_px(cy))

    @staticmethod
    def fit(part, part_px, picture):
        """The transform of a picture's group in the part's own frame: a picture with pins at true scale on its holes
        (`PictureTransform`, P1450 L1), else its viewBox scaled on both axes into Wokwi's box."""
        if picture.pins:
            return PictureTransform.by_pins(picture.pins, part).svg(part, part_px["center"])
        width, height = part_px["size"]
        x, y, view_width, view_height = picture.view_box
        return "scale(%s %s) translate(%s %s)" % (round_px(width / view_width), round_px(height / view_height),
                                                   round_px(-x), round_px(-y))
