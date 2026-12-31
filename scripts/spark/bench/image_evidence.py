"""
What tested an image before a deploy (P337): the strategy that deploy.py and look.py ask whether an image is ready.

`ImageEvidence` holds settings, never an image: each method takes a fresh `ProjectImage`. `PassedRunEvidence` is
today's evidence, a run in sim/runs/ that passed on the image's sha256. `NoSimulationEvidence` stands firmware/ in for a run,
and its `CompileCheck` starts the compile child through the Operation's `outside.run` (P458). It writes nothing.
"""

import abc
import hashlib
import json
import subprocess
from pathlib import Path

from spark.bench import board_codes
from spark.bench import board_grant
from spark.records.brief import UnnamedMust
from spark.records.child_python import child_python
from spark.design import loader
from spark.firmware import image_builder
from spark.firmware import project_image
from spark.firmware import sim_project
from spark.records import onboard_parts
from spark.firmware.project_image import BUILD_IMAGE_HINT, NO_SIMULATION_FLAG
from platform_base.core import outcomes
from platform_base.core import text_guards
from platform_base.core.outside import ProgramRunner
from spark.records import tool_finder
from spark.firmware.scenario_steps import (NO_MAIN, ONE_RUN_MESSAGE, READY, SET_CONTROL, WHY_LOG_UNREADABLE, ScenarioSteps,
                                            file_hashes)
from spark.firmware.sim_project import SimulationLimits

#: Why no must line can be compared with the names of the steps: every passed log is older than step names (an outcomes reason).
WHY_NO_NAMES = "the passed run's log is older than step names"
#: What the person does about a log that cannot say which must lines its steps name.
NAMES_ADVICE = "run its scenario again to name its steps"
#: What `ImageEvidence.simulation` says: a passed run tested the image, or no simulation did (the records keep it).
SIMULATION_PASSED, SIMULATION_NONE = "passed", "none"
#: What the person reads before the gate question when no simulation tested the image (deploy.py's docs quote it).
NO_SIMULATION_CAVEAT = "no simulation tested this image"
# --- MVP ---
#: What the person reads when a passed run's log cannot say what its scenario did, or its scenario did less than a person expects.
#: A log that cannot be counted (outcomes.NOT_CHECKED) says ScenarioSteps.why, then the advice. A log with no counts line
#: (outcomes.NONE_RECORDED) is not "not checked": nothing was recorded in it, and it says so.
UNCOUNTED_ADVICE = "run its scenario again to count them"
OLDER_LOG_CAVEAT = "the passed run's log is older than step counting: run its scenario again to count its steps"
#: What a passed run's limits section that cannot be read tells the person to do (the sentence starts with why it was not checked).
LIMITS_HINT = "fix `sim/WHAT-THIS-CANNOT-SHOW.md`, or run the scenario again"
MANY_RUNS_MESSAGE = "the passed runs (%s) have"
#: P436: the words of the image check that could not run, as a sentence and as a tool_finder.ToolError.
CANNOT_CHECK_MESSAGE = "cannot check %s against firmware/: %s"


def cannot_check(name, cause, error=text_guards.ValueMessageError, **keywords):
    """The error of CANNOT_CHECK_MESSAGE for this name and cause: each line of the cause is a value, so its line breaks stay (P451). `keywords` go to `error`: a ToolError's `code`."""
    lines = str(cause).split("\n")
    return error("\n".join([CANNOT_CHECK_MESSAGE] + ["%s"] * (len(lines) - 1)), name, *lines, **keywords)


#: The flag that turns a run of another image from a refusal into a note.
IGNORE_OLDER_RUNS_FLAG = "--ignore-older-runs"
#: How a refusal for a run that tested another image ends: what to do instead (the PO, 2026-10-12: refuse by default).
OLDER_RUNS_WAY_OUT = (". If a log's scenario is gone, delete the log after the person says yes. To flash anyway, pass "
                      "%s, and deploy.py names the log in a note" % IGNORE_OLDER_RUNS_FLAG)
