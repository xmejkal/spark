"""
The facts of a board of holes that come from its part record (P1892, #2709): `SurfaceRecord`, its body's outline and its
thickness in mm, read from a loaded record and nothing else. The breadboard reads it for the record its drawn surface
stands for (`data/breadboards.json` `records`); the perfboard moves onto it with P2016 (#2863).
"""

import collections

from platform_base.core.errors import SparkError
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


class SurfaceRecord(collections.namedtuple("SurfaceRecord", "id width_mm height_mm thickness_mm relief", defaults=(None,))):
    """Value: a board's `id`, its body's `width_mm` and `height_mm` (the record's `body_mm`) and its `thickness_mm`
    (`physical.thickness_mm`, None when the record holds none: never a default), and a breadboard's `relief` (its `BreadboardRelief`,
    which the breadboard sets; None for a record with none, P2037)."""

    @classmethod
    def of(cls, record):
        """The SurfaceRecord of a loaded part record, or `surface_record_broken` for a body that is not a number above 0 on
        each side, or a thickness that is there but not above 0."""
        body = record.get("body_mm") if isinstance(record.get("body_mm"), dict) else {}
        physical = record.get("physical") if isinstance(record.get("physical"), dict) else {}
        width, height = body.get("width"), body.get("height")
        thickness = physical.get("thickness_mm")
        if not (_size(width) and width > 0 and _size(height) and height > 0):
            raise broken(record.get("id"), "its body_mm needs a width and a height above 0")
        if thickness is not None and not (_size(thickness) and thickness > 0):
            raise broken(record.get("id"), "its physical.thickness_mm is not above 0")
        return cls(record.get("id"), width, height, thickness)
