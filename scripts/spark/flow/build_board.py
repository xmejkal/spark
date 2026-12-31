"""
The build as an Operation on the core (P804): a requirements file in, a board that builds out, and what --keep and
--sim-dir keep. check_spine.py is its CLI, and its `--json` line is the flat one (`FlatJsonLine`): the dict check_spine
printed, so no golden changed. `render`, the verdict's text, moved here from check_spine.py.
"""

import os
import re
import shutil
from pathlib import Path

from spark.bench import board_envelope
from spark.breadboard import tabbed_page
from spark.build import build_codes
from spark.build.build_service import LIMITS_HEAD, NO_SERIAL_NOTE, findings_of, verdict
from spark.build.kept_files import KeepAsked, keep_all, left_off, simulation_dir
from spark.build.requirements_build import RequirementsBuildService
from spark.build.stage_help_table import StageHelpTable
from spark.build.stages import BUILD, BUILD_STAGES, SIMULATION, skipped_the_build
from platform_base.core import outcomes
from platform_base.core.operation import ASKS, COMMON_ARGUMENTS, FETCHES, READS, RUNS, WRITES, Argument, Operation
from platform_base.core.outcomes import EXIT_OK, EXIT_PROBLEMS, EXIT_COULD_NOT_RUN, OK, PROBLEMS, COULD_NOT_RUN, SKIPPED, STATUS_FOR
from platform_base.core.renderers import FlatJsonLine
from platform_base.core.result import NextStep, OperationResult
from platform_base.core.text_guards import guard_lines
from spark.design import design_codes, loader
from spark.records import store
from spark.records.next_steps import kept_requirements
from spark.flow import wired_board
from spark.flow.page_words import STOPPED_FIX_ON_PAGE
from spark.flow.page_file import write_kept_page

#: What a frontend that serves only the flow's build step says of a call that is not that step (P1534): the Operation, then the
#: file the step names.
SIM_DIR_SENTENCE = "build-board: `sim_dir` is not part of the flow's build step; the simulation project goes to `sim` in the folder `keep` names"
STEP_SENTENCE = "build-board: the flow's build step has `requirements` the file requirements.json of the folder `keep` names"
STEP_FIX = "call again with `requirements` %s and `keep` %s"
#: What the closing line adds when a full build's simulation stage is skipped: every part's record skips the simulation (P778).
EVERY_PART_SKIPPED_LINE = "; every part is skipped from the simulation, so the diagram holds none of the project's parts"


def skipped_line(stages):
    """What the closing line of an ok full build adds for its skipped stage, or "" when no stage is skipped: the skipped
    code's own meaning (P1207, P999), and EVERY_PART_SKIPPED_LINE for every_part_skipped or a code CODES lacks."""
    skipped = [stage.code for stage in stages if stage.status == SKIPPED]
    if not skipped:
        return ""
    meaning = None if skipped[0] == build_codes.EVERY_PART_SKIPPED else build_codes.CODES.get(skipped[0])
    return "; " + meaning if meaning else EVERY_PART_SKIPPED_LINE


#: The skipped codes whose closing line opens with the code's meaning (P999): a pin the Wokwi part lacks is fixed in the
#: design, so the line must not open as a pass.
MEANING_FIRST = (build_codes.PIN_NOT_IN_WOKWI_PART,)
#: That closing line, filled with the code's meaning.
MEANING_FIRST_LINE = "  %s; the chain runs end to end up to the simulation"


def ok_line(stages):
    """The closing line of a build that exits 0: the board alone, a skipped code of MEANING_FIRST with its meaning first,
    or the chain run end to end with what `skipped_line` adds."""
    if skipped_the_build(stages):
        return "  the chain runs end to end for the board alone: nothing to wire, so no board was built"
    skipped = [stage.code for stage in stages if stage.status == SKIPPED]
    if skipped and skipped[0] in MEANING_FIRST:
        return MEANING_FIRST_LINE % build_codes.CODES[skipped[0]]
    return "  the chain runs end to end" + skipped_line(stages)


def render(stages, code, unserved=()):
    mark = {OK: "ok  ", PROBLEMS: "!!  ", COULD_NOT_RUN: "????", SKIPPED: "--  "}
    lines = ["", "  idea -> parts -> pin map -> schematic -> footprint -> build -> simulation", ""]
    for stage in stages:
        lines.append("  [%s] %-16s %s" % (mark[stage.status], stage.name, stage.detail))
    lines.append("")
    lines.append({
        EXIT_OK: ok_line(stages),
        EXIT_PROBLEMS: "  the chain is broken",
        EXIT_COULD_NOT_RUN: "  the chain was NOT exercised — this is not a pass",
    }[code] + (" — but not every need is on the board: %s" % ", ".join(unserved) if unserved and code == EXIT_OK else ""))
    return "\n".join(lines) + "\n"


