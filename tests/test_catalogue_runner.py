"""
P1402 (#2009, R2): `CatalogueRunner`, the core Service that runs one Operation of a frontend's registry from its name and
its JSON values, for a frontend that is not the CLI (the MCP server, the local server). These tests hold its refusals,
each the full envelope with one `unchecked` item, its run through `run_operation` with the frontend's Reporter and the
area's builder bound with `json` true, and its two policies with the `make_consent` seam. P1430 (#2047) adds the policy's
`privacy_for` and what `describe()` hides. The toys are test_core's, and this file's own.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_catalogue_runner
"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fakes import FakeReporter  # noqa: E402
from test_core import SOMEONE, TOOL, Masked, ReadsOnly, Reporting, Toy, Writing  # noqa: E402
from spark.core import outcomes  # noqa: E402
from spark.core.catalogue_runner import CatalogueRunner, EnvelopeResult, LocalServerRunPolicy, RunPolicy  # noqa: E402
from spark.core.describe_operations import DescribeOperations  # noqa: E402
from spark.core.events import BEGIN, LINE, Event  # noqa: E402
from spark.core.operation import ASKS, COMMON_ARGUMENTS, READS, RUNS, WRITES, Argument, Operation  # noqa: E402
from spark.core.outside import build_outside_world, refuse_consent  # noqa: E402
from spark.core.privacy import MaskingReporter, Privacy  # noqa: E402
from spark.core.renderers import full_envelope  # noqa: E402
from spark.core.result import Finding, NextStep, OperationResult  # noqa: E402
from spark.core.replies import EITHER, PERSON, YES_NO, GivenReplyStrategy, OneQuestionReplyStrategy, Question, Reply, ReplyStrategy  # noqa: E402
from spark.core.text_guards import guard_lines  # noqa: E402

#: The keys of the full envelope, which every answer of the runner holds, a refusal too.
KEYS = sorted(full_envelope(OperationResult(), "t", "o"))
#: The words and the fixes of the refusals, as an agent reads them: literals, so a test never takes the code's own text.
NOT_SERVED, NEEDS_YES, BAD_ARGUMENT = "not_served", "needs_yes", "bad_argument"
PICK_ONE = "pick one of the operations this frontend lists"
NO_PATH = "leave the path out, or give one inside the project where this frontend takes paths"
SEND_WITH_YES = "ask the person, then send the run again with yes set to true"
AS_THE_SCHEMA = "give the values as the operation's input schema lists them"
REPORT_IT = "report this to the maintainers of the app with the stderr traceback"
NAME_ITS_FOLDER = "run the operation where you name its folder yourself: this frontend sets the project, and the operation takes none"
SERVES_READS_AND_WRITES = "run the operation where it may run programs, touch a board or fetch: this frontend serves reads and writes only"


class NoProject(Operation):
    """Operation: a toy that takes no `project`, only a str positional that could name one."""

    name = "no-project"
    arguments = (Argument(("where",), "where", str, "a folder", required=True), COMMON_ARGUMENTS["json"])
    effects = (READS,)

    def run(self, where, *, outside):
        return OperationResult({"where": where})


def preset():
    """A policy that sets the project itself and refuses nothing."""
    return RunPolicy({"project": Path("fixed")})


def never_built(op):
    """An `outside_for` that fails the test: a refusal builds no world."""
    raise AssertionError("a refusal asked for the builder of %s" % op)


def runner(registry=None, outside_for=never_built, policy=None, reporter=None):
    """A CatalogueRunner over `registry` (the toy and the writing toy when None), with tool `t`."""
    return CatalogueRunner(registry or {"toy": Toy, "writing": Writing}, outside_for, reporter or FakeReporter(), policy or RunPolicy(), "t")


def the_toy_s_builder(asked):
    """An `outside_for` whose builder keeps what it is handed and builds a world that finds the toy's flasher."""
    def builder(project, effects, reporter, values):
        asked.append((project, effects, reporter, values))
        return build_outside_world(effects, reporter, find_tool={"flasher": TOOL}.get)
    return lambda op: builder


