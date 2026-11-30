"""
The build's Operations on the core by the `op` each prints, for the frontends (P804): `build-board` (`check_spine.py`) and
`init-project` (`init_project.py`, P1419). The
table is a module, because the area's `__init__` imports nothing.
"""

from spark.build.build_board import BuildBoard
from spark.build.project_init import InitProject

# --- MVP ---
OPERATIONS = {BuildBoard.name: BuildBoard, InitProject.name: InitProject}
# --- end MVP ---
