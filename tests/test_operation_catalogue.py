"""
P1077 (#1581, P793 piece 4): the Operation catalogue, `scripts/spark/operation_catalogue.py`, is one map of every area's
OPERATIONS table. It sits above the areas, outside the core: no module of the core or of an area imports it, and a
frontend hands it, or its slice, to the core's `DescribeOperations` through the constructor.

These tests hold that every table's Operations are in it once, that every Operation class under scripts/spark is in it,
that each entry builds with no argument and has a sentence (the construction contract), that its network list `NETWORK`
is the ops that declare `fetches`, that `--describe` over it reads `flag` and `dry_run` from each Operation's own
arguments, that the Operations with no `data_keys` (S3) only get fewer, and the import direction by full dotted path.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_operation_catalogue
"""

import ast
import contextlib
import io
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))

import doc_blocks  # noqa: E402
import measure  # noqa: E402
import parts  # noqa: E402
from fakes import FakeOutsideWorld  # noqa: E402
from planted_tree import planted  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from spark.core import outcomes  # noqa: E402
from spark.core.catalogue_runner import CatalogueRunner, RunPolicy  # noqa: E402
from spark.core.describe_operations import DescribeOperations, summary_of  # noqa: E402
from spark.core.operation import Operation  # noqa: E402
from spark.core.result import Finding  # noqa: E402
from spark.flow import run_request  # noqa: E402
from spark.idea.move_hold import MoveHold  # noqa: E402
from spark.sourcing.research import research_part  # noqa: E402

# --- MVP ---
#: The Operation classes under scripts/spark that are no entry, each with its reason (D4): the bases, which no frontend
#: runs (`_FeedbackOperation` is the base of platform-base's feedback Operations, in the copy scripts/spark/base/memory),
#: and the core's DescribeOperations, which needs a registry to be built (the one exception to the construction
#: contract) and is every CLI's.
NO_ENTRY = {"AnswerOperation", "PartOperation", "DescribeOperations", "_FeedbackOperation"}
#: The ops with no `data_keys` today (S3, FE-3's 11). The list only shrinks: P937 #1333 (piece 7) fills them.
NO_DATA_KEYS = {"look", "deploy", "issue-grant", "check-grant", "live", "reach", "needs-drop", "build-board", "list-boards",
                "research-part", "disallow-direct-flashing"}
#: The script a frontend names a network op by, when it is not a parts.py flag (the frontend's fact, P1081 #1585).
SCRIPT_OF = {"research-part": research_part.SCRIPT}
#: The network operations off the core, which agents.md names beside the ones the Operation catalogue lists.
OFF_THE_CORE = ("--install", "--on", "check_vendor_pins.py")


def operation_classes(root):
    """The names of the classes under `root`/scripts/spark (stand_in/ aside) whose bases reach `Operation`, read by base
    name and transitively, Operation itself left out (P1850: `measure.subclasses_of`, one copy of the walk)."""
    paths = [path for path in sorted((root / "scripts" / "spark").rglob("*.py")) if "stand_in" not in path.parts]
    return measure.subclasses_of(measure.sources_of(root, paths), {"Operation"}) - {"Operation"}


def imported_modules(tree):
    """The modules each import statement names, by their full dotted paths, one list per statement: `import a.b` gives a.b,
    and `from a.b import c` gives a.b and a.b.c, so `from spark import flow` holds spark.flow and `from spark.flow.guide
    import x` holds spark.flow.guide."""
    statements = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            statements.append([alias.name for alias in node.names])
        elif isinstance(node, ast.ImportFrom) and node.level:
            statements.append(["." * node.level + (node.module or "")])  # relative: the direction cannot be read, so a finding
        elif isinstance(node, ast.ImportFrom) and node.module:
            statements.append([node.module] + ["%s.%s" % (node.module, alias.name) for alias in node.names])
    return statements


def imports_against_the_direction(root):
    """Each import under `root`/scripts/spark that breaks the direction: a core module that imports an area or the
    Operation catalogue, or an area module that imports the Operation catalogue, as `<module>: <dotted path>`, once per
    import statement (its first name that breaks it). A relative import is a finding too: its direction is not read."""
    spark = root / "scripts" / "spark"
    areas = {folder.name for folder in spark.iterdir() if (folder / "__init__.py").is_file()} - {"core"}
    found = []
    for path in sorted(spark.rglob("*.py")):
        relative = path.relative_to(spark)
        if len(relative.parts) == 1:
            continue  # spark/__init__.py and the Operation catalogue itself
        forbidden = ["spark.operation_catalogue"] + (["spark." + area for area in sorted(areas)] if relative.parts[0] == "core" else [])
        for names in imported_modules(ast.parse(path.read_text())):
            found += ["%s: %s" % (relative.as_posix(), name) for name in names
                      if name.startswith(".") or any(name == one or name.startswith(one + ".") for one in forbidden)][:1]
    return found