#: How long the child may compile every .py file under firmware/ (P427). A guess: the worst compile measured was 1.9 s for 4 MB.
COMPILE_TIMEOUT_S = 30
#: What the child says about the first file that fails, as "kind" (the other line is {"checking": name}, before each file).
SYNTAX, TOO_DEEP, BYTES, UNREADABLE = "syntax", "too_deep", "bytes", "unreadable"
#: The sentences for a file that does not compile (P337; their words are pinned by tests/test_image_evidence.py).
SYNTAX_REASON = "%s, line %s does not compile: %s"
TOO_DEEP_REASON = "%s is too deeply nested or too big to compile"
BYTES_REASON = "%s does not compile: %s"
UNREADABLE_REASON = "cannot read %s: %s"
#: The sentences for a compiler that did not answer (P427): it stopped, or it ran too long. The file is the last one it began.
STOPPED_REASON = "%s could not be compiled: the compiler stopped (%s)"
SIGNAL_DETAIL, EXIT_DETAIL = "signal %d", "exit code %d"
TIMEOUT_REASON = "%s did not compile in %g s"
NO_ANSWER_REASON = "%s could not be compiled: the compiler gave no answer"
#: Named when the compiler stopped before it began a file.
NO_FILE_YET = "firmware/"
#: Named when an answer holds no file name and the child began no file.
NO_NAME = "a firmware file"
#: What each compile child runs (P427): read [name, path] pairs from stdin; say {"checking": name} before each file, then one
#: line for the first file that fails, or {"ok": true}. A JSON line holds no raw newline, so no file name can fake a line.
COMPILE_CHILD = """\
import json, sys

def say(**fields):
    print(json.dumps(fields), flush=True)

def failure(name, path):
    try:
        with open(path, "rb") as opened:
            code = opened.read()
    except OSError as cannot:
        return dict(name=name, kind="%s", msg=str(cannot))
    try:
        compile(code, path, "exec")
    except SyntaxError as broken:
        return dict(name=name, kind="%s", line=broken.lineno, msg=broken.msg)
    except (RecursionError, MemoryError):
        return dict(name=name, kind="%s")
    except ValueError as broken:  # a source with a null byte
        return dict(name=name, kind="%s", msg=str(broken))
    return None

for name, path in json.loads(sys.stdin.read()):
    say(checking=name)
    found = failure(name, path)
    if found:
        say(**found)
        sys.exit(0)
say(ok=True)
""" % (UNREADABLE, SYNTAX, TOO_DEEP, BYTES)


# --- MVP ---
def must_key(text):
    """What a must line and a step name are compared by: the text with its spaces collapsed, in lower case. No fuzzy match."""
    return " ".join(text.split()).casefold()
# --- end MVP ---


