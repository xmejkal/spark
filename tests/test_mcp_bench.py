"""
P1661: init-project, flash-image, look and deploy over spark's MCP server. No MCP call writes a file outside the globs that an
Operation declares (`Operation.inside_project`), and no MCP call erases or writes a board without the person's yes typed in their
own terminal, now or earlier as a deploy grant. The board tests swap `subprocess.run` for a counter: each negative case asserts its
reason, and a positive control (a planted grant) shows that the counter sees the erase.

    python3 -m unittest tests.test_mcp_bench
"""

import getpass
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from fakes import patch_environ  # noqa: E402
from test_mcp_server import GOLDEN, ROOT, ScratchStore, calls, tree_of  # noqa: E402  (the server's paths and the scratch store)

import golden_bench  # noqa: E402
from spark import bench, operation_catalogue  # noqa: E402
from spark.bench import deploy_gate, known_board  # noqa: E402
from platform_base.core import outside  # noqa: E402
from platform_base.core.events import TerminalReporter  # noqa: E402
from platform_base.core.operation import ASKS, resolves_inside  # noqa: E402
from spark.records import store  # noqa: E402

WRITE_HINTS = {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False}


def swapped(case, owner, name, value):
    """Set `owner.name` to `value` until `case` ends (rule T2: a plain swap, as test_mcp_server's `refused` does, no mock.patch)."""
    case.addCleanup(setattr, owner, name, getattr(owner, name))
    setattr(owner, name, value)


class ScratchHome(ScratchStore):
    """A scratch store and a scratch HOME (P1661 fix pass): `~` and `Path.home()` name `self.home`, an empty folder in the scratch store,
    so no test value, regression or mutation can reach the person's own home (a mutation sweep once wrote `~/i.bin` there)."""

    def setUp(self):
        super().setUp()
        self.home = Path(self.store.name) / "home"
        self.home.mkdir()
        patch_environ(self, HOME=str(self.home))
        self.assertEqual(Path.home(), self.home)


def refusal_of(structured):
    """The code and the sentence of a refused call's one Finding."""
    found = structured["unchecked"][0]
    return found["code"], found["sentence"]


