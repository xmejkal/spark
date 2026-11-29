"""
The graph's tests (P1398 rounds 1 and 2): they import LangGraph, so they run only in the agent's venv (Python 3.12), from
servers/agent: `<venv>/bin/python -m unittest tests.test_graph`. On the system's Python 3.9 the import fails, and that
failure is no skip and no pass.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT))

from spark_agent import demo, graph, model, pending, runner, tools  # noqa: E402

#: The runner's answer, as CatalogueRunner gives it.
Answer = namedtuple("Answer", "envelope diagnostics")
RECORDING = {"turns": [{"calls": [{"op": "show-flow", "values": {}}]},
                       {"calls": [{"op": "show-layout", "values": {"holes": "all"}}]}, {"answer": "the button moves"}]}
TOOLS = [tools.Tool("show-flow", "where it stands", {"type": "object", "properties": {}}),
         tools.Tool("show-layout", "the layout", {"type": "object", "properties": {"holes": {"type": "string"}}})]


class FakeRunner:
    """A CatalogueRunner's stand-in: it keeps each run and answers an ok envelope, with a diagnostics line."""

    def __init__(self):
        self.runs = []

    def run(self, op, values, yes=False):
        self.runs.append((op, values, yes))
        return Answer({"outcome": "ok", "tool": "agent", "op": op}, ["a raw line for the frontend's log"])


class CountingModel(model.RecordedModel):
    """The RecordedModel, counting its turns."""

    asked = 0

    def turn(self, messages, tools):
        self.asked += 1
        return super().turn(messages, tools)


class TheWalkTest(unittest.TestCase):
    """The graph's walk (P1398 round 1): the model node, the tools node over the runner, and the checkpoint."""

    def walked(self):
        runner, recorded = FakeRunner(), CountingModel(RECORDING)
        walk = graph.Walk(recorded, runner, TOOLS)
        return walk, runner, recorded, walk.start("move the button", "thread-1")

    def test_the_walk_ends_with_the_recorded_answer_after_each_recorded_call_ran_once_with_no_yes(self):
        _, runner, _, messages = self.walked()
        self.assertEqual((messages[-1], runner.runs), ({"role": "model", "answer": "the button moves"},
                                                       [("show-flow", {}, False), ("show-layout", {"holes": "all"}, False)]))

    def test_the_walks_messages_hold_the_goal_each_call_and_each_envelope_and_no_diagnostics_line(self):
        _, _, _, messages = self.walked()
        self.assertEqual([message["role"] for message in messages], ["person", "model", "tool", "model", "tool", "model"])
        self.assertEqual(messages[2], {"role": "tool", "id": "t1-1", "op": "show-flow",
                                       "envelope": {"outcome": "ok", "tool": "agent", "op": "show-flow"}})
        self.assertNotIn("a raw line", repr(messages))

    def test_a_second_run_from_the_same_checkpoint_adds_nothing_and_asks_the_model_nothing(self):
        walk, runner, recorded, messages = self.walked()
        asked, runs = recorded.asked, list(runner.runs)
        self.assertEqual((walk.resume("thread-1"), recorded.asked, runner.runs), (messages, asked, runs))

    def test_a_walk_on_another_thread_starts_from_its_own_goal(self):
        walk, _, _, _ = self.walked()
        self.assertEqual(walk.resume("thread-2"), [])


#: The committed recording of the demo, the fixture it copies, its move and the layout record that edit-layout writes.
WALK = AGENT / "recorded" / "button-light.json"
FIXTURE = AGENT.parent.parent / "tests" / "data" / "breadboard" / "button-light"
MOVE = {"part": "TactileButton", "pin": "1.l", "hole": "34t.e", "turn": 90}
EDITS = Path(".spark") / "layout-edits.json"


class CountingRunner:
    """spark's real runner, counting each run as (op, values, yes)."""

    def __init__(self, real):
        self.real, self.runs = real, []

    def run(self, op, values, yes=False):
        self.runs.append((op, values, yes))
        return self.real.run(op, values, yes)


