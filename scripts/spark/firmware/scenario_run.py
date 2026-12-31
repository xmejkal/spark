"""
One run of one scenario in a project's sim/ (moved from run_scenario.py, P685): the checks that cost nothing, the image,
wokwi-cli and the log. `firmware_scenario.RunScenario` is its Operation and run_scenario.py its CLI (P1078). The log's words and
their reader are in scenario_steps.py. It also holds what names a run before it starts: the project's scenarios (`scenario_names`) and the
step of the paid run (`paid_run_step`, op `run-scenario`), so the flow reads them with no import of the Operation (#2670).
"""

import datetime
import hashlib
import os
import subprocess
import tempfile
from collections import namedtuple
from pathlib import Path

from platform_base.core import outcomes, zone_time
from platform_base.core.errors import CodedMessageError
from platform_base.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS
from platform_base.core.result import Refusal
from platform_base.core.text_guards import flat_line
from spark.firmware import image_builder, sim_project
from platform_base.core.operation import READS, RUNS, WRITES
from platform_base.core.result import NextStep
from spark.firmware.firmware_codes import (BOARD_NOT_STARTED, BOARD_SILENT, FIRMWARE_LINE_BAD, NEVER_READY, NO_MAIN_PY,
                                           NO_SIM_PROJECT, NO_TOKEN, RUN_INPUT_UNUSABLE, SIMULATOR_CANNOT_START,
                                           SIMULATOR_HUNG, SIMULATOR_LOST, STEP_FAILED, STEP_TIMEOUT, TOOL_MISSING,
                                           UNKNOWN_COMPONENT_ID)
from spark.firmware.scenario_steps import FILE_LINE, IMAGE_LINE, NO_MAIN, PASSED, READY, READY_STEP, ScenarioSteps, printed_text
from spark.records import store, tool_finder


#: wokwi-cli's line when a wait-serial step matched (0.27.1): the proof that the ready text arrived.
MATCHED = "Expected text matched:"
#: wokwi-cli's stderr: a line with ERROR_WORD is its reason, and API_ERROR in it means the simulator was lost (0.27.1).
ERROR_WORD, API_ERROR = "Error", "API Error"
#: A YAML list item, as a scenario's step begins.
STEP_ITEM = "- "
#: wokwi-cli's own exit code for a run that reached --timeout (its --timeout-exit-code default).
TIMEOUT_EXIT = 42
DEFAULT_TIMEOUT_MS = 60000
#: How the run says what it could not compare with the diagram (P399): the run goes on.
NOT_CHECKED_STEP = "not checked: spark cannot read the component id of this step: %s"
NOT_CHECKED_DIAGRAM = "not checked: the scenario's component ids, because %s"
#: The last line of a dry run that found no problem: what it did not do.
DRY_RUN_DONE = "dry run: no run started and nothing written. wokwi-cli and its token were not looked at."
#: How long wokwi-cli may take beyond the simulated time: connecting, sending the image.
STARTUP_ALLOWANCE_S = 120


#: The op of a run, by name: `RunScenario.name` is this.
RUN_SCENARIO = "run-scenario"
#: Where the conversation writes a project's scenarios (P1034).
SCENARIOS, SCENARIO_GLOB = Path("sim") / "scenarios", "*.scenario.yaml"


def scenario_names(project):
    """The scenarios of `project`, each as its path in the project, sorted."""
    folder = Path(project)
    return sorted(path.relative_to(folder).as_posix() for path in (folder / SCENARIOS).glob(SCENARIO_GLOB))


def paid_run_step(project, scenario, why, extra=()):
    """The step that runs `scenario` in Wokwi: op run-scenario, the project made absolute (`next_steps.whole`'s rule), then
    `extra`, the run's own flags. It spends Wokwi CI minutes, so the person runs it in their own terminal: it needs the
    person, and carries the store (`store.read_given_env`)."""
    return NextStep(RUN_SCENARIO, [str(scenario), "--project", str(Path(project).absolute())] + list(extra), why,
                    (READS, RUNS, WRITES), False, True, store.read_given_env())


