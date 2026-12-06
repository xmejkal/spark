"""
The one mask of the paths of a run on a project (P1237, C4): the audit, the flow and show-layout name it as their
`privacy_for`. The bench adds its pasted places to its own (`bench.bench_privacy`). Beside `store`, which is at its
module budget.
"""

from pathlib import Path

from spark.core.privacy import Pasted, Privacy
from spark.records import store


def paths_privacy(project, secrets=(), pasted=Pasted()):
    """The Privacy of a run on `project`: its path, the store's and the home folder's masked (P677), each value of
    `secrets` as `***`, and the places a person pastes (`pasted`) as they are."""
    return Privacy.of(project, store.home(), Path.home(), secrets, pasted)
