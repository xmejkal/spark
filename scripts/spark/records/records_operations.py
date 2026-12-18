"""
The records area's Operations on the core by the `op` each prints, for the frontends (P2064): `manage-tools` (`tools.py`). The table is a
module, because the area's `__init__` imports nothing.
"""

from spark.records.manage_tools import ManageTools

# --- MVP ---
OPERATIONS = {operation.name: operation for operation in (ManageTools,)}
# --- end MVP ---
