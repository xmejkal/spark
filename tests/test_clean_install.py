"""P1870: the clean-install walk (tools/clean_install.py): its clean env, its judges and its stop at the first failed step,
all with a fake `run`. Two slow tests run the walk itself in a child process, on this tree, with no network."""
# story: story-install-and-start

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from fakes import environ_without  # noqa: E402
from suite_runs import slow, tool_missing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import browser_walk  # noqa: E402
import clean_install  # noqa: E402
from platform_base.core.outcomes import COULD_NOT_RUN  # noqa: E402

USR_BIN = "/usr/bin/python3"
SETUP_LINE = "  9 to install: pdftotext wokwi-cli bun tscircuit node littlefs-python micropython-esp32s3 esptool mpremote\n"


def script_of(argv):
    """The spark script an argv runs ('' for the venv and the version asks)."""
    return next((Path(word).name for word in argv if word.endswith(".py")), "")


def done(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


def build_json(stages=None, build="could-not-run", detail="tscircuit needs bun: bun is not installed — /spark:setup installs it"):
    stages = stages or [{"name": name, "status": "ok", "detail": ""} for name in ("board", "schematic", "footprint")]
    return json.dumps({"check": "spine", "status": build, "stages": stages + [{"name": "build", "status": build, "detail": detail}]})


def where(network=False, files=()):
    folder = Path(tempfile.mkdtemp())
    for name in files:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text("x")
    return clean_install.Where(folder / "home", folder, network)


class TheCleanEnvTest(unittest.TestCase):
    def test_the_env_holds_home_path_lang_and_tmpdir_and_nothing_of_the_callers(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": "/x", "XDG_DATA_HOME": "/y", "PYTHONPATH": "/z", "LANG": "cs_CZ.UTF-8", "SHELL": "/bin/zsh"}):
            env = clean_install.clean_env(Path("/h"), "/usr/bin:/bin")
        self.assertEqual(env, {"HOME": "/h", "PATH": "/usr/bin:/bin", "LANG": "cs_CZ.UTF-8", "TMPDIR": "/h/tmp"})

    def test_a_caller_with_no_lang_gives_no_lang(self):
        with environ_without("LANG", SPARK_HOME="/x"):
            env = clean_install.clean_env(Path("/h"), "/usr/bin")
        self.assertNotIn("LANG", env)
        self.assertEqual(sorted(env), ["HOME", "PATH", "TMPDIR"])


class TheJudgesTest(unittest.TestCase):
    def test_the_default_judge_passes_exit_0_and_fails_exit_1_and_a_traceback(self):
        self.assertEqual(clean_install.judge_exit(done(0, "fine"), where()), "")
        self.assertIn("exit 1", clean_install.judge_exit(done(1, "x"), where()))
        self.assertIn("Traceback", clean_install.judge_exit(done(0, "", "Traceback (most recent call last):"), where()))

    def test_setup_passes_exit_0_and_exit_2_with_a_to_install_last_line(self):
        self.assertEqual(clean_install.judge_setup(done(0, "all here\n"), where()), "")
        self.assertEqual(clean_install.judge_setup(done(2, "x\n\n" + SETUP_LINE), where()), "")

    def test_setup_fails_exit_1_exit_2_without_the_line_and_a_traceback(self):
        self.assertNotEqual(clean_install.judge_setup(done(1, SETUP_LINE), where()), "")
        self.assertNotEqual(clean_install.judge_setup(done(2, "nothing said\n"), where()), "")
        self.assertNotEqual(clean_install.judge_setup(done(2, SETUP_LINE, "Traceback (most recent call last):"), where()), "")

    def test_offline_the_build_passes_three_ok_stages_and_a_could_not_run_naming_setup(self):
        here = where(files=["firmware/pins.py"])
        self.assertEqual(clean_install.judge_build(done(2, build_json()), here), "")

    def test_offline_the_build_fails_a_stage_before_it_that_is_not_ok(self):
        here = where(files=["firmware/pins.py"])
        stages = [{"name": "board", "status": "ok", "detail": ""}, {"name": "schematic", "status": "problems", "detail": "x"},
                  {"name": "footprint", "status": "ok", "detail": ""}]
        self.assertIn("schematic", clean_install.judge_build(done(2, build_json(stages)), here))

    def test_offline_the_build_fails_a_could_not_run_without_the_setup_command(self):
        here = where(files=["firmware/pins.py"])
        self.assertNotEqual(clean_install.judge_build(done(2, build_json(detail="no reason given")), here), "")

    def test_the_build_fails_a_missing_pins_file(self):
        self.assertIn("pins.py", clean_install.judge_build(done(2, build_json()), where()))

    def test_with_the_network_the_build_must_be_ok_and_must_write_the_breadboard_sheet(self):
        ok = build_json(build="ok", detail="")
        here = where(network=True, files=["firmware/pins.py"])
        self.assertNotEqual(clean_install.judge_build(done(2, build_json()), here), "")
        stopped = where(network=True, files=["firmware/pins.py", "breadboard.md"])
        self.assertNotEqual(clean_install.judge_build(done(0, build_json()), stopped), "")  # a stop is no build
        self.assertIn("breadboard.md", clean_install.judge_build(done(0, ok), here))
        full = where(network=True, files=["firmware/pins.py", "breadboard.md"])
        self.assertEqual(clean_install.judge_build(done(0, ok), full), "")

    def test_an_offline_build_that_is_ok_is_not_a_clean_install_stop(self):
        here = where(files=["firmware/pins.py", "breadboard.md"])
        self.assertNotEqual(clean_install.judge_build(done(0, build_json(build="ok", detail="")), here), "")

    def test_a_build_that_prints_no_json_fails(self):
        self.assertNotEqual(clean_install.judge_build(done(2, "not json"), where(files=["firmware/pins.py"])), "")


class FakeRun:
    """Answers each step the way a stranger's machine does, and keeps every argv, env and timeout it saw."""

    def __init__(self, fail_at=None):
        self.seen, self.fail_at = [], fail_at

    def __call__(self, argv, **kwargs):
        self.seen.append((list(argv), kwargs))
        script = script_of(argv)
        if "venv" in argv:
            Path(argv[-1], "bin").mkdir(parents=True, exist_ok=True)
            return done(0)
        if "-V" in argv:
            return done(0, "Python 3.9.6\n")
        if script == self.fail_at:
            return done(1, "stopped here, next: %s\n" % kwargs["cwd"])  # a child's words hold the scratch path
        project = Path(kwargs["cwd"])
        if script == "tools.py":
            return done(2, SETUP_LINE)
        if script == "init_project.py":
            store = Path(kwargs["env"]["HOME"]) / ".local" / "share" / "spark"
            store.mkdir(parents=True, exist_ok=True)
            (store / "projects.json").write_text("[]")
        if script == "parts.py" and "--requirements" in argv:
            (project / "requirements.json").write_text(json.dumps(browser_walk.REQUIREMENTS))
        if script == "check_spine.py":
            (project / "firmware").mkdir(exist_ok=True)
            (project / "firmware" / "pins.py").write_text("x")
            return done(2, build_json())
        return done(0, "next: %s\n" % project)


def walk_with(fake, **given):
    tree = Path(tempfile.mkdtemp())
    python = given.pop("python", USR_BIN)
    return clean_install.walk(tree, python, given.pop("path", "/usr/bin:/bin"), run=fake, **given)


class TheWalkTest(unittest.TestCase):
    def test_a_walk_where_every_step_met_its_expectation_passed(self):
        fake = FakeRun()
        result, lines, why, seconds = walk_with(fake)
        self.assertEqual((result, len(lines)), (browser_walk.PASSED, len(clean_install.STEPS)), (lines, why))
        self.assertIn("/spark:setup", why)

    def test_it_stops_at_the_first_failed_step_names_it_and_runs_nothing_after_it(self):
        fake = FakeRun(fail_at="parts.py")
        result, lines, why, seconds = walk_with(fake)
        self.assertEqual(result, browser_walk.FAILED)
        self.assertIn("needs", why)
        self.assertTrue(lines[-1].startswith("FAIL"))
        scripts = [script_of(argv) for argv, _ in fake.seen]
        self.assertNotIn("check_spine.py", scripts)

    def test_every_step_runs_with_the_walks_own_python_the_clean_env_and_a_timeout(self):
        fake = FakeRun()
        walk_with(fake)
        steps = [(argv, kwargs) for argv, kwargs in fake.seen if script_of(argv)]
        self.assertEqual(len(steps), len(clean_install.STEPS))
        for argv, kwargs in steps:
            self.assertTrue(argv[0].startswith(kwargs["env"]["HOME"]), argv[0])
            self.assertEqual(sorted(kwargs["env"]), ["HOME", "LANG", "PATH", "TMPDIR"] if "LANG" in kwargs["env"] else ["HOME", "PATH", "TMPDIR"])
            self.assertEqual(kwargs["timeout"], clean_install.OFFLINE_TIMEOUT)

    def test_no_line_and_no_reason_holds_a_scratch_folder(self):
        fake = FakeRun()
        result, lines, why, seconds = walk_with(fake)
        home = fake.seen[0][1]["env"]["HOME"]
        self.assertNotIn(home, "\n".join(lines) + why)
        fake = FakeRun(fail_at="parts.py")
        result, lines, why, seconds = walk_with(fake)
        self.assertIn("<project>", why)  # the child named its folder, and the walk wrote it as <project>
        for folder in (fake.seen[0][1]["env"]["HOME"], fake.seen[0][1]["cwd"]):
            self.assertNotIn(str(folder), "\n".join(lines) + why)

    def test_the_scratch_folders_are_gone_at_the_end(self):
        fake = FakeRun()
        walk_with(fake)
        self.assertFalse(Path(fake.seen[0][1]["env"]["HOME"]).exists())
        self.assertFalse(Path(fake.seen[0][1]["cwd"]).exists())

    def test_a_timeout_is_a_failure_that_names_the_step_and_still_removes_the_folders(self):
        fake = FakeRun()

        def slow_run(argv, **kwargs):
            if script_of(argv) == "parts.py":
                raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
            return fake(argv, **kwargs)
        result, lines, why, seconds = walk_with(slow_run)
        self.assertEqual(result, browser_walk.FAILED)
        self.assertIn("timed out", why)
        self.assertFalse(Path(fake.seen[0][1]["env"]["HOME"]).exists())

    def test_a_python_that_is_no_file_could_not_run(self):
        fake = FakeRun()
        result, lines, why, seconds = walk_with(fake, python="/no/such/python")
        self.assertEqual(result, COULD_NOT_RUN)
        self.assertEqual(fake.seen, [])

    def test_an_offline_walk_whose_path_holds_the_board_engine_could_not_run(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "tsci").write_text("#!/bin/sh\n")
        (folder / "tsci").chmod(0o755)
        fake = FakeRun()
        result, lines, why, seconds = walk_with(fake, path="%s:/usr/bin:/bin" % folder)
        self.assertEqual(result, COULD_NOT_RUN)
        self.assertIn("board engine", why)
        self.assertEqual(fake.seen, [])

    def test_a_network_walk_with_no_npm_or_bun_on_the_path_could_not_run(self):
        fake = FakeRun()
        result, lines, why, seconds = walk_with(fake, network=True, path=tempfile.mkdtemp())  # a PATH of an empty folder
        self.assertEqual(result, COULD_NOT_RUN)
        self.assertEqual(fake.seen, [])


class TheWalkSaysWhyTest(unittest.TestCase):
    def test_a_step_that_fails_on_stderr_alone_gives_its_last_stderr_line_as_the_reason(self):
        fake = FakeRun()

        def stderr_run(argv, **kwargs):
            return done(1, "", "spark: no such folder\n") if script_of(argv) == "parts.py" else fake(argv, **kwargs)
        result, lines, why, seconds = walk_with(stderr_run)
        self.assertEqual(result, browser_walk.FAILED)
        self.assertIn("no such folder", why)

    def test_a_venv_that_times_out_is_could_not_run_and_removes_the_folders(self):
        fake = FakeRun()

        def slow_venv(argv, **kwargs):
            if "venv" in argv:
                raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
            return fake(argv, **kwargs)
        result, lines, why, seconds = walk_with(slow_venv)
        self.assertEqual(result, "could-not-run")
        self.assertIn("timed out", why)

    def test_the_help_prints_its_first_line_once_and_says_network_needs_npm_and_bun(self):
        said = subprocess.run([sys.executable, str(ROOT / "tools" / "clean_install.py"), "--help"], capture_output=True, text=True).stdout
        self.assertEqual(said.count("a stranger's first steps, run from an empty home"), 1, said)
        self.assertIn("needs npm and bun on --path", said)


class TheWalkInAChildTest(unittest.TestCase):
    def walk(self, *extra):
        done_ = subprocess.run([sys.executable, str(ROOT / "tools" / "clean_install.py"), "--tree", str(ROOT), *extra],
                               capture_output=True, text=True, timeout=300)
        return done_, done_.stdout.strip().splitlines()

    def assert_walk_passed(self, done_, lines):
        self.assertEqual(done_.returncode, 0, done_.stdout + done_.stderr)
        self.assertTrue(lines[-1].startswith("clean install: "), lines[-1])
        self.assertIn("/spark:setup", lines[-1])
        self.assertNotIn(str(ROOT), done_.stdout)
        self.assertNotIn(tempfile.gettempdir(), done_.stdout)

    @slow("runs the stranger's eight steps from an empty home, 2.7 s on 2026-12-12")
    def test_the_walk_passes_on_this_tree_and_its_last_line_says_where_the_build_stopped(self):
        self.assert_walk_passed(*self.walk())

    @slow("the same walk with /usr/bin/python3, the README's oldest Python, 3.7 s on 2026-12-12")
    def test_the_walk_passes_with_the_systems_python_3_9(self):
        found = subprocess.run([USR_BIN, "-c", "import sys; print(sys.version_info[:2] == (3, 9))"], capture_output=True, text=True)
        if found.stdout.strip() != "True":
            self.skipTest(tool_missing("Python 3.9 as /usr/bin/python3", "xcode-select --install"))  # the README's oldest Python was NOT walked
        self.assert_walk_passed(*self.walk("--python", USR_BIN))


if __name__ == "__main__":
    unittest.main()
