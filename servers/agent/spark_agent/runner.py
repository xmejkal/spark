"""
The agent's runner (P1398): spark's core CatalogueRunner over the agent's tools, with the local server's policy. The
project is fixed at the start and a model never names one. The policy masks each answer with the frontend's
`privacy_for` (P1430): the project's path, the store's, the home folder's and the project's secrets. Importing this
module puts the repository's scripts/ on the path, and imports nothing of spark.
"""

import sys
from pathlib import Path

# --- MVP ---
#: The repository's scripts folder, which holds the `spark` package: a path now, a package later (the PO, #2004).
SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
#: The Operations a model may call that only read, and the one that writes, which runs only on the person's yes
#: (round 2): the policy refuses it with `needs_yes`, and `pending` asks.
READ_TOOLS = ("show-flow", "show-layout", "needs", "need", "match", "offer", "list-boards", "show", "kept", "tally")
WRITE_TOOLS = ("edit-layout",)
TOOLS = READ_TOOLS + WRITE_TOOLS
#: The envelope's `tool` of every run of the agent.
TOOL = "agent"


def runner_for(project):
    """The CatalogueRunner of the agent on `project` (a Path): the catalogue's TOOLS, the area's outside builder, a
    Reporter that shows nothing, and LocalServerRunPolicy with `show_flow.privacy_for`."""
    from spark.core.catalogue_runner import CatalogueRunner, LocalServerRunPolicy
    from spark.core.events import Reporter
    from spark.flow import show_flow
    from spark.operation_catalogue import CATALOGUE, outside_builder_for
    policy = LocalServerRunPolicy(Path(project), privacy_for=show_flow.privacy_for)
    return CatalogueRunner({op: CATALOGUE[op] for op in TOOLS}, outside_builder_for, Reporter(), policy, TOOL)
# --- end MVP ---