class TheProjectToolsOverMcpTest(ScratchHome):
    """init-project and flash-image are served whole, behind the client's ask, and flash-image writes only inside its project's
    globs (`files` anywhere in it, `output` a `sim/*.bin`), of a project that holds requirements.json."""

    def setUp(self):
        super().setUp()
        self.folder = Path(self.store.name) / "work"
        self.folder.mkdir()
        self.tools = {tool["name"]: tool for tool in calls.listed()}

    def test_both_are_listed_as_writes_for_the_model_with_their_required_paths(self):
        for op, required in (("init-project", ["project"]), ("flash-image", ["project", "files", "output"])):
            with self.subTest(op=op):
                self.assertEqual(self.tools[op]["annotations"], WRITE_HINTS)
                self.assertEqual(self.tools[op]["_meta"], {"ui": {"visibility": ["model"]}})
                self.assertEqual(self.tools[op]["inputSchema"]["required"], required)
                self.assertNotIn(op, calls.APP_WRITES)

    def test_a_relative_path_is_refused_and_nothing_is_written(self):
        project = self.folder / "p"
        shutil.copytree(GOLDEN, project)
        before = tree_of(self.folder)
        for op, given in (("init-project", {"answers": "a.json"}), ("init-project", {"circuit": "c.json"}),
                          ("flash-image", {"files": "firmware", "output": str(project / "sim" / "i.bin")}),
                          ("flash-image", {"files": str(project / "firmware"), "output": "sim/i.bin"})):
            with self.subTest(op=op, given=given):
                _, structured, is_error = calls.result_of(op, dict({"project": str(project)}, **given))
                self.assertTrue(is_error)
                code, sentence = refusal_of(structured)
                self.assertEqual(code, "bad_argument")
                self.assertIn("not an absolute path", sentence)
                self.assertEqual(tree_of(self.folder), before)

    def test_a_flash_image_outside_the_project_s_globs_is_refused_before_any_write(self):
        project = golden_bench.build_project(self.folder)
        before = tree_of(self.folder)
        for dest, value in (("output", str(self.folder / "i.bin")), ("output", str(project / "sim" / ".." / ".." / "i.bin")),
                            ("output", "~/i.bin"), ("output", str(project / "i.bin")), ("output", str(project / "sim" / "i.txt")),
                            ("output", str(project / "sim" / "deeper" / "i.bin")), ("output", str(project / ".zshrc")),
                            ("files", str(self.folder)), ("files", str(project / ".." )), ("files", str(self.home))):
            with self.subTest(dest=dest, value=value):
                given = {"project": str(project), "files": str(project / "firmware"), "output": str(project / "sim" / "i.bin"),
                         "micropython": str(project / "micropython.bin")}
                _, structured, is_error = calls.result_of("flash-image", dict(given, **{dest: value}))
                self.assertTrue(is_error)
                code, sentence = refusal_of(structured)
                self.assertEqual(code, "bad_argument")
                self.assertIn("`%s`" % dest, sentence)
                self.assertIn("not inside the project", sentence)
                self.assertEqual(tree_of(self.folder), before)
                self.assertEqual(list(self.home.iterdir()), [])  # `~/i.bin` names the scratch home, and nothing lands there

    def test_the_refuter_s_zshrc_write_is_refused(self):
        """The refuter's reproduction (plan check 1): a folder with no requirements.json as the project, its `.zshrc` as the output."""
        home = self.folder / "home"
        (home / "f").mkdir(parents=True)
        (home / "f" / "main.py").write_text("print('ready')\n")
        interpreter = self.folder / "fake.bin"
        interpreter.write_bytes(b"\xe9\x01\x02\x03" + bytes(60))
        for output in (home / ".zshrc", home / "sim" / "a.bin"):
            with self.subTest(output=output.name):
                _, structured, is_error = calls.result_of("flash-image", {"project": str(home), "files": str(home / "f"),
                                                                          "output": str(output), "micropython": str(interpreter)})
                self.assertTrue(is_error)
                code, sentence = refusal_of(structured)
                self.assertEqual(code, "bad_argument")
                self.assertIn("requirements.json", sentence)
                self.assertFalse((home / ".zshrc").exists())
                self.assertFalse((home / "sim").exists())

    def test_a_flash_image_onto_a_symbolic_link_loop_is_refused(self):
        project = golden_bench.build_project(self.folder)
        (project / "sim" / "x.bin").symlink_to(project / "sim" / "x.bin")
        _, structured, is_error = calls.result_of("flash-image", {"project": str(project), "files": str(project / "firmware"),
                                                                  "output": str(project / "sim" / "x.bin"), "micropython": str(project / "micropython.bin")})
        self.assertTrue(is_error)
        self.assertEqual(refusal_of(structured)[0], "bad_argument")
        self.assertIn("not inside the project", refusal_of(structured)[1])

    def test_flash_image_writes_the_image_inside_the_project(self):
        project = golden_bench.build_project(self.folder)
        output = project / "sim" / "mcp-image.bin"
        _, structured, is_error = calls.result_of("flash-image", {"project": str(project), "files": str(project / "firmware"),
                                                                  "output": str(output), "micropython": str(project / "micropython.bin")})
        self.assertFalse(is_error, structured.get("unchecked"))
        self.assertEqual(structured["status"], "ok")
        self.assertTrue(output.is_file())

    def test_a_dry_run_of_init_project_on_a_listed_copy_of_a_project_writes_nothing(self):
        project = self.folder / "p"
        shutil.copytree(GOLDEN, project)
        store.add_project(project)  # P1939: the server refuses init on a folder that is not listed
        before = tree_of(Path(self.store.name))  # the project and the store (its projects list) both
        _, structured, _ = calls.result_of("init-project", {"project": str(project), "dry_run": True})
        self.assertNotEqual(structured["status"], "could-not-run", structured.get("unchecked"))
        self.assertTrue(structured["data"]["dry_run"])
        self.assertEqual(tree_of(Path(self.store.name)), before)


