"""
Where a project stands as an Operation on the core (P825, #1183): each phase's reader in order, one line per phase, the
offers each phase holds, the guide (P977) and the step of its now: the now offer's (P1030), else the now phase's
(P1034, `phase_steps`). It reads and never writes. `flow.py show` is
its CLI. `reading_of` reads the flow once as a FlowReading, which `show` prints and the page (P827) draws (P1060); the
requests (P829) read the same phases.
"""

import datetime
from pathlib import Path

from spark.flow import deploy_reading, flow_codes, page_words, phase_steps
from spark.flow.fingerprint import FILES, fingerprint_of
from spark.flow.flow_reading import FlowReading
from spark.flow.guide import guide_of
from spark.flow.offer_steps import needs_instead
from spark.flow.published_page import PublishedPageStore
from spark.flow.wired_board import read_wired, with_wired
from spark.flow.flow_codes import picked_sentence
from spark.flow.page_words import page_says
from spark.flow.parts_reader import PartsReader, pick_need
from spark.flow.phase_readers import (MARKS, BreadboardReader, BuildReader, DeployReader, FirmwareReader, IdeaReader, NeedsReader,
                                       RequirementsReader, SimulateReader)
from spark.firmware.project_secrets import ProjectSecrets
from spark.records import store
from spark.records.brief import Brief
from spark.records.paths_privacy import paths_privacy
from spark.core.operation import COMMON_ARGUMENTS, READS, Operation
from spark.core.privacy import is_open_placeholder
from spark.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS
from spark.core.renderers import SCRIPTS, copy_line
from spark.core.result import Finding, NextStep, OperationResult
from spark.core.text_guards import printable
from spark.core.zone_time import stamp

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
#: How many offer keys a person's line shows; the rest are counted. The JSON holds them all.
OFFERS_SHOWN = 5
#: One need of the parts phase (P1135): its id, then its pick with the tick, its lines and its pick keys (NEED_OFFERS), each
#: with what you have of its part (HAVE_KEY).
NEED_LINE, NEED_OFFERS, HAVE_KEY = "      %s: %s", "offers: %s", "%s (%s)"
#: A pick's notes (P1180), on a line of their own under its need's line: its key, then its notes.
NOTE_LINE = "        %s: %s"
#: The Finding of a phase that holds problems or could not run: its first sentence, and where to look.
PHASE_SENTENCE = "%s: %s"
PHASE_FIX = "read what the phase says in data.phases"
#: The note of `show` on a secrets file that cannot be read or parsed (P1060 D5): `show` runs, and the mask is off for that
#: file's values. It names the file, never its text: a parse error's text holds the line, and the line the secret.
MASK_OFF = "the mask is off for %s: it cannot be read or parsed, so spark cannot mask its values. Repair or remove it"


def privacy_for(project, secrets=None):
    """The Privacy of a run on `project`: its path, the store's and the home folder's masked (P677), and the values of its
    secrets files as `***` (P1060): `secrets`, else `ProjectSecrets.read`'s. With `secrets=()` it masks the paths only."""
    if secrets is None:
        secrets = ProjectSecrets.read(project).values
    return paths_privacy(project, secrets)


def said_of(items):
    """Items as one text (P1044): a space after one that ends in a full stop, else a comma."""
    return "".join(item + (" " if item.endswith(".") else ", ") for item in items[:-1]) + "".join(items[-1:])


def need_lines(phase):
    """One NEED_LINE per need of the parts phase that has a pick, a line or a pick offer (P1135): its pick with the tick,
    its lines, then its pick keys, each with its `have`; under it a NOTE_LINE per pick that has notes (P1180)."""
    lines = []
    for need in phase.needs or []:
        picks = [offer for offer in phase.offers if pick_need(offer.key) == need.need]
        items = ([MARKS[OK][1] + " " + picked_sentence(need.picked)] if need.picked else []) + need.says
        items += [NEED_OFFERS % ", ".join(HAVE_KEY % (offer.key, offer.have) for offer in picks)] if picks else []
        lines += [NEED_LINE % (need.need, said_of(items))] if items else []
        lines += [NOTE_LINE % (offer.key, said_of(list(offer.notes))) for offer in picks if offer.notes]
    return lines


