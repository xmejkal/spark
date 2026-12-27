"""P380 (#487): what look, deploy, grant --check, live and reach print today stays what they print, so no move breaks it."""

import hashlib
import json
import os
import re
import shlex
import shutil
import site
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_littlefs, needs_rich, needs_tool  # noqa: E402

import golden_bench  # noqa: E402
from spark.records import board_records  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from micropython_fakes import fake_interpreter  # noqa: E402
from spark.bench import board_codes  # noqa: E402
from platform_base.core import codes  # noqa: E402

#: An SGR code, the only escape code the coloured text view may add (P478).
SGR = re.compile(r"\x1b\[[0-9;]*m")


@needs_littlefs
class BenchGoldenTest(unittest.TestCase):
    """Each Case of golden_bench.CASES is one test, named after its golden, run in one project built for the class."""

    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        cls.project = golden_bench.build_project(cls.folder)
        look_ok = next(case for case in golden_bench.CASES if case.golden == "look-ok.json")
        code, out, _ = golden_bench.run_script(look_ok, cls.project, Path(tempfile.mkdtemp(dir=cls.folder)))
        cls.token = (json.loads(out)["data"] or {}).get("token") if code == 0 else None
        assert cls.token, "look-ok gave no token, so no deploy Case can run: %s" % out

    def run_case(self, case):
        store = Path(tempfile.mkdtemp(dir=self.folder))  # each Case its own store, so that no grant leaks
        code, out, err = golden_bench.run_script(case, self.project, store, self.token)
        self.assertEqual(code, case.exit_code, out + err)
        places = golden_bench.replacements_of(self.project, store)
        reasons = [golden_bench.check_golden(case, golden_bench.scrub(out, places))]
        if case.stderr_golden:  # both are checked before one assert, so that one accept run writes both goldens
            reasons.append(golden_bench.check_golden(case, golden_bench.scrub(err, places), case.stderr_golden))
        self.assertEqual([why for why in reasons if why], [])

    def test_no_golden_holds_a_path_of_this_machine(self):
        for golden in sorted(golden_bench.GOLDEN_DIR.iterdir()):
            text = golden.read_text()
            for path in (str(Path.home()), "/Users/", tempfile.gettempdir(), str(golden_bench.ROOT)):
                self.assertNotIn(path, text, golden.name)

    def test_every_golden_has_its_case(self):
        written = {golden.name for golden in golden_bench.GOLDEN_DIR.iterdir()}
        self.assertEqual(written, {name for case in golden_bench.CASES for name in (case.golden, case.stderr_golden) if name})

    def test_every_item_in_every_golden_has_a_listed_code(self):
        # P433: look.py and deploy.py write a code in each problem and each unchecked item (look-ok and the dry run have none)
        items = [(golden.name, item) for pattern in ("look-*.json", "deploy-*.json")
                 for golden in sorted(golden_bench.GOLDEN_DIR.glob(pattern))
                 for key in ("problems", "unchecked") for item in json.loads(golden.read_text())[key]]
        self.assertTrue(items, "no golden holds an item, so the test would pass for nothing")
        self.assertEqual([name for name, item in items if item.get("code") not in {**board_codes.CODES, **codes.CODES}], [])

    @needs_rich
    def test_force_color_paints_the_headings_and_the_status_line_and_never_the_json(self):
        # P478: a pipe with FORCE_COLOR=1 gets the text view with SGR codes; --json keeps its bytes on stdout and stderr
        env = golden_bench.child_env(Path(tempfile.mkdtemp(dir=self.folder)), "s3-flash-id-16mb.txt", "mpremote-devs-one.txt")
        said = {}
        for colour in ({"FORCE_COLOR": "1"}, {}):
            for argv in (("--dry-run",), ("--dry-run", "--json")):
                done = golden_bench.run_child("deploy.py", ["--project", str(self.project), *argv], self.project, dict(env, **colour))
                said[bool(colour), argv] = (done.returncode, done.stdout, done.stderr)
        coloured, plain = said[True, ("--dry-run",)][1], said[False, ("--dry-run",)][1]
        self.assertIn("\x1b[1m[1/5] plan", coloured)
        self.assertRegex(coloured.splitlines()[-1], "^\x1b\\[[0-9;]*m✓")
        self.assertEqual(SGR.sub("", coloured), plain)
        self.assertNotRegex(plain, SGR)
        self.assertEqual(said[True, ("--dry-run", "--json")], said[False, ("--dry-run", "--json")])

    def test_the_token_ends_in_the_image_hash(self):
        # The goldens print the image half as <image>, so this pins it: the first 4 hex of the image's sha256.
        image = next(self.project.glob("sim/*.bin"))
        self.assertTrue(self.token.endswith("-" + hashlib.sha256(image.read_bytes()).hexdigest()[:4]), self.token)


