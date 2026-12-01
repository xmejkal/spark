"""
The top of the layout area (P1237): `kind_for` gives the `SurfaceKind` of a kind name, and `surface_of` reads the
`SurfaceRef` of a surface id from the layout record (P1499, P1500). It imports the kinds, which import the library, so no module of the
library or of a kind imports it; only `show_layout`, `edit_layout` and the catalogue do.
"""

from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
from spark.core.errors import SparkError
from spark.layout.layout_codes import UNKNOWN_SURFACE
from spark.layout.surface_kind import SurfaceRef
from spark.perfboard.perfboard_kind import PerfboardSurfaceKind

# --- MVP ---
#: The one map of kind names to kinds: each kind a surface can be of. A new kind is one entry here and nothing else.
SURFACE_KINDS = {BreadboardSurfaceKind.name: BreadboardSurfaceKind, PerfboardSurfaceKind.name: PerfboardSurfaceKind}
#: The surface id show-layout reads when none is given: the one surface a project has until its layout record names others.
DEFAULT_SURFACE = BreadboardSurfaceKind.name


def surface_of(edits, surface_id):
    """The SurfaceRef of `surface_id`: its entry in the layout record `edits` (a `layout_edits.LayoutEdits`), else the id as
    its own kind with no record, because a surface with no entry is a kind's one default surface, whose id is its kind's name."""
    entry = edits.surfaces.get(surface_id)
    return SurfaceRef(surface_id, entry.kind, entry.record) if entry else SurfaceRef(surface_id, surface_id, None)


def kind_for(kind_name):
    """The SurfaceKind of `kind_name`, or a SparkError with UNKNOWN_SURFACE (could-not-run) that names the kinds."""
    if kind_name not in SURFACE_KINDS:
        raise SparkError("the project has no surface %s: it has %s", kind_name, ", ".join(SURFACE_KINDS),
                         code=UNKNOWN_SURFACE, fix=UNKNOWN_SURFACE.fix % ", ".join(SURFACE_KINDS))
    return SURFACE_KINDS[kind_name]()
# --- end MVP ---
