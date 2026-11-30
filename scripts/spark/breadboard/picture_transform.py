"""
Where a picture with pins goes on the sheet (P1450 L1): a part's picture that holds its pins in mm (`Picture.pins`) is drawn
at true scale, 96 px to the inch, its pins' mean on the mean of the part's holes and turned with the part. Nothing here
draws: the renderer asks `svg(...)` for the picture's transform, and `MadePartPictures` asks `point(...)` where one pin
lands, to hold it to its hole.

    PictureTransform.by_pins(pins, part).svg(part, center)  ->  "translate(x y) scale(3.78 3.78) translate(-mx -my)"
"""

import collections
import math

from spark.breadboard.part_shape import PX_PER_MM
from spark.breadboard.pixels import round_px


def _turned(x, y, degrees):
    """(x, y) turned clockwise, y down, by `degrees` about the origin: SVG's rotate."""
    radians = math.radians(degrees)
    return x * math.cos(radians) - y * math.sin(radians), x * math.sin(radians) + y * math.cos(radians)


def _mean(points):
    points = list(points)
    return sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)


class PictureTransform(collections.namedtuple("PictureTransform", "scale mean holes rotate")):
    """
    Value: how a picture's mm sit on the sheet. `scale` is px per mm, `mean` the mean of the picture's pins (mm), `holes`
    the mean of the part's holes on the sheet (px) and `rotate` the part's turn in degrees. The centre of the part's own
    frame cancels from where a pin lands, so no part_px is read here.
    """

    __slots__ = ()

    @classmethod
    def by_pins(cls, pins, part):
        """The transform of a picture whose `pins` ({name: (x, y)} in mm) a PlacedPart `part` is drawn by: its holes'
        names are the pins' names."""
        return cls(PX_PER_MM, _mean(pins.values()), _mean((hole.x, hole.y) for hole in part.holes.values()), part.rotate)

    def point(self, x, y):
        """Where the picture's point (x, y) in mm lands on the sheet: the holes' mean, plus the pin's offset from the
        pins' mean, scaled and turned with the part."""
        turned = _turned(self.scale * (x - self.mean[0]), self.scale * (y - self.mean[1]), self.rotate)
        return self.holes[0] + turned[0], self.holes[1] + turned[1]

    def svg(self, part, center):
        """The `transform` of the picture's group in the part's own frame (`center` its turn's centre, px): the holes'
        mean moved into that frame, the inverse of the part's own transform (corner, then turn about its centre)."""
        cx, cy = center
        x, y = _turned(self.holes[0] - part.left - cx, self.holes[1] - part.top - cy, -self.rotate)
        return "translate(%s %s) scale(%s %s) translate(%s %s)" % (
            round_px(cx + x), round_px(cy + y), round_px(self.scale), round_px(self.scale), round_px(-self.mean[0]),
            round_px(-self.mean[1]))
