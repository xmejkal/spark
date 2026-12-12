"""
The projects a run may read and list (P1943): over one project, the tools read and list only that project. The CLI and
stdio hold no view, so they read every project on the person's list, as `store.projects()` gives it; the list's writers
and the name checks always read the whole list.
"""

import contextlib
import contextvars
from pathlib import Path

from spark.records import store

_ONLY_PROJECT = contextvars.ContextVar("spark_only_project", default=None)


@contextlib.contextmanager
def only_project(folder):
    """While it holds, in this context, `projects_in_view` gives only the listed project at `folder`."""
    token = _ONLY_PROJECT.set(Path(folder).resolve())
    try:
        yield
    finally:
        _ONLY_PROJECT.reset(token)


def projects_in_view():
    """{name: folder} of the projects a run may read and list: `store.projects()`, or only the project of the `only_project` that holds."""
    listed, only = store.projects(), _ONLY_PROJECT.get()
    return listed if only is None else {name: folder for name, folder in listed.items() if folder.resolve() == only}