class TheOperationCatalogueTest(unittest.TestCase):
    def test_every_table_s_operations_are_in_the_catalogue_once(self):
        tables = operation_catalogue.TABLES
        self.assertEqual([package for package, _ in tables],
                         ["records", "idea", "sourcing", "sourcing.research", "design", "build", "checks", "layout", "breadboard", "firmware", "bench", "flow", "feedback"])
        for package, table in tables:
            for op, cls in table.items():
                self.assertIs(operation_catalogue.CATALOGUE.get(op), cls, (package, op))
                self.assertTrue(cls.__module__.startswith("spark.%s." % package), (package, op, cls.__module__))
        self.assertEqual(sum(len(table) for _, table in tables), len(operation_catalogue.CATALOGUE), "an op is in two tables")

    def test_every_operation_class_under_scripts_spark_is_in_the_catalogue(self):
        self.assertEqual(sorted(operation_classes(ROOT) - NO_ENTRY),
                         sorted(cls.__name__ for cls in operation_catalogue.CATALOGUE.values()))
        root = planted({"scripts/spark/core/operation.py": "class Operation:\n    pass\n",
                        "scripts/spark/x/stray.py": "from spark.core import operation\n\n\nclass Base(operation.Operation):\n    pass\n\n\n"
                                                    "class Stray(Base):\n    pass\n\n\nclass Other:\n    pass\n"}, leaves=False)
        self.assertEqual(operation_classes(root), {"Base", "Stray"})

    def test_each_entry_is_an_operation_named_by_its_op_with_a_sentence_that_builds_with_no_argument(self):
        for op, cls in operation_catalogue.CATALOGUE.items():
            with self.subTest(op=op):
                self.assertTrue(issubclass(cls, Operation))
                self.assertEqual(cls.name, op)
                self.assertEqual(cls().input_schema()["type"], "object")
                sentence = summary_of(cls)
                self.assertIsInstance(sentence, str)
                self.assertTrue(sentence.strip())

    def test_the_network_operations_are_the_ones_that_declare_fetches(self):
        self.assertEqual(operation_catalogue.NETWORK, ("sources", "fetch", "find-documents", "research-part"))

    def test_the_agents_page_names_each_network_operation(self):
        paragraphs = [one for one in (ROOT / "docs" / "guide" / "agents.md").read_text().split("\n\n") if "reach the network" in one]
        self.assertEqual(len(paragraphs), 1, "one paragraph of agents.md says which operations reach the network")
        names = [SCRIPT_OF.get(op, "--" + op) for op in operation_catalogue.NETWORK] + list(OFF_THE_CORE)
        self.assertEqual([name for name in names if not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(name), paragraphs[0])], [])

    def test_describe_over_the_whole_catalogue_reads_flag_and_dry_run_from_the_arguments(self):
        result = DescribeOperations(operation_catalogue.CATALOGUE).run(outside=FakeOutsideWorld())
        rows = result.data["operations"]
        self.assertEqual([row["op"] for row in rows], list(operation_catalogue.CATALOGUE))
        by_op = {row["op"]: row for row in rows}
        self.assertEqual((by_op["look"]["flag"], by_op["look"]["dry_run"]), (None, False))
        self.assertEqual(by_op["fetch"]["flag"], "--fetch")
        self.assertEqual([by_op[op]["dry_run"] for op in ("build-board", "research-part", "deploy", "pick")], [False, False, True, True])

    def test_describe_says_that_the_move_writes_only_with_apply_and_that_a_run_without_it_writes_nothing(self):
        """P1124: `apply` is true only for an Operation with an `--apply` argument, whose run without it is a dry run."""
        rows = {row["op"]: row for row in DescribeOperations({"move-hold": MoveHold, "pick": operation_catalogue.CATALOGUE["pick"]})
                .run(outside=FakeOutsideWorld()).data["operations"]}
        self.assertEqual([(rows[op]["effects"], rows[op]["dry_run"], rows[op]["apply"]) for op in ("move-hold", "pick")],
                         [(["writes"], True, True), (["writes"], True, False)])
        self.assertEqual(rows["move-hold"]["flag"], "--move-hold")

    def test_the_operations_with_no_data_keys_only_get_fewer(self):
        empty = {op for op, cls in operation_catalogue.CATALOGUE.items() if not cls.data_keys}
        self.assertEqual(sorted(empty), sorted(NO_DATA_KEYS), "give the op its keys, with a test that compares them with a real "
                                                              "answer. Then take the op off this list")

    def test_the_page_s_steps_and_the_doc_blocks_read_the_catalogue(self):
        for op, cls in run_request.STEP_OPERATIONS.items():
            self.assertIs(operation_catalogue.CATALOGUE.get(op), cls, op)
        self.assertIs(doc_blocks.block_operations(), operation_catalogue.CATALOGUE)

    def test_the_catalogue_imports_alone_and_no_core_or_area_module_imports_it_by_any_path(self):
        for module in ("spark.operation_catalogue", "spark.sourcing.research.research_operations"):
            run = subprocess.run([sys.executable, "-c", "import %s" % module], cwd=ROOT / "scripts", capture_output=True, text=True,
                                 timeout=60, stdin=subprocess.DEVNULL)
            self.assertEqual((module, run.returncode, run.stderr), (module, 0, ""))
        self.assertEqual(imports_against_the_direction(ROOT), [])
        root = planted({"scripts/spark/__init__.py": "", "scripts/spark/core/__init__.py": "",
                        "scripts/spark/core/deep.py": "from spark.flow.guide import guide_of\nfrom spark.core import outcomes\n",
                        "scripts/spark/flow/__init__.py": "", "scripts/spark/bench/__init__.py": "",
                        "scripts/spark/bench/reader.py": "from spark import operation_catalogue\nimport spark.flow.guide\n",
                        "scripts/spark/bench/near.py": "from . import reader\n"}, leaves=False)
        self.assertEqual(imports_against_the_direction(root), ["bench/near.py: .", "bench/reader.py: spark.operation_catalogue",
                                                               "core/deep.py: spark.flow.guide"])

    def test_every_positional_that_takes_one_value_is_required(self):
        # P1263 (A3): argparse treats it so, and the input schema an MCP client reads then says so
        loose = [(op, argument.dest) for op, operation in operation_catalogue.CATALOGUE.items() for argument in operation().arguments
                 if not argument.flags[0].startswith("-") and argument.nargs is None and not argument.required]
        self.assertEqual(loose, [])

    def test_parts_help_holds_describe_s_lines_in_order(self):
        lines = DescribeOperations(parts.OPERATIONS).run(outside=None).lines
        self.assertEqual(len(lines), len(parts.OPERATIONS))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            parts.main(["--help"])
        text = out.getvalue()
        self.assertEqual([line for line in lines if line not in text], [])
        places = [text.index(line) for line in lines]
        self.assertEqual(places, sorted(places))