class TheRefusalsTest(unittest.TestCase):
    """P1402 steps 1 to 3: a refusal is the full envelope with one `unchecked` item, and no world is built."""

    def refused(self, answer, code, op):
        """The one `unchecked` item of `answer`, which must be a refusal of `code` with the full envelope."""
        envelope = answer.envelope
        self.assertIsInstance(answer, EnvelopeResult)
        self.assertEqual((sorted(envelope), len(envelope), envelope["status"], envelope["tool"], envelope["op"], envelope["problems"]),
                         (KEYS, 11, outcomes.COULD_NOT_RUN, "t", op, []))
        self.assertEqual((len(envelope["unchecked"]), envelope["unchecked"][0]["code"], answer.diagnostics), (1, str(code), []))
        return envelope["unchecked"][0]

    def test_an_op_off_the_registry_is_not_served(self):
        item = self.refused(runner().run("deploy", {}), NOT_SERVED, "deploy")
        self.assertEqual(item["fix"], PICK_ONE)
        self.assertIn("deploy", item["sentence"])

    def test_an_op_that_is_no_str_is_not_served(self):
        for op in (["toy"], 3, None):
            with self.subTest(op=op):
                self.refused(runner().run(op, {}), NOT_SERVED, str(op))

    def test_an_op_that_takes_no_preset_key_is_not_served(self):
        item = self.refused(runner({"no-project": NoProject}, policy=preset()).run("no-project", {"where": "elsewhere"}),
                            NOT_SERVED, "no-project")
        self.assertEqual(item["fix"], NAME_ITS_FOLDER)
        self.assertIn("project", item["sentence"])

    def test_values_that_are_no_json_object_are_a_bad_argument_with_the_variant_s_fix(self):
        for values in (["--what", "ok"], "what=ok", 3):
            with self.subTest(values=values):
                item = self.refused(runner().run("toy", values), BAD_ARGUMENT, "toy")
                self.assertEqual(item["fix"], AS_THE_SCHEMA)

    def test_a_key_no_argument_takes_is_a_bad_argument_with_the_variant_s_fix(self):
        for values in ({"colour": "red"}, {"json": True}):
            with self.subTest(values=values):
                item = self.refused(runner().run("toy", values), BAD_ARGUMENT, "toy")
                self.assertEqual(item["fix"], AS_THE_SCHEMA)
                self.assertIn(sorted(values)[0], item["sentence"])

    def test_a_value_the_parser_refuses_is_a_bad_argument(self):
        item = self.refused(runner().run("toy", {"left": True, "right": True}), BAD_ARGUMENT, "toy")
        self.assertEqual(item["fix"], AS_THE_SCHEMA)

    def test_every_operation_s_own_argument_left_out_is_a_bad_argument_never_a_crash_is_P1822(self):
        from spark.core.operation import own_argument
        from spark.operation_catalogue import CATALOGUE
        everything = runner(CATALOGUE)
        by_argparse = []
        for op, entry in CATALOGUE.items():
            own = own_argument(entry)
            if own is None or own.kind is bool or own.nargs == "?":
                continue
            with self.subTest(op=op):
                item = self.refused(everything.run(op, {}), BAD_ARGUMENT, op)
                if "are required" in item["sentence"]:  # argparse's own sentence for a flag that is required comes first
                    by_argparse.append(op)
                else:
                    self.assertIn("needs `%s`" % own.dest, item["sentence"])
        self.assertEqual(by_argparse, ["keep-picture", "features-set"])  # the two whose other flag is required: a third must be looked at

    def test_values_none_are_no_values(self):
        asked = []
        answer = runner(outside_for=the_toy_s_builder(asked)).run("toy", None)
        self.assertEqual((answer.envelope["status"], answer.envelope["data"]["what"], len(asked)), (outcomes.OK, "ok", 1))


