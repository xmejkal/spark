"""
The build's Operations on the core by the `op` each prints, for the frontends (P804): `init-project`
(`init_project.py`, P1419). `build-board` writes the flow's page too, so it is in the flow's table. The
table is a module, because the area's `__init__` imports nothing.
"""

from spark.build.project_init import InitProject

# --- MVP ---
OPERATIONS = {InitProject.name: InitProject}
# --- end MVP ---
