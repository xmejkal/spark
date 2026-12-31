"""
The page of a project, composed, masked and written (moved from write_flow_page.py, #2670, so `now_follow_up` and the build write the page with no
import of an Operation module): `write_page` reads the flow once (`flow_reading.reading_of`, P1060), composes its FlowPage with the pure
`compose_page`, masks it and writes `page.html` in the project. A build with --keep writes the same page through `write_kept_page`, with the
three pictures it drew. `write_flow_page.WriteFlowPage` is the Operation (`flow.py page`).
"""

from collections import namedtuple
from pathlib import Path

from spark.layout import layout_edits
from spark.breadboard import planned_layout, sheet, tabbed_page, wiring_steps
from spark.breadboard.svg_diagram import SvgBreadboardDiagram
from platform_base.core.errors import CodedMessageError
from spark.flow import deploy_reading, flow_codes
from spark.flow.flow_page import FlowHtmlPage, FlowPage, PageWiring, Picture
from spark.flow.flow_reading import privacy_for, reading_of
from spark.flow.page_sections import PageStep
from spark.records.next_steps import REQUIREMENTS_FILE
from spark.firmware.project_secrets import ProjectSecrets
from spark.records import store

# --- MVP ---
#: Value: what `write_page` wrote: the path, the masked phases, where the project stands, the flow's fingerprint and the
#: masked guide (P977).
Written = namedtuple("Written", "path phases stands_at fingerprint guide")
#: The titles of the pictures, in the order of a build's three tabs.
BREADBOARD_TITLE, SCHEMATIC_TITLE, PCB_TITLE = flow_codes.BREADBOARD_TITLE, "Schematic", "PCB"
#: Value: what a page shows of the project besides its phases: its pictures and its wiring (a PageWiring or None).
PageParts = namedtuple("PageParts", "pictures wiring")
#: Value: one picture the project keeps as a file: its title, the file (in the project) and what to say when it is not there.
KeptPicture = namedtuple("KeptPicture", "title file missing")
#: The pictures a project keeps, in the order of a build's three tabs: the sheet's step writes the first, the build's keep
#: step the other two (`tabbed_page.SCHEMATIC_FILE` and `PCB_FILE`).
KEPT_PICTURES = (KeptPicture(BREADBOARD_TITLE, Path(SvgBreadboardDiagram.FILE_NAME),
                             flow_codes.NO_PICTURE_FILE % SvgBreadboardDiagram.FILE_NAME),
                 KeptPicture(SCHEMATIC_TITLE, tabbed_page.SCHEMATIC_FILE, flow_codes.NOT_DRAWN_HERE),
                 KeptPicture(PCB_TITLE, tabbed_page.PCB_FILE, flow_codes.NOT_DRAWN_HERE))


class FlowPageStore:
    """Adapter: writes the page into the project folder, and says the path it wrote. It writes through the store's
    whole-file write (`store.replace_file`: `.part`, then a rename, P1035 PR 2), so a write that fails halfway leaves the
    old page whole, and an old page that is not UTF-8 is written over, as before."""

    def write(self, project, file_name, text):
        path = Path(project) / file_name
        store.replace_file(path, text)
        return path


class SecretsUnreadableError(CodedMessageError, OSError):
    """Error: the project holds a secrets file that cannot be read or parsed (P1060 D5), so `write_page` writes nothing: the
    page is published, and a value spark cannot read it cannot mask. An OSError, so that every writer that reports a page
    not written reports this one in its own words (its sentence is at the raise: V1). A CodedMessageError too (C5), with the code of a page not written. Its text names
    the files by their paths in the project and holds nothing of them."""


def kept_pictures(project):
    """The pictures `flow.py page` shows, by itself: each one the project holds as a file (`KEPT_PICTURES`), or why it is not
    there. The schematic and the PCB are files only once a build has kept them."""
    pictures = []
    for title, name, missing in KEPT_PICTURES:
        path = Path(project) / name
        try:
            pictures.append(Picture(title, path.read_text(encoding="utf-8"), None))
        except (OSError, ValueError):
            pictures.append(Picture(title, None, flow_codes.UNREADABLE_PICTURE % path.name if path.exists() else missing))
    return pictures


#: How many seconds a kept layout may be newer than the picture before the picture is called old: a build writes the layout and the picture within a moment of each other.
PICTURE_GRACE_SECONDS = 2


def picture_note(project):
    """`flow_codes.PICTURE_IS_OLD` when a kept layout (the editor's breadboard.json, the layout record of edit-layout) is newer than the kept
    breadboard.svg, so that the steps show a move the picture does not (P1267); else None. The page cannot draw a picture: only a build does."""
    project = Path(project)
    # shortcut: mtimes, a copy of the project can fool it, and an Undo with no build leaves the note on a picture that matches again; a fingerprint when the picture is kept with one
    try:
        drawn = (project / SvgBreadboardDiagram.FILE_NAME).stat().st_mtime
    except OSError:
        return None
    moved = [path.stat().st_mtime for path in (project / sheet.EDITABLE_DRAWING.FILE_NAME, project / layout_edits.RECORD_FILE) if path.is_file()]
    return flow_codes.PICTURE_IS_OLD if moved and max(moved) - drawn > PICTURE_GRACE_SECONDS else None