#: P1402 step 3b: a child Python that runs a toy whose own child prints, through a runner with the frontend's Reporter on
#: stderr, and says the run's status on stderr: its stdout is an MCP server's channel, so it must stay empty.
CHILD = """
import sys
sys.path.insert(0, %r)
from spark.core.catalogue_runner import CatalogueRunner, RunPolicy
from spark.core.events import TerminalReporter
from spark.core.operation import READS, RUNS, Operation
from spark.core.outside import build_bare_outside_world
from spark.core.result import OperationResult

class Printing(Operation):
    name, effects = "printing", (READS, RUNS)

    def run(self, *, outside):
        outside.run([sys.executable, "-c", "print('the child said this')"], check=True)
        return OperationResult({"ran": True})

answer = CatalogueRunner({"printing": Printing}, lambda op: build_bare_outside_world, TerminalReporter(sys.stderr), RunPolicy(), "t")
print(answer.run("printing", {}).envelope["status"], file=sys.stderr)
""" % str(ROOT / "scripts")


class TheRunTest(unittest.TestCase):
    """P1402 step 3b: a run goes through `run_operation` with the frontend's Reporter and the area's builder."""

    def test_a_child_s_output_goes_beside_the_events_and_never_on_stdout(self):
        import subprocess
        ran = subprocess.run([sys.executable, "-c", CHILD], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual((ran.returncode, ran.stdout, ran.stderr.split()), (0, "", ["the", "child", "said", "this", outcomes.OK]))

    def test_an_ok_run_and_a_crash_answer_with_the_eleven_keys(self):
        for what, status in (("ok", outcomes.OK), ("problems", outcomes.PROBLEMS), ("crash", outcomes.COULD_NOT_RUN)):
            with self.subTest(what=what):
                envelope = runner(outside_for=the_toy_s_builder([])).run("toy", {"what": what}).envelope
                self.assertEqual((sorted(envelope), envelope["status"], envelope["tool"], envelope["op"]), (KEYS, status, "t", "toy"))

    def test_the_answer_and_the_events_of_an_operation_with_a_privacy_for_are_masked(self):
        reporter = FakeReporter()
        answer = runner({"masked": Masked}, the_toy_s_builder([]), reporter=reporter).run("masked", {"project": str(SOMEONE)})
        self.assertEqual((answer.envelope["data"], answer.envelope["problems"][0]["subject"]), ({"project": "<project>"}, "<project>"))
        self.assertEqual([event.text for event in reporter.events], ["reading <project>"])
        self.assertNotIn(str(SOMEONE), json.dumps(answer.envelope))

    def test_the_events_reach_the_frontend_s_reporter(self):
        reporter = FakeReporter()
        runner({"reporting": Reporting}, the_toy_s_builder([]), reporter=reporter).run("reporting", {})
        self.assertEqual([(event.kind, event.text) for event in reporter.events], [(BEGIN, None), (LINE, "said now")])

    def test_the_builder_gets_the_project_the_masked_reporter_and_json_true(self):
        """P1661: and `terminal` false, so no area's world asks in this process's terminal: the frontend's person is not at it."""
        asked, reporter = [], FakeReporter()
        runner({"masked": Masked}, the_toy_s_builder(asked), reporter=reporter).run("masked", {"project": str(SOMEONE)})
        project, effects, handed, values = asked[0]
        self.assertEqual((len(asked), project, effects, values), (1, SOMEONE, (READS,), {"project": SOMEONE, "json": True, "terminal": False}))
        self.assertEqual((type(handed), handed.inner), (MaskingReporter, reporter))

    def test_a_crash_s_traceback_is_in_the_diagnostics_guarded_and_never_in_the_envelope(self):
        answer = runner(outside_for=the_toy_s_builder([])).run("toy", {"what": "crash"})
        self.assertEqual(answer.envelope["unchecked"][0]["code"], "crash")
        self.assertEqual(answer.diagnostics[:2], ["toy: crashed, RuntimeError", REPORT_IT])
        self.assertIn("RuntimeError: boom at /opt/someone/project", answer.diagnostics)
        self.assertEqual(answer.diagnostics, guard_lines("\n".join(answer.diagnostics)).split("\n"))
        self.assertNotIn("boom", json.dumps(answer.envelope))

    def test_a_crash_s_lines_go_through_the_guard(self):
        class Raw(Toy):
            def run(self, project, what, left, right, *, outside):
                return OperationResult(diagnostics=["a \x1b[31mred\x1b[0m line"])
        answer = runner({"toy": Raw}, the_toy_s_builder([])).run("toy", {})
        self.assertEqual(answer.diagnostics, guard_lines("a \x1b[31mred\x1b[0m line").split("\n"))
        self.assertNotIn("\x1b", "".join(answer.diagnostics))

    def test_describe_is_describe_operations_data_over_the_registry(self):
        registry = {"toy": Toy, "writing": Writing, "masked": Masked}
        self.assertEqual(runner(registry).describe(), DescribeOperations(registry).run(outside=None).data)
        self.assertEqual([one["op"] for one in runner(registry).describe()["operations"]], ["toy", "writing", "masked"])


class Asking(Operation):
    """Operation: a toy that declares `asks` (or not, in the subclass) and keeps the `make_consent` of each world it gets."""

    name = "asking"
    arguments = (COMMON_ARGUMENTS["project"], COMMON_ARGUMENTS["json"])
    effects = (READS, ASKS)
    seen = []

    def run(self, project, *, outside):
        type(self).seen.append(outside.make_consent)
        return OperationResult({"asked": True})


class NotAsking(Asking):
    """Operation: the same toy, with no `asks`."""

    name = "not-asking"
    effects = (READS,)
    seen = []


class Running(Toy):
    """Operation: the toy that declares `runs` and `writes`."""

    name = "running"
    effects = (READS, RUNS, WRITES)


def own_consent(line):
    """The consent of the area's own builder."""
    return "the area's own"


def relayed(line):
    """The consent a frontend relays to the person."""
    return "relayed"


def with_consent():
    """The base policy with a `make_consent` the frontend sets."""
    return RunPolicy(make_consent=relayed)


def the_asking_builder(project, effects, reporter, values):
    """An area's builder that hands its own consent, as the bench's does."""
    return build_outside_world(effects, reporter, make_consent=own_consent)


class TheLocalServerPolicyTest(unittest.TestCase):
    """P1402 step 4: the local server sets the project, refuses a path from the request and a run beyond reads and writes,
    and runs a write only with `yes` true."""

    def local(self, registry, asked=None):
        return runner(registry, the_toy_s_builder([] if asked is None else asked), LocalServerRunPolicy(Path("server-p")))

    def test_reads_run_free_with_the_server_s_project(self):
        asked = []
        answer = self.local({"toy": Toy}, asked).run("toy", {"what": "ok"})
        self.assertEqual((answer.envelope["status"], [given[0] for given in asked]), (outcomes.OK, [Path("server-p")]))

    def test_a_write_with_no_yes_or_a_yes_that_is_not_true_is_not_served_with_the_yes_fix(self):
        # P1430: its own word, needs_yes (was not_served, which three other refusals share)
        for yes in (False, "true", 1, None):
            with self.subTest(yes=yes):
                item = TheRefusalsTest.refused(self, self.local({"writing": Writing}).run("writing", {}, yes=yes), NEEDS_YES, "writing")
                self.assertEqual(item["fix"], SEND_WITH_YES)

    def test_a_write_with_yes_true_runs(self):
        asked = []
        answer = self.local({"writing": Writing}, asked).run("writing", {}, yes=True)
        self.assertEqual((answer.envelope["status"], answer.envelope["data"], len(asked)), (outcomes.OK, {"project": "server-p"}, 1))

    def test_a_dry_run_that_narrows_to_reads_runs_free(self):
        answer = self.local({"writing": ReadsOnly}).run("writing", {})
        self.assertEqual(answer.envelope["status"], outcomes.OK)

    def test_a_run_beyond_reads_and_writes_is_not_served_with_yes_true_too(self):
        for yes in (True, False):
            with self.subTest(yes=yes):
                item = TheRefusalsTest.refused(self, self.local({"running": Running}).run("running", {}, yes=yes), NOT_SERVED, "running")
                self.assertEqual(item["fix"], SERVES_READS_AND_WRITES)
                self.assertIn("runs", item["sentence"])

    def test_a_str_that_a_path_token_marks_is_a_path_too_and_is_refused_as_a_path_kind_is_P1534(self):
        class ReadsAFile(Toy):
            arguments = Toy.arguments + (Argument(("--file",), "file", str, "a file of the project", path_token=0),)

        item = TheRefusalsTest.refused(self, self.local({"toy": ReadsAFile}).run("toy", {"file": "notes.txt"}), NOT_SERVED, "toy")
        self.assertEqual(item["fix"], NO_PATH)
        self.assertIn("file", item["sentence"])
        self.assertEqual(self.local({"toy": ReadsAFile}).describe()["operations"][0]["arguments"].keys() & {"project", "file"}, set())

    def test_a_project_in_the_request_is_not_served_with_the_path_fix(self):
        for project in ("elsewhere", "server-p"):
            with self.subTest(project=project):
                item = TheRefusalsTest.refused(self, self.local({"toy": Toy}).run("toy", {"project": project}), NOT_SERVED, "toy")
                self.assertEqual(item["fix"], NO_PATH)
                self.assertIn("project", item["sentence"])

    def test_an_operation_that_takes_no_project_is_not_served(self):
        item = TheRefusalsTest.refused(self, self.local({"no-project": NoProject}).run("no-project", {"where": "x"}), NOT_SERVED, "no-project")
        self.assertEqual(item["fix"], NAME_ITS_FOLDER)


#: P1430: the places of the policy's mask, and an account token that only the policy knows.
HERE, STORE, HOME, TOKEN = Path("/opt/someone/p"), Path("/opt/someone/store"), Path("/opt/someone"), "tok-1430-secret"


def the_policy_s_privacy(project):
    """The `privacy_for` a frontend hands its policy, as `show_flow.privacy_for` builds one: paths and a token."""
    return Privacy.of(project, STORE, HOME, [TOKEN])


class Leaky(Operation):
    """Operation: a toy with no `privacy_for` that answers paths under the project, the store and the home, and the token,
    in its data, a Finding, an Event and a NextStep's `argv` and `env`."""

    name = "leaky"
    arguments = (COMMON_ARGUMENTS["project"], COMMON_ARGUMENTS["json"])
    effects = (READS,)
    ran = []

    def run(self, project, *, outside):
        type(self).ran.append(project)
        outside.report(Event.line("leaky", "reading %s with %s" % (project, TOKEN)))
        found = Finding(outcomes.PROBLEMS, str(project), "odd", "odd at %s" % project, "look at %s" % (STORE / "parts"))
        step = NextStep("show-flow", ["--project", str(project), "--token", TOKEN], "look at %s" % project, env={"SPARK_HOME": str(STORE)})
        return OperationResult({"project": str(project), "store": str(STORE / "parts"), "home": str(HOME / "notes"), "token": TOKEN},
                               [found], [step])


class OwnMasked(Leaky):
    """Operation: the same toy with a `privacy_for` of its own, of the paths alone: it knows no token."""

    name = "own-masked"
    privacy_for = staticmethod(lambda project: Privacy.of(project, STORE, HOME, ()))


class ThePolicyPrivacyTest(unittest.TestCase):
    """P1430: the policy hands the frontend's `privacy_for`, and the runner masks with it a run's Events, the answered result
    and a refusal, and under a preset a NextStep's `argv` and `env` too."""

    def setUp(self):
        Leaky.ran.clear()

    def answer(self, op, policy, reporter=None, asked=None):
        registry = {"leaky": Leaky, "own-masked": OwnMasked}
        values = {} if policy.preset else {"project": str(HERE)}
        return runner(registry, the_toy_s_builder([] if asked is None else asked), policy, reporter).run(op, values).envelope

    def test_an_operation_with_no_privacy_for_is_masked_by_the_policy_s(self):
        envelope = self.answer("leaky", RunPolicy(privacy_for=the_policy_s_privacy))
        self.assertEqual(envelope["data"], {"project": "<project>", "store": "<store>/parts", "home": "~/notes", "token": "***"})
        self.assertEqual([(item["subject"], item["sentence"], item["fix"]) for item in envelope["problems"]],
                         [("<project>", "odd at <project>", "look at <store>/parts")])
        self.assertEqual(envelope["next"][0]["why"], "look at <project>")

    def test_its_events_are_masked_too(self):
        reporter = FakeReporter()
        self.answer("leaky", RunPolicy(privacy_for=the_policy_s_privacy), reporter)
        self.assertEqual([event.text for event in reporter.events], ["reading <project> with ***"])

    def test_an_operation_with_its_own_privacy_for_is_masked_by_both(self):
        reporter = FakeReporter()
        envelope = self.answer("own-masked", RunPolicy(privacy_for=the_policy_s_privacy), reporter)
        self.assertEqual(envelope["data"], {"project": "<project>", "store": "<store>/parts", "home": "~/notes", "token": "***"})
        self.assertEqual([event.text for event in reporter.events], ["reading <project> with ***"])
        self.assertNotIn(TOKEN, json.dumps(envelope))

    def test_under_a_preset_a_next_step_s_argv_and_env_are_masked(self):
        for op in ("leaky", "own-masked"):
            with self.subTest(op=op):
                envelope = self.answer(op, LocalServerRunPolicy(HERE, privacy_for=the_policy_s_privacy))
                step = envelope["next"][0]
                self.assertEqual((step["argv"], step["env"]), (["--project", "<project>", "--token", "***"], {"SPARK_HOME": "<store>"}))
                self.assertNotIn("/opt/someone", json.dumps(envelope))

    def test_with_no_preset_a_next_step_s_argv_and_env_stay_raw_but_their_tokens(self):
        step = self.answer("leaky", RunPolicy(privacy_for=the_policy_s_privacy))["next"][0]
        self.assertEqual((step["argv"], step["env"]), (["--project", str(HERE), "--token", "***"], {"SPARK_HOME": str(STORE)}))

    def test_a_privacy_for_that_raises_answers_a_crash_and_runs_nothing(self):
        def broken(project):
            raise OSError("no secrets file at %s" % project)
        asked = []
        envelope = self.answer("leaky", RunPolicy(privacy_for=broken), asked=asked)
        self.assertEqual((envelope["status"], [item["code"] for item in envelope["unchecked"]]), (outcomes.COULD_NOT_RUN, ["crash"]))
        self.assertEqual((asked, Leaky.ran), ([], []))
        self.assertNotIn("/opt/someone", json.dumps(envelope))

    def test_a_refusal_that_quotes_the_request_is_masked_too(self):
        # the review of P1430: a refusal skips the run, and its sentence and its op can quote a path and a token
        quoted = "%s/x %s" % (HERE, TOKEN)
        policy = LocalServerRunPolicy(HERE, privacy_for=the_policy_s_privacy)
        for op, values in (("leaky", {quoted: 1}), (quoted, {})):
            with self.subTest(op=op):
                envelope = runner({"leaky": Leaky}, never_built, policy).run(op, values).envelope
                said = json.dumps(envelope)
                self.assertEqual((envelope["status"], len(envelope["unchecked"]), Leaky.ran), (outcomes.COULD_NOT_RUN, 1, []))
                self.assertIn("x ***", envelope["unchecked"][0]["sentence"])
                self.assertEqual([part for part in ("/opt/someone", TOKEN) if part in said], [])

    def test_the_mask_is_made_for_the_project_the_operation_writes_to_P1534(self):
        class Keeps(Operation):
            name = "keeps"
            arguments = (Argument(("--keep",), "keep", Path, "the folder"), COMMON_ARGUMENTS["json"])
            effects = (READS,)

            def written_project(self, values):
                return Path(values["keep"])

            def run(self, keep, *, outside):
                return OperationResult({})

        class KeepsNothing(Keeps):
            def written_project(self, values):
                return None

        for operation, seen in ((Keeps, [Path("/the/kept")]), (KeepsNothing, [None])):
            with self.subTest(operation=operation.__name__):
                masked = []
                policy = RunPolicy(privacy_for=lambda project: masked.append(project))
                runner({"keeps": operation}, the_toy_s_builder([]), policy).run("keeps", {"keep": "/the/kept"})
                self.assertEqual(masked, seen)

    def test_a_policy_with_no_privacy_for_answers_as_today(self):
        asked, reporter = [], FakeReporter()
        envelope = self.answer("leaky", RunPolicy(), reporter, asked)
        self.assertEqual((envelope["data"]["project"], envelope["data"]["token"], envelope["problems"][0]["sentence"]),
                         (str(HERE), TOKEN, "odd at %s" % HERE))
        self.assertEqual((RunPolicy().privacy_for, LocalServerRunPolicy(HERE).privacy_for, asked[0][2]), (None, None, reporter))


class Pathy(Operation):
    """Operation: a toy with a Path beside the project (a replies file), a str and its own flag that carries a value."""

    name = "pathy"
    arguments = (COMMON_ARGUMENTS["project"], Argument(("--replies",), "replies", Path, "a replies file"),
                 Argument(("--pathy",), "words", str, "the words it looks for", nargs="*"), COMMON_ARGUMENTS["json"])
    effects = (READS,)


class OwnFlag(Pathy):
    """Operation: the same toy with its own bool flag."""

    name = "own-flag"
    arguments = (COMMON_ARGUMENTS["project"], Argument(("--own-flag",), "own_flag", bool, "this list"), COMMON_ARGUMENTS["json"])


class TheDescribeHidesTest(unittest.TestCase):
    """P1430: `describe()` lists no argument the policy sets or refuses, so a model never fills one: the preset keys, and
    under the local server's policy every Path."""

    REGISTRY = {"toy": Toy, "writing": Writing, "pathy": Pathy, "own-flag": OwnFlag}

    def arguments(self, policy):
        return {row["op"]: sorted(row["arguments"]) for row in runner(self.REGISTRY, policy=policy).describe()["operations"]}

    def test_a_policy_with_a_preset_hides_its_keys_in_each_row(self):
        self.assertEqual(self.arguments(preset()), {"toy": ["left", "right", "what"], "writing": ["found"], "pathy": ["replies", "words"],
                                                    "own-flag": []})

    def test_the_local_server_s_policy_hides_every_path(self):
        self.assertEqual(self.arguments(LocalServerRunPolicy(HERE)), {"toy": ["left", "right", "what"], "writing": ["found"],
                                                                      "pathy": ["words"], "own-flag": []})

    def test_an_operation_s_own_bool_flag_is_not_in_its_row_and_its_own_flag_with_a_value_stays(self):
        self.assertEqual(self.arguments(RunPolicy()), {"toy": ["left", "project", "right", "what"], "writing": ["found", "project"],
                                                       "pathy": ["project", "replies", "words"], "own-flag": ["project"]})


class TheConsentSeamTest(unittest.TestCase):
    """P1402 step 4: a policy's `make_consent` goes into the world of a run whose effects hold `asks`, and only there."""

    def setUp(self):
        Asking.seen.clear()
        NotAsking.seen.clear()

    def test_a_run_that_asks_gets_the_policy_s_consent(self):
        answer = runner({"asking": Asking}, lambda op: the_asking_builder, with_consent()).run("asking", {})
        self.assertEqual((answer.envelope["status"], Asking.seen), (outcomes.OK, [relayed]))

    def test_a_run_with_no_asks_keeps_refuse_consent(self):
        runner({"not-asking": NotAsking}, lambda op: the_asking_builder, with_consent()).run("not-asking", {})
        self.assertEqual(NotAsking.seen, [refuse_consent])

    def test_a_plain_function_handed_as_make_consent_is_called_with_the_line_alone(self):
        # the review: a function set as a class attribute binds as a method, and gets the policy as `line`
        class Calling(Asking):
            """Operation: the asking toy that calls the world's consent with its line."""

            def run(self, project, *, outside):
                type(self).seen.append(outside.make_consent("run it again"))
                return OperationResult({"asked": True})
        Calling.seen = []
        lines = []
        policy = RunPolicy(make_consent=lambda line: lines.append(line) or "relayed")
        answer = runner({"asking": Calling}, lambda op: the_asking_builder, policy).run("asking", {})
        self.assertEqual((answer.envelope["status"], Calling.seen, lines), (outcomes.OK, ["relayed"], ["run it again"]))

    def test_a_run_that_asks_under_the_base_policy_keeps_the_area_s_own_consent(self):
        runner({"asking": Asking}, lambda op: the_asking_builder).run("asking", {})
        self.assertEqual((RunPolicy().make_consent, Asking.seen), (None, [own_consent]))


PAGE_KEY = "toy.read_board.a1"
PAGE_QUESTION = Question(PAGE_KEY, "Read the board?", YES_NO, PERSON, page_yes=True)
OTHER_QUESTION = Question("toy.read_board.b2", "Read the other board?", YES_NO, EITHER)  # a file answers no PERSON question (P1785)
PAGE_REPLY = Reply(PAGE_KEY, True, "given through the spark page by ada")
AREA_REPLY = Reply(OTHER_QUESTION.key, True, "the area's own")


class Replying(Asking):
    """Operation: the asking toy that puts two questions to the world's `replies` and keeps the answers."""

    name = "replying"
    seen = []

    def run(self, project, *, outside):
        type(self).seen.append((outside.replies(PAGE_QUESTION), outside.replies(OTHER_QUESTION), outside.make_consent))
        return OperationResult({"asked": True})


def the_replying_builder(project, effects, reporter, values):
    """An area's builder that hands its own consent and its own replies, which answer the other question alone."""
    area = GivenReplyStrategy({OTHER_QUESTION.key: AREA_REPLY})
    return build_outside_world(effects, reporter, make_consent=own_consent, replies=area)


class TheRepliesSeamTest(unittest.TestCase):
    """P1727 step 1: the frontend's `replies` of one call go into the world of a run whose effects hold `asks`, before the area's own, and
    a call with `replies` for a run that asks nothing is refused."""

    def setUp(self):
        Replying.seen.clear()
        NotAsking.seen.clear()

    def the_page(self, replies):
        return runner({"replying": Replying}, lambda op: the_replying_builder, with_consent()).run("replying", {}, replies=replies)

    def test_the_call_s_replies_answer_their_question_and_the_area_s_own_answer_the_rest(self):
        answer = self.the_page(OneQuestionReplyStrategy(PAGE_KEY, ConsentStrategyToy()))
        self.assertEqual((answer.envelope["status"], Replying.seen[0][:2]), (outcomes.OK, (PAGE_REPLY, AREA_REPLY)))

    def test_make_consent_and_replies_both_reach_the_world(self):
        self.the_page(OneQuestionReplyStrategy(PAGE_KEY, ConsentStrategyToy()))
        self.assertEqual(Replying.seen[0][2], relayed)

    def test_no_replies_keeps_the_area_s_own(self):
        runner({"replying": Replying}, lambda op: the_replying_builder).run("replying", {})
        self.assertEqual(Replying.seen[0][:2], (None, AREA_REPLY))

    def test_replies_for_a_run_with_no_asks_are_a_bad_argument_and_nothing_is_built(self):
        answer = runner({"not-asking": NotAsking}, never_built, with_consent()).run("not-asking", {}, replies=OneQuestionReplyStrategy(PAGE_KEY, ConsentStrategyToy()))
        item = answer.envelope["unchecked"][0]
        self.assertEqual((answer.envelope["status"], item["code"], NotAsking.seen), (outcomes.COULD_NOT_RUN, BAD_ARGUMENT, []))
        self.assertEqual(item["fix"], AS_THE_SCHEMA)


class ConsentStrategyToy(ReplyStrategy):
    """Strategy: says yes to any question, as a page's relayed yes does after the person pressed Yes."""

    def reply(self, question):
        return Reply(question.key, True, "given through the spark page by ada")


if __name__ == "__main__":
    unittest.main()
