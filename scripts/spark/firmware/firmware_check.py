"""
check-firmware as an Operation on the core (P1208, #1757): the free checks of a project's firmware in one call, with no sim/ and
no board. They are the import check (`import_probe.look`: each firmware module imported on this machine over the stand-ins),
the project's own tests (`own_tests`: PROJECT/tests run with unittest) and the pin names (`pin_map_uses`: each pin name that the
firmware uses, compared with `firmware/pins.py`, read with `ast`, nothing run, P882). `check_firmware.py` is its CLI. It keeps its
answer in one file, the check record `.spark/check-firmware.json` (P1209, `records/check_record`), which `flow.py show` and
the page read. No gate reads it, so it blocks no deploy: the deploy reads the logs of sim/runs/ only.
"""

from pathlib import Path

from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, RUNS, WRITES, Operation
from spark.core.outcomes import COULD_NOT_RUN, NONE_RECORDED, NOT_CHECKED, OK, PROBLEMS, RECORDED
from spark.core.result import Finding, NextStep, OperationResult
from spark.core.text_guards import printable
from spark.core.zone_time import stamp
from spark.firmware import firmware_codes
from spark.firmware.free_path import step_after_check
from spark.firmware.import_probe import IMPORT_TIMEOUT_S, IMPORTED, look
from spark.firmware.own_tests import OWN_TESTS_TIMEOUT_S, TESTS_FOLDER, UnittestReader
from spark.firmware.pin_map_uses import PIN_MAP_PATH, PinMapUses, no_map_sentence
from spark.firmware.project_secrets import FIRMWARE_FOLDER, is_secret_path
from spark.records.check_record import CheckRecordStore, answer_saved

# --- MVP ---
#: The lines of the answer, one sentence each. No tests/ folder is `data.tests.state` and one line, never a note too (P1744).
#: The folders the free checks read, which the check record hashes and its older line names, and the keys of `data` it keeps.
INPUTS, KEPT_KEYS = (FIRMWARE_FOLDER + "/", TESTS_FOLDER + "/"), ("imports", "tests", "pin_map")
IMPORTS_LINE, IMPORTS_NOT_CHECKED_LINE = "imports: %d of %d imported", "imports: not checked (no firmware/ folder)"
TESTS_LINE, SKIPPED_PART = "tests: %d of %d passed (%s/)", ", %d skipped"
NO_TESTS_LINE, TESTS_NOT_CHECKED_LINE = "tests: none (no %s/ folder)", "tests: not checked (%s)"
#: The subject of an import problem that names no module (`nothing_to_import`).
FIRMWARE_SUBJECT = "firmware"
#: With no firmware/pins.py, the one problem of the pin names (its code is a variant with the fix to build the map).

