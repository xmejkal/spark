"""
`flow.py projects`: the person's projects by name and folder, as an Operation on the core (P1751, #2490). The store already maps
a name to a folder (`store.projects()`); this Operation shows that map, and `named_values` turns a name in a project place into
that project's own values, which the MCP policy calls, so a chat can say "button-light" and need no path. It reads and writes nothing.
"""

from spark.core.errors import SparkError
from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, Operation
from spark.core.result import OperationResult
from spark.core.text_guards import printable
from spark.records import project_view, store
from spark.records.paths_privacy import paths_privacy

# --- MVP ---
NO_PROJECTS_LINE = "no projects listed yet: init_project.py --project FOLDER lists one"
MISSING_LINE = "on the list, folder gone: %s"


def _is_there(folder):
    """True for an absolute folder that exists; a folder spark may not look at is not there (Path.is_dir raises on some Pythons)."""
    try:
        return folder.is_absolute() and folder.is_dir()
    except OSError:
        return False


def existing_projects(listed=None):
    """{name: folder} of the listed projects whose folder is absolute and exists, in name order. `listed` is `store.projects()`
    (read here when None); a StoreError goes through."""
    listed = store.projects() if listed is None else listed
    return {name: listed[name] for name in sorted(listed) if _is_there(listed[name])}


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


class ListProjects(Operation):
    """Operation: the store's projects, each with its folder, and the names whose folder is gone. It writes nothing."""

    name = "list-projects"
    summary = "List the person's spark projects by name, with each folder; where a call names its project, a name works as `project`."
    arguments = (COMMON_ARGUMENTS[JSON_DEST],)
    effects = (READS,)
    project_places = ()  # it acts on the store, not on a project
    data_keys = ("projects", "missing")
    privacy_for = staticmethod(paths_privacy)

    def run(self, *, outside):
        try:
            listed = project_view.projects_in_view()
        except store.StoreError as broken:  # a StoreError is no SparkError: the runner would crash on it
            raise SparkError("%s", str(broken), code=broken.code)
        found = existing_projects(listed)
        missing = sorted(set(listed) - set(found))
        lines = ["  %-24s %s" % (printable(name), printable(folder)) for name, folder in found.items()]
        lines.append("  %d project%s" % (len(found), "" if len(found) == 1 else "s") if found else NO_PROJECTS_LINE)
        if missing:
            lines.append(MISSING_LINE % ", ".join(map(printable, missing)))
        return OperationResult({"projects": [{"name": name, "folder": str(folder)} for name, folder in found.items()], "missing": missing}, lines=lines)
# --- end MVP ---
