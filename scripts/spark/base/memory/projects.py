"""`list-projects`: the person's projects by name and folder. Cut from spark's `scripts/spark/flow/list_projects.py` at
its commit 53734a5e3."""

from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, Operation
from spark.core.result import OperationResult
from spark.core.text_guards import printable

NO_PROJECTS_LINE = "no projects listed yet"
MISSING_LINE = "on the list, folder gone: %s"


def _is_there(folder):
    """True for an absolute folder that exists; one the app may not look at is not there."""
    try:
        return folder.is_absolute() and folder.is_dir()
    except OSError:
        return False


class ListProjects(Operation):
    """Operation: the store's projects, each with its folder, and the names whose folder is gone. It writes nothing."""

    name = "list-projects"
    summary = "List the person's projects by name, with each folder."
    arguments = (COMMON_ARGUMENTS[JSON_DEST],)
    effects = (READS,)
    project_places = ()  # it acts on the store, not on a project
    data_keys = ("projects", "missing")
    store = None  # `memory_operations` binds it

    def privacy_for(self, project):
        return self.store.privacy_for(project)

    def run(self, *, outside):
        listed = self.store.projects()
        found = {name: listed[name] for name in sorted(listed) if _is_there(listed[name])}
        missing = sorted(set(listed) - set(found))
        lines = ["  %-24s %s" % (printable(name), printable(folder)) for name, folder in found.items()]
        lines.append("  %d project%s" % (len(found), "" if len(found) == 1 else "s") if found else NO_PROJECTS_LINE)
        if missing:
            lines.append(MISSING_LINE % ", ".join(map(printable, missing)))
        return OperationResult({"projects": [{"name": name, "folder": str(folder)} for name, folder in found.items()],
                                "missing": missing}, lines=lines)
