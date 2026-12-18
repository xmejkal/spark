"""
P2064 #2927 PR 2: the last six scripts, `breadboard.py`, `compare_design.py`, `cost.py`, `emit_board.py`, `emit_footprint.py` and `tools.py`,
are Operations on the core, and each only hands its arguments to `run_cli`. Their text, exit codes and files are held by the tests of each
script and by the golden nets. This file holds what is new: each Operation is in the catalogue and its data keys are the keys of a real
answer, the stale build is asked once, in compare-design, the core holds the write lock of the sheet's folder wherever `--out` goes,
and the one `--json` that the core does not print keeps its bytes.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_script_operations
"""

import contextlib
import fcntl
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import breadboard  # noqa: E402
import cost  # noqa: E402
import emit_footprint  # noqa: E402
import tools  # noqa: E402
from stale_project import stale_circuit  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from spark.breadboard.sheet_operation import WriteBreadboardSheet  # noqa: E402
from spark.checks.compare_operation import CompareDesign  # noqa: E402
from spark.design.emit_board_operation import EmitBoard  # noqa: E402
from spark.design.emit_footprint_operation import EmitFootprint  # noqa: E402
from spark.records.manage_tools import ManageTools  # noqa: E402
from spark.sourcing.show_run_cost import ShowRunCost  # noqa: E402

BUTTON_LIGHT = ROOT / "tests" / "data" / "breadboard" / "button-light"
TRANSCRIPT = json.dumps({"type": "user", "timestamp": "2026-03-04T10:00:00Z"}) + "\n" + json.dumps(
    {"type": "assistant", "timestamp": "2026-03-04T10:07:00Z", "message": {"id": "m", "content": [], "usage": {"input_tokens": 1, "output_tokens": 2}}}) + "\n"


def run(main, argv):
    """(the exit code, stdout, stderr) of `main(argv)`."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TheSixScriptsAreOperationsTest(unittest.TestCase):
    def test_each_is_in_the_catalogue_by_its_op_and_its_data_keys_are_the_keys_of_a_real_answer(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "t.jsonl").write_text(TRANSCRIPT)
        (folder / "requirements.json").write_text(json.dumps({"board": "firebeetle2-esp32s3", "parts": ["l9110s-module"]}))
        answers = {ShowRunCost: dict(transcript=folder / "t.jsonl"), EmitBoard: dict(requirements=str(folder / "requirements.json"))}
        for operation, values in answers.items():
            with self.subTest(op=operation.name):
                self.assertIs(operation_catalogue.CATALOGUE[operation.name], operation)
                self.assertEqual(sorted(operation().run(outside=None, **values).data), sorted(operation.data_keys))
        self.assertIs(operation_catalogue.CATALOGUE[ManageTools.name], ManageTools)
        picture = ManageTools().run(status=True, outside=None)
        self.assertEqual(sorted(picture.data), sorted(ManageTools.data_keys))
        footprint = EmitFootprint().run("no-such-board", outside=None)
        self.assertEqual(sorted(footprint.data), sorted(EmitFootprint.data_keys))
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(BUTTON_LIGHT, project)
        sheet = WriteBreadboardSheet().run(project / "requirements.json", outside=None)
        self.assertEqual(sheet.data, {"sheet": str((project / "breadboard.md").resolve())})
        self.assertEqual(sorted(sheet.data), sorted(WriteBreadboardSheet.data_keys))
        self.assertIs(operation_catalogue.CATALOGUE[CompareDesign.name], CompareDesign)

    def test_a_transcript_that_is_no_file_is_one_could_not_run_finding_and_a_line_on_stderr(self):
        code, out, err = run(cost.main, [str(Path(tempfile.mkdtemp()) / "gone.jsonl")])
        self.assertEqual((code, out, err.startswith("usage: cost.py <transcript.jsonl>")), (2, "", True))
        folder = Path(tempfile.mkdtemp())
        (folder / "t.jsonl").write_text(TRANSCRIPT)
        code, out, _ = run(cost.main, [str(folder / "t.jsonl"), "--json"])
        self.assertEqual((code, json.loads(out)["data"]["minutes"]), (0, 7))

    def test_a_run_of_tools_with_no_mode_is_refused_with_the_code_of_a_bad_argument(self):
        code, out, err = run(tools.main, [])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("one of --status, --install", err)


class TheStaleBuildIsAskedOnceTest(unittest.TestCase):
    def test_compare_design_refuses_it_with_the_sentence_and_code_of_the_build_and_rules_check_no_longer_does(self):
        from spark.checks import rules_check
        from spark.design import built_circuit
        with stale_circuit() as circuit:
            sentence = built_circuit.build_refusal(circuit)
            data = CompareDesign().run(str(circuit), outside=None).data
            self.assertEqual((data["status"], str(data["reason"]), data["reason"].code), ("could-not-run", str(sentence), sentence.code))
            self.assertNotEqual(str(rules_check.compare(circuit, circuit.parent / "no-rules.json")["reason"]), str(sentence))


class TheCoreHoldsTheSheetsFolderTest(unittest.TestCase):
    def _project(self):
        project = Path(tempfile.mkdtemp()) / "button-light"
        shutil.copytree(BUTTON_LIGHT, project)
        return project

    def test_a_second_run_is_refused_write_running_wherever_out_goes_and_the_lock_is_let_go_after(self):
        project = self._project()
        elsewhere = Path(tempfile.mkdtemp())
        for out, held in ((None, project), (str(elsewhere / "sheet.md"), elsewhere)):
            argv = [str(project / "requirements.json")] + (["--out", out] if out else [])
            descriptor = os.open(held, os.O_RDONLY)
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            try:
                code, stdout, stderr = run(breadboard.main, argv)
            finally:
                os.close(descriptor)
            with self.subTest(out=out):
                self.assertEqual((code, stdout), (2, ""))
                self.assertIn("(write_running)", stderr)
                self.assertFalse(Path(out or project / "breadboard.md").exists())
            self.assertEqual(run(breadboard.main, argv)[0], 0, "the lock of the refused run, and of the one before, is let go")


class TheFootprintsFileTest(unittest.TestCase):
    def test_a_link_at_out_is_written_through_and_stays_a_link(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "real.tsx").write_text("old")
        (folder / "link.tsx").symlink_to(folder / "real.tsx")
        self.assertEqual(run(emit_footprint.main, ["--board", "firebeetle2-esp32s3", "-o", str(folder / "link.tsx")])[0], 0)
        self.assertTrue((folder / "link.tsx").is_symlink())
        self.assertNotEqual((folder / "real.tsx").read_text(), "old")


class TheFootprintsJsonIsTheScriptsOwnTest(unittest.TestCase):
    def test_under_json_a_refusal_is_one_line_of_the_document_on_stdout_and_stderr_stays_empty(self):
        code, out, err = run(emit_footprint.main, ["--board", "no-such-board", "--json"])
        self.assertEqual((code, err, sorted(json.loads(out))), (2, "", ["check", "message", "status"]))
        code, out, err = run(emit_footprint.main, ["--board", "no-such-board"])
        self.assertEqual((code, out, err.startswith("could-not-run: ")), (2, "", True))


if __name__ == "__main__":
    unittest.main()