class TheYesTest(unittest.TestCase):
    """The yes (P1398 round 2), on a copy of the fixture through spark's real core, with the checkpoint in SQLite: the
    walk stops at the question with the dry run's lines, and a walk built again on the same file goes on."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.project, store = Path(self.scratch.name) / "project", Path(self.scratch.name) / "store"
        shutil.copytree(str(FIXTURE), str(self.project))
        store.mkdir()
        self.runner = CountingRunner(runner.runner_for(self.project))
        self.before, os.environ["SPARK_HOME"] = os.environ.get("SPARK_HOME"), str(store)
        self.checkpoints, self.walks = store / "agent" / "checkpoints.sqlite", []

    def tearDown(self):
        for walk in self.walks:
            walk.close()
        if self.before is None:
            os.environ.pop("SPARK_HOME", None)
        else:
            os.environ["SPARK_HOME"] = self.before
        self.scratch.cleanup()

    def walk(self, recording=None):
        """A Walk on the test's checkpoint file: a second one is built as a second process builds it."""
        recorded = model.RecordedModel(json.loads(WALK.read_text()) if recording is None else recording)
        built = graph.Walk.at(self.checkpoints, recorded, self.runner, tools.tools_of(self.runner.real))
        self.walks.append(built)
        return built

    def kept(self):
        """The parts the layout record keeps, or None when edit-layout wrote none."""
        record = self.project / EDITS
        return json.loads(record.read_text())["surfaces"]["breadboard"]["parts"] if record.exists() else None

    def test_the_walk_stops_at_the_question_with_the_dry_runs_lines_and_writes_nothing(self):
        messages = self.walk().start("move the button two holes along", "t")
        waiting = self.walk().question("t")
        self.assertEqual((messages[-1]["op"], messages[-1]["dry_run"]["status"], self.kept()), ("edit-layout", "ok", None))
        self.assertEqual(waiting, pending.question_of(pending.pending_of({"id": "t3-1", "op": "edit-layout", "values": MOVE}, messages[-1]["dry_run"])))
        self.assertEqual(waiting["why"], "Keep TactileButton, pin 1.l, in hole 34t.e on breadboard, turned 90.")
        self.assertEqual(self.runner.runs[-2:], [("edit-layout", MOVE, False), ("edit-layout", dict(MOVE, dry_run=True), False)])

    def test_a_yes_to_a_walk_built_again_writes_exactly_the_dry_runs_move_and_runs_nothing_else(self):
        self.walk().start("move the button", "t")
        runs = len(self.runner.runs)
        messages = self.walk().resume("t", True)
        self.assertEqual(self.runner.runs[runs:], [("edit-layout", dict(MOVE, dry_run=True), False), ("edit-layout", MOVE, True)])
        self.assertEqual(self.kept(), [MOVE])
        self.assertEqual([message.get("reply") or message.get("role") for message in messages[-3:]], ["yes", "tool", "model"])
        self.assertEqual((messages[-2]["envelope"]["data"]["written"], messages[-1]["answer"]),
                         (True, json.loads(WALK.read_text())["after_reply"]["yes"][-1]["answer"]))
        self.assertIsNone(self.walk().question("t"))

    def test_a_no_writes_nothing_and_the_model_answers_after_it(self):
        self.walk().start("move the button", "t")
        runs = len(self.runner.runs)
        messages = self.walk().resume("t", False)
        self.assertEqual((self.runner.runs[runs:], self.kept()), ([], None))
        self.assertEqual((messages[-2]["reply"], messages[-1]["answer"]), ("no", json.loads(WALK.read_text())["after_reply"]["no"][-1]["answer"]))

    def test_a_layout_changed_between_the_question_and_the_yes_refuses_the_write_and_asks_again(self):
        self.walk().start("move the button", "t")
        self.runner.real.run("edit-layout", dict(MOVE, hole="36t.e"), yes=True)  # another hand, between the two processes
        messages = self.walk().resume("t", True)
        self.assertEqual(self.kept(), [dict(MOVE, hole="36t.e")])
        self.assertEqual((messages[-1]["changed_since"], self.walk().question("t")["why"]),
                         (True, "Keep TactileButton, pin 1.l, in hole 34t.e on breadboard, turned 90."))
        self.assertNotIn(("edit-layout", MOVE, True), self.runner.runs)

    def test_a_layout_changed_so_the_move_no_longer_stands_writes_nothing_and_ends_with_spark_saying_so(self):
        self.walk().start("move the button", "t")
        led = {"part": "LedRed5mm", "pin": "A", "hole": "35b.f", "turn": 0}
        self.runner.real.run("edit-layout", led, yes=True)  # another hand: the LED's C now holds 34b.f, which the move needs
        messages = self.walk().resume("t", True)
        self.assertEqual(self.kept(), [led])
        self.assertNotIn(("edit-layout", MOVE, True), self.runner.runs)
        self.assertEqual((messages[-1]["role"], self.walk().question("t")), ("spark", None))
        self.assertTrue(messages[-1]["answer"].startswith("Nothing was written: "), messages[-1])
        self.assertIn("34b.f holds LedRed5mm C", messages[-1]["answer"])
        self.assertNotIn("Done", messages[-1]["answer"])
        self.assertFalse(any(message.get("role") == "model" and "Done" in message.get("answer", "") for message in messages))

    def test_one_write_per_model_turn(self):
        led = {"part": "LedRed5mm", "pin": "A", "hole": "41b.f", "turn": 0}
        recording = {"turns": [{"calls": [{"op": "edit-layout", "values": MOVE}, {"op": "edit-layout", "values": led}]}],
                     "after_reply": {"yes": [{"answer": "done"}]}}
        messages = self.walk(recording).start("move both", "t")
        self.assertEqual(messages[-1], {"role": "tool", "id": "t1-2", "op": "edit-layout", "not_run": pending.ONE_WRITE})
        self.walk(recording).resume("t", True)
        self.assertEqual(self.kept(), [MOVE])
        self.assertEqual([run for run in self.runner.runs if run[2]], [("edit-layout", MOVE, True)])


