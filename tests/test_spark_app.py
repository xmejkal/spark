"""#92 and #96: what spark tells the platform's copies about itself (`spark.records.spark_app`). The rule that a table names a
script is platform-base's (`renderers.ScriptTable`, tested there). These tests hold spark's data: its table and its root."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import parts  # noqa: E402
from platform_base.core import spark_version  # noqa: E402
from spark.records.record_kind import Answer  # noqa: E402
from spark.records.spark_app import PARTS_OPS, TABLE, HelpText  # noqa: E402
from spark.records.spark_app import ROOT as APP_ROOT  # noqa: E402


class TheScriptTableTest(unittest.TestCase):
    def test_each_script_in_the_table_is_a_file_of_the_scripts_folder(self):
        self.assertEqual(TABLE.folder, ROOT / "scripts")
        for op, script in TABLE.scripts.items():
            with self.subTest(op=op):
                self.assertTrue((TABLE.folder / script).is_file(), script)

    def test_each_op_with_a_verb_has_its_script_and_its_verb_is_written_after_it(self):
        self.assertEqual(sorted(set(TABLE.verbs) - set(TABLE.scripts)), [])
        self.assertEqual((TABLE.script_of("edit-layout"), TABLE.verb_of("edit-layout")), ("layout.py", ["edit"]))
        self.assertEqual(TABLE.verb_of("show-layout"), [])

    def test_parts_py_runs_each_op_it_lists_and_an_op_with_no_entry_runs_its_own_script(self):
        self.assertEqual(list(PARTS_OPS), [op for op in parts.OPERATIONS if op != "describe"])
        self.assertEqual({TABLE.script_of(op) for op in PARTS_OPS}, {"parts.py"})
        self.assertEqual((TABLE.script_of("look"), TABLE.script_of("run-scenario"), TABLE.script_of("list-feedback")),
                         ("look.py", "run_scenario.py", "feedback.py"))

    def test_the_next_line_of_a_parts_answer_names_the_script_and_its_verb(self):
        step = {"op": "edit-layout", "argv": ["--project", "."], "why": "move it"}
        self.assertEqual(Answer(next=[step]).text_lines(), ["  next: layout.py edit --project . — move it"])

    def test_the_help_text_every_script_builds_carries_the_table(self):
        self.assertIs(HelpText("x.py").table, TABLE)
        self.assertEqual(HelpText("x.py", tool="t").tool, "t")

    def test_the_root_is_the_folder_of_the_plugin_json(self):
        self.assertEqual(spark_version.version(APP_ROOT), json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"])


if __name__ == "__main__":
    unittest.main()
