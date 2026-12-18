"""P442 (#587, W3-3): the core contract, with a toy Operation and no spark area imported: the result, the error, the codes."""

import ast
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.records import deploy_record_store, tool_finder  # noqa: E402
from fakes import FakeDeployRecordStore, FakeOutsideWorld, FakeReporter, FakeToolFinder  # noqa: E402
from spark.core import outcomes, renderers  # noqa: E402
from spark.core.cli import (HelpText, run_cli)
from spark.core.renderers import copy_line, step_command  # noqa: E402
from spark.core.errors import SparkError  # noqa: E402
from spark.core.events import Event  # noqa: E402
from spark.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation  # noqa: E402
from spark.core.privacy import Privacy  # noqa: E402
from spark.core.result import Finding, NextStep, OperationResult  # noqa: E402

PROBLEM = Finding(outcomes.PROBLEMS, "flash", "flash_differs", "the flash differs", "accept it")
UNCHECKED = Finding(outcomes.COULD_NOT_RUN, None, "field_unknown", "flash unknown", "unknown is not a pass")
#: P853: the modules that rebuild a value with `type(value)(...)`, each with why the value is no str that may hold a Code.
TYPE_REBUILDS = {"scripts/spark/records/tool_finder.py": "rebuilds a ToolError with its own class, an exception, never a str"}


def rebuilds_with_its_type(call):
    """P853, P935: `call` makes a value again with the type of another, `type(x)(...)` or `x.__class__(...)`."""
    by_type = isinstance(call.func, ast.Call) and getattr(call.func.func, "id", None) == "type"
    return by_type or isinstance(call.func, ast.Attribute) and call.func.attr == "__class__"


STEP = NextStep("deploy", ["--project", "p", "--token", "t"], "erases the flash", ["deletes", "writes"], True)


class CodeTest(unittest.TestCase):
    """P853: a Code is its word as a key, in a comparison and in JSON, and it keeps its meaning and its fix."""

    def test_no_module_rebuilds_a_value_with_its_own_type_but_the_listed_ones(self):
        # P853: privacy.Replacer did, and a Refusal raised TypeError; a str that may hold a Code is never rebuilt so
        rebuilt = {path.relative_to(ROOT).as_posix() for path in (ROOT / "scripts" / "spark").rglob("*.py")
                   for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.Call) and rebuilds_with_its_type(node)}
        self.assertEqual(sorted(rebuilt), sorted(TYPE_REBUILDS))

    def test_the_rebuild_scan_sees_type_of_a_value_and_its_class_attribute(self):
        # P935: P853's review, row 9
        calls = [node for node in ast.walk(ast.parse("type(x)(y)\nx.__class__(y)\ntype(x)\nx.copy(y)")) if isinstance(node, ast.Call)]
        self.assertEqual([ast.unparse(node) for node in calls if rebuilds_with_its_type(node)], ["type(x)(y)", "x.__class__(y)"])


class Toy(Operation):
    """Operation: the toy of these tests. `--what` picks the path: ok, problems, unchecked, error, run (a program), crash."""

    name = "toy"
    arguments = (COMMON_ARGUMENTS["project"], Argument(("--what",), "what", str, "the path", "ok"),
                 Argument(("--left",), "left", bool, "one side", group="side"), Argument(("--right",), "right", bool, "the other", group="side"),
                 COMMON_ARGUMENTS["json"])
    effects = (READS,)

    def run(self, project, what, left, right, *, outside):
        if what == "error":
            raise SparkError("no %s in %s", "tool", project, code="tool_missing", fix="install it")
        if what == "crash":
            raise RuntimeError("boom at /opt/someone/project")
        if what == "run":
            outside.run(["ls"])
        findings = {"ok": [], "problems": [PROBLEM], "unchecked": [UNCHECKED]}[what]
        return OperationResult({"what": what, "tool": outside.find_tool("flasher").name}, findings, [STEP] if what == "ok" else [],
                               ["  what   %s" % what, "  left   %s" % left], ["an aside"] if what == "problems" else [])


TOOL = tool_finder.Tool("esptool", "flasher", {}, ["esptool"])
TEXT = HelpText("toy.py", "The toy.", "Exit codes: 0, 1, 2.")


def cli(*argv, outside=None):
    """(exit code, stdout, stderr) of the toy run as a CLI with a FakeOutsideWorld, so no builder runs."""
    import contextlib
    import io
    out, err = io.StringIO(), io.StringIO()
    outside = outside or FakeOutsideWorld(find_tool={"flasher": TOOL}.get)
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = run_cli(TEXT, Toy(), list(argv), outside_builder=None, outside=outside)
    return code, out.getvalue(), err.getvalue()


class FakeOutsideWorldTest(unittest.TestCase):
    def test_it_keeps_each_command_and_refuses_what_the_test_gave_it_no_answer_for(self):
        world = FakeOutsideWorld(run=lambda command, **options: (command, options))
        self.assertEqual(world.run(["ls"], check=True), (["ls"], {"check": True}))
        self.assertEqual(world.ran, [["ls"]])
        with self.assertRaises(AssertionError):
            world.find_tool("flasher")
        with self.assertRaises(AssertionError):
            FakeOutsideWorld().run(["ls"])

    def test_it_reports_to_its_own_fake_reporter_or_the_one_given(self):
        world = FakeOutsideWorld()
        world.report(Event.begin("toy"))
        self.assertEqual(world.reporter.events, [Event.begin("toy")])
        given = FakeReporter()
        self.assertIs(FakeOutsideWorld(reporter=given).reporter, given)


