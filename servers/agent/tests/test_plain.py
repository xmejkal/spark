"""
The agent's plain tests (P1398 rounds 1 and 2): the modules of `spark_agent` that import no LangGraph, on the system's Python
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

from spark_agent import demo, environment, model, pending, runner, tools  # noqa: E402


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
             ("kept", {"words": ["button"]}), ("tally", {}),
             ("edit-layout", {"part": "TactileButton", "pin": "1.l", "hole": "34t.e", "turn": 90}))


class TheToolListTest(unittest.TestCase):
    """The agent's tools (P1398): Operations of the catalogue that only read, and the one named write, with no
    argument a model must not set."""

    @classmethod
    def setUpClass(cls):
        cls.tools = tools.tools_of(runner.runner_for(FIXTURE))

    def test_each_tool_is_an_operation_of_the_catalogue_whose_effects_are_reads_alone_but_the_one_named_write(self):
        from spark.core.operation import READS, WRITES
        from spark.operation_catalogue import CATALOGUE
        self.assertEqual((runner.TOOLS, runner.WRITE_TOOLS), (runner.READ_TOOLS + ("edit-layout",), ("edit-layout",)))
        self.assertEqual({op: (op in CATALOGUE) and set(CATALOGUE[op]().effects) for op in runner.TOOLS},
                         dict({op: {READS} for op in runner.READ_TOOLS}, **{"edit-layout": {READS, WRITES}}))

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
    """The committed recording (P1398): it replays to the answer of each reply over the walk's tools."""

    def test_the_recording_replays_to_the_answer_of_each_reply_and_each_call_fits_its_tools_schema(self):
        walk_tools, recorded = tools.tools_of(runner.runner_for(FIXTURE)), model.RecordedModel.read(WALK)
        recording = json.loads(WALK.read_text())
        for reply in (pending.YES, pending.NO):
            messages = said()
            while not messages[-1].get("answer"):
                if len(messages) == 1 + len(recording["turns"]):  # after the write's call, the person's reply
                    messages.append({"role": "person", "reply": reply, "key": "edit-layout"})
                messages.append(model.said(recorded.turn(messages, walk_tools)))  # raises on a call that does not fit
            with self.subTest(reply=reply):
                self.assertEqual(messages[-1]["answer"], recording["after_reply"][reply][-1]["answer"])

    def test_the_recording_names_its_goal_and_its_fixture_and_no_path_outside_the_repository(self):
        recording = json.loads(WALK.read_text())
        self.assertEqual((recording["goal"], recording["fixture"]), ("move the button two holes along", "tests/data/breadboard/button-light"))
        self.assertNotIn(str(Path.home()), WALK.read_text())


#: The recorded walk's move, as edit-layout takes it.
MOVE = {"part": "TactileButton", "pin": "1.l", "hole": "34t.e", "turn": 90}
#: The layout record of a project, which edit-layout writes.
EDITS = Path(".spark") / "layout-edits.json"


class TheRecordedRepliesTest(unittest.TestCase):
    """RecordedModel after the person's reply (P1398 round 2): past its turns it replays the turns of the last reply."""

    RECORDING = {"turns": [{"calls": [{"op": "show-flow", "values": {}}]}],
                 "after_reply": {"yes": [{"calls": [{"op": "show-flow", "values": {}}]}, {"answer": "written"}],
                                 "no": [{"answer": "nothing written"}]}}

    def test_the_turns_after_a_yes_are_the_yes_turns_and_after_a_no_the_no_turns(self):
        recorded, first = model.RecordedModel(self.RECORDING), model.ModelTurn((model.ToolCall("t1-1", "show-flow", {}),), None)
        after = said(first) + [{"role": "person", "reply": "no", "key": "x"}, {"role": "person", "reply": "yes", "key": "x"}]
        second = recorded.turn(after, [FLOW])
        self.assertEqual((second, recorded.turn(after + [model.said(second)], [FLOW])),
                         (model.ModelTurn((model.ToolCall("t2-1", "show-flow", {}),), None), model.ModelTurn((), "written")))
        self.assertEqual(recorded.turn(said(first) + [{"role": "person", "reply": "no", "key": "x"}], [FLOW]),
                         model.ModelTurn((), "nothing written"))

    def test_past_the_turns_with_no_reply_or_past_the_replys_turns_is_refused(self):
        recorded, first = model.RecordedModel(self.RECORDING), model.ModelTurn((model.ToolCall("t1-1", "show-flow", {}),), None)
        for messages in (said(first), said(first) + [{"role": "person", "reply": "no", "key": "x"}, model.said(model.ModelTurn((), "nothing written"))]):
            with self.subTest(messages=len(messages)), self.assertRaises(model.RecordingError):
                recorded.turn(messages, [FLOW])


