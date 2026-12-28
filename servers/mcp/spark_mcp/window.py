"""spark's own window (`servers/desktop/spark_program.py`): the tools of a page that starts with no project. The person picks one on the first page, and from
then on the page is the one of `--web` on that project, until the person goes back to the list. The page hears by the platform's line (`mcp_events`) when a file
of the shown project or of the store changed, so what Claude does from outside shows in the window."""

import os
import zlib

from platform_base.core.codes import BAD_ARGUMENT_VALUES
from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN
from platform_base.core.result import Finding, OperationResult
from platform_base.memory.projects import existing_projects
from platform_base.memory.store import MemoryStore
from platform_base.server.calls import TOLD_META, Tools
from platform_base.server.policy import WebRunPolicy
from spark.records import store
from spark_mcp import CHECKOUT
from spark_mcp import spark_calls as calls
from spark_mcp.start_rules import OneProject

ListProjects = calls.catalogue["list-projects"]
#: The two screens that hold nothing of the person's: the page reads them again when it hears of a change.
TOLD = (ListProjects.name, "show-flow")
#: Folders that a change of the project does not count in: other programs own them, and some hold thousands of files.
NOT_SEEN = {"node_modules", ".git", ".venv", "venv", "__pycache__"}
#: What the home reads from the store beside the project: the list, and what the person owns.
OF_STORE = ("projects", "drawer", "shelf", "boards")
NOT_LISTED = "no project of the list has the name %r, or its folder is gone"
NOT_LISTED_FIX = "pick one of the list"


class OpenProject(Operation):
    """Operation: which project the window shows. It changes the window alone, and writes nothing."""

    name = "open-project"
    summary = "Show one project of the list in this window, or with no name the list."
    arguments = (Argument(("--name",), "name", str, "the project's name, as list-projects gives it (default: none, which shows the list)"), COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS,)
    project_places = ()
    data_keys = ("opened",)
    window = None  # the `WindowTools` that serves it, bound by `tools_for_window`

    def privacy_for(self, project):
        return ListProjects.privacy_for(project)

    def run(self, name=None, *, outside):
        if name is None:
            self.window.web = None
            return OperationResult({"opened": None})
        folder = existing_projects(store.projects()).get(name)
        refused = NOT_LISTED % name if folder is None else OneProject(folder, self.name).refusal()
        if refused:
            return OperationResult({"opened": None}, findings=[Finding.of(COULD_NOT_RUN, None, BAD_ARGUMENT_VALUES, refused, NOT_LISTED_FIX)])
        # a project that was open keeps its policy, which holds its build and its write lock
        self.window.web = self.window.webs.setdefault(str(folder.resolve()), calls.WebPolicy(str(folder.resolve())))
        return OperationResult({"opened": name})


class Files:
    """What the window shows, as the platform's line asks for it: `change_token` is another one when a file at or below a path of `shown()` was made, changed or removed."""

    def __init__(self, shown):
        self.shown = shown

    def change_token(self):
        count = seen = 0
        for path in (path for top in self.shown() for path in self._files(top)):
            try:
                said = os.stat(path)
            except OSError:  # removed since the walk: the next look tells it
                continue
            count, seen = count + 1, zlib.crc32(("%s %d %d" % (path, said.st_mtime_ns, said.st_size)).encode("utf-8", "surrogateescape"), seen)
        return count, seen

    @staticmethod
    def _files(top):
        yield str(top)
        for folder, below, files in os.walk(top):
            below[:] = sorted(set(below) - NOT_SEEN)
            yield from (os.path.join(folder, name) for name in sorted(files))


def tools_for_window():
    """The `Tools` class of one window, which starts on the list of projects."""
    class WindowTools(Tools):
        web = None  # the shown project's `calls.WebPolicy`, or None on the list
        webs = {}

        def __init__(self, *_, **drawn):
            shown = type(OpenProject.__name__, (OpenProject,), {"window": self})
            super().__init__({ListProjects.name: ListProjects, OpenProject.name: shown}, calls.operation_catalogue.outside_builder_for,
                             WebRunPolicy(CHECKOUT, privacy_for=MemoryStore("spark", store.home()).privacy_for), **drawn)

        @property
        def stores(self):
            return (Files(lambda: [store.place(name) for name in OF_STORE] + ([self.web.project] if self.web else [])),)

        def listed(self, app="spark"):
            own = super().listed(app)
            rows = calls.listed(self.web) + [row for row in own if row["name"] == OpenProject.name] if self.web else own
            return [dict(row, _meta=dict(row.get("_meta") or {}, **{TOLD_META: True})) if row["name"] in TOLD else row for row in rows]

        def shown_result_of(self, name, given):
            web = self.web  # read once: a call goes on with its project when the person opens another one
            return super().shown_result_of(name, given) if web is None or name == OpenProject.name else calls.web_result_of(name, given, web)

        def page_reads(self):
            return {"/progress": lambda: calls.web_progress(self.web) if self.web else {"state": "none", "stages": []}}

    return WindowTools