# --- end MVP ---



#: P1263: the shapes the round trip must meet, so an empty catalogue or one that lost a shape cannot pass.
SHAPES = ("positional", "counted flag", "repeated flag", "payload at 0", "payload at 1")


def default_of(argument):
    """What the parser gives for `argument` left out: False for a bool, else the Argument's own default."""
    return False if argument.kind is bool else argument.default


def value_of(argument):
    """A value of `argument`'s kind, as a frontend hands it: its first choice, True for a bool, a list for a counted or a
    repeated flag, and an object at a payload's index."""
    one = argument.choices[0] if argument.choices else {str: "v", Path: Path("v"), int: 2, bool: True}[argument.kind]
    if argument.repeats:
        return ["a=x", "b"]
    if argument.nargs in (None, "?"):
        return {"k": "v"} if argument.payload == 0 else one
    items = [one] * (argument.nargs if isinstance(argument.nargs, int) else 2)
    if argument.payload is not None:
        items[argument.payload] = {"k": [1]}
    return items


def shapes_of(argument):
    """The SHAPES `argument` has."""
    counted = argument.nargs not in (None, "?")
    return {name for name, has in (("positional", not argument.flags[0].startswith("-")), ("repeated flag", argument.repeats),
                                   ("counted flag", counted and argument.flags[0].startswith("-")),
                                   ("payload at 0", argument.payload == 0), ("payload at 1", argument.payload == 1)) if has}


