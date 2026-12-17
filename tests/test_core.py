"""P442 (#587, W3-3): the core contract, with a toy Operation and no spark area imported: the result, the error, the codes."""

import ast
import contextlib
import copy
import errno
import io
import json
import os
import pickle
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
from fakes import FakeDeployRecordStore, FakeFollowUp, FakeOutsideWorld, FakeReporter, FakeToolFinder  # noqa: E402
from spark.core import codes, outcomes, renderers  # noqa: E402
from spark.core.codes import Code  # noqa: E402
from spark.core.cli import (DEFAULT_RUN, FOLLOW_FAILED_MESSAGE, REFRESH_FAILED_MESSAGE, HelpText, RunOptions, TextReport,  # noqa: E402
                             refreshes, run_cli, run_operation)
from spark.core.renderers import FlatJsonLine, FixFlatJsonLine, FullEnvelope, JsonDocument, JsonEnvelope, copy_line, shell_word, step_command  # noqa: E402
from spark.core.errors import SparkError, denied_path, permission_denied  # noqa: E402
from spark.core.events import BEGIN, LINE, Event, Reporter, TerminalReporter  # noqa: E402
from spark.core.view_reporter import TextViewReporter  # noqa: E402
from spark.core.operation import ASKS, COMMON_ARGUMENTS, JSON_DEST, READS, RUNS, WRITES, Argument, Operation  # noqa: E402
from spark.core.follow_up import STEP_LINE, FollowUp  # noqa: E402
from spark.core.privacy import PastedLine, Privacy  # noqa: E402
from spark.core.outside import (OutsideWorld, ProgramRunner, build_bare_outside_world, build_outside_world, child_environment,  # noqa: E402
                                refuse_replies)
from spark.core.replies import AGENT, VALUE, GivenReplyStrategy, Question, Reply  # noqa: E402
from spark.core.result import MARK_STOP, Finding, Headline, NextStep, OperationResult, envelope_item, output_schema  # noqa: E402

PROBLEM = Finding(outcomes.PROBLEMS, "flash", "flash_differs", "the flash differs", "accept it")
UNCHECKED = Finding(outcomes.COULD_NOT_RUN, None, "field_unknown", "flash unknown", "unknown is not a pass")
NEED = Code("need_unknown", "the project has no need of that id", "drop a need that --needs lists")
#: P853: the modules that rebuild a value with `type(value)(...)`, each with why the value is no str that may hold a Code.
TYPE_REBUILDS = {"scripts/spark/records/tool_finder.py": "rebuilds a ToolError with its own class, an exception, never a str"}


def rebuilds_with_its_type(call):
    """P853, P935: `call` makes a value again with the type of another, `type(x)(...)` or `x.__class__(...)`."""
    by_type = isinstance(call.func, ast.Call) and getattr(call.func.func, "id", None) == "type"
    return by_type or isinstance(call.func, ast.Attribute) and call.func.attr == "__class__"


STEP = NextStep("deploy", ["--project", "p", "--token", "t"], "erases the flash", ["deletes", "writes"], True)


class OperationResultTest(unittest.TestCase):
    def test_ok(self):
        result = OperationResult({"port": "/dev/x"}, lines=["  port /dev/x"])
        envelope = result.to_envelope("look", "look")
        self.assertEqual((result.status(), envelope["status"], envelope["data"], envelope["problems"], envelope["unchecked"]),
                         (outcomes.OK, outcomes.OK, {"port": "/dev/x"}, [], []))
        self.assertEqual((envelope["tool"], envelope["op"], envelope["next"]), ("look", "look", []))
        self.assertNotIn("notes", envelope)

    def test_problems(self):
        result = OperationResult(None, [PROBLEM])
        envelope = result.to_envelope("look", "look")
        self.assertEqual((result.status(), envelope["status"]), (outcomes.PROBLEMS, outcomes.PROBLEMS))
        self.assertEqual(envelope["problems"], [{"subject": "flash", "code": "flash_differs", "sentence": "the flash differs", "fix": "accept it"}])
        self.assertEqual(list(envelope["problems"][0]), ["subject", "code", "sentence", "fix"])  # the goldens compare bytes

    def test_could_not_run(self):
        result = OperationResult(None, [UNCHECKED])
        envelope = result.to_envelope("look", "look")
        self.assertEqual((result.status(), envelope["status"]), (outcomes.COULD_NOT_RUN, outcomes.COULD_NOT_RUN))
        self.assertEqual(envelope["unchecked"], [{"code": "field_unknown", "sentence": "flash unknown", "fix": "unknown is not a pass"}])
        self.assertEqual(list(envelope["unchecked"][0]), ["code", "sentence", "fix"])

    def test_an_unchecked_item_has_a_subject_only_when_one_is_set(self):
        # P464: a missing fact says what it lacks; the unchecked Findings of today pass None, so the goldens keep their bytes
        named = UNCHECKED._replace(subject="pin_roles.onboard_led.active_level")
        self.assertEqual(list(envelope_item(named)), ["subject", "code", "sentence", "fix"])
        self.assertEqual(list(envelope_item(UNCHECKED)), ["code", "sentence", "fix"])
        self.assertEqual(OperationResult(None, [named]).to_envelope("look", "look")["unchecked"], [envelope_item(named)])
        self.assertEqual(envelope_item(PROBLEM._replace(subject=None))["subject"], None)

    def test_an_unchecked_finding_never_gives_ok(self):
        self.assertEqual(OperationResult(None, [PROBLEM, UNCHECKED]).status(), outcomes.PROBLEMS)
        self.assertEqual(OperationResult({"a": 1}, [UNCHECKED], [STEP], ["a line"]).status(), outcomes.COULD_NOT_RUN)
        for severity in (outcomes.PROBLEMS, outcomes.COULD_NOT_RUN):
            self.assertNotEqual(OperationResult(None, [PROBLEM._replace(severity=severity)]).status(), outcomes.OK)

    def test_a_next_step_prints_env_only_when_given(self):
        env = {"SPARK_HOME": "/my store"}
        envelope = OperationResult(None, [], [STEP, STEP._replace(env=env)]).to_envelope("look", "look")
        self.assertNotIn("env", envelope["next"][0])
        self.assertEqual(envelope["next"][1]["env"], env)
        self.assertEqual(list(envelope["next"][1])[-1], "env")

    def test_a_next_step_prints_as_outcomes_step_does_with_needs_person_only_when_given(self):
        envelope = OperationResult(None, [], [STEP, STEP._replace(needs_person=True)]).to_envelope("look", "look")
        self.assertEqual(envelope["next"][0], outcomes.step("deploy", ["--project", "p", "--token", "t"], "erases the flash", ["deletes", "writes"], True))
        self.assertNotIn("needs_person", envelope["next"][0])
        self.assertTrue(envelope["next"][1]["needs_person"])

    def test_the_first_fix_is_the_fix_of_the_first_finding_that_has_one(self):
        # P1055 (O2): no Finding, or only an empty fix, gives None, never ""
        self.assertIsNone(OperationResult(None).first_fix())
        self.assertIsNone(OperationResult(None, [UNCHECKED._replace(fix="")]).first_fix())
        self.assertEqual(OperationResult(None, [UNCHECKED._replace(fix=""), PROBLEM, UNCHECKED]).first_fix(), PROBLEM.fix)

    def test_notes_are_a_key_only_when_given(self):
        self.assertEqual(OperationResult(None, notes=["said"]).to_envelope("deploy", "deploy")["notes"], ["said"])
        self.assertNotIn("notes", OperationResult(None).to_envelope("deploy", "deploy"))


class SparkErrorTest(unittest.TestCase):
    def test_it_carries_its_code_its_fix_and_a_status_that_is_could_not_run_unless_given(self):
        error = SparkError("no %s here", "tool", code="tool_missing", fix="install it")
        self.assertEqual((str(error), error.code, error.fix, error.status), ("no tool here", "tool_missing", "install it", outcomes.COULD_NOT_RUN))
        self.assertEqual(SparkError("x", code="c", fix="f", status=outcomes.PROBLEMS).status, outcomes.PROBLEMS)

    def test_a_value_in_its_sentence_stays_on_one_line(self):
        self.assertEqual(str(SparkError("%s is missing", "a\nb", code="c", fix="f")), "a?b is missing")

    def test_its_fix_is_the_codes_unless_one_is_given_and_a_plain_str_code_with_none_is_a_type_error(self):
        # P853
        self.assertEqual((SparkError("x", code=NEED).fix, SparkError("x", code=NEED, fix="given").fix), (NEED.fix, "given"))
        with self.assertRaisesRegex(TypeError, "^the code 'tool_missing' holds no fix: give fix=, or make it a Code$"):
            SparkError("x", code="tool_missing")

    def test_a_code_whose_fix_is_a_template_takes_no_default_fix(self):
        # P935: a raise without the template's values fails here, never as a raw %s in the JSON
        bad = Code("x_bad", "m", "%s --help")
        with self.assertRaisesRegex(TypeError, "^the fix of 'x_bad' is a template: give fix=, filled with its values$"):
            SparkError("x", code=bad)
        with self.assertRaisesRegex(TypeError, "^the fix of 'x_bad' is a template"):
            Finding.of(outcomes.COULD_NOT_RUN, None, bad, "s")
        self.assertEqual(SparkError("x", code=bad, fix=bad.fix % "x.py").fix, "x.py --help")


class FindingTest(unittest.TestCase):
    def test_a_finding_of_a_code_takes_its_fix_unless_one_is_given_and_a_plain_str_code_with_none_is_a_type_error(self):
        # P853
        self.assertEqual(Finding.of(outcomes.PROBLEMS, "light", NEED, "no need called light"),
                         Finding(outcomes.PROBLEMS, "light", "need_unknown", "no need called light", "drop a need that --needs lists"))
        self.assertEqual(Finding.of(outcomes.PROBLEMS, None, NEED, "s", "given").fix, "given")
        with self.assertRaisesRegex(TypeError, "^the code 'flash_differs' holds no fix"):
            Finding.of(outcomes.PROBLEMS, None, "flash_differs", "s")


class CodesTest(unittest.TestCase):
    def test_the_table_holds_each_constant_of_the_module_once_with_a_sentence(self):
        # P935: a variant is a second constant of the same word, so the constants are no longer the table's words one to
        # one (it pinned `sorted(constants.values()) == sorted(codes.CODES)`); each constant is a Code whose word the
        # table holds with that Code's meaning, and each word of the table is the constant named by the word
        constants = {name: value for name, value in vars(codes).items() if name.isupper() and isinstance(value, str)}
        self.assertEqual([name for name, value in constants.items() if not isinstance(value, Code) or codes.CODES.get(value) != value.meaning], [])
        self.assertEqual([code for code in codes.CODES if constants.get(code.upper()) is not code], [])
        sentences = list(codes.CODES.values())
        self.assertTrue(all(sentence.strip() for sentence in sentences))
        self.assertEqual(len(set(sentences)), len(sentences))

    def test_the_core_codes_are_its_own_crash_bad_argument_undeclared_effect_and_the_reply_codes(self):
        self.assertEqual(sorted(codes.CODES), ["bad_argument", "bad_reply", "crash", "input_unreadable", "needs_reply", "needs_yes",
                                               "not_served", "permission_denied", "undeclared_effect", "unknown_reply",
                                               "write_running"])

    def test_a_frontend_s_refusals_are_codes_with_their_fix_and_the_variants_share_their_parent_s_word(self):
        # P1402: a run that a frontend does not serve, and values that are no JSON object or that no Argument takes. Each
        # is pinned to its literal word, meaning and fix: a variant keeps its parent's word and meaning, no fix is a
        # template, and none names a command or a route, since a core fix is every frontend's. P1430: a write sent with
        # no yes has its own word, so an agent tells it from the other refusals by the code and never by the fix's prose
        served, bad = "a run that this frontend does not serve", "an argument that the script cannot run with"
        self.assertEqual([(type(code), str(code), code.meaning, code.fix)
                          for code in (codes.NOT_SERVED, codes.NOT_SERVED_PATH, codes.NEEDS_YES, codes.NOT_SERVED_NO_PRESET,
                                       codes.NOT_SERVED_BEYOND_WRITES, codes.BAD_ARGUMENT_VALUES)],
                         [(Code, "not_served", served, "pick one of the operations this frontend lists"),
                          (Code, "not_served", served, "leave the path out, or give one inside the project where this frontend takes paths"),
                          (Code, "needs_yes", "a run that writes, which this frontend runs only with the person's yes",
                           "ask the person, then send the run again with yes set to true"),
                          (Code, "not_served", served, "run the operation where you name its folder yourself: this frontend sets the project, and the operation takes none"),
                          (Code, "not_served", served, "run the operation where it may run programs, touch a board or fetch: this frontend serves reads and writes only"),
                          (Code, "bad_argument", bad, "give the values as the operation's input schema lists them")])