class CompileCheck:
    """
    The .py files compiled in one child process, so that a source which kills the compiler (a stack overflow, signal 11)
    kills the child and not spark (P427). `why_not` is None, or one sentence. It started like import_probe.import_one:
    this interpreter with -I -B, in spark's own working directory: -I keeps a json.py planted there out, and a relative path
    means what it meant to the parent. The child starts through `run`, the Operation's `outside.run` (P458), so a fake world
    sees it as one more command; `subprocess` is named here for `TimeoutExpired` alone.
    """

    def __init__(self, files, run):
        """`files`: [(name shown, path)] in the order to compile. `run` runs a command as `subprocess.run` does."""
        self.files = [[str(name), str(path)] for name, path in files]
        self.run = run

    def why_not(self):
        command = child_python() + ["-c", COMPILE_CHILD]
        try:
            done = self.run(command, input=json.dumps(self.files), capture_output=True, text=True, errors="replace",
                            timeout=COMPILE_TIMEOUT_S)
        except subprocess.TimeoutExpired as late:
            said = late.stdout.decode(errors="replace") if isinstance(late.stdout, bytes) else late.stdout
            return text_guards.flat_line(TIMEOUT_REASON, self._read(said)[0] or NO_FILE_YET, COMPILE_TIMEOUT_S)
        checking, result = self._read(done.stdout)
        if result is None:
            last = checking or NO_FILE_YET
            if done.returncode == 0:
                return text_guards.flat_line(NO_ANSWER_REASON, last)
            detail = SIGNAL_DETAIL % -done.returncode if done.returncode < 0 else EXIT_DETAIL % done.returncode
            return text_guards.flat_line(STOPPED_REASON, last, detail)
        return self._sentence(result, checking)

    @staticmethod
    def _read(said):
        """(the last name the child began, its answer) from the JSON lines in `said`; a line cut short is no JSON and is skipped."""
        checking, result = None, None
        for line in (said or "").split("\n"):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict):
                continue
            if "checking" in entry:
                checking = str(entry["checking"])
            elif "ok" in entry or "kind" in entry:
                result = entry
                break
        return checking, result

    @staticmethod
    def _sentence(result, checking):
        if result.get("ok"):
            return None
        name = str(result.get("name") or checking or NO_NAME)  # P1320: flat_line puts each value on one line
        kind = result.get("kind")
        if kind == SYNTAX:
            return text_guards.flat_line(SYNTAX_REASON, name, result.get("line"), result.get("msg"))
        if kind == TOO_DEEP:
            return text_guards.flat_line(TOO_DEEP_REASON, name)
        if kind == UNREADABLE:
            return text_guards.flat_line(UNREADABLE_REASON, name, result.get("msg"))
        return text_guards.flat_line(BYTES_REASON, name, result.get("msg"))


def image_of(project, evidence):
    """The project_image.ProjectImage that `evidence` stands for: the one sim/wokwi.toml names, or, for an evidence with no
    simulation, sim/flash-with-firmware.bin when the build wrote no wokwi.toml because Wokwi has no part for the board
    (P1001). DeployError says why there is none."""
    return project_image.ProjectImage(project, default_without_toml=evidence.simulation == SIMULATION_NONE)


class ImageEvidence(abc.ABC):
    """
    Strategy: what tested the image a deploy puts on a board. `grant_refusal` is None, or the board_grant WHY_ code
    that keeps a deploy grant from answering for this evidence.
    """

    grant_refusal = None
    #: SIMULATION_PASSED or SIMULATION_NONE
    simulation = SIMULATION_PASSED

    @abc.abstractmethod
    def why_not_ready(self, image):
        """None when the evidence says `image` may go on a board, else why not. DeployError when a log cannot be read;
        tool_finder.ToolError when a tool the check needs is missing (P436)."""

    def caveats(self, image):
        """Sentences the person reads before the gate question about what tested `image`, or [] when there are none."""
        return []

    # --- MVP ---
    def find_limits(self, image):
        """The sim_project.Limit list of the project that no simulation can show, from this evidence's records, or [] when it holds none."""
        return []
    # --- end MVP ---

    # --- MVP ---
    def find_unnamed_must(self, image, must):
        """The UnnamedMust of the brief's `must` lines for `image`: none here, because no record of this evidence names a step."""
        return UnnamedMust([])
    # --- end MVP ---

    def way_out(self, image):
        """What to do instead of a refusal, as words that end its sentence, or "" when there is nothing to add."""
        return ""

    def notes(self, image):
        """Sentences for the person about this evidence and `image`, or [] when there are none."""
        return []

    @abc.abstractmethod
    def expected_files(self, image):
        """{path in the image: sha256} the board must hold after the flash, or {} when nothing says."""

    @abc.abstractmethod
    def argv(self):
        """The flags that select this evidence, for rerun lines and the steps of an envelope."""