class TheCheckedValuesRoundTripTest(unittest.TestCase):
    """P1263: `checked_values` gives every Operation's values back, once with every Argument given (one per group) and once
    with the required ones alone, and meets each shape of SHAPES on the way."""

    def test_every_operation_s_values_come_back_as_they_went(self):
        from spark.core.cli import checked_values
        from spark.core.outcomes import BadArgumentError
        from spark.core.operation import JSON_DEST, own_argument
        met = set()
        for op, entry in operation_catalogue.CATALOGUE.items():
            arguments = [argument for argument in entry().arguments if argument.dest != JSON_DEST]
            groups, full = set(), {}
            for argument in arguments:
                given = not argument.group or argument.group not in groups  # one per group
                groups.add(argument.group)
                full[argument.dest] = value_of(argument) if given else default_of(argument)
                met |= shapes_of(argument)
            own = own_argument(entry)  # P1822: the core requires an Operation's own argument too, a spec change of this test
            required = {argument.dest: value_of(argument) if argument.required or argument is own else default_of(argument)
                        for argument in arguments}
            for name, values in (("every one", full), ("the required ones", required)):
                with self.subTest(op=op, given=name):
                    self.assertEqual(checked_values(entry(), values), values)
            if own is not None and own.nargs != "?" and own.kind is not bool:
                with self.subTest(op=op, given="the required ones but its own"), self.assertRaises(BadArgumentError):
                    checked_values(entry(), dict(required, **{own.dest: None}))
        self.assertEqual(sorted(met), sorted(SHAPES))
        self.assertGreaterEqual(len(operation_catalogue.CATALOGUE), 54)


class TheOutsideBuilderMapTest(unittest.TestCase):
    """P1402: `outside_builder_for(op)` gives the outside builder of the op's area, the builder its CLI hands `run_cli`."""

    def test_each_area_s_op_gets_the_builder_its_cli_hands(self):
        from spark.bench import build_project_outside_world
        from spark.core.outside import build_bare_outside_world
        from spark.operation_catalogue import outside_builder_for
        from spark.records.tool_finder import build_tool_outside_world
        from spark.sourcing.research import build_research_outside_world
        table = {"look": build_project_outside_world, "deploy": build_project_outside_world,
                 "research-part": build_research_outside_world, "run-scenario": build_tool_outside_world,
                 "check-firmware": build_tool_outside_world, "show-layout": build_bare_outside_world,
                 "add-surface": build_bare_outside_world,
                 "list": build_bare_outside_world, "no-such-op": build_bare_outside_world}
        self.assertEqual({op: outside_builder_for(op) for op in table}, table)

    def test_every_op_of_the_catalogue_gets_a_callable(self):
        from spark.operation_catalogue import AREA_OF, outside_builder_for
        self.assertEqual(sorted(AREA_OF), sorted(operation_catalogue.CATALOGUE))
        self.assertEqual([op for op in operation_catalogue.CATALOGUE if not callable(outside_builder_for(op))], [])

    def test_every_cli_hands_the_builder_the_catalogue_gives_for_each_of_its_ops(self):
        # read off each script's own run_cli call, so no mock patches run_cli (T2). A CLI's ops are the catalogue's classes
        # it names, and the keys of its own OPERATIONS slice (parts.py). `outside_builder or build_tool_outside_world`
        # (run_scenario.py, whose test hands its own) counts its default
        import importlib
        by_class = {}
        for op, entry in operation_catalogue.CATALOGUE.items():
            by_class.setdefault(entry.__name__, []).append(op)
        handed = {}
        for script in sorted((ROOT / "scripts").glob("*.py")):
            tree = ast.parse(script.read_text())
            builders = {(keyword.value.values[-1] if isinstance(keyword.value, ast.BoolOp) else keyword.value).id
                        for node in ast.walk(tree) if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "run_cli"
                        for keyword in node.keywords if keyword.arg == "outside_builder"}
            if not builders:
                continue
            module = importlib.import_module(script.stem)
            names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)} | \
                    {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}
            ops = {op for name in names for op in by_class.get(name, [])}
            ops |= set(getattr(module, "OPERATIONS", {})) & set(operation_catalogue.CATALOGUE)
            self.assertEqual(len(builders), 1, script.name)
            name = builders.pop()  # by the line that imports it, in a function too (boards.py)
            source = next(node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and name in {alias.name for alias in node.names})
            builder = getattr(importlib.import_module(source), name)
            handed.update({op: builder for op in ops})
            with self.subTest(script=script.name):
                self.assertEqual([op for op in sorted(ops) if operation_catalogue.outside_builder_for(op) is not builder], [])
        self.assertEqual((handed["check-firmware"].__name__, handed["run-scenario"].__name__),
                         ("build_tool_outside_world", "build_tool_outside_world"))
        self.assertGreaterEqual(len(handed), 30)


