"""P440 (#585), S3 of refactor plan v2: spark's code is held to the architecture rules, against a baseline that only shrinks.

`tools/measure.py` reads `scripts/` and `tests/` with `ast` and lists each breach with its measured value. This test holds
the list against `tests/architecture_baseline.json`: a breach the baseline does not list fails, a value above the baseline
fails, and so does an entry the code no longer has. A value below the baseline passes. After a fix, run
`python3 tools/measure.py --rules --accept` and commit the shorter file. The rules, in one sentence each, are `measure.RULES`;
the table with their ids is
`docs/discovery/2026-10-19-p323-target-architecture/architecture/notes.md`.

Not here yet: R4, R5, U2, X1, X3, C4, T3 and T5. Each waits for the code it measures (an Operation module, a registry, a
Fake per Strategy) and enters with the slice that first needs it.

    python3 -m unittest discover -s tests
"""

import ast
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import measure  # noqa: E402
from planted_tree import function_of, planted  # noqa: E402
from test_operation_catalogue import imported_modules  # noqa: E402  (P1237, C8: one copy of the helper)

# --- MVP ---
ROOT = Path(__file__).resolve().parent.parent


def rule_test(rule):
    """A test method that holds the code to `rule` against the baseline; its docstring is the rule's sentence."""
    def test(self):
        self.holds(rule)
    test.rule = rule
    test.__doc__ = "%s: %s" % (rule, measure.RULES[rule])
    return test


class ArchitectureRules(unittest.TestCase):
    """Spark's own code, against each rule and the baseline. One method per rule in `measure.RULES`."""

    @classmethod
    def setUpClass(cls):
        cls.found = measure.breaches(ROOT)
        cls.baseline = measure.read_baseline(ROOT)

    def holds(self, rule):
        said = [measure.explain(d) for d in measure.compare(self.found, self.baseline, rule) if d.kind in measure.FAILING]
        self.assertEqual(said, [])

    test_r1_a_function_a_module_and_a_main_are_short = rule_test("R1")
    test_r2_nesting_is_at_most_three_deep = rule_test("R2")
    test_r3_a_function_takes_at_most_five_parameters = rule_test("R3")
    test_r6_a_class_docstring_starts_with_a_role_word = rule_test("R6")
    test_t1_only_an_adapter_touches_the_outside = rule_test("T1")
    test_t2_no_test_file_adds_a_mock_patch = rule_test("T2")
    test_t4_code_never_branches_on_what_is_imported = rule_test("T4")
    test_t6_no_test_file_writes_the_environment = rule_test("T6")
    test_x2_spark_holds_no_main_print_or_exit_outside_a_renderer = rule_test("X2")
    test_u1_the_leaves_import_nothing_of_spark_but_a_leaf_of_the_core = rule_test("U1")
    test_c1_a_file_name_is_unique_and_an_exception_name_ends_in_error = rule_test("C1")
    test_c3_an_exit_code_has_no_second_name = rule_test("C3")
    test_u4_a_library_module_imports_no_operation_module = rule_test("U4")
    test_u5_the_server_imports_only_the_core_the_catalogue_and_the_store = rule_test("U5")
    test_c5_an_error_sits_on_coded_message_error = rule_test("C5")
    test_v1_a_value_message_error_is_made_with_a_constant_template = rule_test("V1")

    def test_v1_has_no_baseline_entry_so_a_new_raw_site_cannot_be_hidden_in_it(self):
        self.assertEqual([key for key in self.baseline if key.startswith("V1:")], [])

    def test_c5_has_no_baseline_entry_so_every_error_stays_on_the_one_tree(self):
        self.assertEqual([key for key in self.baseline if key.startswith("C5:")], [])

    def test_u1_every_module_that_calls_itself_a_leaf_is_one_of_the_leaves(self):
        # P802: idea_codes said "A leaf:" and U1 never checked it, because LEAVES did not list it
        said = {path.stem for path in (ROOT / "scripts").rglob("*.py")
                if re.search(r"(?i)\ba leaf\b", ast.get_docstring(ast.parse(path.read_text())) or "")}
        self.assertIn("idea_codes", said)
        self.assertEqual(sorted(said - set(measure.LEAVES)), [])

    def test_u1_the_spark_and_core_packages_import_nothing_so_a_leaf_of_the_core_imports_alone(self):
        # P853: importing platform_base.core.codes runs spark/__init__.py and platform_base/core/__init__.py first
        for init in ("scripts/spark/__init__.py", "scripts/platform_base/core/__init__.py"):
            tree = ast.parse((ROOT / init).read_text())
            self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [], init)

    def test_u1_the_leaves_that_leaves_import_form_no_cycle(self):
        # P853: a leaf may import a leaf of platform_base.core, so two that import each other could not be imported
        paths = {path.stem: path for path in (ROOT / "scripts").rglob("*.py") if path.stem in measure.LEAVES}
        imports = {stem: measure.imports_of(ast.parse(path.read_text())) & set(paths) - {stem} for stem, path in paths.items()}
        self.assertIn("codes", imports["idea_codes"])
        for stem in imports:
            reached, todo = set(), list(imports[stem])
            while todo:
                name = todo.pop()
                todo += [] if name in reached else imports[name]
                reached.add(name)
            self.assertNotIn(stem, reached)

    def test_every_rule_in_the_table_has_a_test_method_and_no_method_has_none(self):
        held = {method.rule for method in vars(type(self)).values() if hasattr(method, "rule")}
        self.assertEqual(held, set(measure.RULES))

    def test_every_baseline_entry_belongs_to_a_rule_and_the_file_is_one_sorted_line_per_entry(self):
        text = (ROOT / measure.BASELINE).read_text()
        entries = measure.read_baseline(ROOT)
        self.assertEqual(list(entries), sorted(entries))
        self.assertEqual(len(text.splitlines()), len(entries) + 2)
        self.assertEqual({key.split(":")[0] for key in entries} - set(measure.RULES), set())


class TheBaselineOnlyShrinksTest(unittest.TestCase):
    """Spark's words of a drift. How a baseline only shrinks (`compare`, `explain`, the file) is tested in platform-base (P2210 #3138)."""

    KEY = "R1:scripts/spark/big.py:big"

    def test_each_kind_is_told_with_its_rule_its_limit_the_file_the_name_and_the_values(self):
        said = {kind: measure.explain(measure.Drift(self.KEY, kind, 45, 44)) for kind in ("new-breach", "value-rose", "entry-gone", "value-fell")}
        for kind, sentence in said.items():
            with self.subTest(kind=kind):
                self.assertIn("R1: a function, a module and a main are short (a function 40 lines in scripts/spark/ and 60 elsewhere, "
                              "a module 600, a main 15)", sentence)
                self.assertIn("big in scripts/spark/big.py", sentence)
        self.assertIn("is 45 and the baseline does not list it", said["new-breach"])
        self.assertIn("python3 tools/measure.py --rules` lists every breach", said["new-breach"])
        self.assertIn("rose from 44 to 45", said["value-rose"])
        self.assertIn("lists big in scripts/spark/big.py at 44 and the code no longer has it", said["entry-gone"])
        self.assertIn("--rules --accept", said["entry-gone"])
        self.assertIn("fell from 44 to 45", said["value-fell"])


