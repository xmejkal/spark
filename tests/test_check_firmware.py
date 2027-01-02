"""
check-firmware, the free checks in one Operation (P1208, #1757): the import check and the project's own tests, with no sim/
and no board. `spark.firmware.firmware_check.CheckFirmware` is the Operation, and `scripts/check_firmware.py` its CLI.

    python3 -m unittest tests.test_check_firmware

Each test builds a small project in the suite's temp folder and runs real children, because the counts are what is tested.
"""
# story: story-firmware-uses-the-pin-map

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_firmware  # noqa: E402
from fakes import FakeOutsideWorld  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from platform_base.core.codes import Code  # noqa: E402
from platform_base.core.result import Refusal  # noqa: E402
from platform_base.core.operation import READS, RUNS, WRITES  # noqa: E402
from platform_base.core.zone_time import stamp  # noqa: E402
from spark.firmware import own_tests  # noqa: E402
from platform_base.core.renderers import script_path, step_command  # noqa: E402
from spark.records.spark_app import TABLE  # noqa: E402
from spark.firmware.firmware_check import CheckFirmware  # noqa: E402
from spark.firmware.free_path import check_step  # noqa: E402
from spark.records.check_record import CheckRecordStore  # noqa: E402
from spark.firmware.project_secrets import is_secret_path  # noqa: E402
from spark.checks.check_design import CheckDesign  # noqa: E402
from fakes import FakeClock  # noqa: E402

LIGHT = "from machine import Pin\nLED = Pin(2, Pin.OUT)\n"
TWO_PASSING = "import unittest\n\nclass A(unittest.TestCase):\n    def test_one(self):\n        pass\n\n    def test_two(self):\n        pass\n"
USES_JOY = "import pins\nfrom machine import Pin\nPin(pins.JOY_SW)\n"
ONE_FAILING = "import unittest\n\nclass A(unittest.TestCase):\n    def test_fine(self):\n        pass\n\n    def test_bad(self):\n        self.assertEqual(1, 2)\n"


def a_project(firmware=None, tests=None):
    """A project with firmware/ holding one file per entry of `firmware` ({"light": source}) and tests/ one per entry of
    `tests`; None for either leaves its folder out. Returns the project."""
    project = Path(tempfile.mkdtemp()) / "project"
    project.mkdir()
    for folder, files in (("firmware", firmware), ("tests", tests)):
        if files is not None:
            (project / folder).mkdir()
            for name, source in files.items():
                (project / folder / (name + ".py")).write_text(source)
    return project


PAGE_KEYS = ("heading_on_page", "unused_names", "unused_on_page")  # the answer's, for the page (P1744)


def check(project, **keywords):
    """The OperationResult of CheckFirmware over `project`, its children real."""
    return CheckFirmware(**keywords).run(project, outside=FakeOutsideWorld(run=subprocess.run))


def files_of(project):
    return sorted(str(path.relative_to(project)) for path in project.rglob("*"))


class TheBlockStatusesTest(unittest.TestCase):
    """P1691: `data.statuses` is the envelope outcome of each block's own findings, never the whole answer's."""

    def test_a_project_that_is_ok_has_ok_blocks(self):
        result = check(a_project({"light": LIGHT, "pins": "LED = 2\n"}, {"test_a": TWO_PASSING}))
        self.assertEqual(result.data["statuses"], {"imports": "ok", "tests": "ok", "pin_map": "ok"})

    def test_a_failed_import_flags_only_the_imports(self):
        result = check(a_project({"light": LIGHT, "bad": "raise KeyError('k')\n"}))
        self.assertEqual(result.data["statuses"], {"imports": outcomes.PROBLEMS, "tests": "ok", "pin_map": "ok"})

    def test_a_failed_own_test_flags_only_the_tests(self):
        result = check(a_project({"light": LIGHT}, {"test_a": ONE_FAILING}))
        self.assertEqual(result.data["statuses"], {"imports": "ok", "tests": outcomes.PROBLEMS, "pin_map": "ok"})

    def test_a_pin_name_the_map_lacks_flags_only_the_pin_map(self):
        result = check(a_project({"light": LIGHT, "main": USES_JOY, "pins": "LED = 2\n"}))
        self.assertEqual(result.data["statuses"], {"imports": "ok", "tests": "ok", "pin_map": outcomes.PROBLEMS})

    def test_nothing_to_import_is_an_import_problem(self):
        result = check(a_project({}))
        self.assertEqual(result.data["statuses"]["imports"], outcomes.PROBLEMS)


