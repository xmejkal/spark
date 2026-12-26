"""
The facts of one read of a project's flow (P1060, #1558) and the functions that read it: the Value `FlowReading`, which `reading_of` makes
once, with `phases_of`, `flow_and_guide`, `now_steps` and the NOW line's words (moved from show_flow.py, #2670, so the flow's own library
modules import no Operation module). `flow.py show --json` prints the reading as its data, and `page_file.compose_page` draws the
page from it, so the page and `show` never read the project by two routes (D22 of the P1038 design).
"""

import datetime
from collections import namedtuple
from pathlib import Path

from spark.breadboard.tabbed_page import page_title
from platform_base.core.renderers import copy_line
from platform_base.core.result import NextStep
from platform_base.core.text_guards import printable
from platform_base.core.zone_time import stamp
from spark.firmware.project_secrets import ProjectSecrets
from spark.flow import deploy_reading, flow_codes, page_words, phase_steps
from spark.flow.fingerprint import FILES, fingerprint_of
from spark.flow.guide import guide_of, stands_at_of
from spark.flow.page_words import page_says
from spark.flow.parts_reader import PartsReader
from spark.flow.phase_readers import (BreadboardReader, BuildReader, DeployReader, FirmwareReader, IdeaReader, NeedsReader,
                                       RequirementsReader, SimulateReader)
from spark.flow.published_page import PublishedPageStore
from spark.flow.wired_board import read_wired, with_wired
from spark.records import spark_store, store
from spark.records.brief import Brief
from spark.records.spark_app import TABLE


# --- MVP ---
#: The readers of the nine phases, in the order of `flow_codes.PHASES`.
READERS = (IdeaReader(), NeedsReader(), PartsReader(), RequirementsReader(), BuildReader(), BreadboardReader(),
           FirmwareReader(), SimulateReader(), DeployReader())
#: One line of the guide, after the phases (P1030): its label, as the page writes it, and its items, comma apart.
GUIDE_LINE = "  %s: %s"
#: The NOW line's end: the key of the now offer, whose step `next` holds.
NOW_KEY = " [%s]"
#: The NOW line's end for a next-only step (P1034): its op, and NEEDS_YOU for a step that needs the person or their yes.
NOW_STEP, NEEDS_YOU = " [next: %s%s]", ", needs you"


class FlowReading(namedtuple("FlowReading", "name phases guide fingerprint deploy stamp artifact steps goal", defaults=((), None))):
    """Value: every fact of one read of a project's flow. `name` is the project folder's name, `phases` its Phases in
    order, `guide` its guide (`guide_of`, P977, with the line to type of `flow_reading.with_command`, P1286), `fingerprint`
    its sha256 (`fingerprint_of`, P829), `deploy` the newest board log (`deploy_reading.deploy_data`, P1043), `stamp`
    `{"newest": time or None}`, the newest change of the fingerprint's files, `artifact` the id of the Artifact the page is
    published as, or None (P829), and `steps` the NextSteps of its now (`flow_reading.now_steps`), whose argv hold whole paths:
    `show` puts them in `next`, so `to_dict` leaves them out, and `goal` the brief's goal, or None (`flow_reading.goal_of`, P1257)."""

    __slots__ = ()

    @property
    def stands_at(self):
        """Where the project stands: the guide's now phase (`guide.stands_at_of`, the one rule, P1030)."""
        return stands_at_of(self.guide)

    @property
    def title(self):
        """The page's title, from the folder's name (`page_title`): Claude names the published Artifact with it (P1060)."""
        return page_title(self.name)

    def to_dict(self):
        """`data` of `flow.py show`: the keys from before P1060 first, then the name, the title, the stamp and the Artifact."""
        return {"phases": [phase.to_dict() for phase in self.phases], "stands_at": self.stands_at, "fingerprint": self.fingerprint,
                "guide": self.guide, "deploy": self.deploy, "name": self.name, "title": self.title, "stamp": self.stamp,
                "artifact": self.artifact, "goal": self.goal}