class PlantedBreachesTest(unittest.TestCase):
    """For each rule, a tree with its breach (and the cases that are none), and the key and value that `measure` lists."""

    def test_spark_s_limits_and_role_words_reach_the_platform_s_rules(self):
        """The data that spark gives the platform's R1, R3 and R6: a function 40 lines in scripts/spark/ and 60 elsewhere, a main 15,
        a module 600, 5 parameters, and the thirteen role words of docs/guide/patterns-and-names.md. The rules themselves are tested in platform-base."""
        words = "\n\n\n".join('class C%d:\n    """%s: x."""\n' % (number, word) for number, word in enumerate(
            ("Service", "Strategy", "Adapter", "Result", "Error", "Value", "Store", "Decorator", "Renderer", "Platform", "Fake", "Operation", "Facade")))
        root = planted({
            "scripts/spark/limit.py": function_of("exact", 40),
            "scripts/spark/over.py": function_of("over", 41),
            "scripts/old.py": function_of("exact", 60) + "\n\n" + function_of("over", 61),
            "scripts/door.py": function_of("main", 16),
            "scripts/thin.py": function_of("main", 15),
            "scripts/module.py": "X = 1\n" * 601,
            "scripts/short.py": "X = 1\n" * 600,
            "scripts/many.py": "def six(a, b, c, d, e, f):\n    pass\n\n\ndef five(a, b, c, d, e):\n    pass\n",
            "scripts/roles.py": words + '\n\n\nclass Other:\n    """Thing: x."""\n'})
        self.assertEqual(measure.breaches(root), {
            "R1:scripts/spark/over.py:over": 41, "R1:scripts/old.py:over": 61, "R1:scripts/door.py:main": 16,
            "R1:scripts/module.py:<module>": 601, "R3:scripts/many.py:six": 6, "R6:scripts/roles.py:Other": 1})

    def test_r2_a_nest_of_four_and_an_elif_chain_that_is_one_level(self):
        root = planted({"scripts/nest.py": (
            "def deep(a):\n    for x in a:\n        if x:\n            while x:\n                with x:\n                    pass\n\n\n"
            "def chain(a):\n    if a == 1:\n        pass\n    elif a == 2:\n        pass\n    elif a == 3:\n"
            "        if a:\n            if a:\n                pass\n")})
        self.assertEqual(measure.breaches(root), {"R2:scripts/nest.py:deep": 4})

    def test_t1_the_outside_touched_outside_an_adapter(self):
        root = planted({"scripts/touch.py": (
            "import os\nimport subprocess\nimport subprocess as sp\nimport time\nimport urllib.parse\nimport urllib.request\n"
            "from datetime import date, datetime as clock\nfrom pathlib import Path\n\n\n"
            'class Runner:\n    """Adapter: wraps a tool."""\n\n    def go(self):\n        return subprocess.run(["x"]), time.sleep(1), clock.now()\n\n\n'
            'def outside():\n    subprocess.run(["y"])\n    sp.run(["z"])\n    time.monotonic()\n    time.strftime("%Y")\n    time.strftime("%Y", when)\n    time.ctime(when)\n    time.asctime()\n'
            '    urllib.parse.quote("a")\n    urllib.request.urlopen("u")\n    clock.now()\n    date.today()\n'
            '    open("f", "w")\n    open("g")\n    Path("p").write_text("x")\n    os.getenv("B")\n    return os.environ["A"]\n')})
        self.assertEqual(measure.breaches(root), {
            "T1:scripts/touch.py:datetime": 2, "T1:scripts/touch.py:file-write": 2, "T1:scripts/touch.py:os.environ": 1,
            "T1:scripts/touch.py:os.getenv": 1, "T1:scripts/touch.py:subprocess": 2, "T1:scripts/touch.py:time": 3,
            "T1:scripts/touch.py:urllib": 1})

    def test_a_copied_file_is_not_judged_and_the_same_breach_in_a_file_of_spark_is(self):
        source = "class Gone(Exception):\n    \"\"\"Error: x.\"\"\"\n"
        root = planted({"scripts/platform_base/core/copied.py": source, "scripts/spark/design/own.py": source,
                        "tools/platform_copy.json": '{"files": {"scripts/platform_base/core/copied.py": "sha"}}'})
        self.assertEqual({key.split(":")[1] for key in measure.breaches(root)}, {"scripts/spark/design/own.py"})

    def test_u5_the_server_reaches_into_no_area_and_no_script(self):
        root = planted({
            "scripts/parts.py": "", "scripts/spark/records/store.py": "",
            "servers/mcp/spark_mcp/thin.py": (
                "import json\nfrom spark import operation_catalogue\nfrom platform_base.core import cli\nfrom platform_base.core.result import Finding\n"
                "from spark.records import store\nfrom spark.records.spark_app import TABLE\nfrom spark_mcp import tools\n"),
            "servers/mcp/spark_mcp/fat.py": (
                "import parts\nimport spark.design.needs\nfrom spark import bench\nfrom spark.flow.page_words import label_of, other\n"
                "from spark.records import store_room\n\n\ndef late():\n    from spark.records.brief import has_brief\n    return has_brief\n"),
            "servers/mcp/spark_mcp/sub/deep.py": "import spark.build.run\n",
            "servers/mcp/spark_mcp/venv/lib.py": "import spark.build.run\n"})
        said = {key.split(":")[2] for key in measure.breaches(root) if key.startswith("U5:servers/mcp/spark_mcp/fat.py:")}
        self.assertEqual(said, {"imports-bench", "imports-design.needs", "imports-flow.page_words", "imports-parts", "imports-records.brief",
                                "imports-records.store_room"})
        self.assertEqual([key for key in measure.breaches(root) if "thin.py" in key], [])
        self.assertEqual([key for key in measure.breaches(root) if key.startswith("U5:") and ("sub/deep.py" in key or "venv/" in key)],
                         ["U5:servers/mcp/spark_mcp/sub/deep.py:imports-build.run"])

    def test_t2_the_mock_patches_of_a_test_file_but_not_those_on_the_environment(self):
        root = planted({"tests/test_a.py": (
            "import os\nimport sys\nfrom unittest import mock\n\n\n@mock.patch(\"a.b\")\ndef test_x(b):\n"
            "    with mock.patch.object(a, \"b\"):\n        pass\n"
            "    with mock.patch.dict(os.environ, {\"A\": \"1\"}):\n        pass\n"
            "    with mock.patch.dict(sys.modules, {}):\n        pass\n")})
        self.assertEqual(measure.breaches(root), {"T2:tests/test_a.py:mock.patch": 3})

    def test_t6_each_form_of_a_write_of_the_environment_counts(self):
        root = planted({
            "tests/test_a.py": (
                "import os\n\n\ndef test_x(self):\n    os.environ[\"A\"] = \"1\"\n    del os.environ[\"A\"]\n    os.environ.pop(\"A\", None)\n"
                "    os.environ.update({})\n    os.environ.setdefault(\"A\", \"1\")\n    os.environ.clear()\n    os.environ.__setitem__(\"A\", \"1\")\n"
                "    os.environ.__delitem__(\"A\")\n    os.environ.popitem()\n    os.environ[\"B\"] += \"1\"\n"
                "    self.addCleanup(os.environ.__setitem__, \"A\", \"1\")\n"),
            "tests/helper.py": "import os\n\nos.environ[\"TMPDIR\"] = \"x\"\n"})
        self.assertEqual(measure.breaches(root), {"T6:tests/helper.py:os.environ": 1, "T6:tests/test_a.py:os.environ": 11})

    def test_t6_a_read_a_string_a_patch_and_another_mapping_do_not_count(self):
        root = planted({"tests/test_b.py": (
            "import os\nfrom unittest import mock\n\nTEXT = 'os.environ[\"A\"] = 1'\n\n\n"
            "def test_y():\n    with mock.patch.dict(os.environ, {\"A\": \"1\"}):\n        pass\n"
            "    other = {}\n    other[\"A\"] = os.getcwd()\n    other.pop(\"A\")\n"
            "    return os.environ.get(\"A\"), os.environ[\"A\"], os.environ.copy(), os.environ.keys\n")})
        self.assertEqual(measure.breaches(root), {})

    def test_t4_a_branch_on_what_is_imported_counts_each_read_once(self):
        root = planted({"scripts/branch.py": (
            "import sys\n\nif \"unittest\" in sys.modules:\n    pass\nX = 1 if \"x\" in sys.modules else 2\n"
            "Y = sys.modules\nif sys.version_info:\n    pass\n"
            "if \"a\" in (1 if \"b\" in sys.modules else 2):\n    pass\n")})
        self.assertEqual(measure.breaches(root), {"T4:scripts/branch.py:sys.modules": 3})

    def test_x2_output_in_spark_outside_a_renderer_the_terminal_adapter_and_run_cli(self):
        root = planted({
            "scripts/platform_base/core/cli.py": "import sys\n\n\ndef run_cli():\n    print(sys.stderr)\n\n\ndef other():\n    def run_cli():\n        print(1)\n",
            "scripts/platform_base/core/out.py": (
                "import sys\nimport sys as system\n\n\ndef main():\n    pass\n\n\ndef run_cli():\n    print(sys.stderr)\n\n\n"
                'class Service:\n    """Service: runs."""\n\n    def run_cli(self):\n        print(2)\n\n\n'
                "def run():\n    print(\"x\")\n    answer = input()\n"
                "    sys.stdout.write(answer)\n    system.stderr.write(answer)\n    sys.exit(1)\n    sys.stdin.readline()\n"
                "    raise SystemExit(2)\n\n\n"
                'class Draw:\n    """Renderer: draws lines."""\n\n    def draw(self):\n        print("ok")\n\n\n'
                'class Terminal:\n    """Adapter: the tty."""\n\n    def ask(self):\n        return input()\n'),
            "scripts/other.py": "def run():\n    print(\"x\")\n"})
        self.assertEqual(measure.breaches(root), {
            "X2:scripts/platform_base/core/cli.py:print": 1,  # the nested run_cli; the top-level one in cli.py is X2's named function
            "X2:scripts/platform_base/core/out.py:input": 1, "X2:scripts/platform_base/core/out.py:main": 1, "X2:scripts/platform_base/core/out.py:print": 3,
            "X2:scripts/platform_base/core/out.py:sys.stderr": 2,
            "X2:scripts/platform_base/core/out.py:readline": 1, "X2:scripts/platform_base/core/out.py:sys.exit": 1,
            "X2:scripts/platform_base/core/out.py:sys.stdin": 1, "X2:scripts/platform_base/core/out.py:sys.stdout": 1,
            "X2:scripts/platform_base/core/out.py:SystemExit": 1})

    def test_x2_every_route_to_print_read_or_exit_by_what_its_name_stands_for(self):
        # P459: the routes the plain names miss, each counted under the name it resolves to
        root = planted({"scripts/spark/routes.py": (
            "import builtins\nimport builtins as b\nimport os\nfrom builtins import print as say\n"
            "from os import _exit, write as put\nfrom sys import exit as leave, stderr\n\n\n"
            "def run(show=print):\n    builtins.print(1)\n    b.input()\n    say(2)\n    p = print\n    p(3)\n"
            "    os.write(1, b\"x\")\n    put(2, b\"y\")\n    os._exit(1)\n    _exit(2)\n    exit()\n    quit()\n"
            "    leave(3)\n    stderr.write(\"z\")\n    sys.__stderr__.flush()\n    os.getcwd()\n    printer, exited = 1, 2\n    input = None\n")})
        self.assertEqual(measure.breaches(root), {
            "X2:scripts/spark/routes.py:builtins.input": 1, "X2:scripts/spark/routes.py:builtins.print": 2,
            "X2:scripts/spark/routes.py:exit": 1, "X2:scripts/spark/routes.py:os._exit": 2,
            "X2:scripts/spark/routes.py:os.write": 2, "X2:scripts/spark/routes.py:print": 2,
            "X2:scripts/spark/routes.py:quit": 1, "X2:scripts/spark/routes.py:sys.exit": 1,
            "X2:scripts/spark/routes.py:sys.__stderr__": 1, "X2:scripts/spark/routes.py:sys.stderr": 1})

    def test_u1_a_leaf_that_imports_a_script_matching_with_drawer_a_moved_guard_and_a_missing_leaf(self):
        # the layout since wave 6 (P721): drawer and matching in a package, imported through it
        root = planted({
            "scripts/outcomes.py": "from spark.sourcing import drawer\n",
            "scripts/spark/sourcing/drawer.py": "def clean(x):\n    return x\n",
            "scripts/spark/sourcing/matching.py": "from spark.sourcing import drawer\n",
            "scripts/parts.py": "def one_line(x):\n    return x\n",
            "scripts/spark/sourcing/user.py": "import parts as library\nfrom spark.sourcing.drawer import clean\n"
                                              "from spark.sourcing import drawer\n\nlibrary.one_line(clean)\ndrawer.CONTROL\n"})
        self.assertEqual(measure.breaches(root), {
            "U1:scripts/outcomes.py:imports-drawer": 1, "U1:scripts/outcomes.py:imports-spark": 1,
            "U1:scripts/spark/sourcing/matching.py:imports-drawer": 1,
            "U1:scripts/spark/sourcing/user.py:reads-drawer.CONTROL": 1,
            "U1:scripts/spark/sourcing/user.py:reads-drawer.clean": 1,
            "U1:scripts/spark/sourcing/user.py:reads-parts.one_line": 1})
        self.assertEqual(measure.breaches(planted({}, leaves=False))["U1:scripts:no-leaf-outcomes"], 1)

    def test_u1_a_leaf_may_import_leaves_of_the_core_and_nothing_else_of_spark(self):
        # P853 (council D1, refined): a leaf of another package runs that package's __init__, which may import anything
        root = planted({
            "scripts/idea_codes.py": "from platform_base.core.codes import Code\nfrom platform_base.core import codes, outcomes\nimport platform_base.core.text_guards\n",
            "scripts/flow_codes.py": "from spark.idea import idea_codes\n",
            "scripts/sourcing_codes.py": "from spark.idea.idea_codes import NEED_UNKNOWN\n",
            "scripts/records_codes.py": "import spark.idea\n",
            "scripts/check_codes.py": "from platform_base.core import codes, cli\n",
            "scripts/design_codes.py": "from platform_base.core.privacy import Privacy\n"})
        self.assertEqual(measure.breaches(root), {
            "U1:scripts/check_codes.py:imports-codes": 1, "U1:scripts/check_codes.py:imports-platform_base": 1,
            "U1:scripts/design_codes.py:imports-platform_base": 1,
            "U1:scripts/flow_codes.py:imports-idea_codes": 1, "U1:scripts/flow_codes.py:imports-spark": 1,
            "U1:scripts/records_codes.py:imports-spark": 1,
            "U1:scripts/sourcing_codes.py:imports-idea_codes": 1, "U1:scripts/sourcing_codes.py:imports-spark": 1})

    def test_c1_a_basename_in_two_folders(self):
        root = planted({"scripts/a/dup.py": '"""x"""\n', "scripts/b/dup.py": '"""x"""\n', "scripts/a/__init__.py": '"""x"""\n',
                        "scripts/b/__init__.py": '"""x"""\n'})
        self.assertEqual(measure.breaches(root), {"C1:scripts/a/dup.py:basename": 1, "C1:scripts/b/dup.py:basename": 1})

    def test_c3_a_second_name_for_an_exit_code(self):
        root = planted({"scripts/exits.py": (
            "import outcomes\nfrom outcomes import EXIT_PROBLEMS as EXIT_BAD, EXIT_OK as EXIT_OK, EXIT_FOR\n\n"
            "EXIT_THIS = outcomes.EXIT_OK\nEXIT_LOCAL = 3\n")})
        self.assertEqual(measure.breaches(root), {"C3:scripts/exits.py:EXIT_BAD": 1, "C3:scripts/exits.py:EXIT_THIS": 1})

    def test_u4_a_library_module_imports_no_module_that_defines_an_operation(self):
        root = planted({
            "scripts/platform_base/core/operation.py": 'class Operation:\n    """Role: x."""\n',
            "scripts/spark/a/base_op.py": 'from platform_base.core.operation import Operation\n\n\nclass Base(Operation):\n    """Role: x."""\n',
            "scripts/spark/a/do_it.py": 'from spark.a.base_op import Base\n\n\nclass DoIt(Base):\n    """Role: x."""\n',
            "scripts/spark/a/helper.py": "from spark.a import do_it\n",
            "scripts/spark/a/lazy.py": "def f():\n    from spark.a.do_it import DoIt\n    return DoIt\n",
            "scripts/spark/a/uses_core.py": "from platform_base.core.operation import Argument\n",
            "scripts/spark/a/other_op.py": 'from spark.a import do_it\nfrom spark.a.base_op import Base\n\n\nclass Other(Base):\n    """Role: x."""\n',
            "scripts/spark/a/a_operations.py": "from spark.a import do_it\n", "scripts/spark/a/__init__.py": "from spark.a import do_it\n",
            "scripts/platform_base/core/catalogue_runner.py": "from spark.a import do_it\n",
            "scripts/spark/operation_catalogue.py": "from spark.a import do_it\n",
            "scripts/cli.py": "from spark.a import do_it\n"})
        found = {k: v for k, v in measure.breaches(root).items() if k.startswith("U4:")}
        self.assertEqual(found, {"U4:scripts/spark/a/helper.py:imports-do_it": 1, "U4:scripts/spark/a/lazy.py:imports-do_it": 1})
        self.assertEqual({d.kind for d in measure.compare(found, {}, "U4")}, {measure.NEW})

    def test_v1_a_call_of_a_value_message_error_or_a_subclass_with_a_template_that_is_no_constant(self):
        root = planted({"scripts/raises.py": (
                            'class ValueMessageError(Exception):\n    """Error: x."""\n\n\n'
                            'class OneError(ValueMessageError):\n    """Error: x."""\n\n\n'
                            'class TwoError(OneError):\n    """Error: x."""\n\n\n'
                            'class OtherError(Exception):\n    """Error: x."""\n\n\n'
                            "def f(a, b):\n"
                            '    if a == 1:\n        raise OneError("%s is bad", a)\n'
                            '    if a == 2:\n        raise OneError("%s is bad" % a)\n'
                            '    if a == 3:\n        raise TwoError(f"{a} is bad")\n'
                            '    if a == 4:\n        raise TwoError(b, a)\n'
                            '    if a == 5:\n        raise TwoError("%s is " "bad" % a)\n'
                            '    if a == 6:\n        raise OtherError("%s is bad" % a)\n'
                            '    if a == 7:\n        raise OneError()\n'
                            '    if a == 8:\n        stop = OneError("%s is bad" % a)\n        raise stop\n'
                            '    if a == 9:\n        raise OneError(template="%s is bad" % a)\n'
                            '    if a == 10:\n        raise OneError(template="%s is bad", a=a)\n'
                            '    if a == 11:\n        template = "%s is bad" % a\n        raise OneError(template)\n'
                            '    if a == 12:\n        raise OneError("%s is bad", **b)\n'
                            '    raise OneError.of_lines([a])\n\n\n'
                            'def say(template, *values):\n    return OneError(template, *values)\n')})
        self.assertEqual(measure.breaches(root), {
            "C5:scripts/raises.py:OneError": 1, "C5:scripts/raises.py:OtherError": 1, "C5:scripts/raises.py:TwoError": 1,
            "V1:scripts/raises.py:OneError": 6, "V1:scripts/raises.py:TwoError": 3})  # P1850: C5 sees these classes

    def test_v1_only_text_guards_may_hand_a_bare_template_on(self):
        helper = 'def flat_line(template, *values):\n    return ValueMessageError(template, *values)\n'
        root = planted({"scripts/platform_base/core/text_guards.py": 'class ValueMessageError(Exception):\n    """Error: x."""\n\n\n' + helper,
                        "scripts/other.py": 'from platform_base.core.text_guards import ValueMessageError\n\n\n' + helper}, leaves=False)
        self.assertEqual({key: each for key, each in measure.breaches(root).items() if key.startswith("V1")},
                         {"V1:scripts/other.py:ValueMessageError": 1})

    def test_v1_a_baselined_count_that_the_code_no_longer_has_fails_as_gone(self):
        self.assertEqual(measure.compare({}, {"V1:scripts/x.py:OneError": 2}),
                         [measure.Drift("V1:scripts/x.py:OneError", "entry-gone", None, 2)])