def kept_wiring(project):
    """The PageWiring of a built project, or why there is none: a refusal of the sheet in its own words, anything else (a
    broken circuit.json) in one fixed sentence. None when the project has no requirements.json: there is nothing to wire."""
    requirements = Path(project) / REQUIREMENTS_FILE
    if not requirements.is_file():
        return None
    try:
        read = planned_layout.read_build(requirements)
        data = sheet.wiring_data(requirements, read=read)
    except Exception as stopped:  # noqa: BLE001  a circuit.json can hold anything: whatever it raises, the page is written
        return PageWiring([], [], [], str(stopped) if isinstance(stopped, sheet.REFUSALS) else flow_codes.WIRING_UNREADABLE)
    holes = sheet.step_holes(requirements, read)  # P1267: the plan the sheet and show-layout use
    return PageWiring([PageStep(step.number, wiring_steps.with_holes(step.words, holes.get(step.number) if holes else None),
                                *(holes.jumper(step.number) if holes else (None, None))) for step in data.steps], [item._asdict() for item in data.before_power.items],
                      list(data.before_power.records), None, data.parts_lines, picture_note(project))


def kept_parts(project):
    """The PageParts of `project`: its kept pictures and its wiring."""
    return PageParts(kept_pictures(project), kept_wiring(project))


def masked_page(page, privacy, svg_privacy):
    """`page` with every text masked by `privacy`: the title, each phase, the pictures' titles and reasons, the notes, the
    wiring and the guide. A picture's SVG takes `svg_privacy`, the paths-only mask (P1060): a secret's value masked inside a
    drawing would break the drawing."""
    masked = privacy.masked
    pictures = [Picture(masked(picture.title), svg_privacy.masked(picture.svg), masked(picture.why_missing)) for picture in page.pictures]
    wiring = PageWiring(*masked(tuple(page.wiring))) if page.wiring else None
    return FlowPage(masked(page.title), masked(page.phases), masked(page.stands_at), pictures, masked(page.notes), wiring,
                    page.fingerprint, page.written, masked(page.guide), masked(page.deployed))


def compose_page(reading, parts):
    """The FlowPage of `reading`, a FlowReading, and `parts`, its PageParts: the reading's title, its phases as dicts,
    where it stands, the pictures, the bench note, the wiring, the fingerprint, the newest change as `written` and the
    guide, and ON THE BOARD's sentence from `data.deploy` (P1062). Pure: it reads no file, so every fact on the page is one
    that `flow.py show` prints (D22, P1060)."""
    return FlowPage(reading.title, [phase.to_dict() for phase in reading.phases], reading.stands_at,
                    parts.pictures, (flow_codes.BENCH_NOTE,), parts.wiring, reading.fingerprint, reading.stamp["newest"], reading.guide,
                    deploy_reading.deployed_line(reading.deploy))


def write_page(project, read=None, parts=None, renderer=None, store=None):
    """
    Read the flow of `project` once (`read`), compose its FlowPage, mask it, render it and write it: a Written. `read` is
    a function `project -> FlowReading` (None: `reading_of`, the reading `flow.py show` prints, with its readers and its
    scripts folder, so the deploy's line to type is show's, P1286): a test hands its own readers or scripts folder through
    it, as one seam (R3, the review). `parts` is a function `project -> PageParts` (None: `kept_parts`), `store` a
    FlowPageStore. A `renderer` has `FILE_NAME`, `PURPOSE_MESSAGE` and `text(page)`: the page's phases are dicts, its
    pictures Pictures, and a renderer shows a phase through `page_sections.shown_phase`, which holds the tick guard. An
    OSError from the store is the caller's.
    The texts take the mask of the project's secrets (P1060), the SVG and the rendered page the paths-only one. A secrets
    file that cannot be read or parsed raises SecretsUnreadableError before anything is read or written (D5).
    """
    secrets = ProjectSecrets.read(project)
    if secrets.unreadable:
        raise SecretsUnreadableError("%s cannot be read or parsed, so spark cannot mask the values of the project's secrets",
                                         ", ".join(secrets.unreadable), code=flow_codes.PAGE_NOT_WRITTEN)
    page = compose_page((read or reading_of)(project), (parts or kept_parts)(project))
    paths = privacy_for(project, secrets=())
    page = masked_page(page, privacy_for(project, secrets.values), paths)
    renderer = renderer or FlowHtmlPage()
    # masked again once rendered: the inline breadboard's parse turns a character reference (&#47;) into a path
    path = (store or FlowPageStore()).write(project, renderer.FILE_NAME, paths.masked(renderer.text(page)))
    return Written(path, page.phases, page.stands_at, page.fingerprint, page.guide)


def write_kept_page(project, tabs):
    """(the path of the page written in `project`, what it is for): the page a build with --keep writes, with the pictures it
    drew (`tabs`: a title, an SVG or None, and why none) and the wiring the project keeps. The build is handed this function, and `kept_files` imports
    nothing of the flow. An OSError is the caller's."""
    pictures = [Picture(title, svg, None if svg else flow_codes.NOT_DRAWN_BECAUSE % why) for title, svg, why in tabs]
    return write_page(project, parts=lambda _project: PageParts(pictures, kept_wiring(project))).path, FlowHtmlPage.PURPOSE_MESSAGE
# --- end MVP ---
