"""
The top of the layout area (P1237): `kind_for` gives the `SurfaceKind` of a surface id. It imports the kinds, which
import the library, so no module of the library or of a kind imports it; only `show_layout` and the catalogue do.
"""

from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
from spark.core.errors import SparkError
from spark.layout import layout_codes

# --- MVP ---
#: Each kind by the surface id a project gives it: one breadboard per project until the layout record (L3).
KINDS = {BreadboardSurfaceKind.name: BreadboardSurfaceKind}


def kind_for(surface_id):
    """The SurfaceKind of `surface_id`, or a SparkError with UNKNOWN_SURFACE (could-not-run) that names the ids."""
    if surface_id not in KINDS:
        raise SparkError("the project has no surface %s: it has %s", surface_id, ", ".join(KINDS),
                         code=layout_codes.UNKNOWN_SURFACE)
    return KINDS[surface_id]()
# --- end MVP ---