class AChatStartsANewProjectTest(ScratchHome):
    """#3189: over MCP, init-project starts a project in a new folder (missing or empty, outside git) and keeps the goal. Any other
    folder that is not on the list stays refused (P1939), and its line for the terminal keeps the goal."""

    GOAL = "a small light that turns on by itself when it gets dark"

    def setUp(self):
        super().setUp()
        self.folder = Path(tempfile.mkdtemp()).resolve()  # outside the scratch store, which holds no project
        self.project = self.folder / "night light"

    def init(self, **given):
        _, structured, is_error = calls.result_of("init-project", dict({"project": str(self.project), "goal": self.GOAL}, **given))
        return structured, is_error

    def assert_refused_and_unlisted(self, **given):
        before = tree_of(self.folder)
        structured, is_error = self.init(**given)
        self.assertTrue(is_error)
        self.assertIn("'--goal=%s'" % self.GOAL, structured["unchecked"][0]["fix"])
        self.assertIsNone(store.find_listed_name(self.project))
        self.assertEqual(tree_of(self.folder), before)

    def test_a_missing_folder_is_made_listed_and_holds_the_goal(self):
        structured, is_error = self.init(new=True)
        self.assertFalse(is_error, structured.get("unchecked"))
        self.assertEqual(json.loads((self.project / ".spark" / "project.json").read_text())["goal"], self.GOAL)
        self.assertEqual(store.find_listed_name(self.project), "night light")

    def test_an_empty_folder_is_set_up_also_when_the_finder_has_shown_it(self):
        self.project.mkdir()
        (self.project / ".DS_Store").write_bytes(b"")
        structured, is_error = self.init()
        self.assertFalse(is_error, structured.get("unchecked"))
        self.assertEqual(store.find_listed_name(self.project), "night light")

    def test_a_dry_run_on_a_missing_folder_writes_nothing_and_its_next_step_keeps_the_goal(self):
        structured, is_error = self.init(new=True, dry_run=True)
        self.assertFalse(is_error, structured.get("unchecked"))
        self.assertIn(".spark/project.json", structured["data"]["would_write"])
        self.assertEqual(structured["next"][0]["argv"][-2:], ["--new", "--goal=" + self.GOAL])
        self.assertFalse(self.project.exists())
        self.assertIsNone(store.find_listed_name(self.project))

    def test_a_missing_folder_without_new_is_not_made_and_the_fix_names_new(self):
        self.assert_refused_and_unlisted()
        fix = self.init()[0]["unchecked"][0]["fix"]
        self.assertIn("--new '--goal=", fix)
        self.assertIn("`new` true makes it", fix)

    def test_a_folder_that_holds_a_file_stays_refused(self):
        self.project.mkdir()
        (self.project / "main.py").write_text("print('mine')\n")
        self.assert_refused_and_unlisted(new=True)

    def test_a_new_folder_inside_a_git_repository_stays_refused(self):
        for name in (".git", "HEAD"):  # a work tree, a bare repository
            with self.subTest(name=name):
                repository = self.folder / ("in a repository by %s" % name)
                repository.mkdir()
                (repository / name).write_text("")
                self.assert_refused_and_unlisted(new=True, project=str(repository / "new"))

    def test_a_link_to_a_folder_that_holds_a_file_and_a_missing_parent_stay_refused(self):
        (self.folder / "full").mkdir()
        (self.folder / "full" / "main.py").write_text("")
        self.project.symlink_to(self.folder / "full")
        self.assert_refused_and_unlisted(new=True)
        self.project.unlink()
        self.assert_refused_and_unlisted(new=True, project=str(self.folder / "no" / "such"))

    def test_a_link_to_an_empty_folder_inside_a_repository_stays_refused(self):
        (self.folder / "repository" / ".git").mkdir(parents=True)
        (self.folder / "repository" / "empty").mkdir()
        self.project.symlink_to(self.folder / "repository" / "empty")
        self.assert_refused_and_unlisted()

    def test_a_folder_in_spark_s_store_stays_refused(self):
        for folder in (store.home(), store.home() / "parts"):
            with self.subTest(folder=folder.name):
                self.assert_refused_and_unlisted(new=True, project=str(folder))
                self.assertIsNone(store.find_listed_name(folder))
                self.assertFalse((folder / "AGENTS.md").exists())

    def test_a_name_that_is_no_project_yet_is_told_how_to_start_one(self):
        structured, is_error = self.init(project="night light")
        self.assertTrue(is_error)
        self.assertIn("For a new project, call init-project with the absolute path", structured["unchecked"][0]["fix"])

    def test_a_run_that_would_ask_for_the_name_stays_refused(self):
        self.assert_refused_and_unlisted(new=True, ask_name=True)
        self.assert_refused_and_unlisted(new=True, replies=str(self.folder / "replies.json"))

    def test_every_other_operation_stays_refused_on_a_new_folder_and_names_the_way(self):
        self.project.mkdir()
        _, structured, is_error = calls.result_of("check-firmware", {"project": str(self.project)})
        self.assertTrue(is_error)
        self.assertIn("call init-project", structured["unchecked"][0]["fix"])