def phase_line(phase):
    """One phase as a person reads it: `  ✓ needs: 2 need(s): soil, wet (claude)`, where the mark alone says ok, then each
    need's line (`need_lines`), then up to OFFERS_SHOWN keys of the offers that stand on no need's line and how many more,
    indented."""
    word = MARKS[phase.status][0]
    lines = ["  %s %s: %s (%s)" % (phase.mark, phase.phase, said_of(([word] if word else []) + phase.says), phase.by)]
    lines += need_lines(phase)
    named = {need.need for need in phase.needs or []}
    keys = [offer.key for offer in phase.offers if pick_need(offer.key) not in named]
    more = ["+%d more" % (len(keys) - OFFERS_SHOWN)] if len(keys) > OFFERS_SHOWN else []
    lines += ["      offers: %s" % ", ".join(keys[:OFFERS_SHOWN] + more)] if keys else []
    return [printable(line) for line in lines]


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


def guide_lines(guide, steps=()):
    """The guide as a person reads it in a terminal (P1030): NOW with the key of its offer or the op of its next-only step
    (`now_tag`), the deploy's line to type or why there is none (P1286, `with_command`), the design checks text on a
    tagged now (P1341, `joins_now_line`), gate A's row (P1220), DONE,
    LATER, the simulation line (the free checks' state and why there is no simulation, P1209, read with `guide.get`), SET
    ASIDE. A list with no item draws no line. The page draws its
    station line in place of DONE and LATER (P1119); the CLI keeps them. The line that says nothing is open (P1043,
    `guide.get`, as the page reads it) stands where NOW would, right after it: the two never both hold (P1142)."""
    now = guide["now"]
    lines = [guide_now_line(guide, steps)] if now else []
    lines += [GUIDE_LINE % (flow_codes.LINE_TO_TYPE_LABEL, now["command"])] if now and now.get("command") else []  # P1286
    lines += ["  " + now["no_command"]] if now and now.get("no_command") else []
    lines += ["  " + now["design_checks"]] if now and now.get("design_checks") and not joins_now_line(now_tag(now, steps)) else []
    lines += ["  " + now["open_questions"]] if now and now.get("open_questions") else []  # P1118: its own line, so a tag stays last
    lines += ["  " + guide["no_open_phase"]] if guide.get("no_open_phase") else []
    lines += [GUIDE_LINE % (flow_codes.TESTED_LABEL, guide["gate_a"]["says"])] if guide.get("gate_a") else []  # P1220: gate A's row
    lines += [GUIDE_LINE % (flow_codes.GUIDE_DONE, ", ".join(guide["done"]))] if guide["done"] else []
    lines += [GUIDE_LINE % (flow_codes.GUIDE_LATER, ", ".join(guide["later"]))] if guide["later"] else []
    board = guide.get("perfboard")  # P1770: the Perfboard station, its note and its step: the line to type, else the step's op and argv
    step = board.get("step") if board else None
    typed = board.get("command") or " ".join([step["op"], *map(str, step["argv"])]) if step else None
    lines += [GUIDE_LINE % (page_words.PERFBOARD_LABEL, " ".join(filter(None, [board.get("note_says"), typed])) or board["said"])] if board else []
    simulation = guide.get("simulation") or {}
    lines += ["  " + simulation["line"]] if simulation.get("line") else []
    lines += [GUIDE_LINE % (flow_codes.GUIDE_SET_ASIDE, ", ".join(guide["set_aside"]))] if guide["set_aside"] else []
    return [printable(line) for line in lines]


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


def with_perfboard_command(guide, project, scripts=SCRIPTS):
    """`guide` with `command` on its Perfboard station when it holds a step (P1770): the line a person types for it, as `with_command`'s."""
    board = guide.get("perfboard")
    step = board.get("step") if board else None
    if not step:
        return guide
    given = NextStep(step["op"], step["argv"], step["why"], tuple(step["effects"]), step["needs_yes"], step.get("needs_person"), step.get("env"))
    return dict(guide, perfboard=dict(board, command=copy_line(without_default_store(given), Path.home(), privacy_for(project), scripts)))


def with_command(guide, steps, project, scripts=SCRIPTS):
    """`guide` with `command` and `no_command` on its now (P1286): for the deploy, `command` is the line a person types for
    its step (`renderers.copy_line` of `steps[0]` without the default store's env, in the page's privacy), and when there
    is none `no_command` is NO_LINE_TO_TYPE_SAYS; every other now gets both null. Every now also gets `heading` (the NOW box's head, as the page writes it), `heading_on_page` (the same with no actor) and `says_on_page` (the sentence in the words of the `--web` page, `page_words.page_says`; none for a sentence with no row; P1733), and `button_says`: its sentence for a screen that draws the step's button
    (`flow_codes.NOW_BUTTON`), or None for a sentence that has none (P1732). `scripts` is the scripts folder a test
    swaps."""
    guide = with_perfboard_command(guide, project, scripts)
    now = guide["now"]
    if not now:
        return guide
    deploy = now["phase"] == flow_codes.DEPLOY
    command = copy_line(without_default_store(steps[0]), Path.home(), privacy_for(project), scripts) if deploy and steps else None
    no_command = flow_codes.NO_LINE_TO_TYPE_SAYS if deploy and command is None else None
    page_sentence = page_words.next_free_step_says(now["says"], steps, project) or page_says(now["says"])
    page = {"says_on_page": page_sentence} if page_sentence else {}  # no row: the page keeps `says`
    return dict(guide, now=dict(now, command=command, no_command=no_command, button_says=flow_codes.NOW_BUTTON.get(now["says"]), heading=flow_codes.NOW_BY % (now["phase"], flow_codes.NOW_BY_JOIN.join(now["by"])),
                                heading_on_page=flow_codes.GUIDE_NOW % now["phase"], **page))