#: Why a build names the research step next (P945): the breadboard picture cannot draw a part before its facts are found.
WHY_DRAWING_NEXT = "find the physical facts that draw this part on the breadboard picture, before you wire it"


def drawing_next_steps(kept, project):
    """The `next` of a build whose breadboard picture lacks a part's facts: one research step per record a kept entry
    names (the entry's `record`, P945), with `--project` when the build ran in a project. [] when every part is drawn."""
    records = list(dict.fromkeys(entry["record"] for entry in kept or [] if entry.get("record")))
    where = ["--project", str(project)] if project else []
    return [outcomes.add_env(outcomes.step("research", ["--part", record] + where, WHY_DRAWING_NEXT,
                                           effects=(READS, WRITES, ASKS, FETCHES)), store.read_given_env())
            for record in records]


def project_of(requirements):
    """The project folder a requirements file belongs to, or None for none given or the plugin's own library."""
    project = loader.project_for(requirements) if requirements else None
    return None if project is None or loader.is_library(project) else project


# --- MVP ---
#: What the `--web` page says of a part with no record (P1743): the reason once, then the line to paste into Claude Code.
NO_RECORD_ON_PAGE = "spark has no record of the part %s."
RESEARCH_FIX_ON_PAGE = ("Open Claude Code in this project, paste this line and press Enter. "
                        "Claude names the token cost before it starts.")
RESEARCH_LINE = '/spark:research "%s"'
PLAIN_ID = r"[a-z0-9][a-z0-9._-]*"
#: An ok row on the page (P1854): no tool version, and the simulation row without its long note. A core that is not the measured one stays said (P51).
OTHER_CORE_ON_PAGE = "spark has not been tested with this version of the program that builds boards"
UNKNOWN_CORE_ON_PAGE = "the version of the program that builds boards could not be read"
SIMULATED_ON_PAGE = "the simulator's files are written; no simulation ran"
#: What stays of the simulation's long note: that it has limits (P37), and that a test cannot read the board's prints (P190).
LIMITS_ON_PAGE = "; things it cannot show: %s"
NO_SERIAL_ON_PAGE = "; a test cannot read what the board prints"


#: A note of the simulation row (a kept diagram, a converter warning, a part left unwired): a line at the row's first indent that is
#: neither of the two the page says in its own words. The limits' own lines are indented further.
NOTE_LINE = re.compile(r"^ {11}(?! |%s|%s)(.+)$" % (re.escape(LIMITS_HEAD), re.escape(NO_SERIAL_NOTE)), re.M)


def stage_words(stage):
    """
    The page's words for one stage row (P1743). An ok build or simulation row gets `detail_on_page` (P1854: the tool's version and the
    simulation's long note are not the person's); any other row that did not stop gets `{}`. `fix_on_page` for any that stopped, and for
    a part with no record also `detail_on_page` and `line_on_page`, the line that researches it. The id goes into a line to paste, so
    an id that is not a plain slug (`PLAIN_ID`: a quote, a space, a newline) gets the fallback. The `--web` server puts these in place of `detail` and `fix`.
    """
    if stage.status == OK:
        return ok_words(stage)
    if stage.status not in (PROBLEMS, COULD_NOT_RUN):
        return {}
    if stage.code == design_codes.PART_UNUSABLE and stage.part_id and re.fullmatch(PLAIN_ID, stage.part_id):
        return {"detail_on_page": NO_RECORD_ON_PAGE % stage.part_id, "fix_on_page": RESEARCH_FIX_ON_PAGE,
                "line_on_page": RESEARCH_LINE % stage.part_id}
    return {"fix_on_page": STOPPED_FIX_ON_PAGE}


def ok_words(stage):
    """`detail_on_page` of an ok stage row, `{}` when the page says its `detail` as it is."""
    if stage.name == SIMULATION.name:
        limits = re.search(re.escape(LIMITS_HEAD) + r" \((\d+)\):", stage.detail)
        return {"detail_on_page": SIMULATED_ON_PAGE + (LIMITS_ON_PAGE % limits[1] if limits else "")
                + (NO_SERIAL_ON_PAGE if NO_SERIAL_NOTE in stage.detail else "")
                + "".join("; " + note[1] for note in NOTE_LINE.finditer(stage.detail))}
    if stage.name != BUILD.name:
        return {}
    said = stage.detail.replace(", tsci unknown", ", " + UNKNOWN_CORE_ON_PAGE)
    said = re.sub(r", tsci [^;]*", "", said)
    said = re.sub(r"the documents were measured on core [^;]*", OTHER_CORE_ON_PAGE, said)
    return {"detail_on_page": said} if said != stage.detail else {}


