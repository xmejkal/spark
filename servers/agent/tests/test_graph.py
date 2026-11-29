"""
The graph's tests (P1398 round 1): they import LangGraph, so they run only in the agent's venv (Python 3.12), from
servers/agent: `<venv>/bin/python -m unittest tests.test_graph`. On the system's Python 3.9 the import fails, and that
failure is no skip and no pass.
"""

import json
import os
import sys
import tempfile
import unittest
from collections import namedtuple
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT))

from spark_agent import demo, graph, model, tools  # noqa: E402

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


class TheDemoWalkTest(unittest.TestCase):
    """The demo's walk (P1398 step 3): the recorded model over spark's real core, on a copy of the fixture in a scratch
    place of its own, with its own store."""

    @classmethod
    def setUpClass(cls):
        cls.scratch, cls.before = tempfile.TemporaryDirectory(), os.environ.get("SPARK_HOME")
        cls.place = demo.DemoPlace(Path(cls.scratch.name) / demo.PLACE_NAME)
        cls.walk, cls.messages = demo.run(cls.place, graph.Walk)

    @classmethod
    def tearDownClass(cls):
        if cls.before is None:
            os.environ.pop("SPARK_HOME", None)
        else:
            os.environ["SPARK_HOME"] = cls.before
        cls.scratch.cleanup()

    def test_the_walk_ends_with_the_recorded_answer_after_show_flow_and_show_layout_answered_ok(self):
        recording = json.loads(demo.RECORDING.read_text())
        self.assertEqual(self.messages[-1], {"role": "model", "answer": recording["turns"][-1]["answer"]})
        self.assertEqual([(message["op"], message["envelope"]["status"]) for message in self.messages if message["role"] == "tool"],
                         [("show-flow", "ok"), ("show-layout", "ok")])

    def test_the_walk_ran_with_the_demos_own_store(self):
        self.assertEqual(os.environ["SPARK_HOME"], str(self.place.store))

    def test_a_second_run_from_the_same_checkpoint_adds_nothing(self):
        self.assertEqual(self.walk.resume(demo.THREAD), self.messages)

    def test_the_layout_on_the_copy_is_the_fixtures_so_nothing_was_written(self):
        self.assertFalse((self.place.project / ".spark" / "layout-edits.json").exists())


if __name__ == "__main__":
    unittest.main()