class TheDemoTest(unittest.TestCase):
    """The demo (P1398 round 2): `python -m spark_agent demo` stops at the question and prints the resume command, and
    `demo --resume <thread> yes`, in a second process, writes the move on the demo's copy; a no writes nothing. Each
    process runs with the temp folder in the test's scratch, so the demo's place is there, and with a SPARK_HOME of
    its own that stands for the person's store, which the demo never touches."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.place = demo.DemoPlace(Path(self.scratch.name) / demo.PLACE_NAME)
        self.persons = Path(self.scratch.name) / "the-persons-store"
        self.persons.mkdir()

    def tearDown(self):
        self.scratch.cleanup()

    def demo(self, *arguments):
        env = dict(os.environ, TMPDIR=self.scratch.name, PYTHONPATH=str(AGENT), SPARK_HOME=str(self.persons))
        return subprocess.run([sys.executable, "-m", "spark_agent", "demo"] + list(arguments), cwd=self.scratch.name, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=120)

    def kept(self):
        record = self.place.project / EDITS
        return json.loads(record.read_text())["surfaces"]["breadboard"]["parts"] if record.exists() else None

    def test_the_demo_stops_at_the_question_and_prints_the_resume_command_with_the_thread(self):
        first = self.demo()
        self.assertEqual(first.returncode, 0, first.stderr)
        lines = first.stdout.splitlines()
        self.assertIn("spark asks you: May spark run edit-layout and write this to the project? "
                      "Keep TactileButton, pin 1.l, in hole 34t.e on breadboard, turned 90.", lines)
        self.assertEqual(lines[-2:], [demo.RESUME % (demo.THREAD, "yes"), demo.RESUME_NO])
        self.assertEqual((self.kept(), self.place.checkpoints.is_file(), list(self.persons.iterdir())), (None, True, []))

    def test_a_yes_in_a_second_process_writes_the_move_and_shows_the_moved_parts_new_line(self):
        self.demo()
        second = self.demo("--resume", demo.THREAD, "yes")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.kept(), [MOVE])
        self.assertIn(demo.NOW % "TactileButton, turned 90: 1.l in 34t.e, 2.l in 32t.e, 1.r in 34b.f, 2.r in 32b.f", second.stdout.splitlines())
        self.assertIn("you: yes", second.stdout.splitlines())
        self.assertEqual(list(self.persons.iterdir()), [])

    def test_a_no_in_a_second_process_writes_nothing(self):
        self.demo()
        second = self.demo("--resume", demo.THREAD, "no")
        self.assertEqual((second.returncode, self.kept()), (0, None), second.stderr)
        self.assertIn("model: " + json.loads(WALK.read_text())["after_reply"]["no"][-1]["answer"], second.stdout.splitlines())

    def test_a_resume_of_a_thread_that_waits_on_nothing_says_so_and_writes_nothing(self):
        self.demo()
        other = self.demo("--resume", "another-thread", "yes")
        self.assertEqual((other.returncode, other.stderr.strip(), self.kept()), (1, demo.NOTHING_WAITS % "another-thread", None))

    def test_the_walk_ran_with_the_demos_own_store(self):
        before = os.environ.get("SPARK_HOME")
        try:
            walk, _ = demo.start(self.place, graph.Walk)
            walk.close()
            self.assertEqual(os.environ["SPARK_HOME"], str(self.place.store))
        finally:
            if before is None:
                os.environ.pop("SPARK_HOME", None)
            else:
                os.environ["SPARK_HOME"] = before


if __name__ == "__main__":
    unittest.main()