#: What `--help` says after the arguments (P481).
DETAILS = """It needs no sim/, no board and no token. It writes one file, .spark/check-firmware.json, the check record that
`flow.py show` and the page read: the status, the counts, the result lines, the time and the sha256 of each file
under firmware/ and tests/ (the secrets files left out), kept only when firmware/ is there. No gate reads it, so it
blocks no deploy. When the project has a page.html, it writes that page again. After an ok check, `next` names the one next step, unless a run already tested or failed on the
image as it is now: the design checks, the image, or the look with --no-simulation.

The import check imports each PROJECT/firmware/*.py and each package there (a folder holding __init__.py) except the boot
files, main.py and boot.py. PROJECT defaults to `.`. Each import is a process of its own, with spark's machine stand-in first
on sys.path, then firmware/ and firmware/lib, where MicroPython looks for drivers. The stand-ins are in
scripts/spark/firmware/stand_in/: `machine` (a Pin that remembers its level, a PWM that keeps its last frequency and duty, and an
ADC, SPI, SoftSPI, I2C, SoftI2C and I2S that keep their arguments and return fixed values), `micropython` and `framebuf`. A
driver that ships its own `framebuf.py` or `micropython.py` in firmware/ or firmware/lib gets its own, because those two stand-ins
come last on sys.path. Per module the answer is one of:
  - imported;
  - raised: the exception's last line, which names the stand-in and the first name it lacks, for example UART;
  - timed out: it did not return within %g s. Something at module level loops or waits.
    Put it in a function that main.py calls.

An `imported` proves that the names exist and the module-level calls ran. It does not prove that their arguments are
right (the stand-ins take any), that a pin, a wire, a rate or a driver works, or that a device answers: a bus finds no
device, so a module-level `assert 0x3C in i2c.scan()` fails here. Keep such a check in a function that main.py calls.
A name a stand-in lacks is an AttributeError, so a driver's `hasattr(machine, "X")` probe is False. `from machine import X`
is an ImportError with the stand-in file and the action, because the child gives the stand-in's words back (P443).
A driver that sleeps in its constructor imports, because the child gives `time` MicroPython's sleep_ms, sleep_us, ticks_ms,
ticks_us, ticks_add and ticks_diff with fixed values (P443, see import_child.py). A sleep never waits, and ticks_ms() is
always 0, so a driver's wait loop on it times out here.

The boot files are left unrun on purpose: main.py starts the loop, so a two-line main.py over an importable module is
the shape that can be tested. When firmware/ holds nothing to import but the boot files and pins.py, that is a
problem, not a pass: the firmware cannot be imported without running main.py, so move the code out of main.py into a
module that main.py calls. No firmware/ folder is could-not-run.

The pin names: the check reads every .py under firmware/ except pins.py, lib/ and the secrets files, with `ast`, and runs
nothing of them or of pins.py. It compares each pin name that a file uses with the names that firmware/pins.py holds: `pins.X`
after `import pins [as p]`, and each name of `from pins import X`. A name the map lacks is a problem (`pin_map_name_missing`,
with its file and line), and a file or a map that does not parse is could-not-run (`pin_map_not_read`). A use it cannot compare
(`from pins import *`, the module used as a value, a module name that the file binds another way too) is an assumption,
counted in the result line, never a pass. It compares names only. It never sees whether the pin is wired, right or used right.
`data.pin_map` holds `used` (places), `used_names` (each name once, with `in_map`), `missing`, `not_compared` and `names` (the names that firmware/pins.py binds, which `flow.py show` compares to say that they changed), and `has_map`: false, only when firmware/pins.py is not there. The answer alone (never the record) adds the page's words: `heading_on_page`, and `unused_names` with `unused_on_page` when the map holds names the firmware does not use.

The own tests are PROJECT/tests, run with unittest in a process of their own (`own_tests_child.py`), %g s at most.
The tests' code runs on this machine too, in the project folder, and can write files there: spark writes only its record. The
answer's `data.tests` holds `passed` of `total` and the ids of the tests that failed. A failed or raising test is a problem
(`own_test_failed`). A run that timed out, gave no count or ran no test is could-not-run (`own_tests_not_run`), never ok. No
tests/ folder is `data.tests.state` `none-recorded`, said once (no note). A test that passes proves what it asserts, on this machine,
and never the wiring.""" % (IMPORT_TIMEOUT_S, OWN_TESTS_TIMEOUT_S)


def check_step(project, why):
    """The step that runs the free checks on the whole project (P1270): op check-firmware, the project made absolute, reads,
    runs and writes the check record. Claude runs it, so it needs no person and no yes. `why` is the flow's reason."""
    return NextStep(CheckFirmware.name, ["--project", str(Path(project).absolute())], why, (READS, RUNS, WRITES), False, False)


