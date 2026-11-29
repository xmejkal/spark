"""
The one mask of the paths of a run on a project (P1237, C4): the audit, the flow and show-layout name it as their
`privacy_for`. The bench adds its pasted places to its own (`bench.bench_privacy`). Beside `store`, which is at its
module budget.
"""

from pathlib import Path

from spark.core.privacy import Privacy
from spark.records import store


def paths_privacy(project, secrets=()):
    """The Privacy of a run on `project`: its path, the store's and the home folder's masked (P677), and each value of
    `secrets` as `***`."""
    return Privacy.of(project, store.home(), Path.home(), secrets)
