"""P2136 #3035: tools/interface_matrix.py reads which Operation works in which interface from the frontends' own tables."""

import csv
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import interface_matrix as matrix  # noqa: E402
from spark.operation_catalogue import CATALOGUE  # noqa: E402
from spark_mcp import spark_calls as calls  # noqa: E402

#: The commands that run grant.py's three Operations by flags: no command names one of them alone.
UNDERIVED_COMMANDS = {"issue-grant", "check-grant", "disallow-direct-flashing"}


class TheInterfaceMatrixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {row["operation"]: row for row in matrix.matrix() if row["area"] != "journey"}
        cls.steps = [row for row in matrix.matrix() if row["area"] == "journey"]

    def test_each_operation_has_a_row_and_each_journey_step_has_one(self):
        from journey import STEPS
        self.assertEqual(set(self.rows), set(CATALOGUE))
        self.assertEqual([row["operation"] for row in self.steps], [step[0].lower() for step in STEPS])

    def test_only_the_allowlisted_command_cells_say_not_derived(self):
        for op, row in self.rows.items():
            for column in matrix.COLUMNS[3:11]:
                if row[column] == matrix.NOT_DERIVED:
                    self.assertEqual((op, column), (op, "command") if op in UNDERIVED_COMMANDS else None)

    def test_an_operation_is_served_on_stdio_exactly_when_ALLOW_lists_it(self):
        for op, row in self.rows.items():
            self.assertEqual(row["mcp_stdio"] != matrix.NOT_YET, op in calls.ALLOW, op)

    def test_the_team_s_feedback_tools_are_on_stdio_alone_P2163(self):
        for op in calls.STDIO_ONLY:
            self.assertEqual([self.rows[op][column] for column in ("mcp_stdio", "mcp_http", "local_web")], ["works", matrix.NOT_YET, matrix.NOT_YET], op)

    def test_each_operation_has_a_cli_that_works_research_part_too(self):
        for op, row in self.rows.items():
            self.assertTrue(row["cli"].startswith("works"), op)
        self.assertEqual(self.rows["research-part"]["cli"], "works: research.py")

    def test_deploy_is_a_dry_run_over_http_and_on_the_page_and_run_scenario_everywhere(self):
        deploy, scenario = self.rows["deploy"], self.rows["run-scenario"]
        self.assertEqual(deploy["mcp_stdio"], "works")
        for column in ("mcp_http", "local_web"):
            self.assertIn("dry run", deploy[column])
        for column in ("mcp_stdio", "mcp_http", "local_web"):
            self.assertIn("dry run", scenario[column])

    def test_requirements_does_not_take_reply_on_stdio_and_http_but_the_page_does(self):
        row = self.rows["requirements"]
        self.assertIn("reply", row["mcp_stdio"])
        self.assertIn("reply", row["mcp_http"])
        self.assertEqual(row["local_web"], "works")

    def test_an_argument_only_a_screen_presets_is_no_limit(self):
        self.assertEqual(self.rows["show-model"]["mcp_stdio"], "works")

    def test_the_viewer_cell_follows_the_views_of_app_ts(self):
        self.assertTrue(self.rows["show-flow"]["viewer"].startswith("works"))
        self.assertTrue(self.rows["build-board"]["viewer"].startswith("works"))
        self.assertEqual(self.rows["match"]["viewer"], "partly: no view of its own")
        self.assertTrue(set(matrix.views_of()) <= set(CATALOGUE))

    def test_a_command_names_an_operation_by_its_form_and_need_is_not_needs(self):
        texts = {"/spark:a": "run parts.py --needs now", "/spark:b": "run parts.py --need=x", "/spark:c": "parts.py --need-more"}
        self.assertEqual(matrix.naming("parts.py --need", texts), ["/spark:b"])

    def test_grant_operations_have_no_command_cell(self):
        for op in UNDERIVED_COMMANDS:
            self.assertEqual(self.rows[op]["command"], matrix.NOT_DERIVED)

    def test_the_artifact_page_runs_pick_and_not_show_layout(self):
        self.assertEqual(self.rows["pick"]["artifact_page"], "works")
        self.assertEqual(self.rows["show-layout"]["artifact_page"], matrix.NOT_YET)

    def test_a_step_row_sends_a_slash_command_to_command_and_a_script_to_cli(self):
        by_name = {row["operation"]: row for row in self.steps}
        self.assertEqual(by_name["idea"]["command"], "works: /spark:idea")
        self.assertEqual(by_name["idea"]["cli"], matrix.NOT_DERIVED)
        self.assertEqual(by_name["firmware"]["core"], "partly: The import passes on a Mac")
        self.assertEqual(by_name["checks"]["cli"], "works: check_all.py")
        self.assertEqual(by_name["checks"]["command"], matrix.NOT_DERIVED)

    def test_the_csv_has_twelve_columns_details_last_and_no_home_path(self):
        with TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            out = Path(folder) / "interfaces.csv"
            matrix.main(["--csv", str(out)])
            text = out.read_text()
        self.assertEqual(next(csv.reader(io.StringIO(text))),
                         "area operation summary core cli mcp_stdio mcp_http local_web viewer command artifact_page details".split())
        self.assertNotIn(str(Path.home()), text)
        self.assertNotIn(str(ROOT), text)
        self.assertNotIn("SPARK_HOME=/", text)

    def test_a_cell_folds_whitespace_and_replaces_the_home_folder(self):
        row = matrix.tidy([dict.fromkeys(matrix.COLUMNS, "SPARK_HOME=%s/s  b\n%s/x %s/y" % (Path.home(), ROOT, Path.home()))])[0]
        self.assertEqual(row["details"], "b <spark>/x ~/y")


if __name__ == "__main__":
    unittest.main()