class TheFreeChecksTogetherTest(unittest.TestCase):
    def test_a_project_whose_firmware_imports_and_tests_pass_is_ok(self):
        result = check(a_project({"light": LIGHT}, {"test_a": TWO_PASSING}))
        self.assertEqual(result.status(), outcomes.OK, result.findings)
        self.assertEqual(result.data["imports"], {"imported": 1, "total": 1})
        self.assertEqual(result.data["tests"], {"state": "recorded", "passed": 2, "total": 2, "failed": [], "skipped": 0})
        self.assertEqual([entry["module"] for entry in result.data["modules"]], ["light"])
        self.assertIn("imports: 1 of 1 imported", result.lines)
        self.assertIn("tests: 2 of 2 passed (tests/)", result.lines)

    def test_a_failed_own_test_is_a_problem_with_its_code(self):
        result = check(a_project({"light": LIGHT}, {"test_a": ONE_FAILING}))
        self.assertEqual(result.status(), outcomes.PROBLEMS)
        problems = [found for found in result.findings if found.severity == outcomes.PROBLEMS]
        self.assertEqual([(found.subject, found.code) for found in problems], [("test_a.A.test_bad", "own_test_failed")])
        self.assertIn("AssertionError: 1 != 2", problems[0].sentence)
        self.assertEqual(result.data["tests"]["failed"], ["test_a.A.test_bad"])
        self.assertEqual((result.data["tests"]["passed"], result.data["tests"]["total"]), (1, 2))
        self.assertIn("tests: 1 of 2 passed (tests/)", result.lines)

    def test_a_module_that_does_not_import_is_a_problem_with_its_code_and_its_name(self):
        result = check(a_project({"light": LIGHT, "sensor": "import missing_driver\n"}, {"test_a": TWO_PASSING}))
        self.assertEqual(result.status(), outcomes.PROBLEMS)
        self.assertEqual([(found.subject, found.code) for found in result.findings], [("sensor", "import_failed")])
        self.assertEqual(result.data["imports"], {"imported": 1, "total": 2})

    def test_no_tests_folder_is_said_once_and_no_finding(self):
        result = check(a_project({"light": LIGHT}))
        self.assertEqual((result.status(), result.findings), (outcomes.OK, []))
        self.assertEqual(result.data["tests"], {"state": "none-recorded"})
        self.assertIsNone(result.notes)  # P1744: the line and data.tests.state say it once
        self.assertIn("tests: none (no tests/ folder)", result.lines)

    def test_no_firmware_folder_still_runs_the_tests(self):
        result = check(a_project(tests={"test_a": TWO_PASSING}))
        self.assertEqual(result.status(), outcomes.COULD_NOT_RUN)
        self.assertEqual([(found.severity, found.code) for found in result.findings],
                         [(outcomes.COULD_NOT_RUN, "no_firmware_folder")])
        self.assertEqual(result.data["tests"]["state"], "recorded")
        self.assertEqual(result.data["imports"], {"state": "not-checked"})
        self.assertIn("imports: not checked (no firmware/ folder)", result.lines)

    def test_a_test_run_that_cannot_count_is_could_not_run_never_ok(self):
        project = a_project({"light": LIGHT}, {"test_a": "import unittest\n\nclass A(unittest.TestCase):\n    def test_loops(self):\n        while True:\n            pass\n"})
        result = check(project, tests_timeout_s=0.5)
        self.assertEqual(result.status(), outcomes.COULD_NOT_RUN)
        self.assertEqual([(found.severity, found.code) for found in result.findings],
                         [(outcomes.COULD_NOT_RUN, "own_tests_not_run")])
        self.assertEqual(result.data["tests"]["state"], "not-checked")
        self.assertNotIn("passed", result.data["tests"])
        self.assertTrue(result.lines[-1].startswith("tests: not checked ("), result.lines)

    def test_the_import_timeout_is_a_keyword_of_the_operation(self):
        result = check(a_project({"spin": "while True:\n    pass\n"}), import_timeout_s=0.5)
        self.assertEqual([found.code for found in result.findings], ["import_timeout"])

    def test_a_runner_given_to_the_operation_is_the_one_that_reads(self):
        class GivenReader:
            def read(self, project, outside):
                return own_tests.OwnTests("recorded", 5, 5, [], 0)

        result = check(a_project({"light": LIGHT}), own_tests_reader=GivenReader())
        self.assertEqual(result.data["tests"]["total"], 5)

    def test_the_reader_gets_the_whole_outside_world_so_a_runner_can_find_its_tool(self):
        # P1208 review A4: `read(project, outside)`, so a MicroPython host runner can use outside.find_tool
        given = []

        class GivenReader:
            def read(self, project, outside):
                given.append(outside)
                return own_tests.OwnTests("none-recorded")

        outside = FakeOutsideWorld(run=subprocess.run)
        CheckFirmware(own_tests_reader=GivenReader()).run(a_project({"light": LIGHT}), outside=outside)
        self.assertEqual(given, [outside])

    def test_the_tests_timeout_goes_to_the_default_reader_and_a_reader_with_it_is_refused(self):
        self.assertEqual(CheckFirmware(tests_timeout_s=7).reader.timeout_s, 7)
        with self.assertRaises(ValueError):
            CheckFirmware(tests_timeout_s=7, own_tests_reader=object())

    def test_every_test_skipped_is_could_not_run_never_ok(self):
        # P1208 review R3 (delegated: the council decided in the PO's night auto mode, his to change)
        result = check(a_project({"light": LIGHT}, {"test_a": "import unittest\n\nclass A(unittest.TestCase):\n    @unittest.skip('x')\n    def test_a(self):\n        pass\n"}))
        self.assertEqual(result.status(), outcomes.COULD_NOT_RUN)
        self.assertEqual([found.code for found in result.findings], ["own_tests_not_run"])

    def test_an_import_finding_is_built_from_its_module_entry_whatever_the_list_of_problems(self):
        # P1208 review A3: no pairing by position: the entry holds its module, code and detail
        entries = [{"module": "a", "status": "imported", "detail": ""},
                   {"module": "b", "status": "raised", "detail": "KeyError: 'k'", "code": Code("import_failed", "m", "fix one")},
                   {"module": "c", "status": "timed out", "detail": "5 s", "code": Code("import_timeout", "m", "fix two")}]
        found = CheckFirmware.import_findings(entries, [], [])
        self.assertEqual([(each.subject, each.code, each.sentence) for each in found],
                         [("b", "import_failed", "b raised: KeyError: 'k'"), ("c", "import_timeout", "c timed out: 5 s")])
        self.assertTrue(all(each.fix for each in found))

    def test_a_problem_with_no_module_is_one_finding_named_firmware(self):
        nothing = Refusal("nothing to import", Code("nothing_to_import", "m", "fix three"))
        found = CheckFirmware.import_findings([{"module": "pins", "status": "imported", "detail": ""}], [nothing], [])
        self.assertEqual([(each.subject, each.code) for each in found], [("firmware", "nothing_to_import")])

    def test_a_pin_name_the_map_lacks_is_a_problem_with_its_name_and_line(self):
        result = check(a_project({"light": LIGHT, "main": USES_JOY, "pins": "LED = 2\n"}))
        self.assertEqual(result.status(), outcomes.PROBLEMS)
        problems = [found for found in result.findings if found.code == "pin_map_name_missing"]
        self.assertEqual([(found.severity, found.subject, found.sentence) for found in problems],
                         [("problems", "firmware/main.py:3", "firmware/main.py:3 uses pins.JOY_SW, and firmware/pins.py has no JOY_SW")])
        self.assertIn("Do not edit pins.py by hand", problems[0].fix)
        self.assertEqual(result.data["pin_map"], {"state": "recorded", "used": 1, "not_compared": [],
                                                  "used_names": [{"name": "JOY_SW", "in_map": False}],
                                                  "missing": [{"name": "JOY_SW", "file": "firmware/main.py", "line": 3}],
                                                  "names": ["LED"], "heading_on_page": "Firmware uses 1 pin name",
                                                  "unused_names": ["LED"], "unused_on_page": "1 other pin name in pins.py"})
        self.assertIn("pin map: 0 of 1 uses found in firmware/pins.py, not found: JOY_SW (firmware/main.py:3)", result.lines)

    def test_a_firmware_whose_pin_names_all_exist_gives_no_finding(self):
        result = check(a_project({"light": LIGHT, "main": USES_JOY, "pins": "JOY_SW = 4\n"}))
        self.assertEqual((result.status(), result.findings), (outcomes.OK, []))
        self.assertEqual(result.data["pin_map"]["used"], 1)
        self.assertIn("pin map: 1 of 1 uses found in firmware/pins.py", result.lines)

    def test_a_use_it_cannot_compare_is_an_assumption_and_a_line_and_the_status_stays_ok(self):
        result = check(a_project({"light": LIGHT, "main": "from pins import *\n", "pins": "LED = 2\n"}))
        self.assertEqual((result.status(), result.findings), (outcomes.OK, []))
        self.assertEqual(result.assumptions, ["not checked: firmware/main.py:1 takes every name of pins.py with *, so the names it uses are not compared"])
        self.assertEqual(result.data["pin_map"]["not_compared"][0]["line"], 1)
        self.assertIn("pin map: none compared, not compared in 1 place, first firmware/main.py:1", result.lines)

    def test_a_file_that_does_not_parse_is_could_not_run_with_pin_map_not_read(self):
        result = check(a_project({"light": LIGHT, "main": "x = 1\ndef (:\n"}))
        self.assertEqual(result.status(), outcomes.COULD_NOT_RUN)
        self.assertEqual([(found.severity, found.subject, found.code, found.sentence) for found in result.findings],
                         [("could-not-run", "firmware/main.py", "pin_map_not_read", "firmware/main.py does not parse (line 2)")])
        self.assertEqual(result.data["pin_map"], {"state": "not-checked", "why": "firmware/main.py does not parse (line 2)"})
        self.assertIn("pin map: not checked (firmware/main.py does not parse (line 2))", result.lines)

    def test_no_pin_map_while_a_file_uses_pins_is_one_problem_that_says_how_to_build_it(self):
        result = check(a_project({"light": LIGHT, "main": USES_JOY}))
        problems = [found for found in result.findings if found.code == "pin_map_name_missing"]
        self.assertEqual([(found.subject, found.sentence, found.fix) for found in problems],
                         [("firmware/pins.py", "firmware/pins.py is not there, and 1 use needs it, first firmware/main.py:3",
                           "build the board with --keep, which writes firmware/pins.py")])
        self.assertEqual(len(result.data["pin_map"]["missing"]), 1)

    def test_no_firmware_folder_gives_no_pin_map_finding_and_no_line(self):
        result = check(a_project(tests={"test_a": TWO_PASSING}))
        self.assertEqual([found.code for found in result.findings], ["no_firmware_folder"])
        self.assertEqual(result.data["pin_map"], {"state": "not-checked", "why": "no firmware/ folder"})
        self.assertFalse([line for line in result.lines if line.startswith("pin map")])