class TheInsideRuleTest(ScratchHome):
    """`resolves_inside(root, path, pattern)`: the core's one test of a path against a glob relative to a root."""

    def test_the_globs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve() / "p"
            (root / "sim").mkdir(parents=True)
            (root / "sim" / "out").symlink_to(Path(folder).resolve())
            for path, pattern, inside in (("sim/a.bin", "sim/*.bin", True), (str(root / "sim" / "a.bin"), "sim/*.bin", True),
                                          ("sim/a.txt", "sim/*.bin", False), ("a.bin", "sim/*.bin", False),
                                          ("sim/x/a.bin", "sim/*.bin", False), ("sim/a.bin/b", "sim/*.bin", False), ("sim/out/a.bin", "sim/*.bin", False),
                                          ("sim/out/a.bin", "**", False), ("firmware/x/y.py", "**", True), (".", "**", True),
                                          ("..", "**", False), ("~/a", "**", False), ("a\x00b", "**", False)):
                with self.subTest(path=path, pattern=pattern):
                    self.assertIs(resolves_inside(root, path, pattern), inside)

    def test_a_symbolic_link_loop_is_not_inside_and_raises_nothing(self):
        """The fix pass: resolving a loop raises RuntimeError (Python before 3.13) or OSError; either answers "not inside", so it never
        leaves `result_of` as a crash."""
        root = Path(self.store.name).resolve() / "p"
        (root / "sim").mkdir(parents=True)
        (root / "sim" / "x.bin").symlink_to(root / "sim" / "x.bin")
        self.assertIs(resolves_inside(root, "sim/x.bin", "sim/*.bin"), False)

    def test_the_two_operations_declare_their_globs(self):
        self.assertEqual(operation_catalogue.CATALOGUE["flash-image"].inside_project, {"files": "**", "output": "sim/*.bin"})
        self.assertEqual(operation_catalogue.CATALOGUE["run-scenario"].inside_project, {"scenario": "**"})


class TheServersVenvTest(unittest.TestCase):
    """The MCP venv holds what the bench tools import (fix pass): servers/mcp/requirements.txt pins littlefs-python, esptool and mpremote at
    data/tools.json's versions, so flash-image, look and deploy never answer `tool_missing` over MCP."""

    def test_the_venv_s_requirements_pin_the_bench_tools_at_their_tools_json_versions(self):
        tools = json.loads((ROOT / "data" / "tools.json").read_text())
        pinned = dict(line.split("==") for line in (ROOT / "servers" / "mcp" / "requirements.txt").read_text().split() if "==" in line)
        for name in ("esptool", "mpremote"):
            with self.subTest(name=name):
                self.assertEqual(pinned.get(name), tools[name]["version"])
        self.assertIn("littlefs-python", pinned)


class TtyStream(io.StringIO):
    """A stream that says it is a terminal, holding `text` to read."""

    def isatty(self):
        return True