@needs_littlefs
class ThePrintedDeployLineTest(unittest.TestCase):
    """P463: with no simulation, the line deploy.py prints, run in a new shell with no SPARK_HOME, reaches the same
    gate. The store's MicroPython build is all it needs, and only the line's own SPARK_HOME gives it."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.project = golden_bench.build_project(self.folder)
        self.store = self.folder / "the store"
        (self.store / "downloads").mkdir(parents=True)
        lists = tool_finder.merged(self.project)["tools"]
        build = board_records.get(self.project, "micropython_port", golden_bench.BOARD_ID)
        entry = next(entry for entry in lists.values() if entry.get("micropython_port") == build)
        (self.store / "downloads" / entry["file"]).write_bytes(fake_interpreter())
        for image in self.project.glob("sim/*.bin"):
            image.unlink()
        golden_bench.plant_known_board(self.store, self.project, "mpremote-devs-one.txt")  # P865: the look reads it with no question

    def child(self, script, *argv, env=None):
        env = env or golden_bench.child_env(self.store, "s3-flash-id-16mb.txt", "mpremote-devs-one.txt")
        return golden_bench.run_child(script, argv, self.project, env)

    def printed_line(self):
        self.assertEqual(self.child("flash_image.py", "--project", str(self.project), "--files", "firmware", "-o",
                                    "sim/flash-with-firmware.bin").returncode, 0)
        looked = self.child("look.py", "--project", str(self.project), "--no-simulation", "--json")
        token = json.loads(looked.stdout)["data"]["token"]
        self.assertTrue(token, looked.stdout)
        deployed = self.child("deploy.py", "--project", str(self.project), "--no-simulation", "--json", "--token", token)
        self.assertEqual(deployed.returncode, 2, deployed.stdout)
        return json.loads(deployed.stdout)["data"]["run_in_terminal"]

    def prefix(self):
        return "SPARK_HOME=%s " % shlex.quote(str(self.store.resolve()))

    def run_in_a_new_shell(self, line):
        """(exit code, stderr) of `line` in sh with no SPARK_HOME and an empty home, as a person's new terminal window has."""
        env = golden_bench.child_env(self.store, "s3-flash-id-16mb.txt", "mpremote-devs-one.txt")
        del env["SPARK_HOME"]
        env.pop("XDG_DATA_HOME", None)  # it would name the person's own store
        env["HOME"] = tempfile.mkdtemp(dir=self.folder)
        env["PYTHONUSERBASE"] = site.getuserbase()  # pip --user packages live under the real home, which this shell has not
        env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env.get("PATH", "")])
        done = subprocess.run(["sh", "-c", line], cwd=self.folder, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=golden_bench.RUN_TIMEOUT_S)
        return done.returncode, done.stderr

    def test_the_line_starts_with_the_store_and_reaches_the_gate_in_a_new_shell(self):
        line = self.printed_line()
        self.assertTrue(line.startswith(self.prefix()), line)
        code, said = self.run_in_a_new_shell(line)
        self.assertEqual(code, 2, said)
        self.assertIn("no terminal to ask you in", said)

    def test_the_same_line_without_its_store_stops_at_the_missing_build(self):
        line = self.printed_line()
        code, said = self.run_in_a_new_shell(line[len(self.prefix()):])
        self.assertEqual(code, 2, said)
        self.assertIn("not installed", said)
        self.assertNotIn("no terminal to ask you in", said)


    def no_token_reason(self):
        """Why `look.py --no-simulation` gives no token now: its `no_token_reason` sentence."""
        looked = self.child("look.py", "--project", str(self.project), "--no-simulation", "--json")
        reason = json.loads(looked.stdout)["data"]["no_token_reason"]
        self.assertTrue(reason, looked.stdout)
        return reason

    def assertTokenAfter(self, line):
        """`line` runs in a new shell and succeeds, and the look then gives a token."""
        code, said = self.run_in_a_new_shell(line)
        self.assertEqual(code, 0, said)
        looked = self.child("look.py", "--project", str(self.project), "--no-simulation", "--json")
        self.assertTrue(json.loads(looked.stdout)["data"]["token"], looked.stdout)

    def test_the_build_line_of_the_no_image_sentence_runs_in_a_new_shell_and_the_look_gives_a_token(self):
        # P463: the sentence names the whole-path command, led by the store, so it works from any folder
        line = self.no_token_reason().split("build it with this line:\n  ", 1)[1].split("\nthen run look.py --no-simulation", 1)[0]
        self.assertTrue(line.startswith(self.prefix()), line)
        self.assertTokenAfter(line)

    @needs_tool(shutil.which("curl"), "curl", "brew install curl")
    def test_the_lines_for_your_own_build_run_in_a_new_shell_and_the_look_then_gives_a_token(self):
        own = self.folder / "my-micropython.bin"
        own.write_bytes(fake_interpreter(size=0xA000))
        self.assertEqual(self.child("flash_image.py", "--project", str(self.project), "--micropython", str(own), "--files",
                                    "firmware", "-o", "sim/flash-with-firmware.bin").returncode, 0)
        reason = self.no_token_reason()
        hint = reason.split("name it in this project's tools list: ", 1)[1]
        build = reason.split("build it with this line:\n  ", 1)[1].split("\nOr, ", 1)[0]  # P1293: the build line stands once, alone
        new, install, _again = (line.replace("<file>", own.name).replace("<url>", own.as_uri())
                                .replace("<sha256>", hashlib.sha256(own.read_bytes()).hexdigest()) for line in hint.split(", then "))
        for line in (new, install):
            self.assertTrue(line.startswith(self.prefix()), line)
            self.assertEqual(self.run_in_a_new_shell(line)[0], 0, line)
        self.assertTrue((self.store / "downloads" / own.name).is_file(), "the install did not land in the run's store")
        self.assertTokenAfter(build)


for _case in golden_bench.CASES:
    setattr(BenchGoldenTest, "test_" + _case.golden.replace("-", "_").replace(".", "_"),
            lambda self, case=_case: self.run_case(case))


class TheChildEnvironmentTest(unittest.TestCase):
    """P1032 (the review of #1549, refuter 3): a shell that sets FORCE_COLOR or NO_COLOR changes no golden."""

    def test_the_child_carries_no_colour_variable(self):
        with mock.patch.dict(os.environ, {"FORCE_COLOR": "1", "NO_COLOR": "1", "TERM": "xterm"}):
            env = golden_bench.child_env(Path("/nowhere/store"), "s3-flash-id-16mb.txt", "mpremote-devs-one.txt")
        self.assertEqual([name for name in ("FORCE_COLOR", "NO_COLOR") if name in env], [])
        self.assertEqual(env["TERM"], "xterm", "only the colour variables go")


if __name__ == "__main__":
    unittest.main()
