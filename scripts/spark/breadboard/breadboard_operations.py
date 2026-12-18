"""
The breadboard Operations on the core by the `op` each prints, for the frontends (P2064): `write-breadboard-sheet` (`breadboard.py`). The
table is a module, because the area's `__init__` imports nothing.
"""

from spark.breadboard.sheet_operation import WriteBreadboardSheet

# --- MVP ---
OPERATIONS = {operation.name: operation for operation in (WriteBreadboardSheet,)}
# --- end MVP ---