class TheNoTerminalTest(ScratchHome):
    """Decision 1: a frontend with no person at this process's terminal binds `terminal` false, and the bench's world then never asks
    in it, even when stdin and the Reporter's stream are a tty (`--http` started in a window): the consent answers `no_terminal`
    with the line for the person's own terminal."""

    def consent(self, values):
        reporter = TerminalReporter(TtyStream())
        swapped(self, sys, "stdin", TtyStream("yes\n"))
        world = bench.build_project_outside_world(self.home, (ASKS,), reporter, values)
        return world.make_consent("deploy.py --token T")

    def test_a_bound_terminal_false_or_none_bound_refuses_with_the_line(self):
        """The fix pass: a builder that is handed no `terminal` takes the safe side, as if it were false."""
        for values in ({"json": True, "terminal": False}, {"json": True}):
            with self.subTest(values=values), self.assertRaises(deploy_gate.GateClosedError) as closed:
                self.consent(values).require_ready()
            self.assertEqual(closed.exception.reason, "no_terminal")
            self.assertIn("deploy.py --token T", str(closed.exception))

    def test_a_terminal_still_asks_a_person_who_typed_json_in_it(self):
        consent = self.consent({"json": True, "terminal": True})
        consent.require_ready()  # the tty is live, so nothing is raised
        self.assertTrue(consent.opens_erase)


class Counter:
    """`subprocess.run` swapped: each command is recorded, `mpremote devs` and `esptool flash-id` are answered from golden_bench's canned
    files, and a write to the board raises once it is recorded, so no real clock waits after it."""

    def __init__(self, devs="mpremote-devs-one.txt", flash_id="s3-flash-id-16mb.txt"):
        self.commands, self.devs, self.flash_id = [], devs, flash_id

    def __call__(self, command, **options):
        self.commands.append([str(part) for part in command])
        said = " ".join(self.commands[-1])
        if self.touches_flash(self.commands[-1]) and "erase" not in said:
            raise RuntimeError("the counter stops at the board's write")
        text = ""
        if " devs" in said:
            text = (golden_bench.CANNED / self.devs).read_text()
        elif "flash-id" in said or "flash_id" in said:
            text = (golden_bench.CANNED / self.flash_id).read_text()
        binary = not (options.get("text") or options.get("universal_newlines") or options.get("encoding"))
        out = text.encode() if binary else text
        return subprocess.CompletedProcess(command, 0, stdout=out, stderr=b"" if binary else "")

    @staticmethod
    def touches_flash(command):
        """Whether `command` erases or writes the board's flash (`erase-flash`, `erase_flash`, `write-flash`, `write_flash`)."""
        return any(word.replace("_", "-") in ("erase-flash", "write-flash", "erase-region") for word in command)

    def board_writes(self):
        return [command for command in self.commands if self.touches_flash(command)]


FIXTURES = ROOT / "screens" / "tests" / "fixtures" / "p1727"