class TheCheckRecordTest(unittest.TestCase):
    """P1209 (D1, D3): every run that read firmware/ keeps its answer in `.spark/check-firmware.json`, which the flow reads."""

    def test_a_run_keeps_its_answer_in_the_check_record(self):
        project = a_project({"light": LIGHT}, {"test_a": TWO_PASSING})
        result = check(project)
        read = CheckRecordStore(project, "check-firmware").read()
        self.assertEqual((read.state, read.current, read.status), (outcomes.RECORDED, True, outcomes.OK))
        facts = {key: value for key, value in result.data["pin_map"].items() if key not in PAGE_KEYS}  # P1744: the page's words are the answer's alone
        self.assertEqual(read.data, {"imports": result.data["imports"], "tests": result.data["tests"], "pin_map": facts})
        self.assertEqual(read.lines, ["imports: 1 of 1 imported", "tests: 2 of 2 passed (tests/)"])
        self.assertEqual(read.at, stamp(FakeClock().now()))  # the time with its zone
        self.assertIs(result.data["written"], True)

    def test_the_answer_has_the_pin_maps_page_words_and_the_record_has_none(self):
        project = a_project({"light": LIGHT, "main": USES_JOY, "pins": "LED = 2\n"})
        check(project)
        kept = CheckRecordStore(project, "check-firmware").read().data["pin_map"]
        self.assertEqual([key for key in kept if key in PAGE_KEYS], [])
        self.assertEqual(kept["used_names"], [{"name": "JOY_SW", "in_map": False}])

    def test_the_record_keeps_the_pin_map_and_its_line(self):
        project = a_project({"light": LIGHT, "main": USES_JOY, "pins": "LED = 2\n"})
        check(project)
        read = CheckRecordStore(project, "check-firmware").read()
        self.assertEqual(read.data["pin_map"]["missing"], [{"name": "JOY_SW", "file": "firmware/main.py", "line": 3}])
        self.assertEqual(read.lines[-1], "pin map: 0 of 1 uses found in firmware/pins.py, not found: JOY_SW (firmware/main.py:3)")

    def test_a_failed_check_is_kept_with_its_status(self):
        project = a_project({"light": LIGHT}, {"test_a": ONE_FAILING})
        check(project)
        read = CheckRecordStore(project, "check-firmware").read()
        self.assertEqual((read.status, read.data["tests"]["failed"]), (outcomes.PROBLEMS, ["test_a.A.test_bad"]))

    def test_a_record_that_cannot_be_written_is_a_note_and_the_result_stands(self):
        project = a_project({"light": LIGHT}, {"test_a": TWO_PASSING})
        (project / ".spark").write_text("a file where the folder goes")
        result = check(project)
        self.assertEqual((result.status(), result.findings, result.data["written"]), (outcomes.OK, [], False))
        self.assertEqual(result.notes, [{"subject": ".spark/check-firmware.json",
                                         "sentence": "did not keep the check record: FileExistsError"}])
        self.assertEqual(result.lines[-1], "did not keep the check record: FileExistsError")  # the text view shows it (v2-7)

    def test_no_firmware_folder_keeps_no_record(self):
        """v2-5: a mistyped --project is never made into a project with a .spark/."""
        project = a_project(tests={"test_a": TWO_PASSING})
        result = check(project)
        self.assertEqual((result.data["written"], (project / ".spark").exists()), (False, False))

    def test_the_record_keeps_no_module_detail(self):
        """v3-2: no `modules`, no module detail and no traceback text, only the counts and the failed tests' ids."""
        project = a_project({"light": LIGHT, "sensor": "raise KeyError('a-detail-text')\n"}, {"test_a": ONE_FAILING})
        check(project)
        text = (project / ".spark" / "check-firmware.json").read_text()
        self.assertNotIn('"modules"', text)
        for gone in ("a-detail-text", "KeyError", "AssertionError", "1 != 2"):
            self.assertNotIn(gone, text)
        self.assertIn("test_a.A.test_bad", text)

    def test_the_record_names_no_secrets_file(self):
        """v2-12, v3-2: the secrets file is in the record with neither its path nor its sha256."""
        import hashlib
        project = a_project({"light": LIGHT, "wifi_secrets": 'PASSWORD = "hunter2-hunter2"\n'}, {"test_a": TWO_PASSING})
        check(project)
        text = (project / ".spark" / "check-firmware.json").read_text()
        self.assertNotIn("wifi_secrets", text)
        self.assertNotIn(hashlib.sha256((project / "firmware" / "wifi_secrets.py").read_bytes()).hexdigest(), text)
        self.assertIn("firmware/light.py", text)

    def test_the_page_is_written_again_after_a_check(self):
        project = a_project({"light": LIGHT}, {"test_a": TWO_PASSING})
        (project / "page.html").write_text("an older page\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_firmware.main(["--project", str(project), "--json"])
        said = json.loads(out.getvalue())
        self.assertEqual(code, outcomes.EXIT_OK, said)
        self.assertEqual([note["subject"] for note in said["notes"]], ["page.html"])
        self.assertNotEqual((project / "page.html").read_text(), "an older page\n")
        self.assertIn("Free checks, ", (project / "page.html").read_text())  # the page reads the record just kept


class WhatItDeclaresTest(unittest.TestCase):
    def test_it_declares_writes_and_writes_only_its_check_record(self):
        self.assertEqual(CheckFirmware.effects, (READS, RUNS, WRITES))
        project = a_project({"light": LIGHT}, {"test_a": TWO_PASSING})
        before = files_of(project)
        check(project)
        self.assertEqual(files_of(project), sorted(before + [".spark", ".spark/check-firmware.json"]))

    def test_its_data_keys_are_the_keys_of_its_answer(self):
        result = check(a_project({"light": LIGHT}, {"test_a": TWO_PASSING}))
        self.assertEqual(sorted(CheckFirmware.data_keys), sorted(result.data))

    def test_the_project_argument_is_the_only_one_but_json(self):
        self.assertEqual([argument.dest for argument in CheckFirmware.arguments], ["project", "json"])

    def test_it_has_a_summary_and_the_op_named_for_the_script(self):
        self.assertEqual(CheckFirmware.name, "check-firmware")
        self.assertIn("own tests", CheckFirmware.summary)


class TheCommandTest(unittest.TestCase):
    """The CLI, `scripts/check_firmware.py`: one run_cli call over the Operation."""

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_firmware.main([str(each) for each in argv])
        return code, out.getvalue()

    def test_the_text_says_n_of_m(self):
        code, out = self.run_main("--project", a_project({"light": LIGHT}, {"test_a": TWO_PASSING}))
        self.assertEqual(code, outcomes.EXIT_OK, out)
        self.assertIn("imports: 1 of 1 imported", out)
        self.assertIn("tests: 2 of 2 passed", out)

    def test_a_failed_own_test_exits_1_and_the_json_names_its_code(self):
        code, out = self.run_main("--project", a_project({"light": LIGHT}, {"test_a": ONE_FAILING}), "--json")
        said = json.loads(out)
        self.assertEqual((code, said["status"], said["problems"][0]["code"]), (outcomes.EXIT_PROBLEMS, "problems", "own_test_failed"))
        self.assertEqual(said["data"]["tests"]["failed"], ["test_a.A.test_bad"])

    def test_a_missing_pin_name_exits_1_and_the_json_names_it(self):
        code, out = self.run_main("--project", a_project({"light": LIGHT, "main": USES_JOY, "pins": "LED = 2\n"}), "--json")
        said = json.loads(out)
        self.assertEqual((code, said["status"], said["problems"][0]["code"]), (outcomes.EXIT_PROBLEMS, "problems", "pin_map_name_missing"))
        self.assertEqual(said["data"]["pin_map"]["missing"][0]["name"], "JOY_SW")

    def test_tests_that_gave_no_count_exit_2(self):
        project = a_project({"light": LIGHT}, {"test_a": "import unittest\n\nclass A(unittest.TestCase):\n    def test_loops(self):\n        while True:\n            pass\n"})
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_firmware.main(["--project", str(project), "--json"], operation=CheckFirmware(tests_timeout_s=0.5))
        self.assertEqual((code, json.loads(out.getvalue())["unchecked"][0]["code"]), (outcomes.EXIT_COULD_NOT_RUN, "own_tests_not_run"))


def with_image(project, image=b"an image", verdict=None, after_firmware=True, design=True):
    """`project` with sim/wokwi.toml naming sim/image.bin, the image (none when `image` is None) made an hour after firmware/
    was written (or an hour before it), with `verdict` a run log in sim/runs/ that names it, and with `design` a current record
    of an ok check-design."""
    (project / "sim" / "runs").mkdir(parents=True)
    (project / "sim" / "wokwi.toml").write_text('[wokwi]\nversion = 1\nfirmware = "image.bin"\n')
    if design:
        CheckRecordStore(project, "check-design", leave_out=is_secret_path).save(
            ("sim/wokwi.toml",), "2026-12-12T10:00:00+01:00", {"status": "ok", "data": {}, "lines": []})
    for path in (project / "firmware").rglob("*"):
        os.utime(path, (1_700_000_000, 1_700_000_000))
    if image is None:
        return project
    (project / "sim" / "image.bin").write_bytes(image)
    made = 1_700_003_600 if after_firmware else 1_699_996_400
    os.utime(project / "sim" / "image.bin", (made, made))
    if verdict:
        (project / "sim" / "runs" / "one.log").write_text("verdict: %s\nimage sha256: %s\n\n" % (verdict, hashlib.sha256(image).hexdigest()))
    return project


class TheNextStepTest(unittest.TestCase):
    """P1854: an ok check of an image that no run tested names the one next step of the free path; every other check names none."""

    def next_of(self, project):
        return [(step.op, list(step.argv)) for step in check(project).next]

    def light(self):
        return a_project({"light": LIGHT})

    def test_with_no_image_the_next_step_makes_it(self):
        self.assertEqual([op for op, _ in self.next_of(with_image(self.light(), image=None))], ["flash-image"])

    def test_with_a_current_image_the_next_step_is_the_look_with_no_simulation(self):
        said = self.next_of(with_image(self.light()))
        self.assertEqual([op for op, _ in said], ["look"])
        self.assertIn("--no-simulation", said[0][1])

    def test_with_an_image_older_than_the_firmware_the_next_step_makes_it_again(self):
        self.assertEqual([op for op, _ in self.next_of(with_image(self.light(), after_firmware=False))], ["flash-image"])

    def test_after_a_problem_there_is_no_next_step(self):
        project = with_image(a_project({"light": LIGHT, "sensor": "import missing_driver\n"}))
        self.assertEqual(self.next_of(project), [])

    def test_after_a_failed_run_on_the_image_there_is_no_next_step(self):
        self.assertEqual(self.next_of(with_image(self.light(), verdict="failed")), [])

    def test_after_a_passed_run_on_the_image_there_is_no_next_step(self):
        self.assertEqual(self.next_of(with_image(self.light(), verdict="passed")), [])

    def test_with_no_current_design_check_the_next_step_checks_the_design_first(self):
        self.assertEqual([op for op, _ in self.next_of(with_image(self.light(), design=False))], [CheckDesign.name])

    def test_after_a_failed_run_and_newer_firmware_there_is_no_next_step(self):
        self.assertEqual(self.next_of(with_image(self.light(), verdict="failed", after_firmware=False)), [])

    def test_after_a_passed_run_and_newer_firmware_the_next_step_makes_the_image_again(self):
        self.assertEqual([op for op, _ in self.next_of(with_image(self.light(), verdict="passed", after_firmware=False))], ["flash-image"])

    def test_with_no_sim_files_there_is_no_next_step(self):
        self.assertEqual(self.next_of(self.light()), [])

    def test_with_a_log_that_cannot_be_read_there_is_no_next_step(self):
        project = with_image(self.light(), verdict="passed")
        (project / "sim" / "runs" / "one.log").chmod(0)
        self.assertEqual(self.next_of(project), [])


class TheStepTest(unittest.TestCase):
    """P1270: the flow's step after a rewire or a change of pin names runs the free checks on the whole project."""

    def test_its_step_runs_check_firmware_on_the_whole_project(self):
        step = check_step(Path("some") / "project", "because")
        self.assertEqual((step.op, step.why, step.effects, step.needs_yes, bool(step.needs_person)),
                         ("check-firmware", "because", (READS, RUNS, WRITES), False, False))
        self.assertEqual(step.argv, ["--project", str((Path("some") / "project").absolute())])
        self.assertTrue(step_command(step, TABLE).split(" ")[0].endswith("check_firmware.py"), step_command(step, TABLE))
        self.assertTrue(script_path(step, TABLE).is_file())


if __name__ == "__main__":
    unittest.main()
