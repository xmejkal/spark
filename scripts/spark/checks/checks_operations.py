"""
The checks' Operations on the core by the `op` each prints, for the frontends (P804, P2064): `check-design` (`check_all.py`), and the four checks that run
alone, `check-bom`, `check-footprints`, `check-physics` and `check-vendor-pins` (the script of each name). The table is a module, because the area's
`__init__` imports nothing.
"""

from spark.checks.check_bom import CheckBom
from spark.checks.check_design import CheckDesign
from spark.checks.check_footprints import CheckFootprints
from spark.checks.check_physics import CheckPhysics
from spark.checks.check_vendor_pins import CheckVendorPins

# --- MVP ---
OPERATIONS = {operation.name: operation for operation in (CheckDesign, CheckBom, CheckFootprints, CheckPhysics, CheckVendorPins)}
# --- end MVP ---
