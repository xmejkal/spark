"""P1839: the browser walk's driver (tools/browser_walk.py): what it reads of bun's lines, when a push walks, what stops it,
and the record that P1838's reader (tools/board.py last_walks) reads back. No bun and no server runs here, but the one slow test."""
# story: story-whole-journey-in-the-browser

import json
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import slow, tool_missing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import board  # noqa: E402
import browser_walk  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN  # noqa: E402

GREEN = """\
ok     1.0 s  build | home opens, build is the next step
ok     8.2 s  build | build the board
ok     0.4 s  build | home shows the board files done
ok     0.5 s  build | check the design
ok     0.4 s  firmware | check the firmware
ok     0.4 s  firmware | make the flash image
ok     0.3 s  - | the look asks first (not run)
ok     0.6 s  breadboard | the wiring view draws the parts
ok     0.9 s  breadboard | the 3D view draws, picks a part, follows the step line and gives 2D back
ok     0.5 s  - | your drawer opens
all steps: 12.0 s
"""
STOPPED_AT_THE_FIRMWARE = "\n".join(GREEN.splitlines()[:4] + [
    "FAIL  0.9 s  firmware | check the firmware: timed out waiting for text /2 of 2 imported/; the page ends: …import failed"]) + "\n"


def a_tree(with_walk=True):
    folder = Path(tempfile.mkdtemp())
    if with_walk:
        (folder / "tools").mkdir()
        (folder / "tools" / "browser_walk.ts").write_text("")
    return folder


class ParseTest(unittest.TestCase):
    def test_a_green_walk_passes_its_three_phases_and_records_no_dash_step(self):
        walked = browser_walk.parse(GREEN, 0)
        self.assertEqual(walked.result, "passed")
        self.assertEqual(list(walked.phases), ["build", "firmware", "breadboard"])
        self.assertEqual({result for result, _names in walked.phases.values()}, {"passed"})
        self.assertNotIn("the look asks first (not run)", sum((names for _r, names in walked.phases.values()), []))

    def test_a_fail_at_the_firmware_passes_the_build_fails_the_firmware_and_has_no_breadboard(self):
        walked = browser_walk.parse(STOPPED_AT_THE_FIRMWARE, 1)
        self.assertEqual(walked.result, "failed")
        self.assertEqual({phase: result for phase, (result, _names) in walked.phases.items()}, {"build": "passed", "firmware": "failed"})
        self.assertIn("import failed", walked.why)

    def test_exit_2_is_could_not_run_with_the_last_line_said(self):
        walked = browser_walk.parse("could-not-run: this bun has no Bun.WebView\n", 2)
        self.assertEqual(walked.result, COULD_NOT_RUN)
        self.assertIn("no Bun.WebView", walked.why)
        self.assertEqual(walked.phases, {})

    def test_an_exit_other_than_0_or_1_is_could_not_run_even_after_step_lines(self):
        self.assertEqual(browser_walk.parse(GREEN, 2).result, COULD_NOT_RUN)

    def test_exit_1_with_no_step_line_is_could_not_run_not_failed(self):
        self.assertEqual(browser_walk.parse("error: boom\n", 1).result, COULD_NOT_RUN)

    def test_a_green_exit_with_no_step_line_is_could_not_run(self):
        self.assertEqual(browser_walk.parse("", 0).result, COULD_NOT_RUN)

    def test_a_green_exit_that_never_reached_a_recorded_phase_is_could_not_run_naming_it(self):
        walked = browser_walk.parse("\n".join(line for line in GREEN.splitlines() if "breadboard" not in line), 0)
        self.assertEqual(walked.result, COULD_NOT_RUN)
        self.assertIn("never reached the phase breadboard", walked.why)

    def test_a_green_walk_that_never_pressed_3d_is_could_not_run_naming_3d(self):
        walked = browser_walk.parse("\n".join(line for line in GREEN.splitlines() if "the 3D view" not in line), 0)
        self.assertEqual(walked.result, COULD_NOT_RUN)
        self.assertIn("3D", walked.why)

    def test_no_webgl2_is_could_not_run_and_keeps_no_phase(self):
        said = "\n".join(GREEN.splitlines()[:8] + ["could-not-run: this browser has no WebGL2, so the walk cannot draw the 3D view"]) + "\n"
        walked = browser_walk.parse(said, 2)
        self.assertEqual((walked.result, walked.phases), (COULD_NOT_RUN, {}))
        self.assertIn("WebGL2", walked.why)

    def test_a_fail_at_the_3d_step_fails_the_breadboard_phase(self):
        said = "\n".join(GREEN.splitlines()[:8] + ["FAIL  0.4 s  breadboard | the 3D view draws, picks a part, follows the step line and gives 2D back: the 3D canvas did not draw"]) + "\n"
        walked = browser_walk.parse(said, 1)
        self.assertEqual(walked.result, "failed")
        self.assertEqual(walked.phases["breadboard"][0], "failed")

    def test_an_unknown_phase_is_could_not_run_and_names_it(self):
        walked = browser_walk.parse("ok     1.0 s  burn | something new\n", 0)
        self.assertEqual(walked.result, COULD_NOT_RUN)
        self.assertIn("'burn'", walked.why)