class CheckFirmware(Operation):
    """
    Operation: the free checks of a project's firmware, the import check, the project's own tests and the pin names, in one
    answer. Its data is `project`, `imports` ({"imported", "total"}, or {"state": "not-checked"} when firmware/ is not there), `modules` (what `import_probe.look`
    gives: `module`, `status`, `detail`, and `code` for one not imported) and `tests` (the OwnTests: `state`, and `passed`,
    `total`, `failed` and `skipped` only when recorded), `pin_map` (the PinMapUses' `to_data`) and `statuses` (the outcome of the findings of each of
    `imports`, `tests` and `pin_map`: an envelope outcome, never a module's status). A module not imported, a failed
    own test and a pin name that the map lacks are problems; a firmware/
    that is not there and a run of tests that gave no count are could-not-run, never ok; a project with no tests/ is `none-recorded`, no note.
    It reads files, runs children on this machine and writes one file, the check record (P1209): `data.written` says
    whether this run wrote it, and a write that failed is a note and a line, never a finding.
    """

    name = "check-firmware"
    summary = "Check the firmware for free: its imports, the project's own tests and the pin names against firmware/pins.py, with no sim/ and no board."
    details = DETAILS
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project folder with firmware/ and tests/ (default: here)"),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, RUNS, WRITES)
    runs_project_code = True
    data_keys = ("project", "imports", "modules", "tests", "pin_map", "statuses", "written")

    def __init__(self, import_timeout_s=IMPORT_TIMEOUT_S, tests_timeout_s=None, own_tests_reader=None):
        """The timeouts are constants of the firmware area, no setting; a test gives a shorter one. `own_tests_reader` is the
        Strategy that reads the own tests (`read(project, outside)`): unittest's, until a second runner exists. The tests'
        timeout belongs to the reader: `tests_timeout_s` builds the default UnittestReader with it, and a reader given
        together with it is refused (ValueError), never silently left without it."""
        if own_tests_reader is not None and tests_timeout_s is not None:
            raise ValueError("tests_timeout_s is the default reader's: give it to your own_tests_reader instead")
        self.import_timeout_s = import_timeout_s
        self.reader = own_tests_reader or UnittestReader(OWN_TESTS_TIMEOUT_S if tests_timeout_s is None else tests_timeout_s)

    def run(self, project, *, outside):
        """The imports and the own tests of PROJECT, each child started through `outside.run`, and its pin names against firmware/pins.py."""
        modules, import_problems, unchecked = look(project, self.import_timeout_s, outside.run)
        tests = self.reader.read(project, outside)
        pins = PinMapUses.read(project)
        groups = {"imports": self.import_findings(modules, import_problems, unchecked), "tests": self.own_test_findings(tests),
                  "pin_map": self.pin_findings(pins)}
        findings = groups["imports"] + groups["tests"] + groups["pin_map"]
        imports = self.imports_of(modules, unchecked)
        data = {"project": str(project), "imports": imports, "modules": modules, "tests": self.tests_data(tests), "pin_map": pins.to_data(),
                "statuses": {block: OperationResult(None, found).status() for block, found in groups.items()}}
        kept_lines = self.result_lines(imports, tests, data["pin_map"])
        result = OperationResult(data, findings, lines=self.module_lines(modules) + kept_lines,
                                 assumptions=pins.assumptions() or None)
        saved = self.keep(project, result, kept_lines, outside)  # the record first: it keeps facts, never the page's words
        following = step_after_check(project) if saved.status() == OK else []  # P1854: the check screen's next button
        return saved._replace(data=dict(saved.data, pin_map=dict(saved.data["pin_map"], **pins.page_words())), next=following)

    def keep(self, project, result, kept_lines, outside):
        """`result` with `data.written`, after its check record is saved (P1209): its status, the data of KEPT_KEYS and
        `kept_lines`, at `outside.clock`'s time. With no firmware/ nothing is kept. A write that fails adds its sentence
        as a note and a line, and the result stands (`check_record.answer_saved`, the save step check-design shares)."""
        if result.data["imports"].get("state") == NOT_CHECKED:
            return result._replace(data=dict(result.data, written=False))
        answer = {"status": result.status(), "data": {key: result.data[key] for key in KEPT_KEYS}, "lines": kept_lines}
        records = CheckRecordStore(project, self.name, leave_out=is_secret_path)
        return answer_saved(records, result, INPUTS, stamp(outside.clock.now()), answer)[0]

    def written_project(self, values):
        """The project whose check record a run writes, so the core writes its page again (P1035)."""
        return Path(values["project"])

    @staticmethod
    def import_findings(modules, problems, unchecked):
        """A Finding for each module that did not import, built from its entry (`module`, `code`, `detail`), one for the problem
        that names no module (nothing to import), and one for each unchecked item."""
        found = [Finding.of(PROBLEMS, entry["module"], entry["code"], "%s %s: %s" % (entry["module"], entry["status"], entry["detail"]))
                 for entry in modules if entry["status"] != IMPORTED]
        found += [Finding.of(PROBLEMS, FIRMWARE_SUBJECT, problem.code, str(problem)) for problem in problems
                  if problem.code == firmware_codes.NOTHING_TO_IMPORT]
        return found + [Finding.of(COULD_NOT_RUN, None, gap.code, str(gap)) for gap in unchecked]

    @staticmethod
    def own_test_findings(tests):
        """A problem for each failed test, with the last line of its traceback, or one could-not-run when the tests gave no count."""
        if tests.state == NOT_CHECKED:
            return [Finding.of(COULD_NOT_RUN, None, firmware_codes.OWN_TESTS_NOT_RUN, tests.why)]
        return [Finding.of(PROBLEMS, test_id, firmware_codes.OWN_TEST_FAILED, "%s failed: %s" % (test_id, tests.reasons[test_id]))
                for test_id in tests.failed or ()]

    @staticmethod
    def pin_findings(pins):
        """The Findings of the PinMapUses `pins`: a problem for each use whose name the pin map lacks, one problem when the map is
        not there, and one could-not-run, naming the file, when the names could not be read (no firmware/ is the import check's)."""
        if pins.state == NOT_CHECKED:
            return [Finding.of(COULD_NOT_RUN, printable(pins.where), firmware_codes.PIN_MAP_NOT_READ, printable(pins.why))] if pins.where else []
        if not pins.has_map and pins.missing:
            first, count = pins.missing[0], len(pins.missing)
            return [Finding.of(PROBLEMS, PIN_MAP_PATH, firmware_codes.PIN_MAP_NAME_MISSING_NO_MAP,
                               no_map_sentence(count, printable(first.file), first.line))]
        return [Finding.of(PROBLEMS, printable("%s:%d" % (each.file, each.line)), firmware_codes.PIN_MAP_NAME_MISSING, each.sentence())
                for each in pins.missing]

    @staticmethod
    def imports_of(modules, unchecked):
        """The import count, or {"state": "not-checked"} when firmware/ was not there, as `tests` says it: a number nobody took
        is no number."""
        return {"state": NOT_CHECKED} if unchecked else {"imported": sum(entry["status"] == IMPORTED for entry in modules), "total": len(modules)}

    @staticmethod
    def tests_data(tests):
        """The own tests as JSON: the numbers only for a state that has them."""
        if tests.state != RECORDED:
            return {"state": tests.state}
        return {"state": tests.state, "passed": tests.passed, "total": tests.total, "failed": tests.failed, "skipped": tests.skipped}

    @staticmethod
    def module_lines(modules):
        """The text's first lines: one per module, its status, its name and its detail."""
        return ["%-9s %s%s" % (entry["status"], entry["module"], "  " + entry["detail"] if entry["detail"] else "") for entry in modules]

    @staticmethod
    def result_lines(imports, tests, pin_map):
        """The text's last result lines, which the check record keeps too (P1209): the imports line (`imports_of`'s count), the
        tests line and, when the check saw a use or a place and firmware/ is there, the pin map line (`pin_map` is `data.pin_map`)."""
        lines = [IMPORTS_NOT_CHECKED_LINE if imports.get("state") == NOT_CHECKED else IMPORTS_LINE % (imports["imported"], imports["total"])]
        if tests.state == NONE_RECORDED:
            lines.append(NO_TESTS_LINE % TESTS_FOLDER)
        elif tests.state == NOT_CHECKED:
            lines.append(TESTS_NOT_CHECKED_LINE % tests.why)
        else:
            lines.append(TESTS_LINE % (tests.passed, tests.total, TESTS_FOLDER) + (SKIPPED_PART % tests.skipped if tests.skipped else ""))
        pin_line = None if imports.get("state") == NOT_CHECKED else PinMapUses.line_from(pin_map)
        return lines + [pin_line] if pin_line else lines
# --- end MVP ---
