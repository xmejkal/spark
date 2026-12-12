"""
Where a picture with pins goes on the sheet (P1450 L1): a part's picture that holds its pins in mm (`Picture.pins`) is drawn
at true scale, 96 px to the inch, its pins' mean on the mean of the part's holes and turned with the part. Nothing here
draws: the renderer asks `svg(...)` for the picture's transform, and `MadePartPictures` asks `point(...)` where one pin
lands, to hold it to its hole.

    PictureTransform.by_pins(pins, part).svg(part, center)  ->  "translate(x y) [rotate(turn)] scale(3.78 3.78) translate(-mx -my)"
"""

import collections

from spark.layout.surface_record import PX_PER_MM
from spark.breadboard.pixels import round_px
from spark.breadboard.spacing import rotate


def _turned(x, y, degrees):
    """(x, y) turned clockwise by `degrees` about the origin, as Wokwi turns a part (`spacing.rotate`)."""
    return rotate({"point": (x, y)}, (0, 0), degrees)["point"]


def _mean(points):
    points = list(points)
    return sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)


class PictureTransform(collections.namedtuple("PictureTransform", "pin_mean hole_mean rotate turn")):
    """
    Value: how a picture's mm sit on the sheet, at `surface_record.PX_PER_MM`. `pin_mean` is the mean of the picture's pins
    (mm), `hole_mean` the mean of the part's holes on the sheet (px), `rotate` the part's turn in degrees and `turn` the picture's own turn on the part (`part_shape.frame_turn`, P1719: spark's
    frame has the USB-C at the bottom and Wokwi draws it at the top, so a picture in the frame is turned 180). The centre of
    the part's own frame cancels from where a pin lands, so no part_px is read here.
    """

    __slots__ = ()

    @classmethod
    def by_pins(cls, pins, part, turn=0):
        """The transform of a picture whose `pins` ({name: (x, y)} in mm) a PlacedPart `part` is drawn by: its holes'
        names are the pins' names. `turn` is the picture's own turn in degrees."""
        return cls(_mean(pins.values()), _mean((hole.x, hole.y) for hole in part.holes.values()), part.rotate, turn)

    def point(self, x, y):
        """Where the picture's point (x, y) in mm lands on the sheet: the holes' mean, plus the pin's offset from the
        pins' mean, scaled and turned with the part."""
        turned = _turned(PX_PER_MM * (x - self.pin_mean[0]), PX_PER_MM * (y - self.pin_mean[1]), self.rotate + self.turn)
        return self.hole_mean[0] + turned[0], self.hole_mean[1] + turned[1]

    def svg(self, part, center):
        """The `transform` of the picture's group in the part's own frame (`center` its turn's centre, px): the holes'
        mean moved into that frame, the inverse of the part's own transform (corner, then turn about its centre)."""
        cx, cy = center
        x, y = _turned(self.hole_mean[0] - part.left - cx, self.hole_mean[1] - part.top - cy, -self.rotate)
        turn = " rotate(%s)" % self.turn if self.turn else ""
        return "translate(%s %s)%s scale(%s %s) translate(%s %s)" % (
            round_px(cx + x), round_px(cy + y), turn, round_px(PX_PER_MM), round_px(PX_PER_MM), round_px(-self.pin_mean[0]),
            round_px(-self.pin_mean[1]))