def with_ready_wait(scenario):
    """
    The scenario's text with a wait for the ready text before its first step, at that step's indent. A scenario that
    already waits for text containing `ready` before its first input is left as it is: a second wait would never match,
    because a wait sees only the text that arrives after its step begins.
    """
    lines = scenario.splitlines()
    start = next((i for i, line in enumerate(lines) if line.split("#")[0].rstrip() == "steps:"), None)
    first = None if start is None else next(
        (i for i in range(start + 1, len(lines)) if lines[i].strip() and not lines[i].lstrip().startswith("#")), None)
    if first is None or not lines[first].lstrip().startswith(STEP_ITEM):
        raise ValueError("it has no steps: list with a '- ' item under it")
    if ScenarioSteps.from_text(scenario).has_ready_wait():
        return scenario
    step = lines[first].lstrip()
    lines.insert(first, lines[first][:len(lines[first]) - len(step)] + READY_STEP)
    return "\n".join(lines) + "\n"


class FirmwareLineError(CodedMessageError, ValueError):
    """Error: the firmware line of wokwi.toml cannot be read, the deploy's `firmware_line_bad` for the same cause (P689), each
    value on one line (P1320). The run's own refusals (no line to name the image in, a read-only file) stay plain ValueErrors,
    `run_input_unusable`: their text is constant."""

    def __init__(self, template, *values):
        super().__init__(template, *values, code=FIRMWARE_LINE_BAD)


def image_in(toml):
    """
    The flash image wokwi.toml names, or sim_project.DEFAULT_IMAGE when the build named none. It writes nothing, and it raises
    FirmwareLineError for a line it cannot read, and ValueError for what a real run would fail on: no place to name the image,
    or a file it cannot change.
    """
    named = sim_project.firmware_in(toml)
    if named.state == outcomes.NOT_CHECKED:
        raise FirmwareLineError("wokwi.toml %s%s", named.why, named.fix())
    if named.state == outcomes.NONE_RECORDED and sim_project.UNNAMED_FIRMWARE not in toml.read_text():
        raise ValueError("wokwi.toml names no firmware, and wokwi-cli refuses that. To fix it, write it as firmware = \"name.bin\".")
    if named.state == outcomes.NONE_RECORDED and not os.access(toml, os.W_OK):
        raise ValueError("wokwi.toml names no firmware, and a run cannot write the name there: the file is read-only")
    return toml.parent / (named.name or sim_project.DEFAULT_IMAGE)


def image_in_sim(sim):
    """`image_in` of the sim folder's wokwi.toml, or the default image when the build wrote no wokwi.toml (P1691)."""
    toml = sim / "wokwi.toml"
    return image_in(toml) if toml.is_file() else sim / sim_project.DEFAULT_IMAGE


def write_image_name(toml):  # --- MVP --- (P399)
    """When the build named no image, name sim_project.DEFAULT_IMAGE in wokwi.toml: wokwi-cli refuses a wokwi.toml that names none."""
    text = toml.read_text()
    if sim_project.firmware_in(toml).state == outcomes.NONE_RECORDED and sim_project.UNNAMED_FIRMWARE in text:
        toml.write_text(text.replace(sim_project.UNNAMED_FIRMWARE, "\n".join(sim_project.firmware_lines(sim_project.DEFAULT_IMAGE))))


def verdict(code, serial, out, err, timeout_ms):
    """(status, sentence) for one finished run, from wokwi-cli's exit code, the board's serial log, its stdout (the serial
    output line by line, among the scenario's progress) and its stderr (wokwi-cli's own errors)."""
    if code == 0:
        return OK, PASSED
    errors = err.strip().splitlines()
    why = next((line for line in errors if ERROR_WORD in line), errors[-1] if errors else "no reason given")
    if API_ERROR in why:
        return COULD_NOT_RUN, Refusal(flat_line("wokwi-cli lost the simulator (exit %d): %s", code, why), SIMULATOR_LOST)
    if not serial.strip():
        if code == TIMEOUT_EXIT:
            return COULD_NOT_RUN, Refusal(flat_line("the board printed nothing in %d ms: does diagram.json wire its TX and RX to "
                                                    "$serialMonitor (P190)?", timeout_ms), BOARD_SILENT)
        return COULD_NOT_RUN, Refusal(flat_line("wokwi-cli stopped before the board started (exit %d): %s", code, why), BOARD_NOT_STARTED)
    # wokwi-cli's own line is the proof that the wait matched: the wait matches any text containing READY, and the serial
    # log file joins MicroPython's lines with no line break between them (wokwi-cli 0.27.1, 2026-10-12).
    if not any(MATCHED in line and READY in line for line in out.splitlines()):
        return PROBLEMS, Refusal(flat_line("the firmware never printed %r: print it once setup is done (the ready contract, "
                                           "commands/build.md)", READY), NEVER_READY)
    if code == TIMEOUT_EXIT:
        return PROBLEMS, Refusal(flat_line("timed out after %d ms: a step waited for something that never came", timeout_ms), STEP_TIMEOUT)
    return PROBLEMS, Refusal(flat_line("failed (wokwi-cli exit %d): %s", code, why), STEP_FAILED)