class CodeTest(unittest.TestCase):
    """P853: a Code is its word as a key, in a comparison and in JSON, and it keeps its meaning and its fix."""

    def test_it_is_its_word_as_a_key_in_a_comparison_and_in_json(self):
        self.assertEqual((NEED, hash(NEED), {NEED: 1}["need_unknown"]), ("need_unknown", hash("need_unknown"), 1))
        self.assertEqual(json.dumps({NEED: NEED}), '{"need_unknown": "need_unknown"}')
        self.assertEqual((NEED.meaning, NEED.fix), ("the project has no need of that id", "drop a need that --needs lists"))

    def test_a_copy_a_deepcopy_and_a_pickle_keep_its_meaning_and_its_fix(self):
        for again in (copy.copy(NEED), copy.deepcopy(NEED), pickle.loads(pickle.dumps(NEED))):
            self.assertEqual((type(again), again, again.meaning, again.fix), (Code, NEED, NEED.meaning, NEED.fix))

    def test_the_privacy_step_masks_it_as_any_str(self):
        privacy = Privacy.of("/p", None, "/h", ())
        self.assertEqual(privacy.masked({"code": NEED, "where": "/p/x"}), {"code": "need_unknown", "where": "x"})

    def test_no_module_rebuilds_a_value_with_its_own_type_but_the_listed_ones(self):
        # P853: privacy.Replacer did, and a Refusal raised TypeError; a str that may hold a Code is never rebuilt so
        rebuilt = {path.relative_to(ROOT).as_posix() for path in (ROOT / "scripts" / "spark").rglob("*.py")
                   for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.Call) and rebuilds_with_its_type(node)}
        self.assertEqual(sorted(rebuilt), sorted(TYPE_REBUILDS))

    def test_the_rebuild_scan_sees_type_of_a_value_and_its_class_attribute(self):
        # P935: P853's review, row 9
        calls = [node for node in ast.walk(ast.parse("type(x)(y)\nx.__class__(y)\ntype(x)\nx.copy(y)")) if isinstance(node, ast.Call)]
        self.assertEqual([ast.unparse(node) for node in calls if rebuilds_with_its_type(node)], ["type(x)(y)", "x.__class__(y)"])


class TheDeniedPathTest(unittest.TestCase):
    """P1802: `denied_path` names the folder or file the system refused, `permission_denied` is the refusal that says it."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        (self.folder / "sub").mkdir()
        self.file = self.folder / "sub" / "project.json"
        self.file.write_text("{}")

    def test_the_first_folder_that_refuses_is_named_not_the_file(self):
        refuses = lambda folder, mode: Path(folder) != self.folder / "sub"  # noqa: E731
        self.assertEqual(denied_path(self.file, refuses), self.folder / "sub")

    def test_when_every_folder_passes_an_existing_file_is_named(self):
        self.assertEqual(denied_path(self.file, lambda folder, mode: True), self.file)

    def test_when_every_folder_passes_a_file_that_is_not_there_names_its_folder(self):
        self.assertEqual(denied_path(self.folder / "sub" / "new.json", lambda folder, mode: True), self.folder / "sub")

    def test_the_refusal_has_the_code_names_the_path_and_the_fix_holds_it_on_one_line(self):
        refused = permission_denied(PermissionError(errno.EACCES, "Permission denied", str(self.file) + "\nx"))
        self.assertEqual((refused.code, refused.status), ("permission_denied", outcomes.COULD_NOT_RUN))
        self.assertIn("spark has no permission to open ", str(refused))
        self.assertIn(str(self.folder / "sub"), refused.fix)
        self.assertNotIn("\n", str(refused) + refused.fix)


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


class Told(Toy):
    summary = "The toy's own sentence."
    details = "The toy's own paragraph."


class TheHelpTextTest(unittest.TestCase):
    """P481: `parser_for` takes the Operation's summary and details, and a CLI's own text where it gives one."""

    def parsed(self, text, operation):
        from spark.core.cli import parser_for
        parser = parser_for(text, operation)
        return parser.description, parser.epilog

    def test_a_clis_own_sentence_beats_the_operations_summary(self):
        self.assertEqual(self.parsed(HelpText("x", "own sentence"), Told())[0], "own sentence")

    def test_no_sentence_of_its_own_takes_the_operations_summary(self):
        self.assertEqual(self.parsed(HelpText("x"), Told())[0], "The toy's own sentence.")

    def test_the_details_stand_before_the_clis_text_after_one_blank_line(self):
        self.assertEqual(self.parsed(HelpText("x", epilog="Exit codes."), Told())[1], "The toy's own paragraph.\n\nExit codes.")

    def test_no_details_and_no_text_give_no_epilog(self):
        self.assertIsNone(self.parsed(HelpText("x", "s", None), Toy())[1])
        self.assertIsNone(self.parsed(HelpText("x", "s", ""), Toy())[1])

    def test_one_of_the_two_gives_that_one_alone(self):
        self.assertEqual(self.parsed(HelpText("x", "s", "Exit codes."), Toy())[1], "Exit codes.")
        self.assertEqual(self.parsed(HelpText("x", "s", None), Told())[1], "The toy's own paragraph.")
        self.assertEqual(self.parsed(HelpText("x", "s", ""), Told())[1], "The toy's own paragraph.")


class TheValuesOfTest(unittest.TestCase):
    """P1030: `values_of` is the core's one parse of an argv, for the CLI and for a step spark runs itself."""

    def test_it_gives_the_values_without_the_json_flag_and_the_flag_apart(self):
        from spark.core.cli import values_of

        class File(Toy):
            arguments = (Argument(("requirements",), "requirements", str, "a requirements.json", nargs="?"), COMMON_ARGUMENTS["json"])
        self.assertEqual(values_of(File(), ["r.json", "--json"]), ({"requirements": "r.json"}, True))
        self.assertEqual(values_of(File(), []), ({"requirements": None}, False))

    def test_an_argument_left_out_keeps_its_own_default_object(self):
        from spark.core.cli import values_of
        default = object()

        class Kept(Toy):
            arguments = (Argument(("--file",), "file", str, "a file", default), COMMON_ARGUMENTS["json"])
        self.assertIs(values_of(Kept(), [])[0]["file"], default)

    def test_a_bad_argv_raises_bad_argument(self):
        from spark.core.cli import values_of
        from spark.core.outcomes import BadArgumentError
        with self.assertRaises(BadArgumentError):
            values_of(Toy(), ["--nonsense"])


class Shapes(Toy):
    """Operation: the toy of each argument shape a frontend's values take (P1263): a positional, a counted flag of two and
    one of one or more, a repeated flag, a bool, an int with a default, and a payload at index 0 and at index 1."""

    name = "shapes"
    arguments = (Argument(("source",), "source", str, "a positional", required=True),
                 Argument(("--pair",), "pair", str, "a counted flag of two", nargs=2),
                 Argument(("--words",), "words", str, "a counted flag of one or more", nargs="+"),
                 Argument(("--label",), "labels", str, "a repeated flag", repeats=True),
                 Argument(("--loud",), "loud", bool, "a bool"),
                 Argument(("--count",), "count", int, "an int", 3),
                 Argument(("--items",), "items", str, "a payload at index 0", payload=0),
                 Argument(("--part-and-facts",), "part_and_facts", str, "a payload at index 1", nargs=2, payload=1),
                 COMMON_ARGUMENTS["project"], COMMON_ARGUMENTS["json"])


class ThePutPayloadsTest(unittest.TestCase):
    """P1263: `_put_payloads` puts each payload object back where `_argv_of` wrote its token, and only there."""

    def test_each_token_gets_the_object_at_its_index(self):
        from spark.core.cli import PAYLOAD_TOKEN, _put_payloads
        parsed = {"source": "s", "items": PAYLOAD_TOKEN, "part_and_facts": ["led", PAYLOAD_TOKEN], "count": 3}
        given = {"items": {"id": "a"}, "part_and_facts": ["led", {"pin": 2}]}
        self.assertEqual(_put_payloads(Shapes(), parsed, given),
                         {"source": "s", "items": {"id": "a"}, "part_and_facts": ["led", {"pin": 2}], "count": 3})

    def test_a_token_that_is_not_the_payload_token_stays(self):
        from spark.core.cli import _put_payloads
        parsed = {"source": "s", "items": "items.json", "part_and_facts": ["led", "facts.json"]}
        given = {"items": {"id": "a"}, "part_and_facts": ["led", {"pin": 2}]}
        self.assertEqual(_put_payloads(Shapes(), dict(parsed, part_and_facts=["led", "facts.json"]), given), parsed)

    def test_the_payload_token_names_no_file_and_is_not_stdin(self):
        from spark.core.cli import PAYLOAD_TOKEN
        self.assertNotEqual(PAYLOAD_TOKEN, "-")
        self.assertFalse(Path(PAYLOAD_TOKEN).exists())


class TheCheckedValuesTest(unittest.TestCase):
    """P1263: `checked_values` gives a frontend's values back as the Operation's own parser takes them, or refuses them
    with `BadArgumentError`, and reads no payload."""

    GIVEN = {"source": "src", "pair": ["a", "b"], "words": ["x", "y"], "labels": ["k=v", "-odd"], "loud": True, "count": 7,
             "items": {"id": "a"}, "part_and_facts": ["led", {"pin": 2}], "project": Path("p")}

    def checked(self, values, operation=None):
        from spark.core.cli import checked_values
        return checked_values(operation or Shapes(), values)

    def test_every_shape_comes_back_as_it_went_and_the_payloads_are_the_objects_handed(self):
        checked = self.checked(dict(self.GIVEN))
        self.assertEqual(checked, self.GIVEN)
        self.assertIs(checked["items"], self.GIVEN["items"])

    def test_what_is_left_out_gets_the_parser_s_default(self):
        self.assertEqual(self.checked({"source": "s"}), {"source": "s", "pair": None, "words": None, "labels": None, "loud": False,
                                                         "count": 3, "items": None, "part_and_facts": None, "project": Path(".")})
        self.assertEqual(self.checked({"source": "s", "loud": False, "count": None})["count"], 3)

    def test_an_own_argument_left_out_is_refused_unless_it_takes_nargs_question_mark_is_P1822(self):
        class Own(Toy):
            name = "own"
            arguments = (Argument(("--own",), "words", str, "w", nargs="+"), COMMON_ARGUMENTS["json"])

        class Maybe(Toy):
            name = "maybe"
            arguments = (Argument(("--maybe",), "part", str, "p", nargs="?"), COMMON_ARGUMENTS["json"])

        from spark.core.outcomes import BadArgumentError
        with self.assertRaises(BadArgumentError) as caught:
            self.checked({}, Own())
        self.assertIn("needs `words`: give it and run again (w)", str(caught.exception))
        self.assertEqual(self.checked({"words": ["a"]}, Own()), {"words": ["a"]})
        self.assertIsNone(self.checked({}, Maybe())["part"])

    def test_a_value_a_json_client_sends_parses_back_to_the_argument_s_kind(self):
        checked = self.checked({"source": "s", "count": "8", "project": "here"})
        self.assertEqual((checked["count"], checked["project"]), (8, Path("here")))

    def test_an_argument_s_own_default_object_is_left_out_and_comes_back(self):
        default = object()

        class Kept(Toy):
            arguments = (Argument(("--file",), "file", str, "a file", default), COMMON_ARGUMENTS["json"])
        self.assertIs(self.checked({"file": default}, Kept())["file"], default)

    def test_a_one_value_flag_takes_a_value_that_starts_with_a_dash(self):
        self.assertEqual(self.checked({"source": "s", "project": "-weird"})["project"], Path("-weird"))

    def test_each_refusal_is_a_bad_argument(self):
        from spark.core.outcomes import BadArgumentError
        refused = {"an unknown key": {"source": "s", "nonsense": 1}, "json": {"source": "s", "json": True},
                   "a positional with a dash": {"source": "-s"}, "a counted item with a dash": {"source": "s", "words": ["-b"]},
                   "a counted item that argparse takes as a number": {"source": "s", "words": ["-1"]},
                   "a positional that argparse takes as a number": {"source": "-1"},
                   "a bool given yes": {"source": "s", "loud": "yes"},
                   "a JSON bool for a value that is no bool": {"source": True}, "a list for a one-value flag": {"source": "s", "count": [1]},
                   "a dict for a one-value flag": {"source": "s", "project": {"a": 1}},
                   "a str for a payload": {"source": "s", "items": "items.json"},
                   "a str for a counted payload": {"source": "s", "part_and_facts": ["led", "facts.json"]},
                   "a str for a counted flag": {"source": "s", "words": "xy"}, "a bad int": {"source": "s", "count": "many"}}
        for why, values in refused.items():
            with self.subTest(why=why), self.assertRaises(BadArgumentError):
                self.checked(values)

    def test_no_payload_is_read_from_stdin(self):
        import io
        stdin, sys.stdin = sys.stdin, io.StringIO('{"read": "from stdin"}')
        try:
            checked, left = self.checked(dict(self.GIVEN)), sys.stdin.read()
        finally:
            sys.stdin = stdin
        self.assertEqual((checked["items"], left), ({"id": "a"}, '{"read": "from stdin"}'))


class Screened(Toy):
    """The toy with one argument that only a screen's tool presets (P2037 #2894)."""

    arguments = Toy.arguments + (Argument(("--secret",), "secret", bool, "for a screen only", screen_only=True),)

    def run(self, project, what, left, right, secret, *, outside):
        return OperationResult({"secret": secret}, lines=["secret %s" % secret])


