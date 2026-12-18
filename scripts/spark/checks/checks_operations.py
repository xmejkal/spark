"""
The checks' Operations on the core by the `op` each prints, for the frontends (P804, P2064): `check-design` (`check_all.py`), and the five checks that run
alone, `check-bom`, `check-footprints`, `check-physics`, `check-vendor-pins` and `compare-design` (the script of each name). The table is a module, because the area's
`__init__` imports nothing.
"""

from spark.checks.bom_operation import CheckBom
from spark.checks.check_design import CheckDesign
from spark.checks.compare_operation import CompareDesign
from spark.checks.footprints_operation import CheckFootprints
from spark.checks.physics_operation import CheckPhysics
from spark.checks.vendor_pins_operation import CheckVendorPins

# --- MVP ---
OPERATIONS = {operation.name: operation for operation in (CheckDesign, CheckBom, CheckFootprints, CheckPhysics, CheckVendorPins, CompareDesign)}
# --- end MVP ---
