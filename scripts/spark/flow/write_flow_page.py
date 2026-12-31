"""
The page of a project as an Operation on the core (P827, #1185): the flow's phases, each with a status word and a mark, and
the project's pictures and its wiring (P828, #1186), written as `page.html` in the project. `flow.py page` is its CLI. It
draws the reading that `flow.py show` prints (`flow_reading.reading_of`, P1060) with the pure `page_file.compose_page`, which holds the
writing of the page (#2670). A build with --keep writes the same page through `page_file.write_kept_page`, with the three pictures it drew.
"""

from platform_base.core import codes
from platform_base.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN
from platform_base.core.result import Finding, OperationResult
from spark.flow import flow_codes
from spark.flow.flow_page import FlowHtmlPage
from spark.flow.flow_reading import privacy_for
from spark.flow.page_file import SecretsUnreadableError, write_page
from spark.flow.published_page import ARTIFACT_PATTERN, PublishedPageStore
from spark.records import store

# --- MVP ---
#: The Finding of a page that cannot be written: its sentence, and what to do.
PAGE_SENTENCE = "%s was not written: %s"
PAGE_FIX = "make the project folder writable and run it again"
#: The fix of a page whose `.part` is taken by a link, a folder or another writer (P1054): the folder is writable.
PART_FIX = "something else holds %s.part: remove it if it is not yours, and run it again"
#: The fix of that refusal (`page_file.SecretsUnreadableError`).
SECRETS_FIX = "repair or remove it, then run flow.py page again"
#: What WriteFlowPage adds to the refusal: the page it did not write is not the page on disk.
OLD_PAGE = ". The page on disk is the old one"
#: The Finding of an --artifact that is no Artifact id: its sentence, and what to do.
ARTIFACT_SENTENCE = "--artifact is no Artifact id: an id is a UUID in lower case, as get_artifact answers it"
ARTIFACT_FIX = "give the id of the published page, the slug that publish_files or get_artifact answers"


def not_written(file_name, refused):
    """(the sentence, the fix) of a page that `refused` kept from being written: a secrets file that cannot be read (D5)
    names the old page on disk, a `.part` that something else holds (P1054) its own fix."""
    if isinstance(refused, SecretsUnreadableError):
        return PAGE_SENTENCE % (file_name, refused) + OLD_PAGE, SECRETS_FIX
    return PAGE_SENTENCE % (file_name, refused), PART_FIX % file_name if isinstance(refused, store.PartTakenError) else PAGE_FIX


class WriteFlowPage(Operation):
    """
    Operation: write the project's page. It answers the file (relative to the project), what it did, where the project
    stands, each phase's status, the flow's fingerprint (P829), the guide (P977) and the Artifact the page is published as
    (P829 PR 4: `--artifact` keeps its id in .spark/page.json first, through PublishedPageStore). A page that cannot be written is one could-not-run Finding. The phases' own problems
    do not change its status: `flow.py show` reports those. `read` (write_page's), `parts`, `renderer` and `store` are what
    a test swaps (None: the real ones).
    """

    name = "write-flow-page"
    serves = ("story-see-what-comes-next",)
    summary = "Write page.html in the project: each phase of the flow with a status word and a mark, and the project's pictures (P827)."
    details = """flow.py page writes page.html in the project from the one reading that flow.py show prints (P1060): the station line
(each phase's place from data.guide.stations, a ring on now, a note's words under its name, then Perfboard, PCB and
Case greyed, P1119; DONE and LATER stand only in the developer fold), the phases, each with its status word and a mark,
the wiring of a built project (the lines before power, then the steps, one at a time or all at once) and the pictures
the project holds: the breadboard, and the schematic and the PCB that the build with --keep kept as files. No tick on
a phase that is not ok. Only the build with --keep draws the schematic and the PCB. The page reads the project's files and its board logs, and cannot see your wiring or what the board shows now. In
the parts fold each need has a row: its pick with a tick, each part it may pick with what you have of it and its notes, muted
(P1180), then the need's own lines (P1135). A board's own part says so (P1136). A Send box scrolls into view as it opens. Every other offer is a %s with its label, or a choice in a need's row for a pick; its effect stands in its Send box and in the developer
fold, which also says a pick's have and its notes. A pick on the NOW line says its notes under NEXT. The page's <body> carries data-fingerprint (the first 12 hex digits of the
fingerprint) and data-written (the newest change time of .spark/needs.json, requirements.json and .spark/build.json).
Only /spark:page publishes the page.""" % flow_codes.BUTTON_WORD
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder (default: here)"),
                 Argument(("--artifact",), "artifact", str, "the id of the Artifact the page is published as (P829): kept in "
                          ".spark/page.json, the id only, and answered as data.artifact by every later page", metavar="ID"),
                 COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)
    data_keys = ("file", "did", "stands_at", "phases", "fingerprint", "guide", "artifact")
    privacy_for = staticmethod(privacy_for)

    def __init__(self, read=None, parts=None, renderer=None, store=None):
        self.read, self.parts, self.renderer, self.store = read, parts, renderer, store

    def run(self, project, artifact=None, *, outside):
        renderer = self.renderer or FlowHtmlPage()
        if artifact is not None and not ARTIFACT_PATTERN.fullmatch(artifact):
            return OperationResult(findings=[Finding.of(COULD_NOT_RUN, "--artifact", codes.BAD_ARGUMENT, ARTIFACT_SENTENCE, ARTIFACT_FIX)],
                                   lines=[ARTIFACT_SENTENCE])
        published = PublishedPageStore(project)
        try:
            if artifact is not None:
                published.write(artifact)
            written = write_page(project, self.read, self.parts, renderer, self.store)
        except (OSError, UnicodeError) as refused:  # a text the file cannot hold (a lone surrogate) is a page not written
            said, fix = not_written(renderer.FILE_NAME, refused)
            return OperationResult(findings=[Finding(COULD_NOT_RUN, renderer.FILE_NAME, flow_codes.PAGE_NOT_WRITTEN, said, fix)],
                                   lines=[said])
        data = {"file": renderer.FILE_NAME, "did": "wrote", "stands_at": written.stands_at,
                "phases": [{"phase": phase["phase"], "status": phase["status"]} for phase in written.phases],
                "fingerprint": written.fingerprint, "guide": written.guide, "artifact": published.read()}
        return OperationResult(data, lines=["wrote %s: %s" % (renderer.FILE_NAME, renderer.PURPOSE_MESSAGE)])
# --- end MVP ---