def as_json(value):
    """`value` as a frontend's JSON hands it: a Path as its str, in a list too."""
    if isinstance(value, list):
        return [as_json(item) for item in value]
    return str(value) if isinstance(value, Path) else value


class RefuseAll(RunPolicy):
    """Strategy: a RunPolicy that refuses every run, so the runner builds no world."""

    def why_not(self, operation, given, effects, yes):
        return Finding.of(outcomes.COULD_NOT_RUN, None, "not_served", "refused by the test", "the test's fix")


class TheRunnerRoundTripTest(unittest.TestCase):
    """P1402: the CatalogueRunner answers as `run_cli --json` does over every Operation that only reads, and takes every
    Operation's values up to its policy, which comes before any world is built."""

    def test_the_runner_answers_as_the_cli_does_over_every_operation_that_only_reads(self):
        import tempfile
        from spark.core.cli import HelpText, _argv_of, run_cli
        from spark.core.events import TerminalReporter
        from spark.core.operation import JSON_DEST, READS, own_argument
        from spark.core.renderers import JsonDocument
        reads = [op for op, entry in operation_catalogue.CATALOGUE.items() if set(entry.effects) == {READS}]
        project, crashed = Path(tempfile.mkdtemp()), []
        for op in reads:
            operation = operation_catalogue.CATALOGUE[op]()
            own = own_argument(operation)  # P1822: the core requires it, so a call without it is no parity of a real answer
            values = {argument.dest: value_of(argument) for argument in operation.arguments
                      if (argument.required or argument is own) and argument.dest != JSON_DEST}
            values.update({"project": project} if "project" in {argument.dest for argument in operation.arguments} else {})
            out, err, events = io.StringIO(), io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                run_cli(HelpText(op), operation, _argv_of(operation, values) + ["--json"],
                        outside_builder=operation_catalogue.outside_builder_for(op))
            runner = CatalogueRunner(operation_catalogue.CATALOGUE, operation_catalogue.outside_builder_for, TerminalReporter(events),
                                     RunPolicy(), "spark-test")
            answer = runner.run(op, {key: as_json(value) for key, value in values.items()})
            printed = json.loads(out.getvalue())
            document = issubclass(operation.json_renderer, JsonDocument)  # its --json prints only its data (P2064, the PO 2026-12-18)
            printed = printed if document else dict(printed, **{key: [] for key in ("notes", "assumptions") if key not in printed})
            with self.subTest(op=op):
                if document:
                    self.assertEqual(answer.envelope["data"], printed)
                else:
                    self.assertEqual(dict(answer.envelope, tool=None), dict(printed, tool=None))
                self.assertEqual(err.getvalue(), events.getvalue() + "".join(line + "\n" for line in answer.diagnostics))
            if "crash" in [item["code"] for item in answer.envelope["unchecked"]]:
                crashed.append(op)
        # a crash on both roads is no parity of a real answer; the own flag is given now, so none crashes (P1414 #2030, P1822)
        self.assertEqual(crashed, [], "no op may crash: the core refuses an own flag left out (P1822)")
        self.assertGreaterEqual(len(reads), 19)

    def test_a_refused_pass_takes_every_operation_s_values_and_builds_no_world(self):
        from spark.core.events import Reporter
        from spark.core.operation import JSON_DEST

        def never_built(op):
            raise AssertionError("the policy refused %s, and its world was built" % op)
        runner = CatalogueRunner(operation_catalogue.CATALOGUE, never_built, Reporter(), RefuseAll(), "spark-test")
        for op, entry in operation_catalogue.CATALOGUE.items():
            groups, full = set(), {}
            for argument in [argument for argument in entry().arguments if argument.dest != JSON_DEST]:
                given = not argument.group or argument.group not in groups  # one per group, as R1's round trip
                groups.add(argument.group)
                full[argument.dest] = as_json(value_of(argument) if given else default_of(argument))
            with self.subTest(op=op):
                envelope = runner.run(op, full).envelope
                self.assertEqual((len(envelope), envelope["op"], envelope["status"], [item["code"] for item in envelope["unchecked"]]),
                                 (11, op, outcomes.COULD_NOT_RUN, ["not_served"]))
                self.assertEqual(envelope["unchecked"][0]["sentence"], "refused by the test")
        self.assertEqual([one["op"] for one in runner.describe()["operations"]], list(operation_catalogue.CATALOGUE))
        self.assertGreaterEqual(len(operation_catalogue.CATALOGUE), 54)