def privacy_for(project, secrets=None):
    """The Privacy of a run on `project`: its path, the store's and the home folder's masked (P677), and the values of its
    secrets files as `***` (P1060): `secrets`, else `ProjectSecrets.read`'s. With `secrets=()` it masks the paths only."""
    if secrets is None:
        secrets = ProjectSecrets.read(project).values
    return spark_store.privacy_for(project, secrets)


def needs_you(step):
    """Whether a person reads `step` with NEEDS_YOU: it needs the person's hands or their yes (P1035 review, one rule)."""
    return bool(step.needs_person or step.needs_yes)


def now_tag(now, steps):
    """The end of the NOW line: the key of its offer, else the op of its first step (P1034), else nothing."""
    if now["offer"]:
        return NOW_KEY % now["offer"]
    return NOW_STEP % (steps[0].op, NEEDS_YOU if needs_you(steps[0]) else "") if steps else ""


def joins_now_line(tag):
    """Whether NOW's design checks text (P1341, `now.design_checks`) joins the NOW line: only with no tag (`now_tag`), so a
    tag stays last and never reads as the design checks' step. With a tag, `guide_lines` prints the text as its own line."""
    return not tag


def guide_now_line(guide, steps=()):
    """The NOW line of `guide`, with the key of its offer or the op of its next-only step (`now_tag`), or None when it has
    no now: `guide_lines`' first line, and the line a kept build ends with when show names no step (P1292). With no tag,
    the design checks text (P1341, read with `.get`) ends it (`joins_now_line`)."""
    now = guide["now"]
    if not now:
        return None
    tag = now_tag(now, steps)
    joined = [now["design_checks"]] if now.get("design_checks") and joins_now_line(tag) else []  # P1341
    return printable(GUIDE_LINE % (flow_codes.GUIDE_NOW % now["phase"], " ".join([now["says"] + tag] + joined)))


def now_steps(project, phases, guide):
    """The `next` of `show`: the step of the offer the guide's now names (P1030), else the next-only step of the now
    phase (`phase_steps.steps_of`, P1034). An empty `next` means: read data.guide.now."""
    key = guide["now"]["offer"] if guide["now"] else None
    if key:
        return [offer.step for phase in phases for offer in phase.offers if offer.key == key]
    return phase_steps.steps_of(project, phases, guide)


def without_default_store(step):
    """`step` with no SPARK_HOME in its env when that names the default store (`store.default_store()`, both sides
    resolved), and no env at all when nothing else is left (P1286). Only the page's line reads it: `next` keeps P473's env."""
    env = dict(step.env or {})
    if "SPARK_HOME" not in env or Path(env["SPARK_HOME"]).resolve() != store.default_store().resolve():
        return step
    del env["SPARK_HOME"]
    return step._replace(env=env or None)


def phases_of(project, readers=None, deploy=None, board=None):
    """The Phases of `project`, one per reader in the readers' order: the one source of the phases, for `show`, the page
    (P827) and a request (P829), which needs no guide. `readers` are the PhaseReaders a test swaps (None: `READERS`).
    The deploy phase is read from `deploy`, the run's DeployState (P1043; None: read here, once), and the phases are said
    as the WiredBoard `board` says them (P1044, `wired_board.with_wired`; None: read here from the sheet and the deploy)."""
    readers = readers or READERS
    deploy = deploy if deploy is not None else deploy_reading.read_deploy(project)
    readers = [DeployReader(deploy) if isinstance(reader, DeployReader) else reader for reader in readers]
    board = board if board is not None else read_wired(project, deploy)
    phases = [reader.answer(project) for reader in readers]
    return with_wired(project, phases, board)


def flow_and_guide(project, readers=None, deploy=None):
    """(the Phases of `project`, its guide, `guide.guide_of`): `show` and the page compute the guide once (P1030). The
    deploy's state is read once too (`deploy`, else here), and the deploy phase and the guide both take it (P1043), and so
    is the WiredBoard (P1044)."""
    deploy = deploy if deploy is not None else deploy_reading.read_deploy(project)
    board = read_wired(project, deploy)  # once: the phases and data.guide.wired agree (P1044)
    phases = phases_of(project, readers, deploy, board)
    return phases, guide_of(project, phases, deploy=deploy, board=board)