def said_of(stages, code, requirements, kept):
    """
    The dict `check_spine.py --json` prints: check, status and stages, with the needs the requirements file leaves off the
    board (`unserved`, and `left_off`, the CLI's sentence for each, with its picks, P1732) and the facts the board record lacks (`missing_facts`, P464) when there are any, and
    with --keep or --sim-dir what was kept (`kept`, P124), each entry without its `line`,
    which the person reads on stderr. A stage that has a code has its `code` too, after its detail; an ok stage has none
    (P936, the PO 2026-11-20: "Every stage with a code"). A stage with the status `problems` or `could-not-run` has `fix_on_page` after its code, and a part with no
    record also `detail_on_page` and `line_on_page` (P1743, `stage_words`): the `--web` page's words, which its server puts in place. The next steps, the research steps (P945) and with --keep after
    an ok build the steps of `flow.py show` (P1035, P1292), are the result's `next`, which `FlatJsonLine` writes as the
    last key.
    """
    said = {"check": "spine", "status": STATUS_FOR[code],
            "stages": [{"name": s.name, "status": s.status, "detail": s.detail, **({"code": s.code} if s.code else {}), **stage_words(s)} for s in stages],
            **({"unserved": requirements["unserved"], "left_off": left_off(requirements)} if left_off(requirements) else {}),
            **({"missing_facts": held} if (held := [item for entry in kept or [] for item in entry.get("missing_facts", [])]) else {})}
    if kept is not None:
        said["kept"] = [{key: value for key, value in entry.items() if key != "line"} for entry in kept]
    return said