class TheBoardOverMcpTest(ScratchHome):
    """look and deploy are served whole over stdio; over HTTP `deploy` is its dry run alone (P1942, P1943, `calls.HttpPolicy` on the project). No MCP call erases or writes the board without the person's yes: typed in their own terminal
    (the answer names the line) or given earlier there as a deploy grant. The relayed yes never opens the erase."""

    def setUp(self):
        super().setUp()
        self.project = golden_bench.build_project(Path(self.store.name) / "work")
        self.counter = Counter()
        swapped(self, outside.subprocess, "run", self.counter)

    def call(self, op, **given):
        _, structured, _ = calls.result_of(op, dict({"project": str(self.project)}, **given))
        return structured

    def code_of(self, structured):
        return (structured["unchecked"] + structured["problems"])[0]["code"] if structured["unchecked"] + structured["problems"] else None

    def token(self):
        golden_bench.plant_known_board(self.store.name, self.project, self.counter.devs)
        looked = self.call("look")
        self.assertEqual(looked["status"], "ok", looked)
        return looked["data"]["token"]

    def plant_grant(self):
        """A deploy grant for the canned board in the scratch store: the person's earlier yes, given in their own terminal."""
        grant = Path(self.store.name) / "grants" / "dc-da-0c-xx-xx-xx-deploy.json"
        grant.parent.mkdir(parents=True, exist_ok=True)
        grant.write_text(golden_bench.deploy_grant_text())

    def test_both_are_listed_for_the_model_with_no_app(self):
        tools = {tool["name"]: tool for tool in calls.listed()}
        self.assertEqual(tools["deploy"]["annotations"], WRITE_HINTS)
        self.assertEqual(tools["look"]["annotations"], {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False})
        for op in ("look", "deploy"):
            with self.subTest(op=op):
                self.assertEqual(tools[op]["_meta"], {"ui": {"visibility": ["model"]}})
                self.assertEqual(tools[op]["inputSchema"]["required"], ["project"])
                self.assertNotIn(op, calls.APP_WRITES)

    def test_with_no_kept_board_neither_reads_nor_touches_it(self):
        looked = self.call("look")
        self.assertEqual((looked["status"], self.code_of(looked)), ("could-not-run", "needs_reply"))
        deployed = self.call("deploy", token="aa-bb")
        self.assertEqual((deployed["status"], self.code_of(deployed)), ("could-not-run", "no_known_board"))
        self.assertEqual([command for command in self.counter.commands if "esptool" in " ".join(command)], [])

    def page_look(self, **given):
        """One `look` through the `--web` policy of the start's project."""
        _, structured, _ = calls.result_of("look", dict(given), make_policy=calls.WebPolicy(str(self.project)))
        return structured

    def reads(self):
        return [command for command in self.counter.commands if any("flash-id" in word or "flash_id" in word for word in command)]

    def test_the_page_s_yes_to_the_question_reads_and_keeps_the_board_once_P1727(self):
        asked = self.page_look()
        self.assertEqual((asked["status"], self.code_of(asked), self.reads()), ("could-not-run", "needs_reply", []))
        key = asked["data"]["open"][0]["key"]
        kept = self.page_look(yes_to=key)
        self.assertEqual(kept["status"], "ok", kept)
        self.assertEqual(len(self.reads()), 1)
        self.assertEqual(known_board.KnownBoardStore().read(self.project).answered_by, "given through the spark page by " + getpass.getuser())
        self.assertTrue(any("kept" in str(note) for note in kept["notes"]), kept["notes"])
        again = self.page_look()  # a yes answers one look: this canned board shows no USB serial, so the next look asks again
        self.assertEqual((again["status"], self.code_of(again), len(self.reads())), ("could-not-run", "needs_reply", 1))

    def test_the_page_s_look_fixtures_are_what_the_look_answers_today_P1727(self):
        """screens/tests/fixtures/p1727: the first look's answer through `--web` and the answer to its Yes, from the fake esptool and mpremote.
        Rewrite them on purpose with: SPARK_WRITE_FIXTURES=1 python3 -m unittest tests.test_mcp_bench (the folder is `FIXTURES`)."""
        asked = self.page_look()
        kept = self.page_look(yes_to=asked["data"]["open"][0]["key"])
        for name, answer in (("look.needs_reply.web.json", asked), ("look.kept_by_page.web.json", kept)):
            text = json.dumps(answer, indent=1, ensure_ascii=False) + "\n"
            for here in sorted({str(self.project), str(self.project.resolve())}, key=len, reverse=True):
                text = text.replace(here, "/projects/pixel-pad")  # the scratch folder's name changes with each run
            self.assertNotIn("/Users/", text)
            if os.environ.get("SPARK_WRITE_FIXTURES"):
                (FIXTURES / name).parent.mkdir(parents=True, exist_ok=True)
                (FIXTURES / name).write_text(text)
            self.assertEqual((FIXTURES / name).read_text(), text, name)

    def test_the_open_question_has_the_page_s_words_and_the_flag_on_the_page_alone_P1727(self):
        page, chat = self.page_look(), self.call("look")
        self.assertIs(page["data"]["open"][0]["answerable_on_page"], True)
        self.assertEqual(page["unchecked"][0]["fix"], "press Yes below")  # P1758: the scratch project has no line to paste
        self.assertNotIn("answerable_on_page", chat["data"]["open"][0])
        self.assertIn("ask the person to run", chat["unchecked"][0]["fix"])
        self.assertNotIn("fix_on_page", json.dumps(page))

    def test_a_question_with_no_line_to_paste_sends_to_no_line_and_leaves_no_step_P1758(self):
        """The scratch project lies outside the home folder, so the look's step has no line: the page then says only "press Yes below", and shows no step."""
        page = self.page_look()
        self.assertEqual((page["unchecked"][0]["fix"], page["next"]), ("press Yes below", []))

    def test_a_yes_to_the_deploy_s_board_question_is_refused_and_nothing_is_read_P1727(self):
        """The deploy is served on `--web` as its dry run, which asks nothing, so the core refuses `yes_to` for it (and `replies` for any run that asks no question)."""
        key = known_board.question_for("cannot_tell", None, "/dev/cu.usbmodem101", None, known_board.DEPLOY).key
        _, refused, _ = calls.result_of("deploy", {"dry_run": True, "yes_to": key}, make_policy=calls.WebPolicy(str(self.project)))
        self.assertEqual((refused["status"], self.code_of(refused), self.reads()), ("could-not-run", "bad_argument", []))

    def test_the_page_s_press_of_a_tool_is_its_own_yes_and_changes_no_run_swap_58(self):
        """The platform's tool screen sends `yes_to: <tool>` with Keep and Yes. That is the press itself, never a question's key: the
        run is the same as with none (the deploy's dry run is still its own refusal, the look still asks), and nothing is read."""
        web = calls.WebPolicy(str(self.project))
        for name, given in (("deploy", {"dry_run": True}), ("look", {"port": "/dev/cu.usbmodem101"})):
            with self.subTest(name):
                _, plain, _ = calls.result_of(name, dict(given), make_policy=web)
                _, pressed, _ = calls.result_of(name, dict(given, yes_to=name), make_policy=web)
                self.assertEqual((pressed["status"], self.code_of(pressed)), (plain["status"], self.code_of(plain)))
                self.assertNotEqual(self.code_of(pressed), "bad_argument")
        self.assertEqual(self.reads(), [])

    def test_a_yes_to_another_key_leaves_the_question_open_and_reads_nothing_P1727(self):
        refused = self.page_look(yes_to="look.read_board.elsewhere")
        self.assertEqual((refused["status"], self.code_of(refused), self.reads()), ("could-not-run", "needs_reply", []))

    def test_the_open_question_of_the_look_also_has_a_step_the_person_runs_as_it_stands(self):
        """P1692, P1785: the one step is the same look with no replies file, so its line runs as pasted in the person's terminal."""
        steps = self.call("look")["next"]
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps[0]["argv"][0], "--project")  # no script name in it, or the pasted line would say look.py twice
        self.assertTrue(steps[0]["op"] == "look" and steps[0]["needs_person"])
        self.assertNotIn("--replies", steps[0]["argv"])

    def test_a_deploy_with_a_valid_token_answers_no_terminal_and_touches_nothing(self):
        token = self.token()
        deployed = self.call("deploy", token=token)
        self.assertEqual((deployed["status"], self.code_of(deployed)), ("could-not-run", "no_terminal"))
        self.assertIn("--token", deployed["unchecked"][0]["sentence"])
        self.assertEqual(self.counter.board_writes(), [])

    def test_the_line_the_person_runs_in_their_terminal_is_whole(self):
        """The fix pass: over MCP the bench's pasted places (`run_in_terminal`, the no_terminal sentence) keep the store and the project
        raw, as the CLI's do, so the person can paste the line; `<store>` or `<project>` in it would not run."""
        deployed = self.call("deploy", token=self.token())
        line = deployed["data"]["run_in_terminal"]
        for text in (line, deployed["unchecked"][0]["sentence"]):
            with self.subTest(text=text):
                self.assertIn(str(self.project.resolve()), text)  # the run's resolved forms (/private/var on macOS)
                self.assertIn("SPARK_HOME=%s" % Path(self.store.name).resolve(), text)
                self.assertNotIn("<project>", text)
                self.assertNotIn("<store>", text)

    def test_a_yes_typed_in_the_server_s_own_terminal_is_never_asked_for(self):
        """A server started in a terminal (stdio's policy; over `--http` the real deploy is refused first, P1942): stdin and
        stderr are a tty, and stdin holds a yes. The run never reads it."""
        token = self.token()
        typed = TtyStream("yes\n")
        swapped(self, sys, "stdin", typed)
        swapped(self, sys, "stderr", TtyStream())
        deployed = self.call("deploy", token=token)
        self.assertEqual((deployed["status"], self.code_of(deployed)), ("could-not-run", "no_terminal"))
        self.assertEqual(typed.read(), "yes\n")
        self.assertEqual(self.counter.board_writes(), [])

    def test_a_stale_or_missing_token_touches_nothing(self):
        self.token()
        for given, code in (({}, "token_missing"), ({"token": "aa-bb"}, "token_stale")):
            with self.subTest(code=code):
                deployed = self.call("deploy", **given)
                self.assertEqual(self.code_of(deployed), code)
        self.assertEqual(self.counter.board_writes(), [])

    def test_a_dry_run_starts_no_program(self):
        golden_bench.plant_known_board(self.store.name, self.project, self.counter.devs)
        deployed = self.call("deploy", dry_run=True)
        self.assertEqual(deployed["status"], "ok", deployed)
        self.assertEqual(self.counter.commands, [])

    def test_the_positive_control_a_planted_deploy_grant_reaches_the_erase_and_the_write(self):
        token = self.token()
        self.plant_grant()
        self.call("deploy", token=token)
        self.assertEqual(len(self.counter.board_writes()), 2, self.counter.commands)  # the erase, then the write the counter stopped

    def test_over_http_a_planted_grant_erases_nothing_and_the_dry_run_answers_P1942(self):
        token = self.token()
        self.plant_grant()
        before = len(self.counter.commands)
        for given in ({}, {"dry_run": False}):
            with self.subTest(given=given):
                _, structured, is_error = calls.result_of("deploy", dict({"project": str(self.project), "token": token}, **given), calls.HttpPolicy(str(self.project)))
                self.assertTrue(is_error)
                refusal = structured["unchecked"][0]
                self.assertEqual(refusal["code"], "bad_argument")
                self.assertIn("erases ALL of the board's flash", refusal["sentence"])
                fix = refusal["fix"]  # the look first, then the deploy with the look's token, each by its whole path
                self.assertRegex(fix, r"scripts/look\.py --project PROJECT, then \S*scripts/deploy\.py --project PROJECT --token TOKEN")
        self.assertEqual(self.counter.board_writes(), [])
        self.assertEqual(len(self.counter.commands), before)  # a refusal starts no program
        _, structured, is_error = calls.result_of("deploy", {"project": str(self.project), "dry_run": True}, calls.HttpPolicy(str(self.project)))
        self.assertEqual(structured["status"], "ok", structured)
        self.assertEqual(self.counter.board_writes(), [])

    def test_a_sigterm_in_the_write_takes_the_interrupt_path_that_records_flash_not_finished(self):
        """Decision 4: Desktop quitting sends the server SIGTERM. With the server's handler, it is the Ctrl-C of P1096."""
        token = self.token()
        self.plant_grant()
        before = signal.getsignal(signal.SIGTERM)
        self.addCleanup(signal.signal, signal.SIGTERM, before)
        signal.signal(signal.SIGTERM, signal.default_int_handler)  # the handler `__main__.on_quit` raises during a call (the SDK's module, so test_mcp_server's TheQuitTest pins it); the test installs default_int_handler itself, which raises the same KeyboardInterrupt

        def quit_in_the_write(command, **options):
            if "write-flash" in [str(part) for part in command]:
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(2)  # the handler runs before this ends
            return self.counter(command, **options)
        swapped(self, outside.subprocess, "run", quit_in_the_write)
        with self.assertRaises(KeyboardInterrupt):
            self.call("deploy", token=token)
        logs = list((self.project / "sim" / "runs" / "board").glob("*.log"))
        self.assertEqual(len(logs), 1)
        self.assertIn("flash not finished", logs[0].read_text())


if __name__ == "__main__":
    unittest.main()