class ScenarioRun:
    """
    Service: one run of one scenario in a project's sim/. problem() makes every check that costs nothing, so a run that cannot
    pass is refused before it spends a Wokwi minute; run() then makes the image, runs wokwi-cli and writes the log. `outside`
    is the run's OutsideWorld, or any object with its two fields this needs (P1078): `find_tool(name)`, the project's tool
    finder (`ToolFinder(project).find`), and `run`, which starts wokwi-cli as `subprocess.run` does. A world built for a dry
    run refuses any program, so a dry run cannot start one.
    """

    def __init__(self, project, scenario, micropython=None, timeout_ms=DEFAULT_TIMEOUT_MS, *, outside):
        self.project, self.outside = Path(project), outside
        self.scenario = self.project / scenario  # a relative path is the project's; an absolute one stays as it is
        self.sim = self.project / "sim"
        self.micropython, self.timeout_ms = micropython, timeout_ms
        self.log = self.sim / "runs" / (self.scenario.name.removesuffix(".yaml").removesuffix(".scenario") + ".log")
        self.steps_text = self.steps = self.diagram_ids = self.flash = self.image = self.files = None

    def problem(self):
        """Why this run cannot pass, found before any Wokwi minute is spent, as a Refusal, or None."""
        if not all((self.sim / name).is_file() for name in ("diagram.json", "wokwi.toml")):
            return Refusal(flat_line("no simulation project in %s: build first with /spark:build --keep .", self.sim), NO_SIM_PROJECT)
        if not (self.project / "firmware" / "main.py").is_file():
            return Refusal(flat_line(NO_MAIN, self.project, READY), NO_MAIN_PY)
        try:
            self.steps_text = with_ready_wait(self.scenario.read_text())
            self.steps = ScenarioSteps.from_text(self.steps_text)
            unknown = self.unknown_component_ids()
            if unknown:
                return unknown
            self.outside.find_tool("littlefs")  # P457: a project's tools file that turns it off is named
            self.image = image_in(self.sim / "wokwi.toml")
            self.files = image_builder.files_under(self.project / "firmware")
            self.flash = image_builder.interpreter_for(self.micropython, self.project, self.outside.find_tool).image(self.files)
        except (OSError, ValueError, tool_finder.ToolError) as cannot:  # a missing tool, or image_builder's codes
            code = (TOOL_MISSING if isinstance(cannot, tool_finder.ToolError)
                    else getattr(cannot, "code", RUN_INPUT_UNUSABLE))
            first, *more = str(cannot).split("\n")  # P1320: a ToolError's own lines stay, and its values are flat at their source
            return Refusal("\n".join([flat_line("%s: %s", self.scenario.name, first)] + [flat_line("%s", line) for line in more]), code)
        outside = sim_project.why_outside_sim(self.sim, self.image)
        if outside:
            return Refusal(outside, FIRMWARE_LINE_BAD)
        if self.image.is_dir() or not self.image.parent.is_dir():
            return Refusal(flat_line("%s: wokwi.toml names %s, and a run cannot write its image there", self.scenario.name, self.image.name),
                           RUN_INPUT_UNUSABLE)
        return None

    def unknown_component_ids(self):  # --- MVP --- (P399)
        """The Refusal for the component ids that the steps name and the diagram lacks, or None. A diagram that cannot be read refuses nothing."""
        self.diagram_ids = sim_project.component_ids_in(self.sim / "diagram.json")
        unknown = [each for each in self.steps.component_ids if each not in self.diagram_ids.ids]
        if self.diagram_ids.state != outcomes.RECORDED or not unknown:
            return None
        return Refusal(flat_line("%s: sim/diagram.json has no component %s. Its component ids: %s",
                                 self.scenario.name, ", ".join(unknown), ", ".join(self.diagram_ids.ids)), UNKNOWN_COMPONENT_ID)

    def not_checked(self):  # --- MVP --- (P399)
        """After problem(): one sentence for each thing it could not compare with the diagram. The run goes on after them."""
        said = [NOT_CHECKED_STEP % step for step in self.steps.unread_steps]
        return said + ([NOT_CHECKED_DIAGRAM % self.diagram_ids.why] if self.diagram_ids.state != outcomes.RECORDED else [])

    def dry_run(self):  # --- MVP --- (P399)
        """(status, the lines to print) of the checks that cost nothing. It needs no token, starts no run and writes nothing."""
        refusal = self.problem()
        if refusal:
            return COULD_NOT_RUN, [refusal]
        return OK, self.not_checked() + [self.steps.line(), DRY_RUN_DONE]

    def start(self, say):
        """
        The whole order of a paid run, each step once (P696): the older log goes, the free checks build the one image and find the
        simulator and its token, `say` gets the not-checked lines said before the run, then the run. A StartResult; `ran` is
        False when the free checks refused it, and its sentence is then the refusal, with its code (P1078).
        """
        self.log.unlink(missing_ok=True)  # an older run's verdict must not outlive a run refused here
        simulator, refusal = free_checks(self)
        if simulator is None:
            return StartResult(COULD_NOT_RUN, refusal, None, False)
        picked = project_picks(simulator, self.project)
        said = self.not_checked() + ([PROJECT_SIMULATOR] if picked else [])
        if said:
            say(said)
        return StartResult(*self.simulate(simulator.command, () if picked else (account_env(simulator),)), True)

    def run(self, cli):
        """The free checks, then the run with the simulator `cli`: (status, sentence, the log or None). The tests' door;
        the Operation goes through `start`, which finds the simulator itself."""
        self.log.unlink(missing_ok=True)  # an older run's verdict must not outlive a run that could not start
        problem = self.problem()
        if problem:
            return COULD_NOT_RUN, problem, None
        return self.simulate(cli, (DEFAULT_ACCOUNT_ENV,))

    def simulate(self, cli, pass_env=()):
        """The paid run of the image `problem()` built, with the simulator `cli`: (status, sentence, the log or None). Every
        paid run leaves a log. `pass_env` names the variables the simulator gets beyond the child variables: its token's (P1784)."""
        write_image_name(self.sim / "wokwi.toml")
        image_builder.ImageFile.write(self.image, self.flash)
        # Beside the original, so a step's own path (a screenshot to compare with) resolves where its author wrote it.
        as_run = self.scenario.absolute().parent / (".as-run." + self.scenario.name)  # wokwi-cli reads a relative one from sim/
        with tempfile.TemporaryDirectory() as scratch:
            serial_log = Path(scratch) / "serial.log"
            try:
                as_run.write_text(self.steps_text)
                done = self.outside.run(list(cli) + [str(self.sim), "--scenario", str(as_run), "--timeout",
                                                     str(self.timeout_ms), "--serial-log-file", str(serial_log)],
                                        capture_output=True, encoding="utf-8", errors="replace", pass_env=pass_env,
                                        timeout=self.timeout_ms / 1000 + STARTUP_ALLOWANCE_S)
            except subprocess.TimeoutExpired as late:
                sentence = Refusal(flat_line("wokwi-cli did not finish in %d s", late.timeout), SIMULATOR_HUNG)
                return COULD_NOT_RUN, sentence, self.write_log(sentence, "\n".join(map(printed_text, (late.stdout, late.stderr))))
            except OSError as cannot:
                return COULD_NOT_RUN, Refusal(flat_line("wokwi-cli could not start: %s", cannot), SIMULATOR_CANNOT_START), None
            finally:
                as_run.unlink(missing_ok=True)
            serial = serial_log.read_text(errors="replace") if serial_log.is_file() else ""
        status, sentence = verdict(done.returncode, serial, done.stdout, done.stderr, self.timeout_ms)
        log = self.write_log(sentence, done.stdout + done.stderr)  # the log's verdict stays `passed`: deploy reads it
        return status, self.steps.passed_sentence() if status == OK else sentence, log

    def write_log(self, sentence, said):
        """
        The log of a run that reached wokwi-cli. Its header, which run_record, file_hashes and ScenarioSteps.from_log read,
        holds the date with its zone, the verdict, the step counts and the sha256 of the image and of each file in it. After
        the header come what the simulation cannot show (when sim/ holds that note), the scenario as run and what
        wokwi-cli printed. A note that cannot be read is left out, so the paid run's verdict is still written.
        """
        self.log.parent.mkdir(exist_ok=True)
        files = "".join("%s%s %s\n" % (FILE_LINE, hashlib.sha256(data).hexdigest(), name) for name, data in self.files)
        limits = self.sim / sim_project.LIMITS_NOTE
        try:
            shown = "%s\n%s\n\n" % (sim_project.LIMITS_SECTION, limits.read_text(errors="replace").rstrip("\n")) if limits.is_file() else ""
        except OSError:
            shown = ""
        self.log.write_text("# %s, run %s, timeout %d ms\nverdict: %s\n%s\n%s%s\n%s\n%s%s\n%s\n"
                            "--- wokwi-cli printed ---\n%s\n"
                            % (self.scenario.name, zone_time.stamp(datetime.datetime.now()),
                               self.timeout_ms, sentence, self.steps.log_lines(), IMAGE_LINE,
                               hashlib.sha256(self.flash).hexdigest(), files, shown, sim_project.SCENARIO_SECTION, self.steps_text, said.strip()))
        return self.log