class NeedsWalkTest(unittest.TestCase):
    def test_a_tree_with_no_walk_is_never_walked(self):
        self.assertFalse(browser_walk.needs_walk(a_tree(False), None, True))

    def test_docs_scrum_and_tests_only_do_not_walk(self):
        self.assertFalse(browser_walk.needs_walk(a_tree(), ["docs/a.md", "scrum/b.md", "tests/test_x.py"]))

    def test_a_file_of_each_walked_folder_walks(self):
        for name in ("scripts/a.py", "screens/a.ts", "servers/mcp/a.py", "data/a.json", "boards/a.json", "parts/a.json", "chips/a.json",
                     "tools/circuit-to-wokwi/a.ts", "tools/browser_walk.ts", "tests/data/breadboard/button-light/firmware/light.py"):
            with self.subTest(name):
                self.assertTrue(browser_walk.needs_walk(a_tree(), [name]))

    def test_a_doubt_and_the_full_run_walk(self):
        self.assertTrue(browser_walk.needs_walk(a_tree(), None))
        self.assertTrue(browser_walk.needs_walk(a_tree(), ["docs/a.md"], full=True))


class RefusalTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.python = self.folder / "python"
        self.bin = self.folder / "SEEED.bin"
        for made in (self.python, self.bin):
            made.write_text("")

    def refusal(self, bun="/bin/bun", python=None, binary=None):
        return browser_walk.refusal(self.folder, which=lambda _name: bun, python=lambda: python or self.python,
                                    interpreter=lambda _tree: binary or self.bin)

    def test_with_all_three_there_nothing_is_refused(self):
        self.assertIsNone(self.refusal())

    def test_no_bun(self):
        self.assertIn("needs bun", self.refusal(bun=None))

    def test_no_mcp_venv_python(self):
        said = self.refusal(python=self.folder / "none")
        self.assertIn("run servers/mcp/setup.sh", said)
        self.assertIn("<store>/venvs/mcp/bin/python", said)

    def test_no_micropython_file_names_the_file_and_the_fix(self):
        said = self.refusal(binary=self.folder / "gone.bin")
        self.assertIn("gone.bin in <store>/downloads: /spark:setup add micropython-xiao-esp32c6", said)

    def test_no_line_holds_a_home_path(self):
        for said in (self.refusal(bun=None), self.refusal(python=self.folder / "n"), self.refusal(binary=self.folder / "n.bin")):
            self.assertNotIn(str(Path.home()), said)
            self.assertNotIn(str(self.folder), said)

    def test_the_file_name_is_the_tools_records(self):
        self.assertTrue(browser_walk.interpreter_file(ROOT).name.startswith("SEEED_XIAO_ESP32C6"))


class RecordTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.path = self.folder / "store" / board.WALKS

    def test_the_reader_reads_back_each_phase_with_its_commit(self):
        self.assertIsNone(browser_walk.record_walk(self.path, browser_walk.parse(GREEN, 0), "abc1234"))
        asked = []
        last, unreadable = board.last_walks(self.path, on_main=lambda commit: asked.append(commit) or True)
        self.assertEqual((sorted(last), unreadable), (["breadboard", "build", "firmware"], 0))
        self.assertEqual({walk["result"] for walk in last.values()}, {"passed"})
        self.assertEqual({walk["by"] for walk in last.values()}, {browser_walk.BY})
        self.assertEqual(set(asked), {"abc1234"})
        written = [json.loads(line) for line in self.path.read_text().splitlines()]
        self.assertTrue(all(line["commit"] == "abc1234" and line["note"].startswith("abc1234 browser walk: ") for line in written))
        self.assertIn("home opens, build is the next step", written[0]["note"])

    def test_a_failed_phase_reads_back_failed(self):
        browser_walk.record_walk(self.path, browser_walk.parse(STOPPED_AT_THE_FIRMWARE, 1), "abc1234")
        last, _ = board.last_walks(self.path, on_main=lambda _commit: True)
        self.assertEqual({phase: walk["result"] for phase, walk in last.items()}, {"build": "passed", "firmware": "failed"})
        self.assertTrue(any("  ! " in line for line in board.walk_lines(last, 0)))

    def test_a_walk_that_could_not_run_writes_no_line(self):
        self.assertIsNone(browser_walk.record_walk(self.path, browser_walk.parse("", 2), "abc1234"))
        self.assertFalse(self.path.exists())

    def test_a_branch_commit_does_not_count_until_it_is_on_main(self):
        browser_walk.record_walk(self.path, browser_walk.parse(GREEN, 0), "abc1234")
        self.assertEqual(board.last_walks(self.path, on_main=lambda _commit: False), ({}, 0))

    def test_a_torn_last_line_is_closed_first(self):
        self.path.parent.mkdir()
        self.path.write_text('{"step": "build"')
        browser_walk.record_walk(self.path, browser_walk.parse(GREEN, 0), "abc1234")
        last, unreadable = board.last_walks(self.path, on_main=lambda _commit: True)
        self.assertEqual((len(last), unreadable), (3, 1))

    def test_a_folder_that_cannot_be_written_gives_a_reason_and_does_not_raise(self):
        blocker = self.folder / "file"
        blocker.write_text("x")
        self.assertTrue(browser_walk.record_walk(blocker / "walks.jsonl", browser_walk.parse(GREEN, 0), "abc1234"))

    def test_the_po_records_a_phase_with_no_commit_and_it_always_counts(self):
        browser_walk.record_by_hand(self.path, "idea", "passed", "the PO", "walked in Claude Code")
        last, _ = board.last_walks(self.path, on_main=lambda _commit: self.fail("a line with no commit is never asked"))
        self.assertEqual((last["idea"]["by"], last["idea"]["result"]), ("the PO", "passed"))


class SignalsTest(unittest.TestCase):
    def test_sigterm_ends_the_walk_by_system_exit_and_the_old_handler_comes_back(self):
        before = signal.getsignal(signal.SIGTERM)
        with browser_walk.exits_on_signals():
            self.assertIsNot(signal.getsignal(signal.SIGTERM), before)
            self.assertIsNot(signal.getsignal(signal.SIGHUP), signal.SIG_DFL)
            with self.assertRaises(SystemExit):
                signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
        self.assertIs(signal.getsignal(signal.SIGTERM), before)


class StopServerTest(unittest.TestCase):
    def test_a_server_that_ignores_sigterm_is_killed_after_the_patience(self):
        ready = "import signal, sys, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('up', flush=True); time.sleep(5)"
        server = subprocess.Popen([sys.executable, "-c", ready], stdout=subprocess.PIPE, text=True, start_new_session=True)
        self.addCleanup(server.stdout.close)
        server.stdout.readline()  # the handler is set before it prints
        browser_walk.stop_server(server, patience=0.5)
        self.assertEqual(server.returncode, -signal.SIGKILL)


class TheWalkCatchesAFaultTest(unittest.TestCase):
    @slow("starts the MCP server and a WebKit through bun on a scratch store, 38 s on 2026-12-10")
    def test_a_renamed_pin_name_fails_the_firmware_step_with_the_pages_words(self):
        refused = browser_walk.refusal(ROOT)
        if refused:
            self.skipTest(tool_missing("the walk's tools", "python3 tools/browser_walk.py"))  # check_commit's refusal stops --full without bun, the venv or the file, so this skip is no pass
        firmware = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, firmware, True)
        shutil.copytree(ROOT / browser_walk.FIRMWARE, firmware, dirs_exist_ok=True)
        light = firmware / "light.py"
        light.write_text(light.read_text().replace("STATUS_LED", "STATUS_LEDX"))
        walked = browser_walk.walk(ROOT, firmware=firmware)  # an absolute path wins over the tree's
        self.assertEqual(walked.result, "failed", walked.why)
        self.assertEqual(walked.phases["firmware"][0], "failed")


if __name__ == "__main__":
    unittest.main()
