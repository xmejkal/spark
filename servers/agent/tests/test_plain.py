"""
The agent's plain tests (P1398 round 1): the modules of `spark_agent` that import no LangGraph, on the system's Python
3.9 and the standard library alone. Run from servers/agent: `/usr/bin/python3 -m unittest tests.test_plain`. The
graph's own tests are test_graph.py, which runs only in the agent's venv.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT))

from spark_agent import demo, environment, model, runner, tools  # noqa: E402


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


#: The recorded walk of the demo, as committed.
WALK = AGENT / "recorded" / "button-light.json"
#: The fixture the demo copies.
FIXTURE = AGENT.parent.parent / "tests" / "data" / "breadboard" / "button-light"
#: One call of each tool, with values a model could send: the walk's calls and the rest of the tool list.
EACH_TOOL = (("show-flow", {}), ("show-layout", {"holes": "all"}), ("needs", {}), ("need", {"words": ["button"]}),
             ("match", {}), ("offer", {"key": "build"}), ("list-boards", {}), ("show", {"part_id": "TactileButton"}),
             ("kept", {"words": ["button"]}), ("tally", {}))


class TheToolListTest(unittest.TestCase):
    """The tools of round 1 (P1398): Operations of the catalogue that only read, with no argument a model must not
    set."""

    @classmethod
    def setUpClass(cls):
        cls.tools = tools.tools_of(runner.runner_for(FIXTURE))

    def test_each_tool_is_an_operation_of_the_catalogue_whose_effects_are_reads_alone(self):
        from spark.core.operation import READS
        from spark.operation_catalogue import CATALOGUE
        self.assertEqual({op: (op in CATALOGUE) and set(CATALOGUE[op]().effects) for op in runner.TOOLS},
                         {op: {READS} for op in runner.TOOLS})

    def test_the_model_sees_each_tool_and_no_project_and_no_path_in_any_schema(self):
        from spark.operation_catalogue import CATALOGUE
        paths = {op: {argument.dest for argument in CATALOGUE[op]().arguments if argument.kind is Path} for op in runner.TOOLS}
        self.assertEqual([tool.name for tool in self.tools], list(runner.TOOLS))
        self.assertEqual({tool.name: sorted(paths[tool.name] & set(tool.schema["properties"]) | {"project"} & set(tool.schema["properties"]))
                          for tool in self.tools}, {op: [] for op in runner.TOOLS})

    def test_each_call_of_the_one_list_of_each_tool_fits_its_schema(self):
        by_name = {tool.name: tool for tool in self.tools}
        self.assertEqual({op: by_name[op].misfits(values) for op, values in EACH_TOOL}, {op: [] for op in runner.TOOLS})


class TheRecordingTest(unittest.TestCase):
    """The committed recording (P1398 round 1): it replays to its answer over the walk's tools."""

    def test_the_recording_replays_to_its_answer_and_each_call_fits_its_tools_schema(self):
        walk_tools, recorded, messages = tools.tools_of(runner.runner_for(FIXTURE)), model.RecordedModel.read(WALK), said()
        while not messages[-1].get("answer"):
            messages.append(model.said(recorded.turn(messages, walk_tools)))  # raises on a call that does not fit
        self.assertEqual(messages[-1]["answer"], json.loads(WALK.read_text())["turns"][-1]["answer"])

    def test_the_recording_names_its_goal_and_its_fixture_and_no_path_outside_the_repository(self):
        recording = json.loads(WALK.read_text())
        self.assertEqual((recording["goal"], recording["fixture"]), ("move the button two holes along", "tests/data/breadboard/button-light"))
        self.assertNotIn(str(Path.home()), WALK.read_text())