class ThePendingWriteTest(unittest.TestCase):
    """The pending write (P1398 round 2), on a copy of the fixture through spark's real core: the core refuses a write
    with no yes, the dry run is what the person is asked, and the write runs only when its dry run is the same again."""

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.project, store = Path(self.scratch.name) / "project", Path(self.scratch.name) / "store"
        shutil.copytree(str(FIXTURE), str(self.project))
        store.mkdir()
        self.runner = runner.runner_for(self.project)  # first, as spark's store module sets a scratch SPARK_HOME at import
        self.before, os.environ["SPARK_HOME"] = os.environ.get("SPARK_HOME"), str(store)

    def tearDown(self):
        if self.before is None:
            os.environ.pop("SPARK_HOME", None)
        else:
            os.environ["SPARK_HOME"] = self.before
        self.scratch.cleanup()

    def call(self, number, values=None, op="edit-layout"):
        return {"id": "t3-%d" % number, "op": op, "values": dict(MOVE) if values is None else values}

    def test_a_write_is_refused_with_needs_yes_and_its_dry_run_is_the_pending_write_and_nothing_is_written(self):
        messages, waiting = pending.answered(self.runner, [self.call(1)])
        self.assertTrue(pending.needs_yes(messages[0]["envelope"]))
        self.assertEqual((messages[0]["dry_run"]["status"], messages[0]["dry_run"]["data"]["written"]), ("ok", False))
        self.assertEqual({key: waiting[key] for key in ("id", "op", "values", "tell")},
                         {"id": "t3-1", "op": "edit-layout", "values": MOVE, "tell": "Keep TactileButton, pin 1.l, in hole 34t.e on breadboard, turned 90."})
        self.assertEqual([part["id"] for part in waiting["changed"]["parts"]], ["TactileButton", "LedRed5mm", "R1"])
        self.assertFalse((self.project / EDITS).exists())

    def test_a_second_write_in_the_same_turn_is_not_run_and_the_reads_run_as_ever(self):
        led = {"part": "LedRed5mm", "pin": "A", "hole": "41b.f", "turn": 0}
        messages, waiting = pending.answered(self.runner, [self.call(1), self.call(2, {}, "show-flow"), self.call(3, led)])
        self.assertEqual([sorted(message) for message in messages],
                         [["dry_run", "envelope", "id", "op", "role"], ["envelope", "id", "op", "role"], ["id", "not_run", "op", "role"]])
        self.assertEqual((messages[1]["envelope"]["status"], messages[2]["not_run"], waiting["values"]), ("ok", pending.ONE_WRITE, MOVE))

    def test_a_write_whose_dry_run_does_not_stand_asks_nothing(self):
        messages, waiting = pending.answered(self.runner, [self.call(1, dict(MOVE, hole="99t.e"))])
        self.assertEqual((messages[0]["dry_run"]["status"] != "ok", waiting), (True, None))

    def test_needs_yes_reads_the_code_and_never_the_prose(self):
        refusal = {"status": "could-not-run", "problems": [], "unchecked": [{"code": "needs_yes", "sentence": "x"}]}
        other = {"status": "could-not-run", "problems": [], "unchecked": [{"code": "not_served", "sentence": "writes, and needs yes"}]}
        self.assertEqual((pending.needs_yes(refusal), pending.needs_yes(other), pending.needs_yes({"status": "ok"})), (True, False, False))

    def test_the_question_is_the_cores_asked_of_the_person_yes_or_no_with_the_dry_runs_tell(self):
        _, waiting = pending.answered(self.runner, [self.call(1)])
        question = pending.question_of(waiting)
        self.assertEqual({key: question[key] for key in ("key", "kind", "asked_of", "why")},
                         {"key": "edit-layout", "kind": "yes_no", "asked_of": "person", "why": waiting["tell"]})
        self.assertEqual(question["text"], pending.QUESTION % "edit-layout")

    def test_only_true_is_a_yes_and_anything_else_drops_the_pending_write(self):
        _, waiting = pending.answered(self.runner, [self.call(1)])
        self.assertEqual(pending.replied(waiting, True), {"messages": [{"role": "person", "reply": "yes", "key": "edit-layout"}], "pending": waiting})
        for reply in (False, "yes", 1, None):
            with self.subTest(reply=reply):
                self.assertEqual(pending.replied(waiting, reply), {"messages": [{"role": "person", "reply": "no", "key": "edit-layout"}], "pending": None})

    def test_the_write_after_a_yes_writes_exactly_the_dry_runs_move(self):
        _, waiting = pending.answered(self.runner, [self.call(1)])
        message, again = pending.written(self.runner, waiting)
        self.assertEqual((message["envelope"]["status"], message["envelope"]["data"]["written"], again), ("ok", True, None))
        kept = json.loads((self.project / EDITS).read_text())["surfaces"]["breadboard"]["parts"]
        self.assertEqual(kept, [{"hole": "34t.e", "part": "TactileButton", "pin": "1.l", "turn": 90}])

    def test_a_layout_changed_since_the_question_writes_nothing_and_asks_again_with_the_new_dry_run(self):
        _, waiting = pending.answered(self.runner, [self.call(1)])
        self.runner.run("edit-layout", dict(MOVE, hole="36t.e"), yes=True)  # another hand moved the button meanwhile
        record = (self.project / EDITS).read_text()
        message, again = pending.written(self.runner, waiting)
        self.assertEqual(((self.project / EDITS).read_text(), sorted(message), message["changed_since"]),
                         (record, ["changed_since", "dry_run", "id", "op", "role"], True))
        self.assertEqual((again["tell"], again["values"]), (waiting["tell"], MOVE))
        self.assertNotEqual(again["changed"], waiting["changed"])

    def test_a_recheck_that_no_longer_stands_closes_the_walk_with_sparks_own_nothing_was_written(self):
        _, waiting = pending.answered(self.runner, [self.call(1)])
        self.runner.run("edit-layout", {"part": "LedRed5mm", "pin": "A", "hole": "35b.f", "turn": 0}, yes=True)
        message, again = pending.written(self.runner, waiting)
        closing = pending.closing(message, again)
        self.assertEqual((again, closing["role"]), (None, pending.SPARK))
        self.assertEqual(closing["answer"], "Nothing was written: your layout edit is not kept, so spark placed it: pick a free "
                                            "hole: 34b.f holds LedRed5mm C")

    def test_a_write_that_wrote_or_a_question_asked_again_closes_nothing(self):
        _, waiting = pending.answered(self.runner, [self.call(1)])
        self.assertIsNone(pending.closing({"role": "tool", "dry_run": {}, "changed_since": True}, waiting))
        self.assertIsNone(pending.closing(*pending.written(self.runner, waiting)))
        refused = {"status": "problems", "data": {"written": False},
                   "problems": [{"code": "x", "sentence": "the hole is taken", "fix": "pick a free hole"}], "unchecked": []}
        self.assertEqual(pending.closing({"role": "tool", "envelope": refused}, None)["answer"],
                         "Nothing was written: the hole is taken (fix: pick a free hole)")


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
        cls.dry = pending.dry_run(walk_runner, {"op": "edit-layout", "values": MOVE})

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
                         (["show-flow", "show-layout", "edit-layout"], ["ok", "ok", "could-not-run"]))
        self.assertEqual(self.raw(self.answers), {"show-flow": [], "show-layout": [], "edit-layout": []})

    def test_the_writes_dry_run_holds_no_raw_path_and_its_next_names_the_masked_project(self):
        self.assertEqual((self.raw([("edit-layout", self.dry)]), self.dry["status"]), ({"edit-layout": []}, "ok"))
        self.assertIn("<project>", self.dry["next"][0]["argv"])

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

    def test_the_checkpoints_are_a_file_in_the_places_own_store(self):
        self.assertEqual(self.place.checkpoints, self.place.store / "agent" / "checkpoints.sqlite")

    def test_the_moved_parts_line_is_show_layouts_own_line_of_it(self):
        self.place.prepare(FIXTURE)
        agent_runner = runner.runner_for(self.place.project)
        self.assertEqual(demo.part_line(agent_runner, "TactileButton"), "TactileButton, turned 90: 1.l in 32t.e, 2.l in 30t.e, 1.r in 32b.f, 2.r in 30b.f")
        self.assertIsNone(demo.part_line(agent_runner, "NoSuchPart"))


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

    def test_the_write_the_reply_and_what_was_not_run_have_lines_of_their_own(self):
        refusal = {"status": "could-not-run", "data": None, "problems": [], "next": [],
                   "unchecked": [{"code": "needs_yes", "sentence": "edit-layout writes, and this frontend runs a write only with yes"}]}
        dry = {"status": "ok", "problems": [], "unchecked": [], "next": [],
               "data": {"tell": "Keep B in 34t.e.", "changed": {"parts": [{"id": "B"}, {"id": "R1"}], "joins": []}}}
        messages = [{"role": "tool", "id": "t3-1", "op": "edit-layout", "envelope": refusal, "dry_run": dry},
                    {"role": "tool", "id": "t3-2", "op": "edit-layout", "not_run": pending.ONE_WRITE},
                    {"role": "person", "reply": "yes", "key": "edit-layout"},
                    {"role": "tool", "id": "t3-1", "op": "edit-layout", "dry_run": dry, "changed_since": True},
                    {"role": "spark", "answer": "Nothing was written: the hole is taken"}]
        self.assertEqual(demo.transcript(messages), [
            "  edit-layout: could-not-run; edit-layout writes, and this frontend runs a write only with yes",
            "  edit-layout, dry run: ok; Keep B in 34t.e.; moves B, R1",
            "  edit-layout: " + pending.ONE_WRITE,
            "you: yes",
            "  edit-layout, dry run again, as the project changed since the question: ok; Keep B in 34t.e.; moves B, R1",
            "spark: Nothing was written: the hole is taken"])


if __name__ == "__main__":
    unittest.main()