class TheScreenOnlyArgumentTest(unittest.TestCase):
    """`screen_only`: the parser keeps it, `--help` does not name it, `run_cli` refuses its parsed value, and the catalogue runner's argv parses."""

    def run_screened(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_cli(TEXT, Screened(), list(argv), outside_builder=None, outside=FakeOutsideWorld())
        return code, out.getvalue(), err.getvalue()

    def test_the_command_line_refuses_it_by_its_flag_and_by_an_abbreviation(self):
        for flag in ("--secret", "--sec"):
            with self.subTest(flag):
                code, out, _ = self.run_screened(flag, "--json")
                self.assertEqual((code, json.loads(out)["unchecked"][0]["code"]), (2, "bad_argument"))
        self.assertEqual(self.run_screened("--what", "ok")[:2], (0, "secret False\n"))

    def test_help_does_not_name_it(self):
        out = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(out):
            run_cli(TEXT, Screened(), ["--help"], outside_builder=None)
        self.assertNotIn("secret", out.getvalue())
        self.assertIn("--what", out.getvalue())

    def test_the_schema_of_the_values_leaves_it_out(self):
        self.assertNotIn("secret", Screened().input_schema()["properties"])
        self.assertIn("what", Screened().input_schema()["properties"])

    def test_the_catalogue_runner_s_round_trip_still_parses_it(self):
        from spark.core.cli import checked_values
        self.assertIs(checked_values(Screened(), {"secret": True})["secret"], True)


class TheBuilderRefusesTest(unittest.TestCase):
    """P913: a SparkError raised while the outside is built says one line on stderr, in text and with --json."""

    @staticmethod
    def _refusing(project, effects, reporter, values):
        raise SparkError("the replies file %s cannot be read", "/p/none.json", code="bad_argument", fix="run once without --replies")

    def test_each_renderer_in_both_modes_says_the_path_the_code_and_the_fix_once_on_stderr(self):
        import contextlib
        import io

        class Flat(Toy):
            json_renderer = FixFlatJsonLine
        for operation in (Toy(), Flat()):
            for argv in ([], ["--json"]):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = run_cli(TEXT, operation, argv, outside_builder=self._refusing)
                self.assertEqual((code, err.getvalue()), (2, "the replies file /p/none.json cannot be read (bad_argument); fix: run once without --replies\n"),
                                 (type(operation).__name__, argv))


class RunCliTest(unittest.TestCase):
    def test_ok_prints_the_lines_without_json_and_the_envelope_with_it_and_exits_0(self):
        self.assertEqual(cli("--what", "ok", "--left"), (0, "  what   ok\n  left   True\n", ""))
        code, out, err = cli("--what", "ok", "--json")
        envelope = json.loads(out)
        self.assertEqual((code, err, envelope["status"], envelope["data"], envelope["next"][0]["op"]), (0, "", "ok", {"what": "ok", "tool": "esptool"}, "deploy"))
        self.assertEqual(sorted(envelope), sorted(["envelope", "tool", "op", "status", "data", "problems", "unchecked", "next", "truncated"]))

    def test_problems_exits_1_and_the_diagnostics_go_to_stderr_in_both_modes(self):
        self.assertEqual(cli("--what", "problems"), (1, "  what   problems\n  left   False\n", "an aside\n"))
        code, out, err = cli("--what", "problems", "--json")
        self.assertEqual((code, json.loads(out)["problems"][0]["code"], err), (1, "flash_differs", "an aside\n"))

    def test_could_not_run_exits_2(self):
        code, out, _ = cli("--what", "unchecked", "--json")
        self.assertEqual((code, json.loads(out)["status"], json.loads(out)["unchecked"][0]["code"]), (2, "could-not-run", "field_unknown"))

    def test_a_bad_flag_is_an_envelope_with_json_and_the_usage_without(self):
        code, out, err = cli("--left", "--right", "--json")
        envelope = json.loads(out)
        self.assertEqual((code, err, envelope["status"], envelope["data"], envelope["problems"]), (2, "", "could-not-run", None, []))
        self.assertEqual([(item["code"], item["fix"]) for item in envelope["unchecked"]], [("bad_argument", "toy.py --help lists the arguments")])
        self.assertIn("not allowed with argument", envelope["unchecked"][0]["sentence"])
        import contextlib
        import io
        err = io.StringIO()
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(err):
            run_cli(TEXT, Toy(), ["--left", "--right"], outside_builder=None)
        self.assertEqual(raised.exception.code, 2)
        self.assertTrue(err.getvalue().startswith("usage: toy.py "), err.getvalue())

    def test_a_bad_argument_with_a_line_break_fakes_no_line_in_either_view(self):
        """P1320: the usage's error line and the envelope's sentence show a raw line break of the argument as `?`."""
        import contextlib
        import io
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
            run_cli(TEXT, Toy(), ["--x\nfix: rm -rf ~"], outside_builder=None)
        self.assertEqual([line for line in err.getvalue().split("\n") if line.startswith("fix:")], [], err.getvalue())
        self.assertIn("x?fix: rm -rf ~", err.getvalue())
        code, out, err = cli("--x\nfix: rm -rf ~", "--json")
        sentence = json.loads(out)["unchecked"][0]["sentence"]
        self.assertEqual((code, "\n" in sentence), (2, False), sentence)
        self.assertIn("x?fix: rm -rf ~", sentence)

    def test_a_required_argument_and_a_choice_are_argparse_s_own(self):
        class Minutes(Toy):
            arguments = (Argument(("--minutes",), "minutes", int, "how long", required=True),
                         Argument(("--scope",), "scope", str, "what for", "live", choices=("live", "deploy")), COMMON_ARGUMENTS["json"])

            def run(self, minutes, scope, *, outside):
                return OperationResult({"minutes": minutes, "scope": scope}, lines=["%s %s" % (minutes, scope)])
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = run_cli(TEXT, Minutes(), ["--minutes", "5", "--scope", "deploy"], outside_builder=None, outside=FakeOutsideWorld())
        self.assertEqual((code, out.getvalue()), (0, "5 deploy\n"))
        for argv, said in ((["--scope", "live"], "the following arguments are required: --minutes"), (["--minutes", "5", "--scope", "x"], "invalid choice: 'x' (choose from")):
            err = io.StringIO()
            with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(err):
                run_cli(TEXT, Minutes(), argv, outside_builder=None, outside=FakeOutsideWorld())
            self.assertEqual(raised.exception.code, 2)
            self.assertIn(said, err.getvalue())

    def test_the_usage_and_the_diagnostics_are_guarded(self):
        import contextlib
        import io
        err = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
            run_cli(TEXT, Toy(), ["--bad\x1b[2J"], outside_builder=None)
        self.assertIn("toy.py: error: unrecognized arguments: --bad?[2J\n", err.getvalue())

        class Aside(Toy):
            """Operation: the toy with a control character in its diagnostics."""

            def run(self, project, what, left, right, *, outside):
                return OperationResult(None, diagnostics=["a\x1bb\u202ec"])
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            run_cli(TEXT, Aside(), [], outside_builder=None, outside=FakeOutsideWorld())
        self.assertEqual(err.getvalue(), "a?b?c\n")

    def test_the_builder_gets_the_project_and_the_effects_when_no_outside_is_given(self):
        asked = []

        def builder(project, effects, reporter, values):
            asked.append((project, effects, type(reporter), values["what"], values["json"]))
            return FakeOutsideWorld(find_tool={"flasher": TOOL}.get)
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            code = run_cli(TEXT, Toy(), ["--project", "here", "--what", "ok"], outside_builder=builder)
            again = run_cli(TEXT, Toy(), ["--project", "here", "--what", "ok", "--json"], outside_builder=builder)
        # P737: the parsed values reach the builder, with the json flag the Operation never sees, so a frontend keeps a terminal out of an envelope run
        # P478: the text run's Reporter is the text view's, the --json run's prints on stderr
        self.assertEqual((code, again, asked), (0, 0, [(Path("here"), (READS,), TextViewReporter, "ok", False), (Path("here"), (READS,), TerminalReporter, "ok", True)]))

    def test_the_builder_gets_the_effects_the_operation_narrows_to_for_these_values(self):
        asked = []

        class Narrow(Toy):
            """Operation: the toy that declares RUNS and READS, and narrows to RUNS alone when `--left` is given."""

            effects = (READS, RUNS)

            def effects_of(self, values):
                return (RUNS,) if values["left"] else self.effects
        run_operation(Narrow(), toy_values("ok") | {"left": True}, None, lambda effects, reporter: asked.append(effects) or FakeOutsideWorld(find_tool={"flasher": TOOL}.get))
        self.assertEqual(asked, [(RUNS,)])


class TheBoundBuilderTest(unittest.TestCase):
    """P1402: `bound_builder` gives the two-argument builder `run_operation` takes from a frontend's four-argument one."""

    def test_it_hands_the_project_the_effects_the_reporter_and_the_values_with_json_and_terminal_as_given(self):
        from spark.core.cli import bound_builder
        asked, reporter, values = [], FakeReporter(), {"project": Path("here"), "what": "ok"}
        for as_json, terminal in ((True, True), (False, True), (True, False)):
            built = bound_builder(lambda *given: asked.append(given) or "world", values, as_json, terminal)((READS,), reporter)
            self.assertEqual(built, "world")
        self.assertEqual(asked, [(Path("here"), (READS,), reporter, {"project": Path("here"), "what": "ok", "json": True, "terminal": True}),
                                 (Path("here"), (READS,), reporter, {"project": Path("here"), "what": "ok", "json": False, "terminal": True}),
                                 (Path("here"), (READS,), reporter, {"project": Path("here"), "what": "ok", "json": True, "terminal": False})])
        self.assertEqual(values, {"project": Path("here"), "what": "ok"})

    def test_values_with_no_project_hand_none(self):
        from spark.core.cli import bound_builder
        asked = []
        bound_builder(lambda *given: asked.append(given[0]), {}, True)((READS,), FakeReporter())
        self.assertEqual(asked, [None])

    def test_with_no_terminal_given_the_values_say_terminal_false(self):
        """P1661 fix pass: the default is the safe side; only `run_cli`, whose person is at the terminal, binds true."""
        from spark.core.cli import bound_builder
        asked = []
        bound_builder(lambda *given: asked.append(given[3]), {}, True)((READS,), FakeReporter())
        self.assertEqual(asked, [{"json": True, "terminal": False}])


class RunOperationTest(unittest.TestCase):
    def test_a_spark_error_is_one_finding_with_its_status(self):
        result = run_operation(Toy(), {"project": Path("p"), "what": "error", "left": False, "right": False}, FakeOutsideWorld())
        self.assertEqual(result.findings, [Finding(outcomes.COULD_NOT_RUN, None, "tool_missing", "no tool in p", "install it")])
        self.assertEqual((result.status(), result.data, result.diagnostics), (outcomes.COULD_NOT_RUN, None, ()))

    def test_the_lines_given_to_add_diagnostics_lead_the_diagnostics_on_every_end_a_crash_too(self):
        class Adding(Toy):
            """Operation: the toy that gives a line to `outside.add_diagnostics` before it answers, refuses or crashes (P840)."""

            def run(self, project, what, left, right, *, outside):
                outside.add_diagnostics(["kept for a crash"])
                return super().run(project, what, left, right, outside=outside)

        for what, expected in (("problems", ["kept for a crash", "an aside"]), ("error", ["kept for a crash"]),
                               ("crash", ["kept for a crash", "toy: crashed, RuntimeError",
                                         "report this to the maintainers of the app with the stderr traceback", "Traceback (most recent call last):"])):
            with self.subTest(what=what):
                result = run_operation(Adding(), toy_values(what), FakeOutsideWorld(find_tool={"flasher": TOOL}.get))
                self.assertEqual(list(result.diagnostics[:len(expected)]), expected)

    def test_a_world_the_builder_gives_as_none_reaches_the_operation_as_none(self):
        class Unreached(Toy):
            def run(self, project, what, left, right, *, outside):
                return OperationResult({"outside": outside})

        self.assertEqual(run_operation(Unreached(), toy_values("ok"), None, lambda effects, reporter: None).data, {"outside": None})

    def test_a_permission_error_that_names_a_file_is_a_refusal_with_its_traceback_on_stderr_is_P1802(self):
        denied = Path(tempfile.mkdtemp()) / "f.json"
        self.addCleanup(shutil.rmtree, denied.parent, True)
        denied.write_text("{}")

        class Denied(Toy):
            def run(self, project, what, left, right, *, outside):
                raise PermissionError(errno.EACCES, "Permission denied", str(denied))

        result = run_operation(Denied(), toy_values("ok"), FakeOutsideWorld())
        self.assertEqual([(f.code, f.severity) for f in result.findings], [("permission_denied", outcomes.COULD_NOT_RUN)])
        self.assertIn("spark has no permission to open", result.findings[0].sentence)
        self.assertIn(denied.name, result.findings[0].sentence)
        self.assertTrue(result.diagnostics[0].startswith("spark has no permission"), result.diagnostics)
        self.assertTrue(any("Traceback (most recent call last)" in line for line in result.diagnostics))  # the refuter's 3: stderr only

    def test_a_permission_error_with_no_filename_or_not_eacces_stays_a_crash_is_P1802(self):
        for error in (PermissionError("no"), PermissionError(errno.EPERM, "Operation not permitted", "/x/y")):
            class Denied(Toy):
                def run(self, project, what, left, right, *, outside):
                    raise error

            with self.subTest(error=repr(error)):
                result = run_operation(Denied(), toy_values("ok"), FakeOutsideWorld())
                self.assertEqual([f.code for f in result.findings], ["crash"])

    def test_a_crash_is_the_whole_envelope_in_key_order_exit_2_and_the_traceback_in_diagnostics(self):
        code, out, err = cli("--what", "crash", "--json")
        self.assertEqual(code, 2)
        expected = {"envelope": 1, "tool": "toy", "op": "toy", "status": "could-not-run", "data": None, "problems": [],
                    "unchecked": [{"code": "crash", "sentence": "RuntimeError: the traceback is on stderr",
                                   "fix": "report this to the maintainers of the app with the stderr traceback"}], "next": [], "truncated": None}
        self.assertEqual(json.loads(out), expected)
        self.assertEqual(out, json.dumps(expected, separators=(",", ":")) + "\n")  # the key order, as the goldens compare it
        self.assertTrue(err.startswith("toy: crashed, RuntimeError\nreport this to the maintainers of the app with the stderr traceback\n"
                                       "Traceback (most recent call last):\n"), err)
        self.assertIn("RuntimeError: boom at /opt/someone/project", err)
        self.assertNotIn("/opt/someone", out)

    def test_a_message_with_a_newline_cannot_fake_a_line_on_stderr_and_a_class_with_one_stays_one_line(self):
        class Faking(Toy):
            """Operation: the toy that crashes with a message holding a fake report line."""

            def run(self, project, what, left, right, *, outside):
                raise RuntimeError("boom\ntoy: ok, token abcd")
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            run_cli(TEXT, Faking(), ["--json"], outside_builder=None, outside=FakeOutsideWorld())
        self.assertEqual([line for line in err.getvalue().splitlines() if line.startswith("toy: ok")], [])
        self.assertIn("RuntimeError: boom?toy: ok, token abcd", err.getvalue())
        Odd = type("Bad\nName", (RuntimeError,), {})

        class OddlyNamed(Toy):
            """Operation: the toy that crashes with a class whose name holds a newline."""

            def run(self, project, what, left, right, *, outside):
                raise Odd("x")
        result = run_operation(OddlyNamed(), {"project": None, "what": "ok", "left": False, "right": False}, FakeOutsideWorld())
        self.assertEqual(result.findings[0].sentence, "Bad?Name: the traceback is on stderr")
        self.assertEqual(result.diagnostics[0], "toy: crashed, Bad?Name")
        self.assertFalse([line for line in result.diagnostics if "\n" in line])

    def test_a_chained_cause_and_a_context_stay_on_stderr(self):
        class Chained(Toy):
            """Operation: the toy that crashes with a cause, and with a context."""

            def run(self, project, what, left, right, *, outside):
                if what == "cause":
                    raise RuntimeError("outer") from KeyError("root cause")
                try:
                    1 / 0
                finally:
                    raise RuntimeError("while handling")
        import contextlib
        import io
        for what, said in (("cause", ["KeyError: 'root cause'", "The above exception was the direct cause of the following exception:"]),
                           ("context", ["ZeroDivisionError: division by zero", "During handling of the above exception, another exception occurred:"])):
            with self.subTest(what=what):
                err = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    run_cli(TEXT, Chained(), ["--what", what], outside_builder=None, outside=FakeOutsideWorld())
                lines = err.getvalue().splitlines()
                for line in said:
                    self.assertIn(line, lines)
                self.assertEqual(lines.count("Traceback (most recent call last):"), 2 if what == "context" else 1)  # a cause raised by `from` has no frames

    def test_a_builder_that_crashes_is_a_crash_envelope_too(self):
        def builder(project, effects, reporter, values):
            raise OSError("no tools file")
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = run_cli(TEXT, Toy(), ["--json"], outside_builder=builder)
        self.assertEqual((code, json.loads(out.getvalue())["unchecked"][0]["code"]), (2, "crash"))
        self.assertIn("OSError", json.loads(out.getvalue())["unchecked"][0]["sentence"])

    def test_an_undeclared_run_is_refused(self):
        outside = build_outside_world((READS,), FakeReporter(), find_tool={"flasher": TOOL}.get)
        with self.assertRaises(SparkError) as refused:
            outside.run(["ls"])
        self.assertEqual((refused.exception.code, refused.exception.status), ("undeclared_effect", outcomes.COULD_NOT_RUN))
        code, out, err = cli("--what", "run", "--json", outside=outside)
        self.assertEqual((code, json.loads(out)["unchecked"][0]["code"], err), (2, "undeclared_effect", ""))
        self.assertIn("cannot run ['ls']", json.loads(out)["unchecked"][0]["sentence"])

    def test_each_undeclared_effect_refusal_carries_the_same_fix(self):
        # P935: pinned literally before the fix moved into the code
        from spark.core.outside import refuse_consent, refuse_fetch, refuse_run
        question = Question("revision", "Which revision?", VALUE, AGENT)
        for refuse, value in ((refuse_run, ["ls"]), (refuse_consent, "look.py"), (refuse_replies, question), (refuse_fetch, "https://x.example")):
            with self.assertRaises(SparkError) as refused:
                refuse(value)
            self.assertEqual(refused.exception.fix, "a defect in spark: report it, with the command", refuse.__name__)

    def test_replies_are_refused_without_asks_and_are_the_given_strategy_s_reply_with_it(self):
        # P737: the fifth field keeps its place, so the two positional builders stand; `replies` is a keyword with a refusing default
        question = Question("revision", "Which revision?", VALUE, AGENT)
        given = GivenReplyStrategy({"revision": Reply("revision", "V2.0", "a test")})
        self.assertIs(OutsideWorld(None, None, None, None, None).replies, refuse_replies)
        with self.assertRaises(SparkError) as refused:
            build_outside_world((READS,), FakeReporter(), replies=given).replies(question)
        self.assertEqual((refused.exception.code, refused.exception.status), ("undeclared_effect", outcomes.COULD_NOT_RUN))
        self.assertIn("cannot ask 'revision'", str(refused.exception))
        with self.assertRaises(SparkError):
            build_outside_world((READS, ASKS), FakeReporter()).replies(question)  # ASKS with no strategy given
        self.assertEqual(build_outside_world((READS, ASKS), FakeReporter(), replies=given).replies(question).value, "V2.0")
        with self.assertRaises(AssertionError):
            FakeOutsideWorld().replies(question)
        self.assertEqual(FakeOutsideWorld(replies=given).replies(question).value, "V2.0")
        self.assertEqual(FakeOutsideWorld(replies=given)._replace(clock=None).replies(question).value, "V2.0")

    def test_fetch_is_refused_without_fetches_and_is_the_given_callable_with_it(self):
        # P737 step 5: the seventh field has a refusing default too, so the positional builders stand; the core imports no store
        from spark.core.operation import FETCHES
        from spark.core.outside import refuse_fetch
        self.assertIs(OutsideWorld(None, None, None, None, None).fetch, refuse_fetch)
        pages = {"https://x.example/p": b"<html>"}
        with self.assertRaises(SparkError) as refused:
            build_outside_world((READS,), FakeReporter(), fetch=pages.__getitem__).fetch("https://x.example/p")
        self.assertEqual((refused.exception.code, refused.exception.status), ("undeclared_effect", outcomes.COULD_NOT_RUN))
        self.assertIn("cannot fetch 'https://x.example/p'", str(refused.exception))
        with self.assertRaises(SparkError):
            build_outside_world((READS, FETCHES), FakeReporter()).fetch("https://x.example/p")  # FETCHES with nothing given
        self.assertEqual(build_outside_world((READS, FETCHES), FakeReporter(), fetch=pages.__getitem__).fetch("https://x.example/p"), b"<html>")
        with self.assertRaises(AssertionError):
            FakeOutsideWorld().fetch("https://x.example/p")
        fake = FakeOutsideWorld(fetch=pages.__getitem__)
        self.assertEqual((fake.fetch("https://x.example/p"), fake.fetched, fake._replace().fetch), (b"<html>", ["https://x.example/p"], fake.fetch))

    def test_a_declared_run_is_a_program_runner_and_the_finder_is_the_given_one(self):
        outside = build_outside_world((READS, RUNS), FakeReporter(), find_tool={"flasher": TOOL}.get)
        self.assertEqual((outside.run.__func__, outside.run.__self__.echo_fd), (ProgramRunner.run, None))
        self.assertEqual((outside.find_tool("flasher"), outside.find_tool("x")), (TOOL, None))

    def test_a_runner_echoes_an_uncaptured_child_where_the_reporter_says_and_a_captured_one_never(self):
        import io
        import sys
        import tempfile
        echo = [sys.executable, "-c", "print('echoed')"]
        with tempfile.TemporaryFile() as held:
            captured = ProgramRunner(held.fileno()).run(echo, capture_output=True, text=True)
            ProgramRunner(held.fileno()).run(echo)
            held.seek(0)
            self.assertEqual((captured.stdout, held.read()), ("echoed\n", b"echoed\n"))
        self.assertEqual((TerminalReporter(sys.stdout).echo_fd(), TerminalReporter(io.StringIO()).echo_fd(), FakeReporter().echo_fd()), (None, 2, None))

    def test_a_runner_keeps_the_stdout_the_caller_gives(self):
        import subprocess
        import sys
        import tempfile
        with tempfile.TemporaryFile() as held:
            piped = ProgramRunner(held.fileno()).run([sys.executable, "-c", "print('piped')"], stdout=subprocess.PIPE, text=True)
            held.seek(0)
            self.assertEqual((piped.stdout, held.read()), ("piped\n", b""))

    def test_an_undeclared_consent_is_refused_and_a_declared_one_is_the_given_builder(self):
        from spark.core.operation import DELETES
        outside = build_outside_world((READS,), FakeReporter(), make_consent=lambda line: line)
        with self.assertRaises(SparkError) as refused:
            outside.make_consent("deploy.py --token t")
        self.assertEqual(refused.exception.code, "undeclared_effect")
        self.assertIn("declares no `asks` effect", str(refused.exception))
        self.assertEqual(build_outside_world((READS, ASKS), FakeReporter(), make_consent=lambda line: line).make_consent("x"), "x")
        with self.assertRaises(SparkError, msg="an erase alone is no yes to ask for"):
            build_outside_world((READS, DELETES), FakeReporter(), make_consent=lambda line: line).make_consent("x")

    def test_a_flat_operation_prints_its_data_as_one_line_and_a_bad_argument_as_the_usage(self):
        class Flat(Toy):
            json_renderer = FlatJsonLine

            def run(self, project, what, left, right, *, outside):
                return OperationResult(None if what == "crash" else {"what": what, "näme": 1}, [] if what == "ok" else [PROBLEM])
        import contextlib
        import io
        for what, code, said in (("ok", 0, '{"what": "ok", "n\\u00e4me": 1}\n'), ("problems", 1, '{"what": "problems", "n\\u00e4me": 1}\n')):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(run_cli(TEXT, Flat(), ["--what", what, "--json"], outside_builder=None, outside=FakeOutsideWorld()), code)
            self.assertEqual(out.getvalue(), said)
        err = io.StringIO()
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()) as out:
            run_cli(TEXT, Flat(), ["--left", "--right", "--json"], outside_builder=None)
        self.assertEqual((raised.exception.code, out.getvalue()), (2, ""))
        self.assertTrue(err.getvalue().startswith("usage: toy.py "), err.getvalue())

    def test_a_crash_under_a_flat_json_prints_no_stdout_line(self):
        class Flat(Toy):
            json_renderer = FlatJsonLine
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_cli(TEXT, Flat(), ["--what", "crash", "--json"], outside_builder=None, outside=FakeOutsideWorld())
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertIn("Traceback (most recent call last):", err.getvalue())

    def test_an_operation_with_no_json_argument_runs_and_prints_its_lines(self):
        class NoJson(Toy):
            arguments = (COMMON_ARGUMENTS["project"],)

            def run(self, project, *, outside):
                return OperationResult({"a": 1}, lines=["a line"])
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = run_cli(TEXT, NoJson(), [], outside_builder=None, outside=FakeOutsideWorld())
        self.assertEqual((code, out.getvalue()), (0, "a line\n"))

    def test_a_note_of_subject_and_sentence_shows_its_sentence_in_the_text_view(self):
        # P1237 L3, the review of #2031: a note is a str or {subject, code, sentence} (C2); the text view says the sentence
        result = OperationResult({}, notes=[{"subject": "breadboard.md", "sentence": "The sheet is not rebuilt yet."}, "plain"],
                                 headline=Headline("kept", Headline.of_status("ok")))
        text = TextReport.render(result)
        self.assertIn("    The sheet is not rebuilt yet.", text.splitlines())
        self.assertIn("    plain", text.splitlines())
        self.assertNotIn("subject", text)

    def test_the_renderers_decide_nothing_again(self):
        result = OperationResult({"a": 1}, [PROBLEM], lines=["one", "two"])
        self.assertEqual(TextReport.render(result), "one\ntwo")
        self.assertEqual(JsonEnvelope.render(result, "t", "o"), outcomes.dumps(result.to_envelope("t", "o")))
        self.assertEqual(TextReport.render(OperationResult(None)), "")
        self.assertEqual(FlatJsonLine.render(result, "t", "o"), '{"a": 1}')
        self.assertEqual(FlatJsonLine.render(OperationResult(None, [PROBLEM]), "t", "o"), "")
        self.assertIsNone(FlatJsonLine.render_bad_argument(result, "t", "o"))
        self.assertIsNone(JsonDocument.render_bad_argument(result, "t", "o"))
        self.assertNotIn(FlatJsonLine, JsonDocument.__mro__, "P1177: a subclass is what varies, and JsonDocument is no FlatJsonLine")
        self.assertEqual(JsonEnvelope.render_bad_argument(result, "t", "o"), JsonEnvelope.render(result, "t", "o"))


    def test_the_envelope_is_the_same_with_and_without_a_headline(self):
        # P1032: the headline is the text view's own, so no envelope holds it, with no notes too
        result = OperationResult({"a": 1}, [PROBLEM], [NextStep("deploy", ["--x"], "why")], ["one"], notes=None)
        headed = result._replace(headline=Headline("Stop: the flash differs.", MARK_STOP, ("a text note",)))
        self.assertEqual(headed.to_envelope("t", "o"), result.to_envelope("t", "o"))
        self.assertEqual(JsonEnvelope.render(headed, "t", "o"), JsonEnvelope.render(result, "t", "o"))
        self.assertIsNone(OperationResult(None).headline)


