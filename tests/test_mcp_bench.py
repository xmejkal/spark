"""
P1661: init-project, flash-image, look and deploy over spark's MCP server. No MCP call writes a file outside the globs that an
Operation declares (`Operation.inside_project`), and no MCP call erases or writes a board without the person's yes typed in their
own terminal, now or earlier as a deploy grant. The board tests swap `subprocess.run` for a counter: each negative case asserts its
reason, and a positive control (a planted grant) shows that the counter sees the erase.

    python3 -m unittest tests.test_mcp_bench
"""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_mcp_server import GOLDEN, ScratchStore, calls, tree_of  # noqa: E402  (the server's paths and the scratch store)

import golden_bench  # noqa: E402
from spark import bench, operation_catalogue  # noqa: E402
from spark.bench import board_codes, deploy_gate  # noqa: E402
from spark.core.events import TerminalReporter  # noqa: E402
from spark.core.operation import ASKS, resolves_inside  # noqa: E402

WRITE_HINTS = {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False}


def refusal_of(structured):
    """The code and the sentence of a refused call's one Finding."""
    found = structured["unchecked"][0]
    return found["code"], found["sentence"]


class TheProjectToolsOverMcpTest(ScratchStore):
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
        before, home = tree_of(self.folder), os.path.expanduser("~")
        for dest, value in (("output", str(self.folder / "i.bin")), ("output", str(project / "sim" / ".." / ".." / "i.bin")),
                            ("output", "~/i.bin"), ("output", str(project / "i.bin")), ("output", str(project / "sim" / "i.txt")),
                            ("output", str(project / "sim" / "deeper" / "i.bin")), ("output", str(project / ".zshrc")),
                            ("files", str(self.folder)), ("files", str(project / ".." )), ("files", home)):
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

    def test_flash_image_writes_the_image_inside_the_project(self):
        project = golden_bench.build_project(self.folder)
        output = project / "sim" / "mcp-image.bin"
        _, structured, is_error = calls.result_of("flash-image", {"project": str(project), "files": str(project / "firmware"),
                                                                  "output": str(output), "micropython": str(project / "micropython.bin")})
        self.assertFalse(is_error, structured.get("unchecked"))
        self.assertEqual(structured["status"], "ok")
        self.assertTrue(output.is_file())

    def test_a_dry_run_of_init_project_on_a_copy_of_a_project_writes_nothing(self):
        project = self.folder / "p"
        shutil.copytree(GOLDEN, project)
        before = tree_of(Path(self.store.name))  # the project and the store (its projects list) both
        _, structured, _ = calls.result_of("init-project", {"project": str(project), "dry_run": True})
        self.assertNotEqual(structured["status"], "could-not-run", structured.get("unchecked"))
        self.assertTrue(structured["data"]["dry_run"])
        self.assertEqual(tree_of(Path(self.store.name)), before)


class TheInsideRuleTest(unittest.TestCase):
    """`resolves_inside(root, path, pattern)`: the core's one test of a path against a glob relative to a root."""

    def test_the_globs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve() / "p"
            (root / "sim").mkdir(parents=True)
            (root / "sim" / "out").symlink_to(Path(folder).resolve())
            for path, pattern, inside in (("sim/a.bin", "sim/*.bin", True), (str(root / "sim" / "a.bin"), "sim/*.bin", True),
                                          ("sim/a.txt", "sim/*.bin", False), ("a.bin", "sim/*.bin", False),
                                          ("sim/x/a.bin", "sim/*.bin", False), ("sim/out/a.bin", "sim/*.bin", False),
                                          ("sim/out/a.bin", "**", False), ("firmware/x/y.py", "**", True), (".", "**", True),
                                          ("..", "**", False), ("~/a", "**", False), ("a\x00b", "**", False)):
                with self.subTest(path=path, pattern=pattern):
                    self.assertIs(resolves_inside(root, path, pattern), inside)

    def test_the_two_operations_declare_their_globs(self):
        self.assertEqual(operation_catalogue.CATALOGUE["flash-image"].inside_project, {"files": "**", "output": "sim/*.bin"})
        self.assertEqual(operation_catalogue.CATALOGUE["run-scenario"].inside_project, {"scenario": "**"})


class TtyStream(io.StringIO):
    """A stream that says it is a terminal, holding `text` to read."""

    def isatty(self):
        return True


class TheNoTerminalTest(unittest.TestCase):
    """Decision 1: a frontend with no person at this process's terminal binds `terminal` false, and the bench's world then never asks
    in it, even when stdin and the Reporter's stream are a tty (`--http` started in a window): the consent answers `no_terminal`
    with the line for the person's own terminal."""

    def consent(self, terminal):
        reporter = TerminalReporter(TtyStream())
        with mock.patch.object(sys, "stdin", TtyStream("yes\n")):
            outside = bench.build_project_outside_world(Path("."), (ASKS,), reporter, {"json": True, "terminal": terminal})
            return outside.make_consent("deploy.py --token T")

    def test_a_bound_terminal_false_refuses_with_the_line(self):
        with self.assertRaises(deploy_gate.GateClosedError) as closed:
            self.consent(False).require_ready()
        self.assertEqual(closed.exception.reason, board_codes.NO_TERMINAL)
        self.assertIn("deploy.py --token T", str(closed.exception))

    def test_a_terminal_still_asks_a_person_who_typed_json_in_it(self):
        consent = self.consent(True)
        consent.require_ready()  # the tty is live, so nothing is raised
        self.assertTrue(consent.opens_erase)


if __name__ == "__main__":
    unittest.main()
