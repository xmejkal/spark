"""P683 (#920, W6-F1): what run_scenario.py, flash_image.py and check_firmware.py print today stays what they print, so
no move breaks it. No golden run spends a Wokwi minute: ShimGuardTest proves the guard, and FirmwareGoldenTest runs
no Case unless the simulator found is the shim."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_littlefs  # noqa: E402

import golden_bench  # noqa: E402
import golden_firmware  # noqa: E402
from spark.records import tool_finder  # noqa: E402


class ShimGuardTest(unittest.TestCase):
    """The guard (the PO, 2026-10-31: no paid Wokwi run): the simulator a golden child finds is the shim, every child
    carries the fake token, and the shim runs the fake tool with that token alone."""

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        cls.project = cls.folder / "project"
        (cls.project / "sim").mkdir(parents=True)
        cls.tools_list = cls.folder / "store" / "tools.json"
        cls.shim = golden_firmware.name_the_shim(cls.tools_list, cls.folder)

    def run_shim(self, token):
        env = dict(os.environ, WOKWI_CLI_TOKEN=token, FAKE_WOKWI_SERIAL="ready\n")
        log = self.folder / "serial.log"
        return subprocess.run([str(self.shim), "sim", "--serial-log-file", str(log)], env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=golden_bench.RUN_TIMEOUT_S)

    def test_the_simulator_found_is_the_shim(self):
        self.assertEqual(tool_finder.find("simulator", self.project, self.tools_list).command, [str(self.shim)])

    def test_the_person_s_list_names_no_other_place_for_the_simulator(self):
        entry = tool_finder.merged(self.project, self.tools_list)["tools"]["wokwi-cli"]
        self.assertEqual((entry["also"], entry["fetch"]), ([], None))

    def test_every_child_carries_the_fake_token(self):
        env = golden_firmware.child_env(self.folder / "store")
        self.assertEqual(env["WOKWI_CLI_TOKEN"], golden_firmware.FAKE_TOKEN)

    def test_the_shim_refuses_any_other_token(self):
        for token in ("", "wok_a-real-looking-token", golden_firmware.FAKE_TOKEN + "x"):
            done = self.run_shim(token)
            self.assertEqual(done.returncode, golden_firmware.REFUSED_EXIT, token)
            self.assertNotIn("Wokwi CLI", done.stdout, token)

    def test_the_shim_runs_the_fake_tool_with_the_fake_token(self):
        done = self.run_shim(golden_firmware.FAKE_TOKEN)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Wokwi CLI v0.0.0 (fake)", done.stdout)


class FirmwareOpTest(unittest.TestCase):
    """The op an accept run names is the script's name with dashes, for the firmware Cases and the bench's alike."""

    def test_the_op_of_a_firmware_case_is_its_script(self):
        self.assertEqual({golden_bench.op_of(case) for case in golden_firmware.CASES},
                         {"run-scenario", "flash-image", "check-firmware"})

    def test_the_op_of_a_bench_case_is_still_the_first_word_of_its_golden(self):
        self.assertEqual([golden_bench.op_of(case) for case in golden_bench.CASES],
                         [case.golden.split("-")[0] for case in golden_bench.CASES])

    def test_a_missing_golden_names_its_op(self):
        case = golden_firmware.CASES[0]
        why = golden_bench.check_golden(case, "printed", golden_dir=Path(tempfile.mkdtemp()))
        self.assertEqual(why, "%s does not exist: write it with SPARK_ACCEPT=run-scenario" % case.golden)


class TheLogSectionsHoldTest(unittest.TestCase):
    """P1078: the scenario run moves onto the core, and the log it writes keeps its bytes. The sha256 of each golden's
    log section, from the golden marker to the end, is pinned here as a literal taken before the move, so a rewrite of
    the goldens (SPARK_ACCEPT=run-scenario) that changes a log fails here, while the text above the log may change."""

    def test_the_log_section_of_each_paid_run_golden_keeps_its_bytes(self):
        pinned = {"run-scenario-ok.txt": "6a400dff0ca798d2c492822bffe969904b2e3e8091dd033ca26608062536699c",
                  "run-scenario-problems-never-ready.txt": "9333d52ee13dac7db82e532d2b0b90232286a3aff73bd9b11e746de3cc7a7d8a"}
        for name, digest in pinned.items():
            with self.subTest(name):
                text = (golden_firmware.GOLDEN_DIR / name).read_text()
                section = text[text.index("--- sim/runs/s.log ---\n"):]
                self.assertEqual(hashlib.sha256(section.encode()).hexdigest(), digest)


@needs_littlefs
class FirmwareGoldenTest(unittest.TestCase):
    """Each Case of golden_firmware.CASES is one test, named after its golden, run in its own copy of one project built
    for the class: the bench's golden project, with the shim named as its simulator."""

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        cls.project = golden_bench.build_project(cls.folder)
        cls.tools_list = cls.folder / "shim-tools.json"
        cls.shim = golden_firmware.name_the_shim(cls.tools_list, cls.folder)
        # The guard holds before any child runs: no Case starts unless the simulator found is the shim. A raise, not an
        # assert, which python -O strips.
        if tool_finder.find("simulator", cls.project, cls.tools_list).command != [str(cls.shim)]:
            raise RuntimeError("the simulator found is not the shim, so no firmware golden runs")

    def run_case(self, case):
        work = Path(tempfile.mkdtemp(dir=self.folder))
        project, store = work / self.project.name, work / "store"
        shutil.copytree(self.project, project)
        store.mkdir()
        shutil.copy(self.tools_list, store / "tools.json")  # the shim, in the person's own tools list of the run's store
        code, text = golden_firmware.run_script(case, project, store)
        self.assertEqual(code, case.exit_code, text)
        scrubbed = golden_bench.scrub(text, golden_bench.replacements_of(project, store))
        self.assertIsNone(golden_bench.check_golden(case, scrubbed, golden_dir=golden_firmware.GOLDEN_DIR))

    def test_no_golden_holds_a_path_of_this_machine(self):
        for golden in sorted(golden_firmware.GOLDEN_DIR.iterdir()):
            text = golden.read_text()
            for path in (str(Path.home()), "/Users/", tempfile.gettempdir(), str(golden_bench.ROOT)):
                self.assertNotIn(path, text, golden.name)

    def test_every_golden_has_its_case(self):
        written = {golden.name for golden in golden_firmware.GOLDEN_DIR.iterdir()}
        self.assertEqual(written, {case.golden for case in golden_firmware.CASES})


for _case in golden_firmware.CASES:
    setattr(FirmwareGoldenTest, "test_" + _case.golden.replace("-", "_").replace(".", "_"),
            lambda self, case=_case: self.run_case(case))


if __name__ == "__main__":
    unittest.main()
