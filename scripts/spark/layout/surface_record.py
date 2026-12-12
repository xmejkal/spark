"""
The facts of a board of holes that come from its part record (P1892, #2709): `SurfaceRecord`, its body's outline and its
thickness in mm, read from a loaded record and nothing else. The breadboard reads it for the record its drawn surface
stands for (`data/breadboards.json` `records`); the perfboard moves onto it with P2016 (#2863).
"""

import collections

from spark.core.errors import SparkError
from spark.layout import layout_codes

#: Pixels per millimetre: Wokwi, and every picture of spark, draws 96 px to the inch.
PX_PER_MM = 96 / 25.4


def _size(value):
    """True for a number that is not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def broken(record_id, why):
    """The SparkError of a surface record that a surface cannot be drawn from, with its id and the reason."""
    code = layout_codes.SURFACE_RECORD_BROKEN
    return SparkError("the surface record %s cannot be used: %s", record_id, why, code=code,
                      fix=code.fix % {"record": record_id, "why": why})


class SurfaceRecord(collections.namedtuple("SurfaceRecord", "id width_mm height_mm thickness_mm rails_from_row_mm",
                                                                     defaults=(None,))):
    """Value: a board's `id`, its body's `width_mm` and `height_mm` (the record's `body_mm`), its `thickness_mm`
    (`physical.thickness_mm`) and `rails_from_row_mm` (`rails_mm.from_row`, P2029: the distance from the outer row of
    holes to the nearer rail's holes). Thickness and rails' place are None when the record holds none: never a default."""

    @classmethod
    def of(cls, record):
        """The SurfaceRecord of a loaded part record, or `surface_record_broken` for a body that is not a number above 0 on
        each side, or a thickness or rails' place that is there but not above 0."""
        body = record.get("body_mm") if isinstance(record.get("body_mm"), dict) else {}
        physical = record.get("physical") if isinstance(record.get("physical"), dict) else {}
        width, height = body.get("width"), body.get("height")
        thickness = physical.get("thickness_mm")
        rails = record.get("rails_mm") if isinstance(record.get("rails_mm"), dict) else {}
        from_row = rails.get("from_row")
        if not (_size(width) and width > 0 and _size(height) and height > 0):
            raise broken(record.get("id"), "its body_mm needs a width and a height above 0")
        if thickness is not None and not (_size(thickness) and thickness > 0):
            raise broken(record.get("id"), "its physical.thickness_mm is not above 0")
        if from_row is not None and not (_size(from_row) and from_row > 0):
            raise broken(record.get("id"), "its rails_mm.from_row is not above 0")
        return cls(record.get("id"), width, height, thickness, from_row)