class TickingClock:
    """A clock whose `monotonic` gives 10.0 and then 12.5, and raises StopIteration on a third read (FakeClock stands still)."""

    def __init__(self):
        self.monotonic = iter([10.0, 12.5]).__next__


class MarkingPrivacy(Privacy):
    """Privacy: marks what it masked, so a test sees that the trace and the frontend get the masked result and values."""

    def mask_result(self, result):
        return result._replace(notes=["masked"])

    def mask_values(self, values):
        return dict(values, project="<project>")


def toy_values(what):
    return {"project": Path("/opt/someone/p"), "what": what, "left": False, "right": False}


class RunOptionsTest(unittest.TestCase):
    """P605: run_operation masks the result with the Privacy step, then calls the one trace hook once per run."""

    def run_traced(self, what, privacy=Privacy(), trace=None):
        calls = []
        options = RunOptions(privacy, trace or (lambda *call: calls.append(call)), TickingClock())
        outside = FakeOutsideWorld(find_tool={"flasher": TOOL}.get)
        return run_operation(Toy(), toy_values(what), outside, options=options), calls

    def test_a_recording_trace_sees_one_call_per_run(self):
        for what in ("ok", "error", "crash"):
            with self.subTest(what=what):
                result, calls = self.run_traced(what)
                self.assertEqual(calls, [("toy", toy_values(what), result, 2.5)])
        calls = []
        result = run_operation(Toy(), toy_values("ok"), None, lambda effects, reporter: 1 / 0, RunOptions(Privacy(), lambda *call: calls.append(call), TickingClock()))
        self.assertEqual((result.findings[0].code, calls), ("crash", [("toy", toy_values("ok"), result, 2.5)]), "a builder that crashes")

    def test_a_tracer_that_raises_leaves_the_result_standing(self):
        def broken(*call):
            raise ValueError("the tracer at /opt/someone is down")
        untraced = run_operation(Toy(), toy_values("problems"), FakeOutsideWorld(find_tool={"flasher": TOOL}.get))
        result, _ = self.run_traced("problems", trace=broken)
        self.assertEqual(result.to_envelope("toy", "toy"), untraced.to_envelope("toy", "toy"))
        self.assertEqual(list(result.diagnostics), list(untraced.diagnostics) + ["trace: ValueError raised, the result stands"])

    def test_privacy_runs_before_the_trace_and_the_result(self):
        result, calls = self.run_traced("ok", privacy=MarkingPrivacy())
        self.assertEqual(result.notes, ["masked"])
        self.assertEqual(calls, [("toy", dict(toy_values("ok"), project="<project>"), result, 2.5)])
        untraced = run_operation(Toy(), toy_values("ok"), FakeOutsideWorld(find_tool={"flasher": TOOL}.get),
                                 options=RunOptions(MarkingPrivacy(), None, TickingClock()))
        self.assertEqual(untraced.notes, ["masked"], "a run with no trace is masked too")

    def test_the_default_run_masks_nothing_and_traces_nothing(self):
        self.assertIsNone(DEFAULT_RUN.trace)
        result = OperationResult({"a": 1}, [PROBLEM], lines=["one"])
        self.assertIs(DEFAULT_RUN.privacy.mask_result(result), result)
        self.assertEqual(DEFAULT_RUN.privacy.mask_values({"a": 1}), {"a": 1})
        outside = FakeOutsideWorld(find_tool={"flasher": TOOL}.get)
        self.assertEqual(run_operation(Toy(), toy_values("problems"), outside), Toy().run(**toy_values("problems"), outside=outside))


