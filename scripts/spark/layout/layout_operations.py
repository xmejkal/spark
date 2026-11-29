"""
The layout Operations on the core by the `op` each prints, for the frontends (P1237): `show-layout` (`layout.py show`)
and `edit-layout` (`layout.py edit`, L3).
The table is a module, because the area's `__init__` imports nothing.
"""

from spark.layout.edit_layout import EditLayout
from spark.layout.show_layout import ShowLayout

# --- MVP ---
OPERATIONS = {ShowLayout.name: ShowLayout, EditLayout.name: EditLayout}
# --- end MVP ---
