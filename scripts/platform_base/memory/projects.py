"""`list-projects`: the person's projects by name and folder. Cut from spark's `scripts/spark/flow/list_projects.py` at
its commit 53734a5e3."""

from platform_base.core.caller import for_the_owner
from platform_base.core.codes import Code
from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, Operation
from platform_base.core.outcomes import PROBLEMS
from platform_base.core.result import Finding, OperationResult
from platform_base.core.text_guards import printable

NO_PROJECTS_LINE = "no projects listed yet"
MISSING_LINE = "on the list, folder gone: %s"
NOT_THE_OWNER = Code("store_not_the_owner", "this shows the owner's own data, and the caller is someone else",
                     "ask as the owner, or name your own sign-in in PLATFORM_PLAN_OWNERS")


def owner_only(name):
    """None for the owner (`for_the_owner`), else the answer of the Operation `name` that shows nothing: its data is the
    owner's own (folders, notes), and the caller signed in as someone else."""
    if for_the_owner():
        return None
    said = "%s shows the owner's own data, and this caller signed in as someone else, so nothing is shown." % name
    return OperationResult(lines=[said], findings=[Finding.of(PROBLEMS, None, NOT_THE_OWNER, said)])


def existing_projects(listed):
    """{name: folder} of `listed` whose folder is absolute and exists, in name order."""
    return {name: listed[name] for name in sorted(listed) if _is_there(listed[name])}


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
    details = ("It reads the store's list of projects. Only the app's owner sees it, because it names folders on "
               "their computer.")
    arguments = (COMMON_ARGUMENTS[JSON_DEST],)
    effects = (READS,)
    project_places = ()  # it acts on the store, not on a project
    data_keys = ("projects", "missing")
    store = None  # `memory_operations` binds it

    def privacy_for(self, project):
        return self.store.privacy_for(project)

    def listed(self):
        """{name: folder} of the projects to show: the store's list. An app that shows a narrower view overrides it."""
        return self.store.projects()

    def run(self, *, outside):
        refused = owner_only(self.name)  # the folders are the owner's, on the owner's computer
        if refused:
            return refused
        listed = self.listed()
        found = existing_projects(listed)
        missing = sorted(set(listed) - set(found))
        lines = ["  %-24s %s" % (printable(name), printable(folder)) for name, folder in found.items()]
        how = getattr(self.store, "how_to_list", None)  # any member of the store's four methods may have none
        empty = NO_PROJECTS_LINE + (": %s lists one" % how if how else "")
        lines.append("  %d project%s" % (len(found), "" if len(found) == 1 else "s") if found else empty)
        if missing:
            lines.append(MISSING_LINE % ", ".join(map(printable, missing)))
        return OperationResult({"projects": [{"name": name, "folder": str(folder)} for name, folder in found.items()],
                                "missing": missing}, lines=lines)