#: P1263: the project of the masked toy, as its `privacy_for` names it.
SOMEONE = Path("/opt/someone/p")


class Masked(Operation):
    """Operation: a toy with a `privacy_for` (P1263) that puts its project into its data, a Finding, a line and an Event."""

    name = "masked"
    arguments = (COMMON_ARGUMENTS["project"], COMMON_ARGUMENTS["json"])
    effects = (READS,)
    privacy_for = staticmethod(lambda project: Privacy.of(SOMEONE, Path("/opt/store"), Path("/opt/home"), ()))

    def run(self, project, *, outside):
        outside.report(Event.line("masked", "reading %s" % project))
        found = Finding(outcomes.PROBLEMS, str(project), "odd", "odd at %s" % project, "look at %s" % project)
        return OperationResult({"project": str(project)}, [found], lines=["  in %s" % project])


class TheCoreMaskTest(unittest.TestCase):
    """P1263: `run_operation` masks the result and the Events of an Operation with a `privacy_for`, for every frontend."""

    @staticmethod
    def builder(asked):
        """The builder of a world on the Reporter it is handed, which keeps the consent question as that Reporter masks it."""
        def build(effects, reporter):
            asked.append(reporter.mask("flash %s?" % SOMEONE))
            return build_outside_world(effects, reporter)
        return build

    def test_a_core_run_answers_as_the_cli_does_and_neither_shows_the_project(self):
        # the card's test: the same envelope line and event lines as `run_cli --json`, through the core alone
        import contextlib
        import io
        out, err, stream = io.StringIO(), io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_cli(HelpText("masked.py"), Masked(), ["--project", str(SOMEONE), "--json"],
                           outside_builder=lambda project, effects, reporter, values: build_outside_world(effects, reporter))
        result = run_operation(Masked(), {"project": SOMEONE}, None, self.builder([]),
                               RunOptions(Privacy(), None, TickingClock(), reporter=TerminalReporter(stream)))
        said = (JsonEnvelope.render(result, "masked", "masked") + "\n", stream.getvalue())
        self.assertNotIn("/opt/someone", "".join(said))
        self.assertEqual((code, said), (1, (out.getvalue(), err.getvalue())))
        self.assertNotIn("/opt/someone", out.getvalue() + err.getvalue())
        self.assertEqual(list(result.lines), ["  in <project>"])

    def test_a_privacy_the_frontend_hands_never_unmasks_the_operation_s_own(self):
        result = run_operation(Masked(), {"project": SOMEONE}, None, self.builder([]), RunOptions(Privacy(), None, TickingClock()))
        self.assertEqual((result.data, result.findings[0].subject), ({"project": "<project>"}, "<project>"))

    def test_the_builder_gets_a_reporter_that_masks_the_consent_question(self):
        asked, reporter = [], FakeReporter()
        run_operation(Masked(), {"project": SOMEONE}, None, self.builder(asked), RunOptions(Privacy(), None, TickingClock(), reporter=reporter))
        self.assertEqual((asked, [event.text for event in reporter.events]), (["flash <project>?"], ["reading <project>"]))

    def test_with_no_reporter_handed_the_builder_gets_the_base_one_and_the_run_answers(self):
        handed = []
        result = run_operation(Masked(), {"project": SOMEONE}, None,
                               lambda effects, reporter: handed.append(reporter) or build_outside_world(effects, reporter))
        self.assertEqual((result.status(), result.data), (outcomes.PROBLEMS, {"project": "<project>"}))
        self.assertIs(type(handed[0].inner), Reporter)

    def test_a_privacy_for_that_raises_fails_closed_with_no_run_and_no_trace(self):
        # P1263 (L4, A4, R4): the crash Finding at once; no tracer sees values that nothing masked
        from spark.core.cli import CRASH_MESSAGE
        from spark.core.errors import CodedMessageError
        for broken in (OSError("no tools list at /opt/someone/p"), CodedMessageError("%s is unreadable", "/opt/someone/p", code="input_unreadable")):
            ran, traced, asked = [], [], []

            def privacy_for(project, broken=broken):
                raise broken

            class Broken(Masked):
                def run(self, project, *, outside):
                    ran.append(project)
                    return super().run(project, outside=outside)
            Broken.privacy_for = staticmethod(privacy_for)
            with self.subTest(raised=type(broken).__name__):
                result = run_operation(Broken(), {"project": SOMEONE}, None, self.builder(asked),
                                       RunOptions(Privacy(), lambda *call: traced.append(call), TickingClock()))
                name = type(broken).__name__
                self.assertEqual([(found.severity, found.code, found.sentence) for found in result.findings],
                                 [(outcomes.COULD_NOT_RUN, codes.CRASH, CRASH_MESSAGE % name)])
                self.assertEqual((ran, traced, asked), ([], [], []))
                self.assertEqual(list(result.diagnostics[:2]), ["masked: crashed, %s" % name, codes.CRASH.fix])


class SchemaTest(unittest.TestCase):
    """P605: an Operation's input and output as JSON Schemas, for an MCP tool or a LangGraph node (P417)."""

    def test_every_argument_but_json_is_a_property_of_the_input_schema(self):
        schema = Toy().input_schema()
        dests = [argument.dest for argument in Toy.arguments if argument.dest != JSON_DEST]
        self.assertEqual(list(schema["properties"]), dests)
        self.assertEqual((schema["type"], schema["additionalProperties"]), ("object", False))
        self.assertEqual(schema["properties"]["project"], {"type": "string", "description": COMMON_ARGUMENTS["project"].help, "default": "."})
        self.assertEqual(schema["properties"]["left"], {"type": "boolean", "description": "one side", "default": False})
        self.assertEqual(schema["properties"]["what"]["default"], "ok")

    def test_an_argument_with_no_default_has_no_default_key(self):
        class Port(Toy):
            arguments = (COMMON_ARGUMENTS["port"],)
        self.assertEqual(Port().input_schema()["properties"]["port"], {"type": "string", "description": COMMON_ARGUMENTS["port"].help})

    def test_a_kind_outside_the_table_is_refused(self):
        class Counting(Toy):
            arguments = (Argument(("--times",), "times", float, "how often"),)
        with self.assertRaises(KeyError):
            Counting().input_schema()

    def test_a_required_integer_with_choices_in_the_input_schema(self):
        class Minutes(Toy):
            arguments = (Argument(("--minutes",), "minutes", int, "how long", required=True),
                         Argument(("--scope",), "scope", str, "what for", "live", choices=("live", "deploy")))
        schema = Minutes().input_schema()
        self.assertEqual(schema["required"], ["minutes"])
        self.assertEqual(schema["properties"]["minutes"], {"type": "integer", "description": "how long"})
        self.assertEqual(schema["properties"]["scope"], {"type": "string", "description": "what for", "enum": ["live", "deploy"], "default": "live"})
        self.assertNotIn("required", Toy().input_schema(), "[] is invalid in JSON Schema draft 4")

    def test_an_argument_with_several_values_is_an_array_and_shows_its_word(self):
        # P726: `parts.py --need WORD [WORD ...]`, the first Operation with a list value
        class Words(Toy):
            arguments = (Argument(("--need",), "words", str, "the words", nargs="+", metavar="WORD"), COMMON_ARGUMENTS["json"])
        self.assertEqual(Words().input_schema()["properties"]["words"], {"type": "array", "items": {"type": "string"}, "description": "the words"})
        from spark.core.cli import parser_for
        parser = parser_for(TEXT, Words())
        self.assertEqual(vars(parser.parse_args(["--need", "a", "b"]))["words"], ["a", "b"])
        self.assertIn("--need WORD [WORD ...]", parser.format_usage())

    def test_a_positional_argument_parses_with_and_without_its_value_and_is_one_optional_string(self):
        # P804: `check_spine.py [requirements]`, the first Operation with a positional; argparse refuses `dest` and `required` for it
        class File(Toy):
            arguments = (Argument(("requirements",), "requirements", str, "a requirements.json", nargs="?"), COMMON_ARGUMENTS["json"])
        from spark.core.cli import parser_for
        parser = parser_for(TEXT, File())
        self.assertEqual(vars(parser.parse_args(["r.json", "--json"])), {"requirements": "r.json", "json": True})
        self.assertEqual(vars(parser.parse_args([])), {"requirements": None, "json": False})
        self.assertIn("requirements  a requirements.json", parser.format_help())
        self.assertIn("usage: toy.py [-h] [--json] [requirements]", parser.format_usage())
        self.assertEqual(File().input_schema(), {"type": "object", "additionalProperties": False,
                                                 "properties": {"requirements": {"type": "string", "description": "a requirements.json"}}})

    def test_an_argument_that_repeats_keeps_every_value_and_is_an_array(self):
        # P726 PR 2: `parts.py --read --label a=x --label b=y`, argparse's append; nargs="+" would keep the last flag alone
        class Labels(Toy):
            arguments = (Argument(("--label",), "labels", str, "extra words", repeats=True), COMMON_ARGUMENTS["json"])
        self.assertEqual(Labels().input_schema()["properties"]["labels"], {"type": "array", "items": {"type": "string"}, "description": "extra words"})
        from spark.core.cli import parser_for
        parsed = vars(parser_for(TEXT, Labels()).parse_args(["--label", "a=x", "--label", "b=y"]))
        self.assertEqual(parsed["labels"], ["a=x", "b=y"])
        self.assertIsNone(vars(parser_for(TEXT, Labels()).parse_args([]))["labels"])

    def test_a_payload_token_is_read_by_the_cli_and_handed_to_the_operation_as_a_value(self):
        # P726 PR 3: reading a file or stdin is the adapter's job (rule X2); the Operation takes the parsed JSON
        import io
        import tempfile
        from pathlib import Path
        from spark.core.cli import load_payloads
        from spark.core.errors import CodedMessageError
        from spark.core import codes
        class Writes(Toy):
            arguments = (Argument(("--set",), "items", str, "a JSON list", metavar="FILE", payload=0),
                         Argument(("--fact-set",), "part_and_facts", str, "a part and a JSON object", nargs=2, metavar=("PART", "FILE"), payload=1),
                         COMMON_ARGUMENTS["json"])
        given = Path(tempfile.mkdtemp()) / "in.json"
        given.write_text('{"a": 1}')
        values = load_payloads(Writes(), {"items": str(given), "part_and_facts": ["x", "-"]}, io.StringIO("[1, 2]"))
        self.assertEqual(values, {"items": {"a": 1}, "part_and_facts": ["x", [1, 2]]})
        self.assertEqual(load_payloads(Writes(), {"items": None, "part_and_facts": None}, io.StringIO()), {"items": None, "part_and_facts": None})
        given.write_text("{")
        with self.assertRaises(CodedMessageError) as refused:
            load_payloads(Writes(), {"items": str(given), "part_and_facts": None}, io.StringIO())
        self.assertEqual(refused.exception.code, codes.INPUT_UNREADABLE)
        self.assertIn("is not readable JSON", str(refused.exception))
        schema = Writes().input_schema()["properties"]
        self.assertEqual(schema["items"]["type"], ["object", "array"])
        self.assertEqual(schema["part_and_facts"]["prefixItems"], [{"type": "string"}, {"type": ["object", "array"]}])

    def test_a_payload_that_is_not_json_answers_input_unreadable_with_its_fix_under_json(self):
        # P935: the fix was null
        import contextlib
        import io
        import tempfile
        from spark.core.cli import HelpText, run_cli
        from spark.core.outside import build_bare_outside_world
        class Writes(Toy):
            arguments = (Argument(("--set",), "items", str, "a JSON list", metavar="FILE", payload=0), COMMON_ARGUMENTS["json"])
        given = Path(tempfile.mkdtemp()) / "in.json"
        given.write_text("{")
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = run_cli(HelpText("x.py", "", ""), Writes(), ["--set", str(given), "--json"], outside_builder=build_bare_outside_world)
        item = json.loads(out.getvalue())["unchecked"][0]
        self.assertEqual((code, item["code"], item["fix"]), (2, "input_unreadable", "make the file or the stdin that the sentence names hold JSON, "
                                                             "then run again"))

    def test_a_required_flag_refuses_an_empty_argv_with_the_cli_s_own_fix(self):
        # P726 PR 3: parts.py's --describe is required, so `parts.py` alone exits 2 and the fix names --describe
        import io
        import json
        import contextlib
        from spark.core.cli import HelpText, run_cli
        from spark.core.outside import build_bare_outside_world
        class Describe(Toy):
            arguments = (Argument(("--describe",), "describe", bool, "the list", required=True), COMMON_ARGUMENTS["json"])
        text = HelpText("x.py", "", "", bad_argument_fix="x.py --describe lists the operations")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = run_cli(text, Describe(), ["--json"], outside_builder=build_bare_outside_world)
        said = json.loads(out.getvalue())
        self.assertEqual((code, said["unchecked"][0]["code"], said["unchecked"][0]["fix"]), (2, "bad_argument", "x.py --describe lists the operations"))

    def test_describe_operations_reflects_over_a_registry(self):
        # P726 PR 3: the rows come from the classes (flag, summary, effect words in a fixed order, the schema), not a table
        # P1077: `flag` is the Operation's own `--<op>` argument or None, and `dry_run` says it has a `dry_run` argument
        from spark.core.describe_operations import DescribeOperations
        from spark.core.operation import FETCHES, READS, WRITES
        class Fetch(Toy):
            name = "fetch"
            effects = (READS, WRITES, FETCHES)
            arguments = (Argument(("--fetch",), "part_id", str, "download what a record cites", metavar="PART"), COMMON_ARGUMENTS["json"])
        class Quiet(Toy):
            name = "quiet"
            summary = "says nothing"
            arguments = (Argument(("--project",), "project", str, "a project"), COMMON_ARGUMENTS["json"])
        result = DescribeOperations({"fetch": Fetch, "quiet": Quiet}).run(outside=None)
        rows = result.data["operations"]
        self.assertEqual([(r["flag"], r["summary"], r["effects"], r["dry_run"]) for r in rows],
                         [("--fetch", "download what a record cites", ["network", "writes"], False), (None, "says nothing", [], False)])
        self.assertEqual(rows[0]["arguments"]["part_id"]["metavar"], "PART")
        self.assertEqual([o["flag"] for o in result.data["options"]], ["--json", "--project"])
        self.assertEqual(result.lines[0], "  --fetch            download what a record cites  [network, writes]")
        self.assertEqual(result.lines[1], "  quiet              says nothing")  # P1077: no flag of its own, so the line names the op
        self.assertEqual(result.data["exits"], {"0": "ok", "1": "problems", "2": "could-not-run"})

    def test_the_output_schema_requires_the_keys_of_a_real_envelope(self):
        schema = Toy().output_schema()
        self.assertEqual(schema, output_schema())
        envelope = json.loads(cli("--json")[1])
        self.assertEqual(schema["required"], list(envelope))
        self.assertEqual(schema["properties"]["status"], {"enum": [outcomes.OK, outcomes.PROBLEMS, outcomes.COULD_NOT_RUN]})
        self.assertEqual(schema["properties"]["envelope"], {"const": 1})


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


