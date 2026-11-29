"""
The agent's plain tests (P1398 round 1): the modules of `spark_agent` that import no LangGraph, on the system's Python
3.9 and the standard library alone. Run from servers/agent: `/usr/bin/python3 -m unittest tests.test_plain`. The
graph's own tests are test_graph.py, which runs only in the agent's venv.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT))

from spark_agent import environment, model, tools  # noqa: E402


class TheScrubTest(unittest.TestCase):
    """The scrub (P1398): no key and no tracing variable reaches LangGraph, and tracing is off."""

    SHELL = {"PATH": "/bin", "ANTHROPIC_API_KEY": "sk-not-a-key", "ANTHROPIC_BASE_URL": "x", "LANGSMITH_API_KEY": "ls",
             "LANGSMITH_TRACING": "true", "LANGCHAIN_TRACING_V2": "true", "LANGCHAIN_API_KEY": "lc", "HOME": "/h"}

    def test_the_scrub_drops_every_anthropic_langsmith_and_langchain_variable_and_keeps_the_rest(self):
        self.assertEqual(environment.scrubbed(self.SHELL), {"PATH": "/bin", "HOME": "/h", "LANGSMITH_TRACING": "false"})

    def test_the_scrub_sets_tracing_off_where_the_shell_had_no_word_of_it(self):
        self.assertEqual(environment.scrubbed({}), {"LANGSMITH_TRACING": "false"})

    def test_the_scrub_leaves_the_environment_it_was_given_as_it_was(self):
        given = dict(self.SHELL)
        environment.scrubbed(given)
        self.assertEqual(given, self.SHELL)

    def test_the_main_module_scrubs_before_anything_named_langgraph_is_imported(self):
        # A stand-in `langgraph` writes the environment it sees at its import and stops the run, so no demo starts.
        with tempfile.TemporaryDirectory() as scratch:
            stand_in, seen = Path(scratch) / "langgraph", Path(scratch) / "seen.txt"
            stand_in.mkdir()
            (stand_in / "__init__.py").write_text(
                "import os, sys\nopen(%r, 'w').write('\\n'.join(sorted('%%s=%%s' %% item for item in os.environ.items()"
                " if item[0].startswith(('ANTHROPIC_', 'LANGSMITH_', 'LANGCHAIN_')))))\nsys.exit(3)\n" % str(seen))
            env = dict(self.SHELL, PATH=os.environ.get("PATH", ""), PYTHONPATH=os.pathsep.join((scratch, str(AGENT))),
                       SPARK_HOME=str(Path(scratch) / "store"))
            ran = subprocess.run([sys.executable, "-m", "spark_agent", "demo"], cwd=scratch, env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            self.assertEqual((ran.returncode, seen.read_text()), (3, "LANGSMITH_TRACING=false"), ran.stderr)


#: Two tools as `tools_of` gives them, for the model's tests: no runner, no store.
LAYOUT = tools.Tool("show-layout", "show the layout", {"type": "object", "properties": {
    "holes": {"type": "string", "enum": ["taken", "all"]}, "svg": {"type": "boolean"}, "start": {"type": "integer"},
    "words": {"type": "array", "items": {"type": "string"}}}})
FLOW = tools.Tool("show-flow", "where the project stands", {"type": "object", "properties": {}})
#: A recording of two tool turns and the answer.
RECORDING = {"turns": [{"calls": [{"op": "show-flow", "values": {}}]},
                       {"calls": [{"op": "show-layout", "values": {"holes": "all", "svg": False}}]}, {"answer": "done"}]}


def said(*turns):
    """The messages of a walk whose model said `turns` (each a ModelTurn), after the person's goal."""
    return [{"role": "person", "text": "the goal"}] + [model.said(turn) for turn in turns]


class TheRecordedModelTest(unittest.TestCase):
    """RecordedModel (P1398): a ModelStrategy that replays its recording, one turn per turn the walk's model had."""

    def test_the_first_turn_is_the_recordings_first_with_ids_the_tool_messages_answer_to(self):
        turn = model.RecordedModel(RECORDING).turn(said(), [LAYOUT, FLOW])
        self.assertEqual(turn, model.ModelTurn((model.ToolCall("t1-1", "show-flow", {}),), None))

    def test_the_turn_after_two_model_turns_is_the_answer_whatever_the_tools_said_between(self):
        recorded = model.RecordedModel(RECORDING)
        first = recorded.turn(said(), [LAYOUT, FLOW])
        second = recorded.turn(said(first) + [{"role": "tool", "id": "t1-1", "op": "show-flow", "envelope": {}}], [LAYOUT, FLOW])
        self.assertEqual(recorded.turn(said(first, second), [LAYOUT, FLOW]), model.ModelTurn((), "done"))

    def test_a_turn_past_the_recordings_end_is_refused(self):
        recorded = model.RecordedModel({"turns": [{"answer": "done"}]})
        with self.assertRaisesRegex(model.RecordingError, "turn 2"):
            recorded.turn(said(model.ModelTurn((), "done")), [FLOW])

    def test_a_call_to_a_tool_the_walk_does_not_hold_is_refused(self):
        recorded = model.RecordedModel({"turns": [{"calls": [{"op": "edit-layout", "values": {}}]}]})
        with self.assertRaisesRegex(model.RecordingError, "edit-layout"):
            recorded.turn(said(), [LAYOUT, FLOW])

    def test_a_call_whose_values_do_not_fit_the_tools_schema_is_refused(self):
        for values, word in (({"project": "."}, "project"), ({"holes": "some"}, "holes"), ({"svg": "yes"}, "svg"),
                             ({"start": True}, "start"), ({"words": "one"}, "words"), ({"words": [1]}, "words")):
            recorded = model.RecordedModel({"turns": [{"calls": [{"op": "show-layout", "values": values}]}]})
            with self.subTest(values=values), self.assertRaisesRegex(model.RecordingError, word):
                recorded.turn(said(), [LAYOUT, FLOW])

    def test_a_turn_with_both_calls_and_an_answer_or_neither_is_refused(self):
        for recorded_turn in ({"calls": [{"op": "show-flow", "values": {}}], "answer": "done"}, {}):
            with self.subTest(turn=recorded_turn), self.assertRaises(model.RecordingError):
                model.RecordedModel({"turns": [recorded_turn]}).turn(said(), [FLOW])

    def test_a_message_of_the_model_holds_its_calls_or_its_answer_as_plain_json(self):
        call = model.ToolCall("t1-1", "show-flow", {})
        self.assertEqual((model.said(model.ModelTurn((call,), None)), model.said(model.ModelTurn((), "done"))),
                         ({"role": "model", "calls": [{"id": "t1-1", "op": "show-flow", "values": {}}]},
                          {"role": "model", "answer": "done"}))


if __name__ == "__main__":
    unittest.main()
