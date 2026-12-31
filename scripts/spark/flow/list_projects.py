"""
`flow.py projects`: the person's projects by name and folder, as an Operation on the core (P1751, #2490). The store already maps
a name to a folder (`store.projects()`); this Operation shows that map, and `named_values` turns a name in a project place into
that project's own values, which the MCP policy calls, so a chat can say "button-light" and need no path. It reads and writes nothing.
"""

from platform_base.memory import projects as platform_projects
from platform_base.core.errors import SparkError
from spark.records import project_view, store
from spark.records import spark_store

# --- MVP ---
def existing_projects(listed=None):
    """{name: folder} of the listed projects whose folder is absolute and exists, in name order: the platform's. `listed` is
    `store.projects()` (read here when None); a StoreError goes through."""
    return platform_projects.existing_projects(store.projects() if listed is None else listed)


def named_values(operation, values):
    """What replaces, in `values`, each project place of `operation` that holds a listed project's name: its `fills_in` value (token 0
    of a list place, the call's other items kept). A value that is absolute or starts with `~` is a path and keeps itself. It never
    raises: a list or a folder that cannot be read gives nothing, and the policy refuses the value as it did."""
    try:
        known = existing_projects()
    except (store.StoreError, OSError):
        return {}
    replaced = {}
    for dest in operation.project_places:
        value = values.get(dest)
        token = value[0] if isinstance(value, list) and value else value
        if isinstance(token, str) and token in known and not token.startswith(("/", "~")):
            filled = operation.fills_in(str(known[token])).get(dest)
            if isinstance(filled, list) and isinstance(value, list):
                replaced[dest] = [str(filled[0])] + value[1:]
            elif filled is not None and not isinstance(filled, list) and not isinstance(value, list):
                replaced[dest] = str(filled)  # a list in a single place, or one name in a list place, stays as given: the runner refuses it
    return replaced


class ListProjects(platform_projects.ListProjects):
    """Operation: the platform's list of the store's projects, over spark's store and the projects a run may see. It writes nothing."""

    summary = "List the person's spark projects by name, with each folder; where a call names its project, a name works as `project`."
    store = spark_store.SPARK_STORE
    privacy_for = staticmethod(spark_store.privacy_for)

    def listed(self):
        try:
            return project_view.projects_in_view()
        except store.StoreError as broken:  # a StoreError is no SparkError: the runner would crash on it
            raise SparkError("%s", str(broken), code=broken.code)
# --- end MVP ---