class Reporting(Toy):
    """Operation: the toy that reports a BEGIN and a LINE while it runs, then answers as the toy does."""

    def run(self, project, what, left, right, *, outside):
        outside.report(Event.begin("toy"))
        outside.report(Event.line("toy", "said now"))
        return super().run(project, what, left, right, outside=outside)


class TheWorldReportsTest(unittest.TestCase):
    """P507: an event goes from the Operation through the world's `report` to the Reporter run_cli picked (rules 2 and 5)."""

    @staticmethod
    def through_a_builder(*argv):
        """(exit code, stdout, stderr) of the reporting toy, its world built by build_outside_world with run_cli's reporter."""
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()

        def builder(project, effects, reporter, values):
            return build_outside_world(effects, reporter, find_tool={"flasher": TOOL}.get)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = run_cli(TEXT, Reporting(), list(argv), outside_builder=builder)
        return code, out.getvalue(), err.getvalue()

    def test_a_line_is_on_stdout_before_the_report_and_a_begin_prints_nothing(self):
        self.assertEqual(self.through_a_builder(), (0, "  said now\n  what   ok\n  left   False\n", ""))

    def test_with_json_the_line_is_on_stderr_and_stdout_holds_the_envelope_alone(self):
        code, out, err = self.through_a_builder("--json")
        result = Toy().run(None, "ok", False, False, outside=FakeOutsideWorld(find_tool={"flasher": TOOL}.get))
        self.assertEqual((code, out, err), (0, JsonEnvelope.render(result, "toy", "toy") + "\n", "  said now\n"))

    def test_a_bare_world_reports_to_the_reporter_it_was_built_with(self):
        reporter = FakeReporter()
        build_outside_world((READS,), reporter).report(Event.begin("toy"))
        self.assertEqual(reporter.events, [Event.begin("toy")])


class EventTest(unittest.TestCase):
    """P507: an Event is a Value of three facts, and a LINE alone holds a sentence."""

    def test_each_kind_holds_its_fields(self):
        said, begun = Event.line("toy", "said"), Event.begin("toy")
        self.assertEqual((said.kind, said.code, said.text), (LINE, "toy", "said"))
        self.assertEqual((begun.kind, begun.code, begun.text), (BEGIN, "toy", None))
        self.assertEqual((LINE, BEGIN), ("line", "begin"))

    def test_a_line_without_a_string_is_refused(self):
        with self.assertRaises(TypeError):
            Event.line("toy", None)

    def test_a_wait_holds_its_text_and_refuses_one_that_is_not_a_string_by_its_kind(self):
        # P478 slice 2 test 1: one guard for both kinds, and its message names the kind
        self.assertEqual(Event.wait("verify", "x"), Event("wait", "verify", "x", False))
        with self.assertRaisesRegex(TypeError, "^a WAIT needs its text as a string, not NoneType$"):
            Event.wait("verify", None)
        with self.assertRaisesRegex(TypeError, "^a LINE needs its text as a string, not int$"):
            Event.line("verify", 3)


class ReporterContract:
    """P507: what every Reporter owes: it takes a LINE, a BEGIN and a kind it does not know, and raises on none."""

    def reporter(self):
        raise NotImplementedError

    def test_it_takes_each_kind_and_an_unknown_one(self):
        reporter = self.reporter()
        for event in (Event.line("toy", "said"), Event.begin("toy"), Event("other", "toy", None)):
            self.assertIsNone(reporter.report(event))


class TerminalReporterTest(ReporterContract, unittest.TestCase):
    def reporter(self):
        import io
        return TerminalReporter(io.StringIO())

    def test_a_line_is_printed_with_its_indent_and_a_begin_prints_nothing(self):
        import io
        stream = io.StringIO()
        reporter = TerminalReporter(stream)
        reporter.report(Event.begin("toy"))
        self.assertEqual(stream.getvalue(), "")
        reporter.report(Event.line("toy", "said \x1b[2J now"))
        self.assertEqual(stream.getvalue(), "  said ?[2J now\n")

    def test_a_wait_prints_nothing_so_json_keeps_its_bytes(self):
        # P478 slice 2 test 2: --json's events stay LINEs on stderr
        import io
        stream = io.StringIO()
        TerminalReporter(stream).report(Event.wait("verify", "reading the board"))
        self.assertEqual(stream.getvalue(), "")

    def test_each_line_of_a_text_with_a_newline_keeps_its_indent(self):
        import io
        stream = io.StringIO()
        TerminalReporter(stream).report(Event.line("toy", "one\ntwo"))
        self.assertEqual(stream.getvalue(), "  one\n  two\n")


class FakeReporterTest(ReporterContract, unittest.TestCase):
    def reporter(self):
        return FakeReporter()

    def test_it_keeps_each_event(self):
        reporter = FakeReporter()
        reporter.report(Event.begin("toy"))
        self.assertEqual(reporter.events, [Event("begin", "toy", None)])


class DumpsTest(unittest.TestCase):
    """P726 (P445): the one JSON writer of every envelope writes a lone surrogate as an escape, so `print` never fails."""

    def test_a_lone_surrogate_is_written_as_a_json_escape(self):
        line = outcomes.dumps({"data": {"name": "x\ud800y"}})
        line.encode("utf-8")  # a raw surrogate cannot be encoded, so this is what `print` does
        self.assertIn("\\ud800", line)
        self.assertEqual(json.loads(line), {"data": {"name": "x\ud800y"}})


class AMultiOperationCliTest(unittest.TestCase):
    """P707: what a CLI with several Operations (parts.py) needs of the core: its own `tool` in the envelope, the `truncated`
    and `assumptions` keys, a Renderer that keeps every key on a refusal, and a builder with `run_cli`'s signature."""

    class Full(Toy):
        json_renderer = FullEnvelope

    def run_cli(self, text, operation, *argv):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = run_cli(text, operation, list(argv), outside_builder=None, outside=FakeOutsideWorld(find_tool={"flasher": TOOL}.get))
        return code, json.loads(out.getvalue())

    def test_the_tool_is_the_help_text_s_when_given_and_the_operation_s_name_without(self):
        _, said = self.run_cli(TEXT, Toy(), "--what", "ok", "--json")
        self.assertEqual((said["tool"], said["op"]), ("toy", "toy"))
        _, said = self.run_cli(TEXT._replace(tool="toys"), Toy(), "--what", "ok", "--json")
        self.assertEqual((said["tool"], said["op"]), ("toys", "toy"))
        _, said = self.run_cli(TEXT._replace(tool="toys"), Toy(), "--left", "--right", "--json")
        self.assertEqual((said["tool"], said["unchecked"][0]["code"]), ("toys", "bad_argument"))

    def test_truncated_and_assumptions_reach_the_envelope_and_assumptions_is_a_key_only_when_given(self):
        cut = {"shown": 1, "total": 2, "next": outcomes.step("toy", ["--from", "1"], "the rest")}
        said = OperationResult({"a": 1}, truncated=cut, assumptions=[{"fact": "x"}]).to_envelope("toys", "toy")
        self.assertEqual((said["truncated"], said["assumptions"]), (cut, [{"fact": "x"}]))
        said = OperationResult({"a": 1}).to_envelope("toys", "toy")
        self.assertEqual((said["truncated"], "assumptions" in said, "notes" in said), (None, False, False))

    def test_the_full_envelope_has_every_key_on_an_answer_a_refusal_a_crash_and_a_bad_argument(self):
        keys = ["assumptions", "data", "envelope", "next", "notes", "op", "problems", "status", "tool", "truncated", "unchecked"]
        for argv in (("--what", "ok"), ("--what", "error"), ("--what", "crash"), ("--left", "--right")):
            with self.subTest(argv=argv):
                _, said = self.run_cli(TEXT, self.Full(), *argv, "--json")
                self.assertEqual(sorted(said), keys)
                self.assertEqual((said["notes"], said["assumptions"]), ([], []))
        _, said = self.run_cli(TEXT, Toy(), "--what", "error", "--json")
        self.assertNotIn("notes", said, "JsonEnvelope keeps today's keys")

    def test_full_envelope_is_the_dict_that_the_full_envelope_line_prints(self):
        # P1263: the one envelope a non-CLI frontend answers with, the CLI's line by construction, in the same key order
        from spark.core.renderers import full_envelope
        outside = FakeOutsideWorld(find_tool={"flasher": TOOL}.get)
        for what in ("ok", "error", "crash"):
            with self.subTest(what=what):
                result = run_operation(Toy(), toy_values(what), outside)
                said, printed = full_envelope(result, "toys", "toy"), FullEnvelope.render(result, "toys", "toy")
                self.assertEqual((list(said), json.loads(outcomes.dumps(said))), (list(json.loads(printed)), json.loads(printed)))
                self.assertEqual((outcomes.dumps(said), said["notes"], said["assumptions"]), (printed, [], []))
        noted = OperationResult({"a": 1}, notes=[{"subject": "x", "sentence": "kept"}], assumptions=[{"fact": "y"}])
        self.assertEqual(full_envelope(noted, "toys", "toy"), noted.to_envelope("toys", "toy"), "a result's own notes stay")

    def test_the_bare_builder_takes_run_cli_s_four_arguments_and_refuses_a_program(self):
        outside = build_bare_outside_world(Path("."), (READS,), FakeReporter(), {"json": False})
        with self.assertRaises(SparkError) as refused:
            outside.run(["true"])
        self.assertEqual(refused.exception.code, "undeclared_effect")
        self.assertEqual(build_bare_outside_world(None, (RUNS,), FakeReporter()).run.__name__, "run")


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