class EveryScriptRunsThroughTheCoreTest(unittest.TestCase):
    """P2064 (#2927): each script in `scripts/*.py` is a frontend of the core, so it calls `run_cli`, and a script that does not fails the
    test by its name."""
    #: A script that is no frontend of the core, by name, with its reason. None is.
    NOT_THROUGH_THE_CORE = {}

    @classmethod
    def without_run_cli(cls, scripts):
        """The names of the scripts in `scripts` whose `main` reaches no `run_cli`, itself or through a function of the script, but those the table excuses."""
        def calls_it(path):
            calls = {each.name: {node.func.id for node in ast.walk(each) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
                     for each in ast.parse(path.read_text()).body if isinstance(each, ast.FunctionDef)}
            reached, waiting = set(), ["main"]
            while waiting:
                name = waiting.pop()
                if name not in reached:
                    reached.add(name)
                    waiting += calls.get(name, ())
            return "run_cli" in reached
        return sorted(path.name for path in scripts.glob("*.py") if path.name not in cls.NOT_THROUGH_THE_CORE and not calls_it(path))

    def test_each_script_calls_run_cli(self):
        self.assertEqual(self.without_run_cli(ROOT / "scripts"), [])

    def test_a_planted_script_that_parses_and_prints_itself_is_named(self):
        import tempfile
        scripts = Path(tempfile.mkdtemp())
        (scripts / "thin.py").write_text("def main():\n    return run_cli(None, None)\n")
        (scripts / "fat.py").write_text("import argparse\n\n\ndef main():\n    return argparse.ArgumentParser().parse_args()\n\n\ndef unused():\n    return run_cli(None, None)\n")
        self.assertEqual(self.without_run_cli(scripts), ["fat.py"])


class EveryScriptHandsItsTableToTheCoreTest(unittest.TestCase):
    """#92: a CLI's text view writes each step's command from the app's script table, so each script in `scripts/*.py` builds its
    `HelpText` from `spark.records.spark_app`, which carries the table, and a script that does not fails the test by its name. Without
    a table, `run_cli` ends a text view that has a step in a crash line."""

    @staticmethod
    def without_table(scripts):
        """The names of the scripts in `scripts` that call a `HelpText` that is not spark_app's with no `table=`, or call none."""
        named = []
        for path in sorted(scripts.glob("*.py")):
            tree = ast.parse(path.read_text())
            ours = {each.asname or each.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module == "spark.records.spark_app"
                    for each in node.names}
            calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and (getattr(node.func, "id", None) == "HelpText" or getattr(node.func, "attr", None) == "HelpText")]
            handed = [call for call in calls if getattr(call.func, "id", None) in ours or any(word.arg == "table" for word in call.keywords)]
            if not handed or len(handed) != len(calls):
                named.append(path.name)
        return named

    def test_each_script_builds_its_help_text_with_the_table(self):
        self.assertEqual(self.without_table(ROOT / "scripts"), [])

    def test_a_planted_script_with_the_core_s_help_text_or_none_is_named(self):
        import tempfile
        scripts = Path(tempfile.mkdtemp())
        (scripts / "good.py").write_text("from spark.records.spark_app import HelpText\n\n\ndef main():\n    return HelpText('good.py')\n")
        (scripts / "keyword.py").write_text("from platform_base.core.cli import HelpText\n\n\ndef main():\n    return HelpText('k.py', table=1)\n")
        (scripts / "core.py").write_text("from platform_base.core.cli import HelpText\n\n\ndef main():\n    return HelpText('core.py')\n")
        (scripts / "none.py").write_text("def main():\n    return 0\n")
        self.assertEqual(self.without_table(scripts), ["core.py", "none.py"])


