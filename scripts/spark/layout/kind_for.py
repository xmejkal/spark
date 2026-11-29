"""
The top of the layout area (P1237): `kind_for` gives the `SurfaceKind` of a surface id. It imports the kinds, which
import the library, so no module of the library or of a kind imports it; only `show_layout` and the catalogue do.
"""

from spark.breadboard.breadboard_kind import BreadboardSurfaceKind
from spark.core.codes import Code
from spark.core.errors import SparkError

# --- MVP ---
#: The refusal of a surface id the project has no surface of. It stays here, beside its one raiser, because
#: layout_codes.CODES is the same-pins check's three (tests/test_layout_connected.py) and every Code of that module must
#: be in it (tests/test_json_contracts.py).
UNKNOWN_SURFACE = Code("unknown_surface", "the project has no surface of that id", "give --surface one of: breadboard")
#: Each kind by the surface id a project gives it: one breadboard per project until the layout record (L3).
KINDS = {BreadboardSurfaceKind.name: BreadboardSurfaceKind}


def kind_for(surface_id):
    """The SurfaceKind of `surface_id`, or a SparkError with UNKNOWN_SURFACE (could-not-run) that names the ids."""
    if surface_id not in KINDS:
        raise SparkError("the project has no surface %s: it has %s", surface_id, ", ".join(KINDS),
                         code=UNKNOWN_SURFACE)
    return KINDS[surface_id]()
# --- end MVP ---