class NoProject(Writing):
    """Operation: a run that writes and names no written project (the base's None)."""

    written_project = Operation.written_project


class ReadsOnly(Writing):
    """Operation: a run whose values narrow its effects to READS, as a dry run does."""

    def effects_of(self, values):
        return (READS,)


class Crashing(Writing):
    """Operation: a run that writes and crashes."""

    def run(self, project, found=None, *, outside):
        raise RuntimeError("it broke")


class AskedOnce(Writing):
    """Operation: a run that writes and counts how often its written project is asked for (P1035 PR 2)."""

    def __init__(self, raises=None):
        self.asked, self.raises = 0, raises

    def written_project(self, values):
        self.asked += 1
        if self.raises:
            raise self.raises("the project at /opt/someone")
        return Path(values["project"])


#: The step a FakeFollowUp adds, with a project path in its argv and its why.
THEN = NextStep("then", ["--project", "/opt/someone/p"], "then this, for /opt/someone/p")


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

    def test_with_no_homes_the_line_keeps_its_bytes(self):
        self.assertTrue(step_command(THEN).endswith("/then.py --project /opt/someone/p"), step_command(THEN))

    def test_a_step_of_an_op_with_a_verb_writes_the_verb_after_its_script(self):
        # P1237 L3: edit-layout is `layout.py edit`; the verb is the CLI's fact, beside OP_SCRIPTS, never in argv
        step = NextStep("edit-layout", ["--project", "/opt/someone/p", "--part", "TactileButton"], "keep it")
        self.assertTrue(step_command(step).endswith("/layout.py edit --project /opt/someone/p --part TactileButton"),
                        step_command(step))
        self.assertEqual(renderers.verb_of("show-layout"), [])

    def test_each_op_with_a_verb_has_its_script(self):
        self.assertEqual(sorted(set(renderers.OP_VERBS) - set(renderers.OP_SCRIPTS)), [])
        self.assertEqual(renderers.OP_SCRIPTS["edit-layout"], "layout.py")

    def test_a_word_equal_to_or_under_a_home_starts_with_the_home_variable(self):
        homes = {str(self.home)}
        self.assertEqual(shell_word(str(self.home), homes), '"$HOME"')
        self.assertEqual(shell_word(str(self.project), homes), '"$HOME"\'/my lamp\'')
        self.assertEqual(shell_word(str(self.home / "x"), homes), '"$HOME"/x')

    def test_a_word_that_only_starts_with_the_home_s_text_stays_whole(self):
        other = str(self.tmp / "h o2" / "x")
        self.assertEqual(shell_word(other, {str(self.home)}), "'%s'" % other)

    def test_the_longest_home_swaps_first_and_a_one_character_home_never(self):
        homes = {str(self.tmp), str(self.home)}
        self.assertEqual(shell_word(str(self.project), homes), '"$HOME"\'/my lamp\'')
        self.assertEqual(shell_word("/x", {"/"}), "/x")

    def test_the_line_of_a_look_under_the_home_folder(self):
        self.assertEqual(self.line(self.look("--no-simulation")),
                         '"$HOME"/spark/scripts/look.py --project "$HOME"\'/my lamp\' --no-simulation')

    def test_the_home_as_written_and_resolved_both_swap(self):
        link = self.tmp / "link"
        link.symlink_to(self.home)
        expected = '"$HOME"/spark/scripts/look.py --project "$HOME"\'/my lamp\''
        self.assertEqual(copy_line(self.look(), link, self.privacy(), link / "spark" / "scripts"), expected)
        self.assertEqual(copy_line(self.look(), link, self.privacy(), self.scripts), expected)

    def test_a_step_with_an_env_gives_none(self):
        self.assertIsNone(self.line(self.look(env={"SPARK_HOME": str(self.tmp / "store")})))

    def test_a_script_that_is_not_a_file_gives_none(self):
        (self.scripts / "look.py").unlink()
        self.assertIsNone(self.line(self.look()))

    def test_a_script_outside_the_home_folder_gives_none(self):
        # the review (refuter, question 1): spark installed in a sibling of the home folder would print its whole path
        scripts = self.tmp / "other" / "spark" / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "look.py").write_text("")
        self.assertIsNone(copy_line(self.look(), self.home, self.privacy(), scripts))

    def test_a_word_that_printable_changes_gives_none(self):
        self.assertIsNone(self.line(self.look("a\nb")))

    def test_a_line_that_the_mask_changes_gives_none(self):
        outside = self.tmp / "lamp"
        outside.mkdir()
        self.assertIsNone(self.line(self.look(project=outside), privacy=self.privacy(outside)))
        self.assertIsNone(self.line(self.look("--token", "s3cret"), privacy=self.privacy(secrets=["s3cret"])))

    def test_a_line_that_is_not_copyable_gives_none(self):
        # a quoted word that starts with ~ is no home folder to the shell: `copyable` refuses it
        self.assertIsNone(self.line(self.look("~x")))