class TheBenchAreaTest(unittest.TestCase):
    """W5-3a (P679, S11): the bench's modules live in `scripts/spark/bench/`, and each one imports alone."""
    BENCH = ROOT / "scripts" / "spark" / "bench"

    def test_no_bench_module_stays_in_scripts(self):
        # W6-R3a (P718): board_codes, read by bench modules alone, is the bench's leaf; board_pads and
        # deploy_record_store are the records area's
        left = sorted(path.name for pattern in ("board_*.py", "deploy_*.py") for path in (ROOT / "scripts").glob(pattern))
        self.assertEqual(left, [])
        self.assertTrue((self.BENCH / "board_codes.py").is_file())

    def test_no_bench_module_has_a_second_copy_in_scripts(self):
        # the review of #915: flasher.py or image_evidence.py back in scripts/ would pass the glob above
        twins = sorted(path.name for path in self.BENCH.glob("*.py")
                       if path.name != "__init__.py" and (ROOT / "scripts" / path.name).exists())
        self.assertEqual(twins, [])

    def test_the_next_lines_name_the_cli_in_scripts(self):
        # the refuter of #915: the next lines build the CLI's path from its own file, two folders up since the move (P1256:
        # next_text became next_lines)
        code = "from spark.bench import board_envelope; print(board_envelope.next_lines([{'op': 'look', 'argv': [], 'why': 'w'}]))"
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True,
                             timeout=60, stdin=subprocess.DEVNULL)
        self.assertIn(str(ROOT / "scripts" / "look.py"), run.stdout, run.stderr)

    def test_each_bench_module_imports_alone(self):
        each_module_imports_alone(self, "bench")


