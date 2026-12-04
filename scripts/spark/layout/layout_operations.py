"""
The layout Operations on the core by the `op` each prints, for the frontends (P1237): `show-layout` (`layout.py show`)
and `edit-layout` (`layout.py edit`, L3) and `add-surface` (`layout.py add`, P1500) and `undo-layout-edit` and `redo-layout-edit` (`layout.py undo`, `layout.py redo`, P1485).
The table is a module, because the area's `__init__` imports nothing.
"""

from spark.layout.add_surface import AddSurface
from spark.layout.edit_layout import EditLayout
from spark.layout.show_layout import ShowLayout
from spark.layout.undo_layout_edit import RedoLayoutEdit, UndoLayoutEdit

# --- MVP ---
OPERATIONS = {ShowLayout.name: ShowLayout, EditLayout.name: EditLayout, AddSurface.name: AddSurface, UndoLayoutEdit.name: UndoLayoutEdit,
              RedoLayoutEdit.name: RedoLayoutEdit}
# --- end MVP ---