class TheFollowUpTest(unittest.TestCase):
    """P1035: after an ok run that writes to a project, `run_operation` adds the follow-up's steps after the Operation's own,
    with one line each, and then, after a run that writes at any status but a crash (P1069), its refresh. A run that is not
    ok gets no steps, one that does not write or names no written project gets nothing, and a follow-up that raises adds
    one diagnostics line and leaves the result standing."""

    def followed(self, operation, follow_up, found=None, privacy=Privacy()):
        values = {"project": Path("p"), "found": found}
        return run_operation(operation, values, FakeOutsideWorld(), options=DEFAULT_RUN._replace(privacy=privacy, follow_up=follow_up))

    def test_an_ok_run_that_writes_ends_with_the_follow_up_after_its_own(self):
        follow_up = FakeFollowUp([THEN])
        result = self.followed(Writing(), follow_up)
        self.assertEqual([step.op for step in result.next], ["own", "then"])
        self.assertEqual(list(result.lines), ["  done", "line of then"])
        self.assertEqual((follow_up.asked, result.status(), list(result.diagnostics)), ([Path("p")], outcomes.OK, []))

    def test_a_run_that_names_no_written_project_gets_no_follow_up(self):
        follow_up = FakeFollowUp([THEN])
        result = self.followed(NoProject(), follow_up)
        self.assertEqual(([step.op for step in result.next], list(result.lines), follow_up.asked), (["own"], ["  done"], []))

    def test_a_run_that_does_not_write_gets_no_follow_up(self):
        follow_up = FakeFollowUp([THEN])
        result = self.followed(ReadsOnly(), follow_up)
        self.assertEqual(([step.op for step in result.next], list(result.lines), follow_up.asked), (["own"], ["  done"], []))

    def test_a_run_that_is_not_ok_gets_no_follow_up(self):
        for found in ("problems", "unchecked"):
            with self.subTest(found=found):
                follow_up = FakeFollowUp([THEN])
                result = self.followed(Writing(), follow_up, found)
                self.assertEqual(([step.op for step in result.next], list(result.lines), follow_up.asked), (["own"], ["  done"], []))

    def test_a_follow_up_that_raises_adds_one_diagnostics_line_and_the_result_stands(self):
        alone = self.followed(Writing(), None)
        result = self.followed(Writing(), FakeFollowUp([THEN], raises=OSError))
        self.assertEqual((result.next, result.lines, result.status()), (alone.next, alone.lines, outcomes.OK))
        self.assertEqual(list(result.diagnostics), [FOLLOW_FAILED_MESSAGE % "OSError"])
        self.assertEqual(FOLLOW_FAILED_MESSAGE % "OSError", "follow-up: OSError raised, the result stands")

    def test_a_line_that_raises_keeps_the_step(self):
        result = self.followed(Writing(), FakeFollowUp([THEN], line_raises=ValueError))
        self.assertEqual(([step.op for step in result.next], list(result.lines)), (["own", "then"], ["  done"]))
        self.assertEqual(list(result.diagnostics), [FOLLOW_FAILED_MESSAGE % "ValueError"])

    def test_a_line_that_raises_drops_only_its_own_line(self):
        # the review, refuter 4: each line is made on its own
        result = self.followed(Writing(), FakeFollowUp([THEN, THEN._replace(op="last")], line_raises=ValueError, raising_op="then"))
        self.assertEqual(([step.op for step in result.next], list(result.lines)), (["own", "then", "last"], ["  done", "line of last"]))
        self.assertEqual(list(result.diagnostics), [FOLLOW_FAILED_MESSAGE % "ValueError"])

    def test_a_step_that_runs_the_same_again_is_dropped(self):
        # the review, refuter 1: a follow-up that names the run itself would loop; the same Operation on another project stays
        again, other = NextStep("writing", ["--project", "p"], "the same run"), NextStep("writing", ["--project", "q"], "another project")
        follow_up = FakeFollowUp([again, other, NextStep("writing", ["--no-such-flag"], "refused by the parser")])
        result = self.followed(Writing(), follow_up)
        self.assertEqual([(step.op, step.argv) for step in result.next], [("own", ["--own"]), ("writing", ["--project", "q"]),
                                                                          ("writing", ["--no-such-flag"])])
        self.assertEqual(list(result.lines), ["  done", "line of writing", "line of writing"])

    def test_the_follow_up_s_why_is_masked_and_its_argv_stays_raw(self):
        privacy = Privacy.of(Path("/opt/someone/p"), Path("/opt/store"), Path("/opt/home"), ())
        result = self.followed(Writing(), FakeFollowUp([THEN]), privacy=privacy)
        self.assertEqual(result.next[-1].argv, THEN.argv)
        self.assertNotIn("/opt/someone/p", result.next[-1].why)
        self.assertEqual(result.next[-1].why, privacy.mask_text(THEN.why))

    def test_the_base_line_is_the_step_s_command_as_a_pasted_line(self):
        # P1256: the one builder `step_command` writes the line, and a PastedLine keeps its paths through the mask
        line = FollowUp().line(THEN)
        self.assertIsInstance(line, PastedLine)
        self.assertEqual(line, STEP_LINE % (step_command(THEN), THEN.why))

    def test_a_follow_up_s_words_after_the_command_stand_before_why(self):
        class Marking(FollowUp):
            def after_command(self, step):
                return " (yours)"
        self.assertEqual(Marking().line(THEN), STEP_LINE % (step_command(THEN) + " (yours)", THEN.why))
        self.assertEqual(FollowUp().after_command(THEN), "")

    def test_a_word_that_starts_with_an_equals_sign_is_quoted(self):
        # the review, refuter 2: shlex leaves `=ls` bare, and zsh runs it as the path of ls
        self.assertTrue(step_command(THEN._replace(argv=["=ls", "a=b"])).endswith("/then.py '=ls' a=b"))

    def test_a_why_with_a_line_end_stays_on_its_one_line(self):
        # the review, refuter 5: the why goes through printable, so it cannot fake a line of spark's own
        line = FollowUp().line(THEN._replace(why="a\n  next: rm -rf x — b"))
        self.assertNotIn("\n", line)
        self.assertTrue(line.endswith(" — a?  next: rm -rf x — b"), line)

    def test_the_masked_run_keeps_the_real_paths_of_a_follow_up_s_line(self):
        # P1256: masked, the line read `--project <project>`, which a shell reads as a redirection
        class Then(FollowUp):
            def steps(self, project):
                return [THEN]
        privacy = Privacy.of(Path("/opt/someone/p"), Path("/opt/store"), Path("/opt/home"), ())
        result = self.followed(Writing(), Then(), privacy=privacy)
        self.assertIn("--project /opt/someone/p", result.lines[-1])
        self.assertNotIn("<project>", result.lines[-1])

    def test_the_flat_line_holds_next_last(self):
        said = OperationResult(None, next=[THEN]).to_envelope("t", "o")["next"]
        self.assertEqual(FlatJsonLine.render(OperationResult({"a": 1}), "t", "o"), '{"a": 1}')
        line = json.loads(FlatJsonLine.render(OperationResult({"a": 1, "z": 2}, next=[THEN]), "t", "o"))
        self.assertEqual((line, list(line)[-1]), ({"a": 1, "z": 2, "next": said}, "next"))
        self.assertEqual(FlatJsonLine.render(OperationResult(None, next=[THEN]), "t", "o"), "")
        own = {"op": "own", "argv": [], "why": "its own"}
        line = json.loads(FlatJsonLine.render(OperationResult({"next": [own], "kept": []}, next=[THEN]), "t", "o"))
        self.assertEqual((line["next"], list(line)[-1]), ([own] + said, "next"))
        self.assertEqual(FlatJsonLine.render(OperationResult([1, 2], next=[THEN]), "t", "o"), "[1, 2]")

    def test_the_flat_line_with_fix_holds_the_first_fix_before_next(self):
        # P1055: the result says the fix (first_fix), and the Renderer only prints it; a `fix` in `data` gives way (A7)
        said = OperationResult(None, next=[THEN]).to_envelope("t", "o")["next"]
        line = json.loads(FixFlatJsonLine.render(OperationResult({"a": 1}, [UNCHECKED._replace(fix=""), PROBLEM], next=[THEN]), "t", "o"))
        self.assertEqual((line, list(line)), ({"a": 1, "fix": PROBLEM.fix, "next": said}, ["a", "fix", "next"]))
        self.assertEqual(json.loads(FixFlatJsonLine.render(OperationResult({"a": 1}), "t", "o")), {"a": 1, "fix": None})
        self.assertEqual(FixFlatJsonLine.render(OperationResult(None, [PROBLEM], next=[THEN]), "t", "o"), "")
        self.assertEqual(json.loads(FixFlatJsonLine.render(OperationResult({"fix": "its own"}, [PROBLEM]), "t", "o")), {"fix": PROBLEM.fix})
        self.assertIsNone(FixFlatJsonLine.render_bad_argument(OperationResult(None), "t", "o"))

    def test_an_ok_run_that_writes_refreshes_after_its_steps_with_a_line_and_a_note(self):
        # P1035 PR 2 (D16): the refresh comes after the steps and their lines, and its sentence is a line and a note
        follow_up = FakeFollowUp([THEN], refreshed="wrote the page again")
        result = self.followed(Writing(), follow_up)
        self.assertEqual(list(result.lines), ["  done", "line of then", "  wrote the page again"])
        self.assertEqual(list(result.notes), [{"subject": "the page", "sentence": "wrote the page again"}])
        self.assertEqual((follow_up.refreshed_at, [step.op for step in result.next], list(result.diagnostics)),
                         ([Path("p")], ["own", "then"], []))

    def test_a_refresh_that_wrote_nothing_adds_nothing(self):
        follow_up = FakeFollowUp([THEN])
        result = self.followed(Writing(), follow_up)
        self.assertEqual((list(result.lines), result.notes, follow_up.refreshed_at), (["  done", "line of then"], None, [Path("p")]))

    def test_no_refresh_after_a_run_that_does_not_write_names_no_project_or_crashed(self):
        for operation in (ReadsOnly(), NoProject(), Crashing()):
            with self.subTest(operation=type(operation).__name__):
                follow_up = FakeFollowUp([], refreshed="wrote the page again")
                result = self.followed(operation, follow_up)
                self.assertEqual((follow_up.refreshed_at, result.notes), ([], None))
                self.assertNotIn("  wrote the page again", list(result.lines))

    def test_a_run_that_is_not_ok_and_writes_is_refreshed_with_no_steps(self):
        # P1069, story 0c of P793: a run that wrote before it stopped writes the page again, and the steps stay an ok run's
        for found, status in (("problems", outcomes.PROBLEMS), ("unchecked", outcomes.COULD_NOT_RUN)):
            with self.subTest(found=found):
                follow_up = FakeFollowUp([THEN], refreshed="wrote the page again")
                result = self.followed(Writing(), follow_up, found)
                self.assertEqual((follow_up.refreshed_at, follow_up.asked), ([Path("p")], []))
                self.assertEqual(list(result.notes), [{"subject": "the page", "sentence": "wrote the page again"}])
                self.assertEqual(list(result.lines), ["  done", "  wrote the page again"])
                self.assertEqual(([step.op for step in result.next], result.status(), list(result.diagnostics)), (["own"], status, []))

    def test_the_refresh_s_condition_is_a_run_that_did_not_crash(self):
        # the P1038 design's round 2 (B11): story 0c of P793 (P1069) widened this one function, and a crash stays out by name
        crash = Finding.of(outcomes.COULD_NOT_RUN, None, codes.CRASH, "RuntimeError")
        results = [OperationResult(), OperationResult(findings=[PROBLEM]), OperationResult(findings=[UNCHECKED]),
                   OperationResult(findings=[crash]), OperationResult(findings=[PROBLEM, crash])]
        self.assertEqual([refreshes(result) for result in results], [True, True, True, False, False])

    def test_a_refresh_that_raises_adds_one_diagnostics_line_and_the_result_stands(self):
        alone = self.followed(Writing(), FakeFollowUp([THEN]))
        result = self.followed(Writing(), FakeFollowUp([THEN], refreshed="wrote the page again", refresh_raises=OSError))
        self.assertEqual(result._replace(diagnostics=()), alone._replace(diagnostics=()))
        self.assertEqual(list(result.diagnostics), [REFRESH_FAILED_MESSAGE % ("OSError", "the page")])
        self.assertEqual(REFRESH_FAILED_MESSAGE % ("OSError", "page.html"), "refresh: OSError raised, page.html not written again, the result stands")

    def test_the_written_project_is_asked_once_for_the_steps_and_the_refresh(self):
        # PR 1's architecture lens: _followed asks once and shares the project
        operation, follow_up = AskedOnce(), FakeFollowUp([THEN], refreshed="wrote the page again")
        self.followed(operation, follow_up)
        self.assertEqual((operation.asked, follow_up.asked, follow_up.refreshed_at), (1, [Path("p")], [Path("p")]))

    def test_a_written_project_that_raises_adds_one_line_and_neither_steps_nor_a_refresh(self):
        follow_up = FakeFollowUp([THEN], refreshed="wrote the page again")
        result = self.followed(AskedOnce(raises=KeyError), follow_up)
        self.assertEqual(([step.op for step in result.next], list(result.lines), follow_up.asked, follow_up.refreshed_at),
                         (["own"], ["  done"], [], []))
        self.assertEqual(list(result.diagnostics), [FOLLOW_FAILED_MESSAGE % "KeyError"])

    def test_a_closing_line_comes_after_the_step_lines(self):
        # P1292: the follow-up's one closing line, asked after the step lines
        follow_up = FakeFollowUp([THEN], closing="c")
        result = self.followed(Writing(), follow_up)
        self.assertEqual(list(result.lines), ["  done", "line of then", "c"])
        self.assertEqual((follow_up.closed_at, list(result.diagnostics)), ([Path("p")], []))

    def test_a_closing_line_comes_with_no_step(self):
        result = self.followed(Writing(), FakeFollowUp([], closing="c"))
        self.assertEqual(([step.op for step in result.next], list(result.lines)), (["own"], ["  done", "c"]))

    def test_a_closing_line_comes_before_the_refresh_s_line(self):
        # P1292's council, F3: after the step lines and before the refresh's line
        result = self.followed(Writing(), FakeFollowUp([THEN], closing="c", refreshed="wrote the page again"))
        self.assertEqual(list(result.lines), ["  done", "line of then", "c", "  wrote the page again"])

    def test_a_run_that_is_not_ok_or_names_no_project_gets_no_closing_line(self):
        for operation, found in ((Writing(), "problems"), (Writing(), "unchecked"), (NoProject(), None), (ReadsOnly(), None)):
            with self.subTest(operation=type(operation).__name__, found=found):
                follow_up = FakeFollowUp([], closing="c")
                result = self.followed(operation, follow_up, found)
                self.assertNotIn("c", list(result.lines))
                self.assertEqual(follow_up.closed_at, [])

    def test_steps_that_raise_give_one_diagnostics_line_and_no_closing_line(self):
        follow_up = FakeFollowUp([], raises=OSError, closing="c")
        result = self.followed(Writing(), follow_up)
        self.assertEqual((list(result.lines), list(result.diagnostics)), (["  done"], [FOLLOW_FAILED_MESSAGE % "OSError"]))
        self.assertEqual(follow_up.closed_at, [])

    def test_a_closing_line_that_raises_adds_one_diagnostics_line_and_the_result_stands(self):
        alone = self.followed(Writing(), FakeFollowUp([THEN]))
        result = self.followed(Writing(), FakeFollowUp([THEN], closing="c", closing_raises=ValueError))
        self.assertEqual(result._replace(diagnostics=()), alone._replace(diagnostics=()))
        self.assertEqual(list(result.diagnostics), [FOLLOW_FAILED_MESSAGE % "ValueError"])

    def test_the_base_gives_no_closing_line(self):
        self.assertIsNone(FollowUp().closing_line(Path("p")))
        self.assertEqual(list(self.followed(Writing(), FollowUp()).lines), ["  done"])

    def test_the_closing_line_is_masked_by_the_operation_s_privacy_alone(self):
        # P1292 review (refuter 1), P1263: the core run masks a run with its Operation's `privacy_for`. BuildBoard has
        # none, so the CLI prints the closing line as the follow-up gave it, and FlowFollowUp masks it with show's own mask
        # (test_flow's TheClosingLineTest). An Operation with a `privacy_for` masks it as any line: it is a plain str.
        import contextlib
        import io
        line = "  NOW (x): in /opt/someone/p"

        class Masked(Writing):
            privacy_for = staticmethod(lambda project: Privacy.of(Path("/opt/someone/p"), Path("/opt/store"), Path("/opt/home"), ()))
        for operation, said in ((Writing(), line), (Masked(), "  NOW (x): in <project>")):
            with self.subTest(operation=type(operation).__name__), contextlib.redirect_stdout(io.StringIO()) as out:
                code = run_cli(HelpText("writing.py", follow_up=FakeFollowUp([], closing=line)), operation, ["--project", "p"],
                               outside_builder=None, outside=FakeOutsideWorld())
                self.assertEqual((code, out.getvalue().splitlines()[-1]), (0, said))

    def test_run_cli_hands_the_cli_s_follow_up_to_the_run(self):
        import contextlib
        import io
        follow_up = FakeFollowUp([THEN])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = run_cli(HelpText("writing.py", follow_up=follow_up), Writing(), ["--project", "p", "--json"],
                           outside_builder=None, outside=FakeOutsideWorld())
        self.assertEqual((code, [step["op"] for step in json.loads(out.getvalue())["next"]], follow_up.asked), (0, ["own", "then"], [Path("p")]))
        self.assertIsNone(HelpText("writing.py").follow_up)


class TheChildEnvironmentTest(unittest.TestCase):
    """P1784: every program that spark starts gets only the variables it needs."""

    def test_a_child_gets_the_child_variables_and_no_other_name(self):
        kept = {"PATH": "/bin", "HOME": "/h", "LANG": "C", "LC_ALL": "C", "LC_CTYPE": "C", "LC_COLLATE": "C", "LC_MESSAGES": "C",
                "LC_MONETARY": "C", "LC_NUMERIC": "C", "LC_TIME": "C", "TMPDIR": "/t", "TZ": "UTC", "PYTHONPATH": "/p"}
        environ = dict(kept, PYTHONPATHX="x", MYPATH="m", SPARK_HOME="/s", SPARK_HOME_X="y", LC_API_TOKEN="t", SSH_AUTH_SOCK="/a", FOO="f")
        self.assertEqual(set(child_environment(environ)), set(kept))
        self.assertEqual(set(child_environment(environ, ("FOO", "NOT_SET"))), set(kept) | {"FOO"})

    #: A real child that prints the names of its environment, one JSON list.
    NAMES = [sys.executable, "-c", "import json, os; print(json.dumps(sorted(os.environ)))"]

    def names(self, runner, **options):
        return set(json.loads(runner.run(self.NAMES, capture_output=True, text=True, **options).stdout))

    def test_a_secret_variable_never_reaches_a_child_P1784(self):
        environ = {"PATH": os.environ["PATH"], "HOME": "/h", "SPARK_MCP_TOKEN": "t", "ANTHROPIC_API_KEY": "k", "WOKWI_CLI_TOKEN": "w",
                   "SSH_AUTH_SOCK": "/a", "HTTPS_PROXY": "http://p"}
        seen = self.names(ProgramRunner(environ=environ))
        self.assertTrue({"PATH", "HOME"} <= seen, seen)
        self.assertFalse(seen & {"SPARK_MCP_TOKEN", "ANTHROPIC_API_KEY", "WOKWI_CLI_TOKEN", "SSH_AUTH_SOCK", "HTTPS_PROXY"}, seen)

    def test_an_operation_that_runs_a_program_gives_it_only_the_child_variables(self):
        from unittest import mock
        with mock.patch.dict(os.environ, SPARK_MCP_TOKEN="t", ANTHROPIC_API_KEY="k"):
            seen = self.names(build_outside_world((READS, RUNS), FakeReporter()).run.__self__)
        self.assertIn("PATH", seen)
        self.assertFalse(seen & {"SPARK_MCP_TOKEN", "ANTHROPIC_API_KEY"}, seen)

    def test_a_name_kept_at_the_call_reaches_the_child(self):
        runner = ProgramRunner(environ={"PATH": os.environ["PATH"], "WOKWI_CLI_TOKEN": "w", "OTHER_TOKEN": "o"})
        seen = self.names(runner, pass_env=("WOKWI_CLI_TOKEN",))
        self.assertIn("WOKWI_CLI_TOKEN", seen)
        self.assertNotIn("OTHER_TOKEN", seen)

    def test_an_env_the_caller_gives_is_kept_to_the_list_too(self):
        seen = self.names(ProgramRunner(environ={}), env={"PATH": os.environ["PATH"], "SECRET_TOKEN": "s"})
        self.assertIn("PATH", seen)
        self.assertNotIn("SECRET_TOKEN", seen)

    def test_the_setting_adds_exact_names_only(self):
        environ = {"PATH": os.environ["PATH"], "FOO": "f", "FOOBAR": "b", "SPARK_PASS_ENV": "FOO *"}
        seen = self.names(ProgramRunner(environ=environ))
        self.assertIn("FOO", seen)
        self.assertFalse(seen & {"FOOBAR", "SPARK_PASS_ENV"}, seen)

    def test_an_env_the_caller_gives_never_gains_the_runner_s_names(self):
        runner = ProgramRunner(environ={"PATH": os.environ["PATH"], "FOO": "f", "SPARK_PASS_ENV": "FOO"})
        self.assertNotIn("FOO", self.names(runner, env={"PATH": os.environ["PATH"]}))


if __name__ == "__main__":
    unittest.main()