def each_module_imports_alone(test, area):
    """A child Python per module of `scripts/spark/<area>/`: an import cycle shows as "partially initialized module", which
    a warm process hides."""
    for module in sorted(path.stem for path in (ROOT / "scripts" / "spark" / area).glob("*.py") if path.name != "__init__.py"):
        with test.subTest(module=module):
            run = subprocess.run([sys.executable, "-c", "import spark.%s.%s" % (area, module)], cwd=ROOT / "scripts",
                                 capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            test.assertEqual(run.returncode, 0, run.stderr)


# --- MVP ---
class TheFirmwareAreaTest(unittest.TestCase):
    """W6-F3 (P685): the firmware's modules live in `scripts/spark/firmware/`, its `__init__.py` imports nothing, and each
    module imports alone. `scripts/` keeps the three CLIs only."""
    FIRMWARE = ROOT / "scripts" / "spark" / "firmware"

    #: Each CLI's own top-level functions: `main` and what only it uses to parse and print. A library function back in a
    #: CLI, under any name, fails the check.
    CLIS = {"flash_image.py": ["main"], "check_firmware.py": ["main"], "run_scenario.py": ["main"]}

    def test_scripts_holds_the_three_clis_and_no_firmware_library_module(self):
        names = {path.stem for path in self.FIRMWARE.glob("*.py") if path.name != "__init__.py"}
        self.assertEqual(sorted(names & {path.stem for path in (ROOT / "scripts").glob("*.py")}), [])
        self.assertFalse((ROOT / "scripts" / "stand_in").exists())
        for cli, own in self.CLIS.items():
            with self.subTest(cli=cli):
                tree = ast.parse((ROOT / "scripts" / cli).read_text())
                self.assertEqual(sorted(node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))), own)

    def test_the_area_s_init_imports_nothing(self):
        # an __init__ that imports its modules made the cycles of wave 5 (P676 rows 4 and 10)
        tree = ast.parse((self.FIRMWARE / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_firmware_module_imports_alone(self):
        each_module_imports_alone(self, "firmware")
# --- end MVP ---


# --- MVP ---
class TheBreadboardAreaTest(unittest.TestCase):
    """W6-B3 (P694): the breadboard's modules live in `scripts/spark/breadboard/`, its `__init__.py` imports nothing, and
    each module imports alone. `scripts/` keeps the CLI `breadboard.py`, which defines `main` only."""
    BREADBOARD = ROOT / "scripts" / "spark" / "breadboard"
    #: The modules of the area, by the names of its page (`areas/breadboard.md`); `part_shape` came in W6-D3b,
    #: `before_power` in P826, `svg_diagram` in P945, `picture_check` and `picture_makers` in P946, `feature_check`,
    #: `feature_measure` and `features_picture` in P956, `spacing`, `wire_routing` and `part_captions` in P953, `board_marks`, `wire_pills`, `breadboard_scene` and `label_measure` in P969,
    #: `pixels` and `wokwi_diagram` in P1357, `planned_layout`, `breadboard_kind` and `breadboard_json_scene` in P1237, `svg_part` in P1359 S2, `part_footprint`
    #: and `place_rules` in P1237 L2, `kept_edits` in L3, `family_drawings` in P1467 F1, `part_bodies` in P2037.
    MODULES = ["before_power", "bench_changes", "board_marks", "breadboard_codes", "breadboard_json_scene", "breadboard_kind", "breadboard_operations",
               "breadboard_scene", "drawing", "drawing_catalog", "drawing_match", "family_drawings", "feature_check", "feature_measure", "features_picture",
               "keep_picture", "kept_edits", "kept_moves", "label_measure", "make_picture", "part_bodies", "part_captions", "part_footprint", "part_pictures",
               "part_shape", "picture_check", "picture_frame", "picture_makers", "picture_transform", "pixels", "place_rules", "planned_layout", "rails",
               "set_features", "sheet", "sheet_operation", "sheet_reading", "spacing", "svg_diagram", "svg_part", "tabbed_page", "wire_pills", "wire_routing",
               "wiring_steps", "wokwi_diagram"]

    def test_scripts_holds_the_cli_and_no_breadboard_library_module(self):
        self.assertEqual(sorted(path.stem for path in self.BREADBOARD.glob("*.py") if path.name != "__init__.py"), self.MODULES)
        old = ["part_pictures.py", "part_shape.py", "tabbed_page.py"] + [path.name for path in (ROOT / "scripts").glob("breadboard*.py")]
        self.assertEqual(sorted(name for name in old if (ROOT / "scripts" / name).exists()), ["breadboard.py"])
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in (ROOT / "scripts").glob("*.py")}), [])
        tree = ast.parse((ROOT / "scripts" / "breadboard.py").read_text())
        self.assertEqual([node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))], ["main"])

    def test_the_area_s_init_imports_nothing(self):
        # an __init__ that imports its modules made the cycles of wave 5 (P676 rows 4 and 10)
        tree = ast.parse((self.BREADBOARD / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_breadboard_module_imports_alone(self):
        each_module_imports_alone(self, "breadboard")
# --- end MVP ---


# --- MVP ---
class TheChecksAreaTest(unittest.TestCase):
    """W6-C3 (P695): the checks' modules live in `scripts/spark/checks/`, its `__init__.py` imports nothing, and each
    module imports alone. `scripts/` keeps the six CLIs, `check_spine.py` (the build's) and `check_firmware.py` (the firmware's,
    P1208), and each CLI defines `main` only."""
    CHECKS = ROOT / "scripts" / "spark" / "checks"
    #: The modules of the area, by the names of its page (`areas/checks.md`).
    MODULES = ["bom_operation", "build_check", "check", "check_codes", "check_design", "checked_folder", "checks_operations", "compare_operation", "footprints_operation", "lone_check", "order_check", "physics_board", "physics_check", "physics_operation", "rules_check", "vendor_pins_check", "vendor_pins_operation"]
    CLIS = ["check_all.py", "check_bom.py", "check_footprints.py", "check_physics.py", "check_vendor_pins.py",
            "compare_design.py"]

    def test_scripts_holds_the_six_clis_and_no_checks_library_module(self):
        self.assertEqual(sorted(path.stem for path in self.CHECKS.glob("*.py") if path.name != "__init__.py"), self.MODULES)
        scripts = ROOT / "scripts"
        self.assertEqual(sorted(path.name for path in [*scripts.glob("check_*.py"), *scripts.glob("compare_design.py")]),
                         sorted(self.CLIS + ["check_spine.py", "check_firmware.py"]))
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in scripts.glob("*.py")}), [])
        for cli in self.CLIS:
            with self.subTest(cli=cli):
                tree = ast.parse((scripts / cli).read_text())
                self.assertEqual([node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))],
                                 ["main"])

    def test_the_area_s_init_imports_nothing(self):
        # an __init__ that imports its modules made the cycles of wave 5 (P676 rows 4 and 10)
        tree = ast.parse((self.CHECKS / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_checks_module_imports_alone(self):
        each_module_imports_alone(self, "checks")

    def test_the_operations_table_maps_each_op_to_its_operation_class(self):
        # P804: check_all as the Operation `check-design`; the table is a module, because the area's __init__ imports nothing
        code = ("from platform_base.core.operation import Operation; from spark.checks import checks_operations as c; "
                "print(sorted(c.OPERATIONS)); print([op for op, cls in c.OPERATIONS.items() if cls.name != op or not issubclass(cls, Operation)])")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.split("\n")[:2], ["['check-bom', 'check-design', 'check-footprints', 'check-physics', 'check-vendor-pins', 'compare-design']", "[]"], run.stderr)
# --- end MVP ---


# --- MVP ---
class TheDesignAreaTest(unittest.TestCase):
    """W6-D3a (P702), W6-D3b (P703), W6-D3c (P704) and W6-S3b (P721): the design values, the emitters, the needs and the
    goal handlers live in `scripts/spark/design/`, its `__init__.py` imports nothing, and each module imports alone.
    `scripts/` keeps the three CLIs."""
    DESIGN = ROOT / "scripts" / "spark" / "design"
    #: The modules of the area so far, by the names of its page (`areas/design.md`).
    MODULES = ["audit_records", "board_components", "board_emitter", "board_sections", "built_circuit", "circuit_ends", "copper", "design_codes", "design_operations", "emit_board_operation", "emit_footprint_operation", "entry_origin", "fab",
               "find_offers", "footprint_emitter", "list_boards", "list_needs", "loader", "match_needs", "need_requirements",
               "needs", "needs_basis", "netlist", "owned_pick", "pad_order", "pick_parts", "pin_assigner", "pin_assignment", "pin_map_writer", "power_rails", "restricted_pins", "set_needs", "show_offer", "show_shopping_list", "tally_cost",
               "to_get", "write_requirements"]
    #: Each CLI's own top-level functions: `main` and what only it uses to print. A library function back in a CLI, under
    #: any name, fails the check.
    CLIS = {"assign_pins.py": ["main"], "emit_board.py": ["main"], "emit_footprint.py": ["main"]}

    def test_scripts_holds_the_cli_and_no_design_library_module(self):
        self.assertEqual(sorted(path.stem for path in self.DESIGN.glob("*.py") if path.name != "__init__.py"), self.MODULES)
        scripts = ROOT / "scripts"
        old = ["assign_pins.py", "copper.py", "design.py", "design_codes.py", "emit_board.py", "emit_footprint.py", "fab.py",
               "needs.py", "netlist.py", "restricted_pins.py"]
        self.assertEqual([name for name in old if (scripts / name).exists()], sorted(self.CLIS))
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in scripts.glob("*.py")}), [])
        for cli, own in self.CLIS.items():
            with self.subTest(cli=cli):
                tree = ast.parse((scripts / cli).read_text())
                self.assertEqual(sorted(node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))),
                                 own)

    def test_the_area_s_init_imports_nothing(self):
        # an __init__ that imports its modules made the cycles of wave 5 (P676 rows 4 and 10)
        tree = ast.parse((self.DESIGN / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_design_module_imports_alone(self):
        each_module_imports_alone(self, "design")

    def test_no_design_module_imports_the_layout_or_a_kind_of_board(self):
        # P1380: the layout's top reads the built circuit, and a kind of board (breadboard, perfboard) reads the design
        for module in sorted(self.DESIGN.glob("*.py")):
            with self.subTest(module=module.name):
                self.assertEqual(spark_areas_imported(ast.parse(module.read_text())) & {"layout", "breadboard", "perfboard"},
                                 set())

    def test_the_operations_table_maps_each_op_to_its_operation_class(self):
        # P707 (N19): the table is a module, because the area's __init__ imports nothing; a frontend reads it as bench.OPERATIONS
        code = ("from platform_base.core.operation import Operation; from spark.design import design_operations as d; "
                "print(sorted(d.OPERATIONS)); print([op for op, cls in d.OPERATIONS.items() if cls.name != op or not issubclass(cls, Operation)])")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.split("\n")[:2], ["['assign-pins', 'audit', 'emit-board', 'emit-footprint', 'list-boards', 'match', 'need', 'needs', 'needs-set', 'offer', 'pick', 'requirements', 'shopping-list', 'tally']", "[]"], run.stderr)
# --- end MVP ---


# --- MVP ---
class TheBuildAreaTest(unittest.TestCase):
    """W6-U3 (P705): the build's modules live in `scripts/spark/build/`, its `__init__.py` imports nothing, and each module
    imports alone. `scripts/` keeps the two CLIs. P706: `build_service.BuildService` runs the stages over
    `board_engine.TscircuitEngine` and `board_emitter.BoardEmitter` in process, so no build module starts a child."""
    BUILD = ROOT / "scripts" / "spark" / "build"
    #: The modules of the area, by the names of its page (`areas/build.md`).
    MODULES = ["ai_files", "board_alone_input", "board_engine", "build_codes", "build_operations", "build_service", "ignore_list", "kept_files", "kept_traces",
               "pour_contact", "project_init", "project_refusals", "project_setup", "requirements_build", "spark_section", "stage_help_table", "stages"]
    #: Each CLI's own top-level functions: `main` alone, since P804 `check_spine.py`'s too (`render` and the keep step moved to
    #: `build_board`). A library function back in a CLI, under any name, fails the check.
    CLIS = {"check_spine.py": ["main"], "init_project.py": ["main"]}

    def test_scripts_holds_the_two_clis_and_no_build_library_module(self):
        self.assertEqual(sorted(path.stem for path in self.BUILD.glob("*.py") if path.name != "__init__.py"), self.MODULES)
        scripts = ROOT / "scripts"
        old = ["ai_files.py", "build_codes.py", "check_spine.py", "init_project.py"]
        self.assertEqual([name for name in old if (scripts / name).exists()], sorted(self.CLIS))
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in scripts.glob("*.py")}), [])
        for cli, own in self.CLIS.items():
            with self.subTest(cli=cli):
                tree = ast.parse((scripts / cli).read_text())
                self.assertEqual(sorted(node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))),
                                 own)

    def test_the_area_s_init_imports_nothing(self):
        # an __init__ that imports its modules made the cycles of wave 5 (P676 rows 4 and 10)
        tree = ast.parse((self.BUILD / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_build_module_imports_alone(self):
        each_module_imports_alone(self, "build")

    def test_the_operations_table_maps_each_op_to_its_operation_class(self):
        # P804: the build as the Operation `build-board`; the table is a module, because the area's __init__ imports nothing
        code = ("from platform_base.core.operation import Operation; from spark.build import build_operations as b; "
                "print(sorted(b.OPERATIONS)); print([op for op, cls in b.OPERATIONS.items() if cls.name != op or not issubclass(cls, Operation)])")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.split("\n")[:2], ["['init-project']", "[]"], run.stderr)

    def test_the_build_service_imports_no_subprocess_and_the_plugin_root_is_the_plugin_folder(self):
        # P706: the board file is written in process and `tsci` runs through the engine Adapter, so build_service starts nothing
        code = ("import sys; from spark.records import board_records; from spark.build import build_service; "
                "print('subprocess' in dir(build_service)); print(board_records.PLUGIN_ROOT)")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True,
                             timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.split("\n")[:2], ["False", str(ROOT)], run.stderr)
