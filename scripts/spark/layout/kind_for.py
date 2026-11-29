"""
The top of the layout area (P1237): `kind_for` gives the `SurfaceKind` of a surface id. It imports the kinds, which
import the library, so no module of the library or of a kind imports it; only `show_layout` and the catalogue do.
"""

from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
from spark.core.errors import SparkError
from spark.layout.layout_codes import UNKNOWN_SURFACE

# --- MVP ---
#: Each kind by the surface id a project gives it: one breadboard per project until the layout record (L3).
SURFACE_KINDS = {BreadboardSurfaceKind.name: BreadboardSurfaceKind}
#: The surface id show-layout reads when none is given: the one surface a project has today.
DEFAULT_SURFACE = BreadboardSurfaceKind.name


def kind_for(surface_id):
    """The SurfaceKind of `surface_id`, or a SparkError with UNKNOWN_SURFACE (could-not-run) that names the ids."""
    if surface_id not in SURFACE_KINDS:
        raise SparkError("the project has no surface %s: it has %s", surface_id, ", ".join(SURFACE_KINDS),
                         code=UNKNOWN_SURFACE, fix=UNKNOWN_SURFACE.fix % ", ".join(SURFACE_KINDS))
    return SURFACE_KINDS[surface_id]()
# --- end MVP ---