def stamp_of(project):
    """`{"newest": time}`: the newest change time of the fingerprint's files in `project`, in the machine's zone
    (`zone_time.stamp`), or None when none is there. Python writes it, so the page stays the same bytes for the same flow
    (P829); the page carries it as data-written."""
    times = [path.stat().st_mtime for path in (Path(project) / name for name in FILES) if path.is_file()]
    return {"newest": stamp(datetime.datetime.fromtimestamp(max(times))) if times else None}


def goal_of(project):
    """The brief's goal as `Brief.read` reads it (the reader of the idea phase), or None for none, a blank one or an unreadable brief (P1257)."""
    brief, _ = Brief.read(project)  # a second read, kept: the idea phase's reading holds the goal only inside its sentence, so reading_of has no goal to take
    return brief.goal if brief.has_goal else None


def with_perfboard_command(guide, project, table=TABLE):
    """`guide` with `command` on its Perfboard station when it holds a step (P1770): the line a person types for it, as `with_command`'s."""
    board = guide.get("perfboard")
    step = board.get("step") if board else None
    if not step:
        return guide
    given = NextStep(step["op"], step["argv"], step["why"], tuple(step["effects"]), step["needs_yes"], step.get("needs_person"), step.get("env"))
    return dict(guide, perfboard=dict(board, command=copy_line(without_default_store(given), Path.home(), privacy_for(project), table)))


def with_command(guide, steps, project, table=TABLE):
    """`guide` with `command` and `no_command` on its now (P1286): for the deploy, `command` is the line a person types for
    its step (`renderers.copy_line` of `steps[0]` without the default store's env, in the page's privacy), and when there
    is none `no_command` is NO_LINE_TO_TYPE_SAYS; every other now gets both null. Every now also gets `heading` (the NOW box's head, as the page writes it), `heading_on_page` (the same with no actor) and `says_on_page` (the sentence in the words of the `--web` page, `page_words.page_says`; none for a sentence with no row; P1733), and `button_says`: its sentence for a screen that draws the step's button
    (`flow_codes.NOW_BUTTON`), or None for a sentence that has none (P1732). `table` is the ScriptTable a test swaps (`TABLE._replace(folder=...)`)."""
    guide = with_perfboard_command(guide, project, table)
    now = guide["now"]
    if not now:
        return guide
    deploy = now["phase"] == flow_codes.DEPLOY
    command = copy_line(without_default_store(steps[0]), Path.home(), privacy_for(project), table) if deploy and steps else None
    no_command = flow_codes.NO_LINE_TO_TYPE_SAYS if deploy and command is None else None
    page_sentence = page_words.next_free_step_says(now["says"], steps, project) or page_says(now["says"])
    page = {"says_on_page": page_sentence} if page_sentence else {}  # no row: the page keeps `says`
    return dict(guide, now=dict(now, command=command, no_command=no_command, button_says=flow_codes.NOW_BUTTON.get(now["says"]), heading=flow_codes.NOW_BY % (now["phase"], flow_codes.NOW_BY_JOIN.join(now["by"])),
                                heading_on_page=flow_codes.GUIDE_NOW % now["phase"], **page))


def reading_of(project, readers=None, table=TABLE):
    """The FlowReading of `project`, the flow read once (P1060): its folder's name, the phases and the guide
    (`flow_and_guide`) with the deploy's line to type (`with_command`, P1286), the fingerprint, the deploy, the stamp, the
    Artifact the page is published as and the now's steps (`now_steps`). `show` prints it and the page draws it. `readers`
    are the PhaseReaders a test swaps (None: `READERS`), `table` the ScriptTable."""
    deploy = deploy_reading.read_deploy(project)  # once: the phase, the guide and data.deploy agree (the review of #1579)
    phases, guide = flow_and_guide(project, readers, deploy)
    steps = now_steps(project, phases, guide)
    return FlowReading(Path(project).resolve().name, phases, with_command(guide, steps, project, table), fingerprint_of(project, phases),
                       deploy_reading.deploy_data(deploy), stamp_of(project), PublishedPageStore(project).read(), steps, goal_of(project))
# --- end MVP ---