# --- end MVP ---


# --- MVP ---
class TheRecordsAreaTest(unittest.TestCase):
    """W6-R3a (P718), W6-R3b (P719) and W6-S3a (P720, `record_kind`): the records' modules live in
    `scripts/spark/records/`, its `__init__.py` imports nothing, and each module imports alone. `scripts/` keeps the CLIs
    `boards.py` and `tools.py`."""
    RECORDS = ROOT / "scripts" / "spark" / "records"
    #: The modules of the area so far, by the names of its page (`areas/records.md`).
    MODULES = ["answer_operation", "board_pads", "board_records", "board_rules", "brief", "build_record", "check_record", "chip_table", "deploy_record_store",
               "fact_needs", "folder_walk", "kept_document", "launcher", "manage_tools", "missing_facts", "next_steps", "onboard_parts", "project_commit",
               "project_view", "provenance", "record_kind", "records_codes", "records_operations", "registered_project_store", "setup_report", "spark_app",
               "spark_store", "storage", "store", "tool_choices", "tool_finder", "tool_python", "versions"]
    #: Each CLI's own top-level functions: `main` and what only it uses to print (`_validate_all`).
    #: `boards.py --list` runs design's `ListBoards`, imported inside `main` (P707). A library function back in a CLI,
    #: under any name, fails the check.
    CLIS = {"boards.py": ["_validate_all", "main"], "tools.py": ["main"]}

    def test_scripts_holds_the_cli_and_no_records_library_module(self):
        modules = sorted(path.stem for path in self.RECORDS.glob("*.py") if path.name != "__init__.py")
        self.assertEqual(modules, self.MODULES)
        scripts = ROOT / "scripts"
        old = ["board_codes.py", "board_pads.py", "boards.py", "brief.py", "deploy_record_store.py", "missing_facts.py",
               "onboard_parts.py", "provenance.py", "records_codes.py", "store.py", "tools.py", "versions.py"]
        self.assertEqual([name for name in old if (scripts / name).exists()], sorted(self.CLIS))
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in scripts.glob("*.py")}), [])
        for cli, own in self.CLIS.items():
            with self.subTest(cli=cli):
                tree = ast.parse((scripts / cli).read_text())
                defined = [node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
                self.assertEqual(sorted(defined), own)

    def test_the_area_s_init_imports_nothing(self):
        # an __init__ that imports its modules made the cycles of wave 5 (P676 rows 4 and 10)
        tree = ast.parse((self.RECORDS / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_records_module_imports_alone(self):
        each_module_imports_alone(self, "records")

    def test_onboard_parts_imports_only_records_and_core(self):
        # P708: `onboard_parts` imported `sheet`, `loader` and `sim_project` from above; that half is the build's now
        tree = ast.parse((self.RECORDS / "onboard_parts.py").read_text())
        self.assertEqual(spark_areas_imported(tree), {"records"})
        self.assertEqual([alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names
                          if alias.name.startswith("spark")], [])

    def test_the_plugin_folder_is_three_folders_up(self):
        # store.PLUGIN, board_records.LIBRARY and PLUGIN_ROOT read the plugin by parents[3] since the move, and
        # tool_finder.PLUGIN reads PLUGIN_ROOT (P719)
        code = ("from spark.records import board_records, store, tool_finder; print(store.PLUGIN); "
                "print(board_records.PLUGIN_ROOT); print(board_records.LIBRARY); print(tool_finder.PLUGIN)")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True,
                             timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.split("\n")[:4], [str(ROOT), str(ROOT), str(ROOT / "boards"), str(ROOT)],
                         run.stderr)
# --- end MVP ---


# --- MVP ---
class TheSourcingAreaTest(unittest.TestCase):
    """W6-S2 (P717), W6-S3a (P720), W6-S3b (P721) and P726 PR 2: the sourcing area holds the pull-up band and the part rules in
    `scripts/spark/sourcing/part_rules.py`, the part records, the part facts, the datasheets, the drawer, the write
    helpers, the twenty-three sourcing Operations on the core (one module each, on `part_operation.PartOperation`, in
    `sourcing_operations.OPERATIONS`), the matchers, the cost of a run and the leaf `sourcing_codes`. Its `__init__.py`
    imports nothing, and each module imports alone. Checks read the band from there, so no module imports the checks area
    for it. `scripts/` keeps the CLIs `cost.py`, `main` alone, and `parts.py`, the registry, the route, the help epilog and
    the one flag shape (P726 PR 3)."""
    SOURCING = ROOT / "scripts" / "spark" / "sourcing"
    #: The modules of the area, by the names of its page (`areas/sourcing.md`).
    MODULES = ["brief_choices", "datasheets", "drawer", "fetch_documents", "find_documents", "find_kept", "find_passages", "import_drawer", "index_passages",
               "keep_file", "kept_model", "list_catalog", "list_drawer", "list_parts", "list_signals", "list_unverified", "maker_answers", "mark_step", "matching",
               "offers", "part_facts", "part_families", "part_operation", "part_records", "part_rules", "passage_index", "passages", "promote_record",
               "read_datasheet", "record_home", "resolve_sources", "retriever", "run_cost", "seller_links", "set_drawer", "set_facts", "set_function", "show_model",
               "show_part", "show_run_cost", "sourcing_codes", "sourcing_operations", "validate_parts", "vendor_documents", "write_answers", "write_skeleton"]
    #: `parts.py`'s own top-level names since P726 PR 3: the CLI's flag shape of `DropNeed`, the route to the Operations on
    #: the core, the help epilog and `main`. The text printer's rule is `record_kind.Answer.text_lines` and `run_cli`'s.
    PARTS_CLI = ["DropNeedFlag", "asked_on_the_core", "main", "on_the_core", "operations_epilog"]

    def test_the_area_holds_its_modules_and_the_band_is_bound_there_alone(self):
        modules = sorted(path.stem for path in self.SOURCING.glob("*.py") if path.name != "__init__.py")
        self.assertEqual(modules, self.MODULES)
        # any binding of a name, a tuple's element too (the refuter's `PULLUP_MIN_OHM, PULLUP_MAX_OHM = 1000, 10000`)
        bound = {str(path.relative_to(ROOT)) for path in (ROOT / "scripts").rglob("*.py")
                 for node in ast.walk(ast.parse(path.read_text())) if isinstance(node, ast.Name)
                 and isinstance(node.ctx, ast.Store) and node.id in ("PULLUP_MIN_OHM", "PULLUP_MAX_OHM")}
        self.assertEqual(sorted(bound), ["scripts/spark/sourcing/part_rules.py"])
        scripts = ROOT / "scripts"
        self.assertEqual([name for name in ("cost.py", "drawer.py", "matching.py", "sourcing_codes.py")
                          if (scripts / name).exists()], ["cost.py"])
        tree = ast.parse((scripts / "cost.py").read_text())
        self.assertEqual([node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))], ["main"])

    def test_parts_py_defines_only_its_cli_and_no_module_imports_it(self):
        tree = ast.parse((ROOT / "scripts" / "parts.py").read_text())
        self.assertEqual(sorted(node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))),
                         self.PARTS_CLI)
        # `import parts`, and `from parts import x` too, at the top or lazily: the flat modules are no library any more
        importers = sorted(str(path.relative_to(ROOT)) for path in (ROOT / "scripts").rglob("*.py")
                           for node in ast.walk(ast.parse(path.read_text()))
                           if isinstance(node, ast.Import) and any(alias.name in ("parts", "drawer") for alias in node.names)
                           or isinstance(node, ast.ImportFrom) and node.level == 0 and node.module in ("parts", "drawer"))
        self.assertEqual(importers, [])

    def test_the_area_s_init_imports_nothing(self):
        # an __init__ that imports its modules made the cycles of wave 5 (P676 rows 4 and 10)
        tree = ast.parse((self.SOURCING / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_sourcing_module_imports_alone(self):
        each_module_imports_alone(self, "sourcing")
    def test_the_operations_table_maps_each_op_to_its_operation_class(self):
        # P726 PR 2: the table is a module, as design's; each class is named by the op it prints, its flag first
        code = ("from platform_base.core.operation import Operation; from spark.sourcing import sourcing_operations as s; "
                "print(sorted(s.OPERATIONS)); print([op for op, cls in s.OPERATIONS.items() if cls.name != op or not issubclass(cls, Operation)])")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.split("\n")[:2], ["['catalog', 'drawer', 'drawer-import', 'drawer-set', 'fact-set', 'fetch', 'find-documents', 'find-passages', 'function-set', 'index-passages', 'keep', 'kept', "
                                                     "'list', 'promote', 'read', 'show', 'show-model', 'show-run-cost', 'signals', 'skeleton', 'sources', 'step', 'unverified', 'validate']", "[]"], run.stderr)

    def test_the_first_argument_of_every_parts_operation_is_its_flag(self):
        # P726 PR 2: parts.py routes by that flag, and a PartError's subject is its value (`PartOperation.answer_refusal`)
        code = ("from spark.design import design_operations as d; from spark.sourcing import sourcing_operations as s; "
                "print([op for op, cls in {**d.OPERATIONS, **s.OPERATIONS}.items() if cls.arguments[0].flags != ('--' + op,) and op not in ('list-boards', 'assign-pins', 'emit-board', 'emit-footprint', 'show-run-cost')])")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.strip(), "[]", run.stderr)