class BuildBoard(Operation):
    """
    Operation: the build. It runs the chain on a requirements file (None: the reference design) with the
    RequirementsBuildService it was given, keeps what --keep and --sim-dir ask for (`kept_files.keep_all`) and removes
    the work folder, after a crash in its own steps too; the service removes one it raised past (P939). Its data is the
    dict check_spine printed with --json (`said_of`), its `next` its own steps (the drawing's research, P945; no look of
    its own since P1292: the follow-up adds show's steps, else show's NOW line), and with --keep the project it kept into is its written project (P1035), its lines the verdict's text, its diagnostics each kept entry's
    line, after the service's own lines (the service gives them to `outside.add_diagnostics`, so a crash later keeps
    them, P840, P938), and its Findings `build_service.findings_of` the stages.
    """

    name = "build-board"
    serves = ("story-build-the-design", "story-refuse-a-wrong-board")
    summary = "The one thing that has to work: a module list in, a board that builds out."
    stages = BUILD_STAGES
    details = StageHelpTable.render(stages)
    arguments = (Argument(("requirements",), "requirements", str, "a requirements.json; omit for the reference design. "
                          "\"board_only\": true with no parts builds the board alone. A file that names no board takes the "
                          "project's board: its requirements.json's, else boards/active.json's", nargs="?", path_token=0),
                 COMMON_ARGUMENTS["json"]._replace(help="the verdict as one JSON object: check, status, stages, kept with --keep or --sim-dir, "
                                                   "and next last: the research steps (P945), then with --keep and an ok build the steps that "
                                                   "flow.py show names now (P1035); with no step from show, the text ends with show's NOW line (P1292)"),
                 Argument(("--keep",), "keep", Path,
                          "write the built board into DIR: board.tsx, its footprint and "
                          "dist/, where every check already looks; after a build that left no dist/board/circuit.json, an earlier dist/ stays and is named as an earlier build's here, and check_all says the last build did not write it (P816); a build that left it replaces dist/ whole (P1088). After a build whose build stage ended ok, a board.tsx that spark wrote and nobody changed is `replaced` "
                          "(its previous version is .spark/previous/board.tsx.txt), or `unchanged` when this build made the "
                          "same board. Other .tsx files are left alone and named, and so is one when the build did not finish or the replace failed; "
                                                    "`traces differ` names the traces that differ from this build's; with --json, each file is listed under kept. With a requirements "
                          "file it also writes breadboard.md, the parts and how to wire them on a breadboard, "
                          "breadboard.json, the same wiring drawn on a Wokwi breadboard (the XIAO ESP32-C6 today; a part "
                          "you moved in it, a resistor or a jumper too, stays where you put it, or the build names it as "
                          "`move not kept`; an end the drawing joins differently from the points is a `drawing differs` entry), "
                          "breadboard.svg, that drawing as a picture, "
                          "a rebuild also lists what to change on the bench (one `changed` entry for each line), page.html, in a project the flow's phases "
                          "with their status words and the breadboard, schematic and PCB, else the three in tabs, to open in a browser, firmware/pins.py, the pins the firmware imports, with one "
                          "`missing_facts` item for each fact the board record lacks; a refused requirements file leaves the earlier one, named (P1109). In a project it writes .spark/build.json, which flow.py reads, "
                          "the reference design's too, with `requirements` null (P1095). A reference-design build names an earlier breadboard.md, its drawings and spark's firmware/pins.py as an earlier build's (P1114, P1121). "
                          "In a project, after a build of a requirements file that wrote dist/, a .spark/rules.json that names no rail is merged (`merged`) with what init derives from this build, as init --force would: the power rails are named, an empty list is filled, every value you stated stays; the lists are filled from the *requirements.json files in DIR only (P1872). "
                          "The simulation project goes to DIR/sim", metavar="DIR"),
                 Argument(("--sim-dir",), "sim_dir", Path, "keep the simulation project here instead of DIR/sim: diagram.json, "
                          "wokwi.toml, the chips", metavar="DIR"),
                 Argument(("--firmware",), "firmware", str, "the flash image wokwi.toml names, relative to the sim dir (flash_image.py "
                          "writes one); without it, the image a kept wokwi.toml names is kept", metavar="IMAGE"))
    effects = (READS, RUNS, WRITES)
    json_renderer = FlatJsonLine
    unset_in_step = ("sim_dir",)
    #: The flow's build step writes the project's own requirements.json into the project (`next_steps.build_step`).
    project_places = ("requirements", "keep")

    @classmethod
    def fills_in(cls, project):
        return {"requirements": kept_requirements(project), "keep": project}
    step_help = {"requirements": "the requirements.json of the folder `keep` names, as the flow's build step gives it (the reference design is "
                                 "not built into a project); \"board_only\": true with no parts builds the board alone",
                 "keep": "the project folder: write the built board into it (board.tsx, its footprint, dist/, breadboard.md, breadboard.json, "
                         "breadboard.svg, page.html, firmware/pins.py and .spark/build.json); a part you moved with edit-layout stays where you put it; "
                         "if .spark/rules.json names no rail, the build names the rails and fills the empty rule lists in it, and every value you stated stays"}

    def __init__(self, service=None):
        self.service = service or RequirementsBuildService()

    def step_refusal(self, values):
        """The flow's build step is `requirements` the file of `keep` and no `sim_dir` (`next_steps.build_step`, P1534); a call that is
        not it gets `(sentence, fix)`. A call with no `keep` or no `requirements` is another frontend's to refuse."""
        keep, requirements = values.get("keep"), values.get("requirements")
        if values.get("sim_dir") is not None:
            return SIM_DIR_SENTENCE, STEP_FIX % (requirements, keep)
        if keep and requirements and os.path.normpath(str(requirements)) != os.path.normpath(str(kept_requirements(keep))):
            return STEP_SENTENCE, STEP_FIX % (kept_requirements(keep), keep)
        return None

    def written_project(self, values):
        return Path(values["keep"]) if values.get("keep") else None

    def run(self, requirements=None, keep=None, sim_dir=None, firmware=None, *, outside):
        """The build of `requirements` (a path as given, or None), `keep` and `sim_dir` each a str, a Path or None."""
        keep, sim_dir = (Path(keep) if keep else None), (Path(sim_dir) if sim_dir else None)
        built = self.service.build(requirements, firmware, simulation_dir(sim_dir, keep), add_diagnostics=outside.add_diagnostics,
                                   report=outside.report)
        try:
            code = verdict(built.stages)
            kept = keep_all(built.stages, built.workdir, KeepAsked(requirements, keep, sim_dir, wired_board.acted_at), tabbed_page.TscircuitExport(built.toolchain), write_kept_page)
            # P945: find the facts that draw a part before the wiring; the follow-up adds show's steps (P1292)
            own_steps = drawing_next_steps(kept, project_of(requirements))
            text = guard_lines(render(built.stages, code, left_off(built.requirements)))
            # P1256 (B4): the step lines join after the split, as PastedLines the mask leaves whole
            return OperationResult(said_of(built.stages, code, built.requirements, kept), findings_of(built.stages),
                                   [NextStep(**step) for step in own_steps],
                                   lines=text[:-1].split("\n") + board_envelope.next_lines(own_steps),  # the one final newline is `print`'s
                                   diagnostics=["  %s" % entry["line"] for entry in kept or []])
        finally:
            if built.workdir is not None:
                shutil.rmtree(built.workdir, ignore_errors=True)
# --- end MVP ---