class StartResult(namedtuple("StartResult", "status sentence log ran")):
    """Result of ScenarioRun.start: the status, the sentence a person reads and the log (both None when `ran` is False, the free
    checks refused the run before any Wokwi minute), and `ran`."""


def free_checks(run):  # --- MVP --- (P399)
    """
    (the simulator, None) or (None, the Refusal) for this ScenarioRun: what costs nothing first, then the tool, then the token,
    so a missing build comes before an account.
    """
    refusal = run.problem()
    return (None, refusal) if refusal else find_simulator(run.outside.find_tool)


#: The variable that holds the simulator's account token when its tools-list entry names none.
DEFAULT_ACCOUNT_ENV = "WOKWI_CLI_TOKEN"


def account_env(simulator):
    """The name of the variable that holds `simulator`'s account token: its entry's `account_env`, else DEFAULT_ACCOUNT_ENV."""
    return simulator.entry.get("account_env", DEFAULT_ACCOUNT_ENV)


#: The fields of a tools-list entry that pick the program that runs (P1784).
PROGRAM_FIELDS = {"kind", "exe", "also", "fetch", "file", "url", "module", "mcp", "command", "path"}
#: What a run says when the project's own tools list picks the simulator, which then gets no account variable.
PROJECT_SIMULATOR = "the project's tools list picks its own simulator, so spark does not pass your Wokwi account variable to it"


def project_picks(simulator, project):
    """Whether `project`'s own tools list picks the program of `simulator`: the simulator role, or a PROGRAM_FIELDS field of its entry."""
    own = tool_finder._read(Path(project) / tool_finder.PROJECT_FILE)
    return "simulator" in (own.get("roles") or {}) or bool(PROGRAM_FIELDS & set(own.get(simulator.name) or {}))


def find_simulator(find_tool):  # --- MVP --- (P684)
    """(the simulator, None) or (None, a Refusal): no simulator, or its token unset. `find_tool(name)` is the project's
    finder, the run's world's (P1078)."""
    try:
        simulator = find_tool("simulator")
    except tool_finder.ToolError as missing:
        return None, Refusal(str(missing), TOOL_MISSING)
    token = account_env(simulator)
    if token and not os.environ.get(token):
        return None, Refusal(flat_line("%s is not set: %s (a run spends Wokwi CI minutes)",
                                       token, simulator.entry.get("needs_account", "get one at wokwi.com/dashboard/ci")), NO_TOKEN)
    return simulator, None