# --- end MVP ---


# --- MVP ---
class TheIdeaAreaTest(unittest.TestCase):
    """P802: the idea area's modules live in `scripts/spark/idea/`, and each one imports alone. Its `__init__.py` imports
    `DropNeed` for `OPERATIONS`, as bench's does."""
    IDEA = ROOT / "scripts" / "spark" / "idea"
    #: The modules of the area, by the names of its page (`areas/idea.md`).
    MODULES = ["drop_need", "idea_codes", "move_hold"]

    def test_the_area_holds_its_modules_and_scripts_holds_no_copy(self):
        self.assertEqual(sorted(path.stem for path in self.IDEA.glob("*.py") if path.name != "__init__.py"), self.MODULES)
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in (ROOT / "scripts").glob("*.py")}), [])

    def test_each_idea_module_imports_alone(self):
        each_module_imports_alone(self, "idea")


def spark_areas_imported(tree):
    """P1378: the `X` of every `spark.X...` import in the tree, in each form: `from spark.X.m import`, `from spark.X
    import`, `import spark.X.m` and `from spark import X`. (`measure.imports_of` misses the first and the third.) An import of
    the platform's library outside its core, which every area may use, is there as `platform_base.X`."""
    dotted = [name for names in imported_modules(tree) for name in names if name.startswith("platform_base.")]
    found = {".".join(name.split(".")[:2]) for name in dotted} - {"platform_base.core"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[1] for alias in node.names if alias.name.startswith("spark.")}
        elif isinstance(node, ast.ImportFrom) and node.module:
            parts = node.module.split(".")
            if parts[0] == "spark" and len(parts) > 1:
                found.add(parts[1])
            elif node.module == "spark":
                found |= {alias.name for alias in node.names}
    return found


def imports_of_the_top(tree, top):
    """P1237: each dotted name an import in `tree` gives (`imported_modules`) that is a module of the layout's `top`, or a
    name under one, in the order of the statements."""
    names = ["spark.layout." + module for module in top]
    return [name for statement in imported_modules(tree) for name in statement
            if any(name == one or name.startswith(one + ".") for one in names)]