class ThePathsOfAnOperationTest(unittest.TestCase):
    """P1534: which argument is a path is the Operation's own fact, `path_arguments`, which every frontend's policy reads."""

    NAMED = {"project", "requirements", "keep", "sim_dir", "replies", "move"}

    def test_every_argument_that_names_a_project_or_a_file_of_one_is_a_path_across_the_catalogue(self):
        for op, operation in operation_catalogue.CATALOGUE.items():
            held = {dest for dest, _ in operation().path_arguments()}
            for argument in operation.arguments:
                if argument.dest in self.NAMED or argument.dest.startswith("project_and"):
                    self.assertIn(argument.dest, held, "%s: %s" % (op, argument.dest))

    #: The str arguments whose help says file or folder and that are no path, each with its reason (P1534). A payload token is a file the
    #: frontend reads, and the walk leaves it out.
    NOT_A_PATH = {("find-documents", "part_id"): "a part id", ("keep", "url"): "a URL", ("keep", "part_id"): "a part id", ("show-model", "part_id"): "a part id",
                  ("keep-picture", "url"): "a URL", ("offer", "key"): "a record's id", ("assign-pins", "board"): "a board id", ("register-project", "origin"): "a remote's text",
                  ("run-scenario", "scenario"): "relative to the project, joined by ScenarioRun",
                  ("check-design", "boards"): "a list of any length: a path_token marks one index, so its files wait for a card"}

    def test_every_str_argument_whose_help_names_a_file_or_folder_is_a_path_or_is_listed_with_its_reason(self):
        for op, operation in operation_catalogue.CATALOGUE.items():
            held = {dest for dest, _ in operation.path_arguments()}
            for argument in operation.arguments:
                names = re.search(r"\b(files?|folders?|director(y|ies))\b", argument.help or "", re.I)
                if argument.kind is str and names and argument.payload is None and argument.dest not in held:
                    self.assertIn((op, argument.dest), self.NOT_A_PATH, "%s %s is no path_token, and no reason says why" % (op, argument.dest))
        for dest in ("file", "datasheet", "circuit", "rules", "package", "requirements"):  # named in review: files that no help says
            self.assertTrue(all(dest in {d for d, _ in operation.path_arguments()} for op, operation in operation_catalogue.CATALOGUE.items()
                                if op in ("keep", "keep-picture", "features-set", "read", "check-design", "assign-pins")
                                and any(a.dest == dest for a in operation.arguments)), dest)

    def test_pick_s_path_is_its_item_0_and_a_flash_image_is_no_path(self):
        pick = operation_catalogue.CATALOGUE["pick"]()
        self.assertEqual(pick.path_arguments(), [("project_and_picks", 0)])
        self.assertEqual(pick.paths_of({"project_and_picks": ["/p", "a=b"]}), [("project_and_picks", 0, "/p")])
        self.assertNotIn("firmware", [dest for dest, _ in operation_catalogue.CATALOGUE["build-board"]().path_arguments()])

    def test_run_scenario_s_scenario_is_relative_to_the_project_and_no_path_P1534(self):
        self.assertEqual(operation_catalogue.CATALOGUE["run-scenario"].path_arguments(), [("project", None), ("micropython", None)])

    def test_a_path_token_may_name_several_items_and_a_short_list_gives_no_value(self):
        move = operation_catalogue.CATALOGUE["move-hold"]()
        self.assertEqual(move.path_arguments(), [("move", 0), ("move", 1)])
        self.assertEqual(move.paths_of({"move": ["/a", "/b", "n=i"]}), [("move", 0, "/a"), ("move", 1, "/b")])
        self.assertEqual(move.paths_of({"move": ["/a"]}), [("move", 0, "/a")])
        self.assertEqual(move.paths_of({"move": 7}), [])

    def test_a_str_that_is_a_path_and_a_path_kind_are_both_listed_with_their_values(self):
        build = operation_catalogue.CATALOGUE["build-board"]()
        given = {"requirements": "r.json", "keep": Path("/k"), "sim_dir": None, "firmware": "f.bin"}
        self.assertEqual(build.paths_of(given), [("requirements", 0, "r.json"), ("keep", None, Path("/k"))])


if __name__ == "__main__":
    unittest.main()
