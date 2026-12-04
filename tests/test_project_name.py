"""
Proof of P1616 (#2293): a project's name. It is a field of the brief beside the goal, `init` asks for it once and never
guesses it (needs_reply, the replies file), and the scene's surface title carries it ("Breadboard · <name>"). A project with
no name keeps its title.

    python3 -m unittest tests.test_project_name
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import init_project  # noqa: E402
from spark.build import project_setup  # noqa: E402
from spark.layout import scene_fingerprint, show_layout  # noqa: E402
from spark.layout.surface_kind import SurfaceKind  # noqa: E402
from spark.records.brief import Brief  # noqa: E402


def a_project(brief=None):
    """A project folder whose project.json holds `brief` (a dict; None: no file)."""
    root = Path(tempfile.mkdtemp())
    if brief is not None:
        (root / ".spark").mkdir()
        (root / ".spark" / "project.json").write_text(json.dumps(brief))
    return root


def init(root, *flags):
    """(exit code, the envelope) of `init_project.py --json` in `root`."""
    out = io.StringIO()
    with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(io.StringIO()):
        code = init_project.main(["--project", str(root), "--json", *flags])
    return code, json.loads(out.getvalue())


def name_in(root):
    return Brief.from_project(root).name


class TheBriefHoldsTheNameTest(unittest.TestCase):
    def test_the_name_is_read_when_it_is_a_text_and_none_otherwise(self):
        self.assertEqual(name_in(a_project({"name": "Waving bin"})), "Waving bin")
        for brief in (None, {}, {"name": None}, {"name": 3}, {"name": ["a"]}):
            self.assertIsNone(name_in(a_project(brief)), brief)

    def test_the_name_is_collapsed_trimmed_and_capped_and_a_blank_one_is_none(self):
        self.assertEqual(name_in(a_project({"name": "  Waving\n  bin "})), "Waving bin")
        self.assertIsNone(name_in(a_project({"name": "   "})))
        self.assertEqual(len(name_in(a_project({"name": "a" * 5000}))), 60)

    def test_the_answers_take_a_name_that_is_a_text_and_refuse_another(self):
        folder = Path(tempfile.mkdtemp())
        answers = folder / "answers.json"
        answers.write_text('{"name": "Waving bin"}')
        self.assertEqual(project_setup.answers_in(answers, folder / "project.json"), {"name": "Waving bin"})
        for bad in ('{"name": 3}', '{"name": " "}'):
            answers.write_text(bad)
            self.assertIn("name is not a text", str(project_setup.answers_in(answers, folder / "project.json")), bad)


class InitAsksForTheNameTest(unittest.TestCase):
    def test_with_no_name_it_asks_and_writes_no_name(self):
        root = a_project()
        code, envelope = init(root, "--ask-name")
        self.assertEqual(code, 2)
        self.assertEqual([each["key"] for each in envelope["data"]["open"]], ["project.name"])
        self.assertEqual([each["code"] for each in envelope["unchecked"]], ["needs_reply"])
        self.assertIsNone(name_in(root))
        self.assertIsNone(json.loads((root / ".spark" / "research-replies.json").read_text())["replies"]["project.name"]["value"])
        self.assertIn("--replies", envelope["next"][0]["argv"])

    def test_the_next_step_keeps_the_answers_and_the_name_reply_keeps_the_goal(self):
        root = a_project()
        answers = root / "answers.json"
        answers.write_text('{"goal": "wave at the bin", "must": ["quiet"]}')
        code, envelope = init(root, "--ask-name", "--answers", str(answers))
        argv = envelope["next"][0]["argv"]
        self.assertEqual((code, argv[argv.index("--answers") + 1]), (2, str(answers.resolve())))
        replies = Path(argv[argv.index("--replies") + 1])
        replies.write_text('{"replies": {"project.name": "Waving bin"}}')
        self.assertEqual(init(root, *argv[2:])[0], 0)
        brief = Brief.from_project(root)
        self.assertEqual((brief.name, brief.goal, brief.must), ("Waving bin", "wave at the bin", ("quiet",)))

    def test_the_text_view_prints_the_question(self):
        root = a_project()
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()}), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            code = init_project.main(["--project", str(root), "--ask-name"])
        self.assertEqual(code, 2)
        self.assertIn("What do you call this project?", out.getvalue())

    def test_a_plain_run_asks_nothing(self):
        root = a_project()
        code, envelope = init(root)
        self.assertEqual((code, envelope["data"]["open"]), (0, []))
        self.assertIsNone(name_in(root))

    def test_the_reply_is_written_as_the_name(self):
        root = a_project()
        replies = root / "replies.json"
        replies.write_text('{"replies": {"project.name": "Waving bin"}}')
        code, envelope = init(root, "--replies", str(replies))
        self.assertEqual((code, name_in(root), envelope["data"]["open"]), (0, "Waving bin", []))

    def test_a_name_in_the_answers_or_already_in_the_brief_asks_nothing(self):
        root = a_project()
        answers = root / "answers.json"
        answers.write_text('{"name": "Waving bin"}')
        self.assertEqual((init(root, "--answers", str(answers))[0], name_in(root)), (0, "Waving bin"))
        self.assertEqual(init(a_project({"name": "Old"}), "--ask-name")[0], 0)

    def test_a_dry_run_asks_nothing(self):
        root = a_project()
        code, envelope = init(root, "--dry-run", "--ask-name")
        self.assertEqual((code, envelope["data"]["open"]), (0, []))
        self.assertFalse((root / ".spark" / "research-replies.json").exists())


class AKind(SurfaceKind):
    """A kind that gives a scene with `title` in its surface."""

    name = "fake"

    def __init__(self, title):
        self.title = title

    def plan(self, project, read, edits=None):
        return "plan"

    def scene(self, read, plan, all_holes, svg):
        return {"schema": 1, "surface": {"id": "fake", "kind": "fake", "record": None, "title": self.title}, "surfaces": [],
                "holes": [], "parts": [], "joins": [], "steps": []}

    def refused_edits(self, plan):
        return set()

    def input_files(self, surface):
        return ()


class TheSceneTitleTest(unittest.TestCase):
    def title(self, root, title="Breadboard"):
        edits = show_layout.read_edits(root)
        return show_layout.plan_and_scene(AKind(title), root, "read", edits, show_layout.View("fake"))[1]["surface"]["title"]

    def test_the_name_follows_the_title_after_a_middle_dot(self):
        self.assertEqual(self.title(a_project({"name": "Waving bin"})), "Breadboard · Waving bin")

    def test_no_name_leaves_the_title_and_no_title_stays_none(self):
        self.assertEqual(self.title(a_project({"goal": "x"})), "Breadboard")
        self.assertEqual(self.title(a_project()), "Breadboard")
        self.assertIsNone(self.title(a_project({"name": "Waving bin"}), None))

    def test_a_new_name_changes_the_fingerprint(self):
        root, view = a_project({"name": "A"}), show_layout.View("fake")
        before = scene_fingerprint.SceneFingerprint.of(root, AKind("x"), None, view, {})
        (root / ".spark" / "project.json").write_text('{"name": "B"}')
        self.assertNotEqual(before, scene_fingerprint.SceneFingerprint.of(root, AKind("x"), None, view, {}))


if __name__ == "__main__":
    unittest.main()