class TheLayoutAreaTest(unittest.TestCase):
    """P1378: the layout area's modules live in `scripts/spark/layout/`, its `__init__.py` imports nothing, each module
    imports alone, and its library imports `platform_base.core` and itself only: the kinds of board import it, never the other
    way. P1237: the top (its Operations, their table and `kind_for`) imports the kinds, and nothing but the catalogue
    imports the top (design.md's import direction)."""
    LAYOUT = ROOT / "scripts" / "spark" / "layout"
    #: The library, which imports platform_base.core and the layout only, and no module of the top; `layout_edits` came in L3.
    LIBRARY = ["surface_record", "connected", "footprint", "grid_search", "hole_runs", "joins", "json_scene", "label_placer", "layout_codes", "layout_edits", "move_preview", "placement", "surface", "surface_kind"]
    #: The top: the Operations, their table and kind_for, which import the kinds (design.md's import direction);
    #: `edit_layout` came in L3.
    TOP = ["add_surface", "edit_layout", "kind_for", "layout_operations", "scene_fingerprint", "show_layout", "undo_redo"]
    MODULES = sorted(LIBRARY + TOP)
    #: What each top module may import, by package under spark. A kind joins kind_for's before kind_for imports it.
    TOP_IMPORTS = {"kind_for": {"layout", "breadboard", "perfboard"}, "show_layout": {"layout", "records"},
                   "layout_operations": {"layout"}, "scene_fingerprint": {"layout", "records"}, "edit_layout": {"layout", "records"},
                   "add_surface": {"layout", "records", "sourcing"}, "undo_redo": {"layout", "records"}}

    def test_the_area_holds_its_modules_and_scripts_holds_no_copy(self):
        modules = sorted(path.stem for path in self.LAYOUT.glob("*.py") if path.name != "__init__.py")
        self.assertEqual(modules, self.MODULES)
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in (ROOT / "scripts").glob("*.py")}), [])

    def test_the_area_s_init_imports_nothing(self):
        tree = ast.parse((self.LAYOUT / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_layout_module_imports_alone(self):
        each_module_imports_alone(self, "layout")

    def test_the_library_imports_only_the_core_and_itself_and_no_module_of_the_top(self):
        for module in ["__init__"] + self.LIBRARY:
            with self.subTest(module=module):
                tree = ast.parse((self.LAYOUT / (module + ".py")).read_text())
                self.assertEqual(spark_areas_imported(tree) - {"layout"}, set())
                self.assertEqual(imports_of_the_top(tree, self.TOP), [])

    def test_no_module_outside_the_top_imports_it(self):
        # P1237 (A4, R4): every module of scripts/spark but the top and the catalogue, so a module of build or flow that
        # imports the top makes no cycle through the breadboard
        spark = ROOT / "scripts" / "spark"
        outside = [found for found in sorted(spark.rglob("*.py"))
                   if not (found.parent == self.LAYOUT and found.stem in self.TOP) and found.name != "operation_catalogue.py"]
        said = ["%s: %s" % (found.relative_to(spark).as_posix(), name) for found in outside
                for name in imports_of_the_top(ast.parse(found.read_text()), self.TOP)]
        self.assertEqual(said, [])

    def test_the_scan_sees_each_form_of_an_import_of_the_top(self):
        top = ["kind_for", "layout_operations", "show_layout", "undo_redo"]
        for source, name in (("from spark.layout.kind_for import kind_for", "spark.layout.kind_for"),
                             ("from spark.layout import show_layout", "spark.layout.show_layout"),
                             ("import spark.layout.layout_operations", "spark.layout.layout_operations")):
            with self.subTest(source=source):
                self.assertIn(name, imports_of_the_top(ast.parse(source), top))
        self.assertEqual(imports_of_the_top(ast.parse("from spark.layout import surface_kind"), top), [])

    def test_the_top_imports_only_its_allowed_packages(self):
        self.assertEqual(sorted(self.TOP_IMPORTS), sorted(self.TOP))
        for module in self.TOP:
            with self.subTest(module=module):
                tree = ast.parse((self.LAYOUT / (module + ".py")).read_text())
                self.assertEqual(spark_areas_imported(tree) - self.TOP_IMPORTS[module], set())

    def test_the_helper_sees_every_form_of_an_import_of_an_area(self):
        for source in ("from spark.breadboard.drawing import Hole", "from spark.breadboard import drawing",
                       "import spark.breadboard.drawing", "from spark import breadboard"):
            with self.subTest(source=source):
                self.assertEqual(spark_areas_imported(ast.parse(source)), {"breadboard"})


class ThePerfboardAreaTest(unittest.TestCase):
    """P1500: the perfboard's modules live in `scripts/spark/perfboard/`, its `__init__.py` imports nothing, each module
    imports alone, and it imports `platform_base.core`, the layout's library (never its top), the breadboard's modules and sourcing.
    The breadboard modules it imports are, with P1359 S2: `drawing` (`drawn_part`, `placed_part`, `refuse_unknown_pins`, the
    codes), `part_footprint` (`BreadboardFootprints`), `spacing` (`BodyBox`), `breadboard_codes` (`BODY_OFF_BOUNDS`), `drawing_match`
    (`DrawnNets`, `contacts_of`, P1501),
    `planned_layout` (the build's read, its refusals, `load_part_inputs`, `PART_PICTURES`), `part_pictures` (the data keys),
    `svg_part` (`SvgPartPicture`, `GradientDefinitions`, the SVG helpers), `pixels` and `wiring_steps` (`NumberedStep`, `role_of`); P1520 (#2159) moves some of
    them to the layout's library. Only `layout.kind_for` imports it, and the breadboard never does."""
    PERFBOARD = ROOT / "scripts" / "spark" / "perfboard"
    MODULES = ["join_weights", "kept_trails", "pad_lattice_rules", "part_labels", "part_links", "perfboard_codes", "perfboard_kind", "perfboard_planner", "perfboard_steps",
               "perfboard_surface", "point_pads", "svg_perfboard", "tight_pads", "trail_router", "trail_search"]

    def modules_importing_perfboard(self):
        spark = ROOT / "scripts" / "spark"
        return {found.relative_to(spark).as_posix() for found in sorted(spark.rglob("*.py"))
                if found.parent != self.PERFBOARD and "perfboard" in spark_areas_imported(ast.parse(found.read_text()))}

    def test_the_area_holds_its_modules(self):
        self.assertEqual(sorted(path.stem for path in self.PERFBOARD.glob("*.py") if path.name != "__init__.py"), self.MODULES)

    def test_the_area_s_init_imports_nothing(self):
        tree = ast.parse((self.PERFBOARD / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_the_trail_router_imports_only_the_core_the_layout_library_and_the_area_s_trail_search(self):
        tree = ast.parse((self.PERFBOARD / "trail_router.py").read_text())
        self.assertEqual(spark_areas_imported(tree) - {"layout", "perfboard"}, set())
        own = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("spark.perfboard")}
        self.assertEqual(own, {"spark.perfboard.trail_search"})

    def test_each_perfboard_module_imports_alone(self):
        each_module_imports_alone(self, "perfboard")

    def test_it_imports_only_core_the_layout_library_the_breadboard_and_sourcing(self):
        for module in self.MODULES:
            with self.subTest(module=module):
                tree = ast.parse((self.PERFBOARD / (module + ".py")).read_text())
                self.assertEqual(spark_areas_imported(tree) - {"layout", "breadboard", "sourcing", "perfboard"}, set())
                self.assertEqual(imports_of_the_top(tree, TheLayoutAreaTest.TOP), [])

    def test_only_the_layout_s_kind_for_imports_it_and_the_breadboard_never_does(self):
        self.assertEqual(self.modules_importing_perfboard(), {"layout/kind_for.py"})
        for found in sorted((ROOT / "scripts" / "spark" / "breadboard").glob("*.py")):
            with self.subTest(module=found.name):
                self.assertNotIn("perfboard", spark_areas_imported(ast.parse(found.read_text())))


class TheCoreImportsNoAreaTest(unittest.TestCase):
    """P1035 review (the lens, S1): the core is what every area shares, so no module of `scripts/platform_base/core/` imports an
    area. The follow-up is a Strategy of the core that the flow fills in, never the flow imported by the core."""

    def test_no_core_module_imports_an_area(self):
        spark = ROOT / "scripts" / "spark"
        areas = {folder.name for folder in spark.iterdir() if (folder / "__init__.py").is_file()}
        self.assertTrue({"flow", "bench", "records"} <= areas, areas)
        found = {path.name: sorted((spark_areas_imported(ast.parse(path.read_text())) | measure.imports_of(ast.parse(path.read_text()))) & areas) for path in sorted((ROOT / "scripts" / "platform_base" / "core").glob("*.py"))}
        self.assertIn("cli.py", found)
        self.assertEqual({name: names for name, names in found.items() if names}, {})


class TheShellLineIsALeafTest(unittest.TestCase):
    """P1256 (R3-8): the rule a printed command passes, `shell_line.copyable`, imports only the standard library, so any
    interface asks it with no import of spark: a stricter rule than U1's, which lets a leaf import a leaf of the core."""

    def test_shell_line_imports_only_the_standard_library(self):
        tree = ast.parse((ROOT / "scripts" / "platform_base" / "core" / "shell_line.py").read_text())
        self.assertIn("shell_line", measure.LEAVES)
        self.assertEqual(sorted(name for name in measure.imports_of(tree) if name not in sys.stdlib_module_names), [])


class TheFeedbackAreaTest(unittest.TestCase):
    """P2135: the feedback area's modules live in `scripts/spark/feedback/`, its `__init__.py` imports nothing, and each module
    imports alone. `scripts/` keeps the CLI `feedback.py`."""
    FEEDBACK = ROOT / "scripts" / "spark" / "feedback"

    def test_the_area_s_init_imports_nothing(self):
        tree = ast.parse((self.FEEDBACK / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_feedback_module_imports_alone(self):
        each_module_imports_alone(self, "feedback")


class TheFlowAreaTest(unittest.TestCase):
    """P825: the flow area's modules live in `scripts/spark/flow/`, its `__init__.py` imports nothing, each module imports
    alone, and `flow_operations.OPERATIONS` maps each op to its Operation. `scripts/` keeps the CLI `flow.py`."""
    FLOW = ROOT / "scripts" / "spark" / "flow"
    #: The modules of the area, as the map lists them (`docs/guide/map/flow.md`).
    MODULES = ["build_board", "checks_reading", "deploy_reading", "fingerprint", "flow_codes", "flow_operations", "flow_page", "flow_reading", "guide",
               "list_projects", "next_words", "no_model", "now_follow_up", "offer_steps", "page_file", "page_script_words", "page_sections", "page_words",
               "parts_reader", "phase_readers", "phase_steps", "pick_notes", "published_page", "request_codes", "run_request", "show_flow", "wired_board",
               "write_flow_page"]

    def test_the_area_holds_its_modules_and_scripts_holds_no_copy(self):
        self.assertEqual(sorted(path.stem for path in self.FLOW.glob("*.py") if path.name != "__init__.py"), self.MODULES)
        self.assertEqual(sorted(set(self.MODULES) & {path.stem for path in (ROOT / "scripts").glob("*.py")}), [])

    def test_the_area_s_init_imports_nothing(self):
        tree = ast.parse((self.FLOW / "__init__.py").read_text())
        self.assertEqual([node.lineno for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom))], [])

    def test_each_flow_module_imports_alone(self):
        each_module_imports_alone(self, "flow")

    def test_the_operations_table_maps_each_op_to_its_operation_class(self):
        code = ("from platform_base.core.operation import Operation; from spark.flow import flow_operations as f; "
                "print(sorted(f.OPERATIONS)); print([op for op, cls in f.OPERATIONS.items() if cls.name != op or not issubclass(cls, Operation)])")
        run = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "scripts", capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        self.assertEqual(run.stdout.split("\n")[:2], ["['build-board', 'list-projects', 'run-request', 'show-flow', 'write-flow-page']", "[]"], run.stderr)


#: Spark's six modules and the feedback notes: the areas of each, and the modules it may import. The order has no circle, so a module
#: can be read, tested and changed with only what stands above it here.
MODULES = {
    "parts and facts": (("records", "sourcing"), ()),
    "needs and design": (("idea", "design"), ("parts and facts",)),
    "wiring boards": (("layout", "breadboard", "perfboard"), ("parts and facts", "needs and design")),
    "firmware and bench": (("firmware", "bench"), ("parts and facts", "needs and design")),
    "build and check": (("build", "checks"), ("parts and facts", "needs and design", "wiring boards", "firmware and bench")),
    "journey": (("flow",), ("parts and facts", "needs and design", "wiring boards", "firmware and bench", "build and check")),
    "feedback": (("feedback",), ("parts and facts",)),
}


def imports_over_a_border(root):
    """Each import in an area under `root` of an area that MODULES does not let its module import, as `<file>: <area>`, and of a
    script of `scripts/`, which reaches every area. An import by a name in a string (`importlib`) is not seen."""
    found, scripts = [], {path.stem for path in (root / "scripts").glob("*.py")}
    for areas, above in MODULES.values():
        allowed = set(areas).union(*(MODULES[name][0] for name in above))
        for area in areas:
            for path in sorted((root / "scripts" / "spark" / area).rglob("*.py")):
                if "stand_in" not in path.parts:
                    tree = ast.parse(path.read_text())
                    found += ["%s/%s: %s" % (area, path.name, name) for name in sorted({name.split(".")[0] for names in imported_modules(tree) for name in names} & scripts)]
                    found += ["%s/%s: %s" % (area, path.name, other) for other in sorted(spark_areas_imported(tree) - allowed)
                              if not other.startswith("platform_base.")]
    return found


class TheSixModulesTest(unittest.TestCase):
    def test_each_area_is_in_one_module(self):
        named = [area for areas, _ in MODULES.values() for area in areas]
        self.assertEqual(sorted(named), sorted(path.parent.name for path in (ROOT / "scripts" / "spark").glob("*/__init__.py")))

    def test_no_module_imports_one_that_it_may_not(self):
        self.assertEqual(imports_over_a_border(ROOT), [])

    def test_the_scan_names_an_import_over_a_border_at_the_top_or_inside_a_function(self):
        root = planted({"scripts/spark/sourcing/a.py": "from spark.breadboard import drawing\nfrom spark.records import store\n",
                        "scripts/spark/build/b.py": "def late():\n    from spark.flow.page_words import X\n",
                        "scripts/spark/design/c.py": "import flow\n", "scripts/flow.py": ""})
        self.assertEqual(imports_over_a_border(root), ["sourcing/a.py: breadboard", "design/c.py: flow", "build/b.py: flow"])


#: P2010 (#2856): the areas below the flow, which the flow imports and which import nothing of it.
BELOW_THE_FLOW = ("layout", "perfboard", "breadboard")


def files_importing_flow(spark):
    """P2010: each file of the areas in BELOW_THE_FLOW under `spark` that imports `spark.flow`, at the top or inside a function."""
    return ["%s/%s" % (area, found.name) for area in BELOW_THE_FLOW for found in sorted((spark / area).glob("*.py"))
            if "flow" in spark_areas_imported(ast.parse(found.read_text()))]


class TheAreasBelowTheFlowTest(unittest.TestCase):
    """P2010 (#2856): `layout`, `perfboard` and `breadboard` import nothing of `flow`, so the two never import each other."""

    def test_no_file_of_the_layout_the_perfboard_or_the_breadboard_imports_the_flow(self):
        self.assertEqual(files_importing_flow(ROOT / "scripts" / "spark"), [])

    def test_the_scan_names_a_file_that_imports_the_flow_at_the_top_or_inside_a_function(self):
        root = planted({"scripts/spark/layout/a.py": "from spark.flow import offer_steps\n",
                        "scripts/spark/perfboard/b.py": "def late():\n    import spark.flow.guide\n",
                        "scripts/spark/breadboard/c.py": "def late():\n    from spark.flow.offer_steps import whole\n",
                        "scripts/spark/breadboard/d.py": "from spark.records.next_steps import whole\n"})
        self.assertEqual(files_importing_flow(root / "scripts" / "spark"), ["layout/a.py", "perfboard/b.py", "breadboard/c.py"])
# --- end MVP ---


if __name__ == "__main__":
    unittest.main()
