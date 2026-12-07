"""
One part's picture on an SVG canvas (P1359 S2, moved from `svg_diagram`): `SvgPartPicture`, the Renderer of a placed part
as its `g.part[data-part]`, turned as Wokwi shows it and its picture fitted to Wokwi's box (or, with pins, at true scale on
its holes). Every surface's diagram draws its parts through it, the breadboard's sheet and the perfboard. The module also
holds the two helpers of SVG that those diagrams share, `svg_tag` and `svg_element`, and `GradientDefinitions` (P1450 L2):
each drawing makes one for its root, and `draw` takes it, so every gradient of a part's picture stands once in the root's
one `<defs>` under its drawn id (`part_pictures.drawn_id`), and no part's group holds one. A drawing's own gradient (the perfboard's
solder, P1530) goes through `paint` of the same helper, so it stands under a drawn id too.
"""

import xml.etree.ElementTree as ElementTree

from spark.breadboard import part_pictures, part_shape
from spark.breadboard.picture_transform import PictureTransform
from spark.breadboard.pixels import round_px


#: The dashes of a wire that needs more bends than a wire may have, and of the box of a part with no top view (P1450 L4).
DASHES = "4 2"
#: The mark of a part that no maker draws (P1450 L4): the stroke of its box, the colour and size of its words.
NO_TOP_VIEW = {"words": "no top view", "stroke": "#8a8a8a", "font_px": 8, "fill_opacity": 0.85}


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


class GradientDefinitions:
    """Renderer helper, one for each drawing (P1450 L2): `place(markup)` takes the gradients out of one picture and puts each
    into the root's one `<defs>`, made at the first need and first under the root, under its drawn id. A picture drawn
    twice writes its gradients once, and two different pictures never share an id. It moves gradients only: a gradient with
    no id is dropped, and a `stop` outside a gradient stays in its group. `PictureCheck` refuses a child of a `defs` that is
    no gradient and two gradients of one id."""

    def __init__(self, root):
        self.root = root
        self.defs = None
        self.ids = set()

    def place(self, markup):
        """The elements of `markup` with its gradients taken out, each `fill` and `stroke` that names one following its
        drawn id, and each `<defs>` that this emptied dropped."""
        group = ElementTree.fromstring('<g xmlns="%s">%s</g>' % (part_pictures.SVG_NAMESPACE, markup))
        parents = {child: parent for parent in group.iter() for child in parent}
        drawn = {}
        for gradient in [element for element in group.iter() if part_pictures.local_name(element.tag) in part_pictures.GRADIENTS]:
            parents[gradient].remove(gradient)
            own = gradient.get("id")
            if own is not None and own not in drawn:
                drawn[own] = part_pictures.drawn_id(markup, own)
                gradient.set("id", drawn[own])
                self._define(gradient)
        for element in group.iter():
            for name in part_pictures.PAINT_ATTRIBUTES:
                match = part_pictures.GRADIENT_URL.fullmatch(element.get(name, ""))
                if match and match.group(1) in drawn:
                    element.set(name, "url(#%s)" % drawn[match.group(1)])
        for element in reversed(list(group.iter())):
            if part_pictures.local_name(element.tag) == "defs" and not len(element) and element in parents:
                parents[element].remove(element)
        return list(group)

    def paint(self, markup, own_id):
        """`place(markup)` for a drawing's own gradient, and its `fill` or `stroke`: `url(#<drawn id>)` of the gradient `own_id` of `markup`."""
        self.place(markup)
        return "url(#%s)" % part_pictures.drawn_id(markup, own_id)

    def _define(self, gradient):
        if self.defs is None:
            self.defs = ElementTree.Element(svg_tag("defs"))
            self.root.insert(0, self.defs)
        if gradient.get("id") not in self.ids:
            self.ids.add(gradient.get("id"))
            self.defs.append(gradient)


class SvgPartPicture:
    """Renderer: one placed part, as one group under the canvas's root (`draw`). `page` is the colour of the drawing's
    background, which the box of a part with no top view is lightly filled with, so that its words read over the holes."""

    def __init__(self, page="#ffffff"):
        self.page = page

    def draw(self, root, part, part_px, picture, gradients):
        """The group of `part` (a PlacedPart), whose `part_px` is its geometry and `picture` its picture: turned about its
        center to its corner, with the picture's markup in an inner group fitted to the part's box, and the picture's
        credit as its title. `gradients` is the drawing's `GradientDefinitions`: no default, so no caller can forget it."""
        group = ElementTree.SubElement(root, svg_tag("g"), {"transform": self.turn(part, part_px), "class": "part",
                                                          part_pictures.DATA_PART: part.id})
        if isinstance(picture, part_pictures.NoPicture):
            return self.no_top_view(group, part, part_px)
        inner = ElementTree.SubElement(group, svg_tag("g"), {"transform": self.fit(part, part_px, picture)})
        for child in gradients.place(picture.markup):
            inner.append(child)
        if picture.credit:
            ElementTree.SubElement(group, svg_tag("title")).text = picture.credit
        return group

    def no_top_view(self, group, part, part_px):
        """The mark of a part with no top view (P1450 L4): a dashed box, lightly filled with the page's colour, over the part's own box, the one that the router and the
        captions keep clear, and the words "no top view" at its center, turned back so that they read upright."""
        width, height = part_px["size"]
        svg_element(group, "rect", x=0, y=0, width=width, height=height, fill=self.page, stroke=NO_TOP_VIEW["stroke"],
                    **{"stroke-width": 1, "stroke-dasharray": DASHES, "fill-opacity": NO_TOP_VIEW["fill_opacity"]})
        svg_element(group, "text", NO_TOP_VIEW["words"], x=width / 2, y=height / 2, fill=NO_TOP_VIEW["stroke"],
                    **{"font-size": NO_TOP_VIEW["font_px"], "text-anchor": "middle", "dominant-baseline": "middle",
                       "transform": "rotate(%s %s %s)" % (-part.rotate, round_px(width / 2), round_px(height / 2))})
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
            return PictureTransform.by_pins(picture.pins, part, part_shape.frame_turn(part.record)).svg(part, part_px["center"])
        width, height = part_px["size"]
        x, y, view_width, view_height = picture.view_box
        return "scale(%s %s) translate(%s %s)" % (round_px(width / view_width), round_px(height / view_height),
                                                   round_px(-x), round_px(-y))