class FakeToolFinderTest(unittest.TestCase):
    TOOL = tool_finder.Tool("esptool", "flasher", {}, ["/opt/esptool"])

    def test_it_answers_from_its_dict_and_keeps_each_name_and_project_asked(self):
        finder = FakeToolFinder({"flasher": self.TOOL})
        self.assertIs(finder.find("flasher", "a-project"), self.TOOL)
        self.assertIs(finder.find("flasher"), self.TOOL)
        self.assertEqual(finder.asked, [("flasher", "a-project"), ("flasher", None)])

    def test_an_entry_that_is_an_exception_is_raised(self):
        with self.assertRaises(KeyError):
            FakeToolFinder({"flasher": KeyError("the test's own")}).find("flasher")

    def test_a_name_it_lacks_is_a_missing_tool_in_its_own_words_or_the_fall_back_s_answer(self):
        with self.assertRaises(tool_finder.ToolMissingError) as missing:
            FakeToolFinder({}).find("littlefs", "p")
        self.assertEqual((str(missing.exception), missing.exception.code),
                         ("littlefs is not installed — the test gave no entry for it", tool_finder.records_codes.TOOL_MISSING))
        finder = FakeToolFinder({}, fall_back=lambda name, project: (name, project))
        self.assertEqual(finder.find("littlefs", "p"), ("littlefs", "p"))


class FakeDeployRecordStoreTest(unittest.TestCase):
    def test_its_read_keeps_each_mac_asked_and_gives_the_last_deploy_given_or_none_recorded(self):
        # P458: the store the look reads comes through LookAtBoard(records=)
        records = FakeDeployRecordStore()
        self.assertEqual((records.read_last_deploy("aa:bb").state, records.asked), (outcomes.NONE_RECORDED, ["aa:bb"]))
        last = deploy_record_store.LastDeploy(outcomes.RECORDED, "p", "ready", "2026-10-17T09:00:00+02:00")
        records = FakeDeployRecordStore(path=Path("kept.json"), last=last)
        self.assertIs(records.read_last_deploy(None), last)
        self.assertEqual(records.asked, [None])


class ReporterContract:
    """P507: what every Reporter owes: it takes a LINE, a BEGIN and a kind it does not know, and raises on none."""

    def reporter(self):
        raise NotImplementedError

    def test_it_takes_each_kind_and_an_unknown_one(self):
        reporter = self.reporter()
        for event in (Event.line("toy", "said"), Event.begin("toy"), Event("other", "toy", None)):
            self.assertIsNone(reporter.report(event))


class FakeReporterTest(ReporterContract, unittest.TestCase):
    def reporter(self):
        return FakeReporter()

    def test_it_keeps_each_event(self):
        reporter = FakeReporter()
        reporter.report(Event.begin("toy"))
        self.assertEqual(reporter.events, [Event("begin", "toy", None)])


class Writing(Operation):
    """Operation: a run that writes to a project (P1035): its written project is `project`, it gives one own step `own`
    and the line `  done`, and `--found` adds one Finding of that kind (problems, unchecked)."""

    name = "writing"
    arguments = (COMMON_ARGUMENTS["project"], Argument(("--found",), "found", str, "the Finding it adds"), COMMON_ARGUMENTS["json"])
    effects = (READS, WRITES)

    def written_project(self, values):
        return Path(values["project"])

    def run(self, project, found=None, *, outside):
        return OperationResult({"project": str(project)}, {None: [], "problems": [PROBLEM], "unchecked": [UNCHECKED]}[found],
                               [NextStep("own", ["--own"], "its own step")], ["  done"])


class TheCopyLineTest(unittest.TestCase):
    """P1286 step 2: one builder, two forms. `step_command(step)` keeps its bytes; with `homes` a word equal to or under the
    person's home folder starts with `"$HOME"`; `copy_line` is the line a page offers, or None. The home folder is a resolved
    temp folder with a space in its name, never the person's, and the scripts a folder of stubs under it."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "h o"
        self.scripts = self.home / "spark" / "scripts"
        self.scripts.mkdir(parents=True)
        (self.scripts / "look.py").write_text("")
        self.project = self.home / "my lamp"
        self.project.mkdir()

    def look(self, *argv, project=None, env=None):
        return NextStep("look", ["--project", str(project or self.project), *argv], "why", None, False, True, env)

    def privacy(self, project=None, secrets=()):
        return Privacy.of(project or self.project, self.tmp / "store", self.home, secrets)

    def line(self, step, home=None, privacy=None):
        return copy_line(step, home or self.home, privacy or self.privacy(), self.scripts)

    def test_a_step_of_an_op_with_a_verb_writes_the_verb_after_its_script(self):
        # P1237 L3: edit-layout is `layout.py edit`; the verb is the CLI's fact, beside OP_SCRIPTS, never in argv
        step = NextStep("edit-layout", ["--project", "/opt/someone/p", "--part", "TactileButton"], "keep it")
        self.assertTrue(step_command(step).endswith("/layout.py edit --project /opt/someone/p --part TactileButton"),
                        step_command(step))
        self.assertEqual(renderers.verb_of("show-layout"), [])

    def test_each_op_with_a_verb_has_its_script(self):
        self.assertEqual(sorted(set(renderers.OP_VERBS) - set(renderers.OP_SCRIPTS)), [])
        self.assertEqual(renderers.OP_SCRIPTS["edit-layout"], "layout.py")


if __name__ == "__main__":
    unittest.main()