class PassedRunEvidence(ImageEvidence):
    """
    Strategy: a run log in sim/runs/ that passed on the image's sha256. A log that tested another image refuses,
    unless `ignore_older_runs` turns it into a note. A log that failed on this image always refuses.
    """

    def __init__(self, ignore_older_runs=False):
        self.ignore_older_runs = ignore_older_runs
        self.grant_refusal = board_grant.WHY_IGNORE_OLDER_RUNS if ignore_older_runs else None

    def why_not_ready(self, image):
        why = image.why_untested()
        if why or self.ignore_older_runs:
            return why
        return image.why_other_runs()

    # --- MVP ---
    def caveats(self, image):
        """
        What the passed runs of `image` did not test. Call it only for an image `why_not_ready` passed. It first says what the
        scenarios did not do, from the step counts in the logs' headers: a control in any counted log clears the no-control
        sentence, and a log that cannot be counted says its own sentence and makes no claim about a control, because it may press
        the button. Then it adds a sentence for each log whose limits section could not be read.
        """
        logs = image.find_passed_logs()
        read = [(log, ScenarioSteps.from_log(log)) for log in logs]
        merged = ScenarioSteps.merge([steps for _, steps in read])
        # With no control in any counted log, an unreadable log has said so in its steps sentence already.
        return self._control_caveats(logs, read, merged) + self._limits_caveats(logs, said_unreadable=not merged.count(SET_CONTROL))

    # --- MVP ---
    def find_limits(self, image):
        """The Limits in the limits section of every passed log of `image`, in name order, each once."""
        found = [limit for _, each in self._limits_of(image.find_passed_logs()) for limit in each.limits]
        return list(dict.fromkeys(found))
    # --- end MVP ---

    # --- MVP ---
    def find_unnamed_must(self, image, must):
        """
        The UnnamedMust of `must`: the lines that no step name of a passed log equals under `must_key`, by the logs whose names are
        RECORDED. A log that is NOT_CHECKED for names always gets a caveat, also beside a RECORDED one. A log from before names gets one
        only when no log is RECORDED, and then no line is claimed. A caveat is left out when the log's control caveat already tells the
        person to run its scenario again. With no must line there is nothing to say.
        """
        if not must:
            return UnnamedMust([])
        logs = image.find_passed_logs()
        read = [ScenarioSteps.from_log(log) for log in logs]
        named = ScenarioSteps.merge(read)
        counted = named.count(SET_CONTROL)
        caveats = []
        for log, each in zip(logs, read):
            why = each.names_why if each.names_state == outcomes.NOT_CHECKED else WHY_NO_NAMES
            if each.names_state == outcomes.RECORDED or (each.names_state == outcomes.NONE_RECORDED and named.names_state == outcomes.RECORDED):
                continue
            if each.state != outcomes.RECORDED and not counted:
                continue  # the control caveat of this log already says to run its scenario again
            caveats.append(PassedRunEvidence._named(log, "%s; %s" % (outcomes.NOT_CHECKED_MESSAGE % why, NAMES_ADVICE), len(logs) > 1))
        if named.names_state != outcomes.RECORDED:
            return UnnamedMust([], tuple(caveats))
        said = {must_key(name) for name in named.names}
        return UnnamedMust([line for line in must if must_key(line) not in said], tuple(caveats))
    # --- end MVP ---

    @staticmethod
    def _limits_of(logs):
        """[(log, SimulationLimits)], each log read once."""
        return [(log, SimulationLimits.from_log(log)) for log in logs]

    @staticmethod
    def _control_caveats(logs, read, merged):
        if not logs or merged.count(SET_CONTROL):
            return []
        uncounted = [PassedRunEvidence._named(log, PassedRunEvidence._uncounted_sentence(steps), len(logs) > 1)
                     for log, steps in read if steps.state != outcomes.RECORDED]
        if uncounted:
            return uncounted
        subject = MANY_RUNS_MESSAGE % ", ".join(log.name for log in logs) if len(logs) > 1 else ONE_RUN_MESSAGE
        return [merged.control_caveat(subject)]  # merged is RECORDED here: the uncounted logs returned above

    @staticmethod
    def _limits_caveats(logs, said_unreadable):
        """A sentence for each log whose limits section is NOT_CHECKED. An unreadable log is skipped when `said_unreadable`: its steps sentence says so."""
        return [PassedRunEvidence._named(log, "%s; %s" % (outcomes.NOT_CHECKED_MESSAGE % each.why, LIMITS_HINT), len(logs) > 1)
                for log, each in PassedRunEvidence._limits_of(logs)
                if each.state == outcomes.NOT_CHECKED and not (said_unreadable and each.why == WHY_LOG_UNREADABLE)]

    @staticmethod
    def _uncounted_sentence(steps):
        """The sentence for a passed log whose steps are not RECORDED."""
        if steps.state == outcomes.NOT_CHECKED:
            return "%s; %s" % (outcomes.NOT_CHECKED_MESSAGE % steps.why, UNCOUNTED_ADVICE)
        return OLDER_LOG_CAVEAT

    @staticmethod
    def _named(log, said, named):
        """`said`, started with the log's name when `named` (several logs passed)."""
        return "%s: %s" % (log.name, said) if named else said

    def way_out(self, image):
        refused_for_other_runs = not self.ignore_older_runs and not image.why_untested() and image.why_other_runs()
        return OLDER_RUNS_WAY_OUT if refused_for_other_runs else ""

    def notes(self, image):
        changed = image.find_newer_files()
        notes = [text_guards.flat_line("%s changed after this image was made: the board gets the image that passed, not the change. "
                                       "Run its scenario again to test it.", ", ".join(changed))] if changed else []
        other = image.why_other_runs()
        return notes + [other] if other else notes

    def expected_files(self, image):
        passed = image.find_passed_log()
        return file_hashes(passed) if passed else {}

    def argv(self):
        return [IGNORE_OLDER_RUNS_FLAG] if self.ignore_older_runs else []


