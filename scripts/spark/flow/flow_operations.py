"""
The flow Operations on the core by the `op` each prints, for the frontends (P825): `show-flow` (`flow.py show`) and `write-flow-page`
(`flow.py page`, P827) and `run-request` (`flow.py run-request`, P829) and `list-projects` (`flow.py projects`, P1751)
and `build-board` (`check_spine.py`, P804), which builds and then writes the page. The table is a module, because the area's `__init__` imports nothing.
"""

from spark.flow.build_board import BuildBoard
from spark.flow.list_projects import ListProjects
from spark.flow.run_request import RunRequest
from spark.flow.show_flow import ShowFlow
from spark.flow.write_flow_page import WriteFlowPage

# --- MVP ---
OPERATIONS = {ShowFlow.name: ShowFlow, WriteFlowPage.name: WriteFlowPage, RunRequest.name: RunRequest, ListProjects.name: ListProjects,
              BuildBoard.name: BuildBoard}
# --- end MVP ---