def reading_of(project, readers=None, scripts=SCRIPTS):
    """The FlowReading of `project`, the flow read once (P1060): its folder's name, the phases and the guide
    (`flow_and_guide`) with the deploy's line to type (`with_command`, P1286), the fingerprint, the deploy, the stamp, the
    Artifact the page is published as and the now's steps (`now_steps`). `show` prints it and the page draws it. `readers`
    are the PhaseReaders a test swaps (None: `READERS`), `scripts` the scripts folder."""
    deploy = deploy_reading.read_deploy(project)  # once: the phase, the guide and data.deploy agree (the review of #1579)
    phases, guide = flow_and_guide(project, readers, deploy)
    steps = now_steps(project, phases, guide)
    return FlowReading(Path(project).resolve().name, phases, with_command(guide, steps, project, scripts), fingerprint_of(project, phases),
                       deploy_reading.deploy_data(deploy), stamp_of(project), PublishedPageStore(project).read(), steps, goal_of(project))


def read_flow(project, readers=None):
    """(the Phases of `project`, and `stands_at`, the guide's now phase): a projection of `reading_of`, for the tests."""
    reading = reading_of(project, readers)
    return reading.phases, reading.stands_at


class ShowFlow(Operation):
    """
    Operation: where a project stands. Its data is the FlowReading of `reading_of` (P1060): `data.phases` (each Phase as a
    dict), `data.stands_at`, the guide's now phase (`stands_at_of`, P1030), `data.fingerprint` (`fingerprint_of`, P829),
    `data.guide` (`guide_of`, P977), `data.deploy`, the newest board log (`deploy_reading.deploy_data`, P1043), then
    `data.name`, `data.title` (the page's), `data.stamp`, `data.artifact` and `data.goal`, the brief's goal or None (P1257). Its lines start with the guide's, and `next`
    holds the now offer's step (P1030), else the now phase's next-only step (P1034). A phase
    that holds problems or could not run adds one Finding of that status, so the exit says so; every phase still answers.
    `readers` are the PhaseReaders a test swaps (None: `READERS`), `scripts` the scripts folder (None: `SCRIPTS`).
    """

    name = "show-flow"
    summary = "Say where a project stands, phase by phase from the idea to the deploy, and what each phase offers next (P825)."
    details = """flow.py show reads the project's files and the store, and writes nothing. It says each phase in order: idea,
needs, parts, requirements, build, breadboard, firmware, simulate and deploy. Each phase has a status (ok, problems,
could-not-run, not-started, partial or stale, or none), who does it (you, claude or your terminal), what it says, its
offers and needs (each need of the parts phase that counts, with picked, its picks by name, and says, its own lines;
null on every other phase and on a parts phase with problems or that could not run, P1135). With a goal in the brief
(.spark/project.json), the idea is ok and says the goal. With no goal, or with a brief that cannot be read, it has none
and says so. A hand-written project (requirements.json and no needs) has none for its needs and parts, and so has a
project whose last need was dropped, which says so. Written firmware and a simulated image have none, because what their
sentences say is for you to judge. An offer is a key, such as pick:soil:x-led, with a label (the words of its button,
such as Build the board), its effect (plain sentences that name every write it makes), makes_stale (the phases it can
make out of date, only those that hold something now), part (a pick's part, else null), have (what you have of a
pick's part, in the breadboard sheet's words: yours, in your drawer or to get; else null) and notes, a pick's notes as
plain sentences, [] for none (P1180), and own_part, the board's own part that serves the need, such as onboard button,
else null: a board's pick for a need that does not compute names it in its label, and its first note says when a
compute need picked that board (P1136). The text says a pick's notes on a line of its own under its need's line.
With listed changes in breadboard.md and no follow-up after the sheet that last changed the list (no board log, no check record of the free checks
later than it), the breadboard is now, by you and Claude: data.guide.now.changes holds the count of the sheet's own
"Changes since" lines, and the next step is check-firmware (P1270). A simulate that no run tested names the free step first in next (P1738):
check-design while no current check-design record exists, or a current one found problems or could not look while the free checks have not passed (P1795, P1827),
then check-firmware while no current record says ok, then flash-image while the sim/ folder holds no image or firmware/ changed after
it, then the look with --no-simulation, then deploy --no-simulation --dry-run, which reads, runs the compile check and flashes nothing (it writes no record, so the look comes first). The paid run-scenario step
comes after it. A deploy ok on the image the project holds now closes the simulate. After the pin names changed since the free checks last
read them, the firmware is stale, and the next step is check-firmware. A pin that moved keeps its name, so it does not make
the firmware stale, and spark still says to rewire. A rebuild of the same design keeps the time of the sheet that last changed the list. A check or a board log after it keeps the rewire closed (P1363).
Each station of data.guide.stations also says its words (P1732): name (its plain name), shown_mark (its mark, never a tick
for a status that is not ok), word (its status word) and note_says (its note's words, or null; the Parts station's adds the line that names each part to get, P1900) and said (its place and word, for a screen reader). A station after a stale one (note after-stale) shows the stale mark and word, while its phase in data.phases keeps its own status (P1741). data.guide.unbuilt lists the steps spark has not built (PCB and Case: key, name, said). Each station also holds `step` (P1770): the show-layout step on the Wiring station after a fresh, good build, else null, and the needs step on the Needs station on every project (P1823, P1257) and on the Parts station once a need is written; before that its note_says says why (P1854). data.guide.perfboard is the Perfboard station (key, name, place, said, note_says, step): its step is show-layout on the perfboard surface of the layout record, after a fresh, good build. data.guide.now.heading is the NOW box's head, as the page writes it, and data.guide.now.button_says
is the now sentence for a screen that draws the step's button, or null when the sentence has none. The core speaks to a chat and a terminal, and the
`--web` page has neither (P1733): data.guide.now.says_on_page is the now sentence in the page's own words (absent where the page has none yet), and
data.guide.now.heading_on_page its head with no actor. The `--web` server puts each in the place of its key (`host_words.on_page`); the CLI and stdio keep both
keys beside the chat's words, and so do data.guide.now.design_checks_on_page and data.guide.no_open_phase_on_page. data.guide.now.open_questions (P1118) names the keys that .spark/research-replies.json holds with no value, and open_questions_on_page says it with no key. A layout edit after the build makes the breadboard stale, and its next step is the build (P1413). flow.py show runs no offer."""
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder (default: here)"), COMMON_ARGUMENTS["json"])
    effects = (READS,)
    data_keys = ("phases", "stands_at", "fingerprint", "guide", "deploy", "name", "title", "stamp", "artifact", "goal")
    privacy_for = staticmethod(privacy_for)

    @classmethod
    def for_screen(cls, envelope, project):
        """The `next` step of a pick that still holds a `<part>` is the needs step (P1854): a screen has no line to paste for it."""
        if not isinstance(envelope.get("next"), list):
            return envelope
        return dict(envelope, next=[needs_instead(step) if isinstance(step, dict) and step.get("op") == "pick"
                                    and any(is_open_placeholder(str(word)) for word in step.get("argv") or []) else step
                                    for step in envelope["next"]])

    def __init__(self, readers=None, scripts=None):
        self.readers = readers or READERS
        self.scripts = scripts or SCRIPTS

    def run(self, project, *, outside):
        reading = reading_of(project, self.readers, self.scripts)
        phases, guide = reading.phases, reading.guide
        findings = [Finding(phase.status, phase.phase, flow_codes.PHASE_PROBLEMS if phase.status == PROBLEMS else flow_codes.PHASE_COULD_NOT_RUN,
                            PHASE_SENTENCE % (phase.phase, phase.says[0]), PHASE_FIX)
                    for phase in phases if phase.status in (PROBLEMS, COULD_NOT_RUN)]
        steps = reading.steps
        lines = guide_lines(guide, steps)
        lines += [line for phase in phases for line in phase_line(phase)]
        data = reading.to_dict()
        notes = [{"subject": name, "sentence": MASK_OFF % name} for name in ProjectSecrets.read(project).unreadable]
        lines += [printable("  " + note["sentence"]) for note in notes]  # show has no headline, so its text holds its lines only
        return OperationResult(data, findings, steps, lines=lines, notes=notes or None)
# --- end MVP ---