class TheMaskTest(unittest.TestCase):
    """No envelope of the walk holds the project's, the store's or the home folder's path (P1398, P1430): the policy
    masks each tool's answer, whether its Operation has a mask of its own or none."""

    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.project, cls.store = Path(cls.scratch.name) / "project", Path(cls.scratch.name) / "store"
        shutil.copytree(str(FIXTURE), str(cls.project))
        cls.store.mkdir()
        walk_runner = runner.runner_for(cls.project)  # first, as spark's store module sets a scratch SPARK_HOME at import
        cls.before, os.environ["SPARK_HOME"] = os.environ.get("SPARK_HOME"), str(cls.store)
        from spark.records import store
        cls.home = store.home()
        recorded = [call for turn in json.loads(WALK.read_text())["turns"] for call in turn.get("calls", [])]
        cls.answers = [(call["op"], walk_runner.run(call["op"], call["values"]).envelope) for call in recorded]
        cls.each = [(op, walk_runner.run(op, values).envelope) for op, values in EACH_TOOL]

    @classmethod
    def tearDownClass(cls):
        if cls.before is None:
            os.environ.pop("SPARK_HOME", None)
        else:
            os.environ["SPARK_HOME"] = cls.before
        cls.scratch.cleanup()

    def raw(self, answers):
        """The paths that each answer's JSON holds raw, by op: none, when the mask holds."""
        paths = {str(self.project), str(self.project.resolve()), str(self.store), str(self.store.resolve()), str(Path.home())}
        return {op: sorted(found for found in paths if found in json.dumps(envelope)) for op, envelope in answers}

    def test_the_walks_calls_ran_and_their_envelopes_hold_no_raw_path(self):
        self.assertEqual(self.home, self.store)
        self.assertEqual(([op for op, _ in self.answers], [envelope["status"] for _, envelope in self.answers]),
                         (["show-flow", "show-layout"], ["ok", "ok"]))
        self.assertEqual(self.raw(self.answers), {"show-flow": [], "show-layout": []})

    def test_no_envelope_of_any_tool_holds_a_raw_path(self):
        self.assertEqual(self.raw(self.each), {op: [] for op in runner.TOOLS})

    def test_the_mask_shows_where_it_masked_the_project(self):
        self.assertIn("<project>", json.dumps(dict(self.answers)["show-flow"]))


class TheDemoPlaceTest(unittest.TestCase):
    """The demo's scratch place (P1398 step 3): a copy of the fixture and a store of its own, never the person's."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.place = demo.DemoPlace(Path(self.scratch.name) / demo.PLACE_NAME)

    def tearDown(self):
        self.scratch.cleanup()

    def test_the_place_is_under_the_systems_temp_folder_by_a_fixed_name(self):
        self.assertEqual(demo.PLACE, Path(tempfile.gettempdir()) / "spark-agent-demo")

    def test_prepare_copies_the_fixture_into_project_and_makes_an_empty_store_beside_it(self):
        self.place.prepare(FIXTURE)
        self.assertEqual((sorted(entry.name for entry in self.place.project.iterdir()), list(self.place.store.iterdir())),
                         (sorted(entry.name for entry in FIXTURE.iterdir()), []))

    def test_prepare_again_starts_from_a_fresh_copy(self):
        self.place.prepare(FIXTURE)
        (self.place.project / "left-over").write_text("x")
        self.place.prepare(FIXTURE)
        self.assertFalse((self.place.project / "left-over").exists())

    def test_clean_removes_the_place_and_says_whether_there_was_one(self):
        self.place.prepare(FIXTURE)
        self.assertEqual((self.place.clean(), self.place.root.exists(), self.place.clean()), (True, False, False))

    def test_a_place_by_another_name_is_refused_so_clean_never_removes_a_folder_of_the_persons(self):
        with self.assertRaises(ValueError):
            demo.DemoPlace(Path(self.scratch.name) / "project")


class TheTranscriptTest(unittest.TestCase):
    """The demo's transcript (P1398 step 3): each message as one line, each tool's answer from its masked envelope."""

    def test_each_message_is_one_line_and_a_tools_line_says_its_status_data_and_next_steps(self):
        messages = [{"role": "person", "text": "move it"},
                    {"role": "model", "calls": [{"id": "t1-1", "op": "show-flow", "values": {}}]},
                    {"role": "tool", "id": "t1-1", "op": "show-flow", "envelope": {
                        "status": "ok", "data": {"phases": []}, "problems": [], "unchecked": [],
                        "next": [{"op": "build-board", "argv": ["requirements.json", "--keep", "<project>"], "env": {"SPARK_HOME": "<store>"}}]}},
                    {"role": "model", "calls": [{"id": "t2-1", "op": "show", "values": {"part_id": "x"}}]},
                    {"role": "tool", "id": "t2-1", "op": "show", "envelope": {
                        "status": "problems", "data": None, "problems": [{"sentence": "no part x"}], "unchecked": [], "next": []}},
                    {"role": "model", "answer": "done"}]
        self.assertEqual(demo.transcript(messages), [
            "you: move it",
            "model calls show-flow {}",
            "  show-flow: ok; data: phases; next: build-board requirements.json --keep <project> (SPARK_HOME=<store>)",
            'model calls show {"part_id": "x"}',
            "  show: problems; no part x",
            "model: done"])


if __name__ == "__main__":
    unittest.main()