#: The words of the refusal that the image is not a build of firmware/ as it is now: the deploy reads them to name the image step (P1738).
DOES_NOT_MATCH = "does not match a build of firmware/"


class NoSimulationEvidence(ImageEvidence):
    """
    Strategy: no simulation tested the image, so firmware/ stands for it. The image is ready when firmware/ has a
    main.py, every .py file under it compiles and the image file holds firmware/ as it is now. It does not run the
    firmware: the board is the test. `run` starts the compile child (the Operation's `outside.run`; None runs it on this
    machine, `ProgramRunner`, for a direct caller). Its limits come from the project's records, not a log, and every must
    line is unnamed (P778). It writes nothing.
    """

    simulation = SIMULATION_NONE
    grant_refusal = board_grant.WHY_NO_SIMULATION

    def __init__(self, project, find_tool=None, run=None):
        self.project = Path(project)
        #: a name -> Tool for the image check's MicroPython build, or None for the project's tools list. littlefs is
        #: asked without the project either way, as flash_image.py asked it before P1419; the project-aware lookup is a later card
        self.find_tool = find_tool
        #: what runs the compile child, as `subprocess.run` does, or None: resolved at the call, as board_engine does (P458)
        self.run = run
        #: (the loader.Design of the project's requirements.json, None) or (None, why it does not load); None until `_design` reads it
        self._loaded = None

    def why_not_ready(self, image):
        """None, or one sentence. A broken file is a sentence; a missing tool raises a ToolError (P436)."""
        return (self._why_no_main() or self._why_not_compiling() or self._why_run_failed(image)
                or self._why_board_build_unknown(image) or self._why_image_differs(image))

    def caveats(self, image):
        design, why = self._design()
        return [NO_SIMULATION_CAVEAT] + ([] if why is None else [outcomes.NOT_CHECKED_MESSAGE % why])

    # --- MVP ---
    def find_limits(self, image):
        """The sim_project.Limit list of the project from its records (P778): `sim_project.limits_of` of the design its
        requirements.json loads, then `onboard_parts.limits_of_board` of its board, as the build of that design says them
        (the board's own parts wired with parts or without, P792). [] when the file or the board does not load, and then
        `caveats` says so."""
        design, _ = self._design()
        if design is None:
            return []
        return [sim_project.Limit(component, sentence)
                for component, sentence in sim_project.limits_of(design) + onboard_parts.limits_of_board(design.board, None, None)]

    def find_unnamed_must(self, image, must):
        """The UnnamedMust of every `must` line: no run, so no scenario named any of them."""
        return UnnamedMust(list(must))

    def _design(self):
        """(the loader.Design of the project's requirements.json, None), or (None, why it does not load) as one line; read once."""
        if self._loaded is None:
            try:
                self._loaded = (loader.load(self.project / "requirements.json", self.project), None)
            except loader.DesignError as broken:
                self._loaded = (None, " ".join(str(broken).split()))
        return self._loaded
    # --- end MVP ---

    def _why_no_main(self):
        if not (self.project / "firmware" / "main.py").is_file():
            return text_guards.flat_line(NO_MAIN, self.project, READY)  # a pasted code's sentence: the project as given
        return None

    def _why_not_compiling(self):
        firmware = self.project / "firmware"
        files = [(source.relative_to(self.project), source) for source in sorted(firmware.rglob("*.py"))
                 if "__pycache__" not in source.parts]
        return CompileCheck(files, self.run or ProgramRunner().run).why_not() if files else None

    def _why_run_failed(self, image):
        """A run that did not pass on this image refuses here too: a passed run is not needed, a failed one still counts."""
        for log, verdict in image.failed_runs():  # P1220: the one reader, which the flow's guide and gate A read too
            return text_guards.flat_line("%s did not pass on this image (verdict: %s): deploy.py flashes no image that a run failed",
                                         log.name, verdict)
        return None

    # --- MVP --- P436: a board record that cannot be read is a sentence (evidence_refuses), not a missing tool
    def _why_board_build_unknown(self, image):
        try:
            tool_finder.board_build(self.project)
        except tool_finder.ToolError as cannot:
            return str(cannot_check(image.path.name, cannot))
        return None

    # --- MVP --- P436: a missing tool raises its ToolError (tool_missing: /spark:setup); an unreadable file is a sentence
    def _why_image_differs(self, image):
        try:
            # P457: a missing or turned-off littlefs names its own fix
            find_tool = self.find_tool or (lambda name: tool_finder.find(name, self.project))  # a name -> Tool (P725)
            find_tool("littlefs")
            built = image_builder.interpreter_for(None, self.project, find_tool).image(image_builder.files_under(self.project / "firmware"))
            held = image.path.read_bytes()
        except (tool_finder.ToolError, ImportError) as cannot:
            raise cannot_check(image.path.name, cannot, tool_finder.ToolError,
                               code=getattr(cannot, "code", board_codes.TOOL_MISSING))
        except (OSError, ValueError) as cannot:  # image_builder's errors, FilesystemError too (P689)
            return str(cannot_check(image.path.name, cannot))
        if held != built:
            build, entry = tool_finder.build_entry(self.project)
            own = image_builder.own_build_hint_for(self.project, build, entry and entry[0])
            return text_guards.flat_line("%s " + DOES_NOT_MATCH + " as it is now (firmware/, the board's MicroPython or "
                                         "how spark builds images changed since): " + BUILD_IMAGE_HINT + ("\nOr, %s" if own else ""), image.path.name,
                                         image_builder.build_command(self.project, image.path), *([own] if own else []))
        return None
    # --- end MVP ---

    def expected_files(self, image):
        return {path: hashlib.sha256(data).hexdigest()
                for path, data in image_builder.files_under(self.project / "firmware")}

    def argv(self):
        return [NO_SIMULATION_FLAG]


def evidence_for(project, no_simulation, ignore_older_runs, find_tool=None, run=None):
    """The evidence the flags of look.py and deploy.py select (they exclude each other in argparse). `find_tool` and `run`
    are the NoSimulationEvidence's: a name -> tool_finder.Tool (the project's tools list when None) and what starts its
    compile child (the Operation's `outside.run`; this machine when None). PassedRunEvidence takes neither."""
    return NoSimulationEvidence(project, find_tool, run) if no_simulation else PassedRunEvidence(ignore_older_runs)
