"""
The read of a finished build (P1380): `spark.design.built_circuit` reads the circuit a build kept and the design it was
built from, and refuses a build that is missing, stale, failed or unreadable, with a design code that holds a fix.

    python3 -m unittest tests.test_built_circuit
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import breadboard_codes  # noqa: E402
from spark.breadboard import sheet  # noqa: E402
from platform_base.core.codes import Code  # noqa: E402
from platform_base.core.result import Refusal  # noqa: E402
from spark.design import built_circuit  # noqa: E402
from spark.design import design_codes  # noqa: E402

FIXTURE = ROOT / "tests" / "data" / "breadboard" / "button-light"


def a_copy():
    """The fixture project in a folder of its own."""
    project = Path(tempfile.mkdtemp()) / "button-light"
    shutil.copytree(FIXTURE, project)
    return project


class TheOldNamesTest(unittest.TestCase):
    def test_the_old_names_are_the_same_objects(self):
        self.assertIs(sheet.NotBuiltError, built_circuit.NotBuiltError)
        for module in (sheet, built_circuit):
            with self.subTest(module=module.__name__):
                self.assertEqual(module.CIRCUIT, Path("dist/board/circuit.json"))
                self.assertEqual(module.BUILT_FROM, Path("dist/board/built-from.json"))
                self.assertEqual(module.BOARD_COMPONENT, "Mcu")


class TheRefusalsOfTheReadTest(unittest.TestCase):
    def refusal(self, project):
        with self.assertRaises(built_circuit.NotBuiltError) as said:
            built_circuit.read_built(project / "requirements.json")
        return said.exception.code

    def test_each_refusal_of_the_read_names_a_design_code_with_a_fix(self):
        board = Path("dist") / "board"
        changes = {
            "not_built": lambda project: (project / board / "circuit.json").unlink(),
            "built_from_other_requirements": lambda project: (project / "requirements.json").write_text(
                json.dumps({"board": "firebeetle2-esp32s3", "parts": ["tactile-button"]})),
            "build_failed": lambda project: (project / board / "circuit.json").write_text(
                json.dumps([{"type": "source_trace_not_connected_error"}])),
            "build_unreadable": lambda project: (project / board / "circuit.json").write_text("{"),
        }
        for word, change in changes.items():
            with self.subTest(word):
                project = a_copy()
                change(project)
                code = self.refusal(project)
                self.assertEqual(code, word)
                self.assertIsInstance(code, Code)
                self.assertTrue(code.fix.strip())

    def test_each_code_of_a_build_not_read_is_the_design_s(self):
        for word in ("not_built", "built_from_other_requirements", "built_from_other_records", "built_from_unknown_records",
                     "build_failed", "build_unreadable"):
            with self.subTest(word):
                self.assertIn(word, design_codes.CODES)
                self.assertNotIn(word, breadboard_codes.CODES)


AGAIN = "build again in the project folder: `check_spine.py requirements.json --keep .`"


class TheRecordsTest(unittest.TestCase):
    """P2111: a part or board record that differs from the one the build read refuses the build, and names the record."""

    def setUp(self):
        self.home = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})  # an empty store: no `store:` layer
        self.home.start()
        self.addCleanup(self.home.stop)

    def built(self):
        """The button-and-LED project, built as `check_spine --keep` records it: it reads as a finished build."""
        project = Path(tempfile.mkdtemp()) / "xiao"
        shutil.copytree(FIXTURE.parent / "button-light-xiao", project)
        sheet.record_built_from(project / "requirements.json", project / "dist" / "board" / "built-from.json")
        built_circuit.read_built(project / "requirements.json")  # passes before the edit, so a refusal comes from the edit
        return project

    def refusal(self, project):
        with self.assertRaises(built_circuit.NotBuiltError) as said:
            built_circuit.read_built(project / "requirements.json")
        return said.exception

    def copy_of(self, project, record, rail="logic"):
        """A project copy of a part record (or the copy again, edited): its first power rail is `rail`."""
        file = project / "parts" / (record + ".json")
        file.parent.mkdir(exist_ok=True)
        data = json.loads((file if file.is_file() else ROOT / "parts" / (record + ".json")).read_text())
        data["power"][0]["rail"] = rail
        file.write_text(json.dumps(data, indent=1) + "\n")

    def test_a_project_copy_edited_after_the_build_is_refused_and_named(self):
        project = self.built()
        self.copy_of(project, "tactile-button", "ground")  # a copy that already won when the build ran
        sheet.record_built_from(project / "requirements.json", project / "dist" / "board" / "built-from.json")
        built_circuit.read_built(project / "requirements.json")
        self.copy_of(project, "tactile-button")  # edited after it
        refused = self.refusal(project)
        self.assertEqual(refused.code, "built_from_other_records")
        self.assertEqual(str(refused), "the part record tactile-button (the project copy parts/tactile-button.json) differs from the "
                         "one dist/board/circuit.json was built with: " + AGAIN)

    def test_a_project_copy_that_wins_after_the_build_is_refused_and_named(self):
        project = self.built()
        self.copy_of(project, "tactile-button")
        self.assertEqual(str(self.refusal(project)), "the part record tactile-button (the project copy parts/tactile-button.json) "
                         "differs from the one dist/board/circuit.json was built with: " + AGAIN)

    def test_a_board_record_edited_after_the_build_is_refused(self):
        project = self.built()
        board = project / "boards" / "xiao-esp32-c6-fresh.json"
        board.write_text(board.read_text().rstrip() + "\n\n")
        refused = self.refusal(project)
        self.assertEqual(refused.code, "built_from_other_records")
        self.assertIn("the board record xiao-esp32-c6-fresh (the project copy boards/xiao-esp32-c6-fresh.json) differs", str(refused))

    def test_two_records_that_differ_are_named_in_one_sentence(self):
        project = self.built()
        (project / "parts").mkdir()  # a copy of the same bytes now wins over spark's record: only its name differs
        shutil.copy(ROOT / "parts" / "tactile-button.json", project / "parts")
        board = project / "boards" / "xiao-esp32-c6-fresh.json"
        board.write_text(board.read_text().rstrip() + "\n\n")  # a record edited in place
        self.assertEqual(str(self.refusal(project)),
                         "the board record xiao-esp32-c6-fresh (the project copy boards/xiao-esp32-c6-fresh.json) and the part record "
                         "tactile-button (the project copy parts/tactile-button.json) differ from the ones dist/board/circuit.json "
                         "was built with: " + AGAIN)

    def test_two_records_of_one_kind_are_named_in_the_plural(self):
        project = self.built()
        self.copy_of(project, "tactile-button")
        self.copy_of(project, "led-red-5mm")
        self.assertEqual(str(self.refusal(project)),
                         "the part records led-red-5mm (the project copy parts/led-red-5mm.json) and tactile-button (the project copy "
                         "parts/tactile-button.json) differ from the ones dist/board/circuit.json was built with: " + AGAIN)

    def test_a_board_record_of_the_shelf_that_wins_after_the_build_is_a_board_record(self):
        project = self.built()
        board = project / "boards" / "xiao-esp32-c6-fresh.json"
        shelf = Path(os.environ["SPARK_HOME"]) / "shelf" / "boards"
        shelf.mkdir(parents=True)
        (shelf / board.name).write_text(board.read_text())
        board.unlink()
        sheet.record_built_from(project / "requirements.json", project / "dist" / "board" / "built-from.json")  # built with the shelf's record
        built_circuit.read_built(project / "requirements.json")
        (shelf / board.name).write_text((shelf / board.name).read_text() + "\n")
        self.assertIn("the board record xiao-esp32-c6-fresh (the shelf's record shelf/boards/xiao-esp32-c6-fresh.json) differs",
                      str(self.refusal(project)))

    def test_a_record_that_the_shelf_holds_is_named_by_its_layer(self):
        project = self.built()
        shelf = Path(os.environ["SPARK_HOME"]) / "shelf"
        shelf.mkdir()
        (shelf / "tactile-button.json").write_text((ROOT / "parts" / "tactile-button.json").read_text() + "\n")
        self.assertIn("(the shelf's record shelf/tactile-button.json)", str(self.refusal(project)))

    def test_a_build_that_kept_no_record_hashes_cannot_be_checked(self):
        project = self.built()
        kept = json.loads((project / "dist" / "board" / "built-from.json").read_text())
        del kept["records_sha256"]
        (project / "dist" / "board" / "built-from.json").write_text(json.dumps(kept))
        refused = self.refusal(project)
        self.assertEqual(refused.code, "built_from_unknown_records")
        self.assertEqual(str(refused), "dist/board/circuit.json was built before spark kept record fingerprints: build again in the "
                         "project folder to check it: `check_spine.py requirements.json --keep .`")

    def test_record_hashes_that_cannot_be_read_are_said_so_never_built_before(self):
        project = self.built()
        kept = json.loads((project / "dist" / "board" / "built-from.json").read_text())
        kept["records_sha256"] = list(kept["records_sha256"])  # a hand-damaged file: the key is there, its value is no table
        (project / "dist" / "board" / "built-from.json").write_text(json.dumps(kept))
        refused = self.refusal(project)
        self.assertEqual(refused.code, "built_from_unknown_records")
        self.assertIn("has record fingerprints in built-from.json that cannot be read: build again", str(refused))
        self.assertNotIn("built before", str(refused))

    def test_a_record_that_the_sheet_reader_cannot_read_is_could_not_check_never_none(self):
        from spark.breadboard import sheet_reading
        project = self.built()
        board = project / "boards" / "xiao-esp32-c6-fresh.json"
        board.chmod(0)  # a record file that cannot be read
        self.addCleanup(board.chmod, 0o644)
        code, sentence = sheet_reading.why_records_differ(project)
        self.assertEqual(code, "built_from_unknown_records")
        self.assertIn("breadboard.md could not be checked against its part and board records: ", sentence)
        self.assertIn("Permission denied", sentence)


class TheBuildRefusalTest(unittest.TestCase):
    """P2120: `build_refusal` turns read_built's refusal of a circuit path into the core's Refusal, or gives None."""

    def setUp(self):
        self.home = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})
        self.home.start()
        self.addCleanup(self.home.stop)
        self.records = TheRecordsTest()
        self.project = self.records.built()
        self.circuit = self.project / "dist" / "board" / "circuit.json"

    def test_a_fresh_build_gives_none(self):
        self.assertIsNone(built_circuit.build_refusal(self.circuit))

    def test_edited_requirements_give_read_built_s_sentence_and_code(self):
        requirements = self.project / "requirements.json"
        data = json.loads(requirements.read_text())
        data["parts"] = data["parts"][:-1]
        requirements.write_text(json.dumps(data))
        refused = built_circuit.build_refusal(self.circuit)
        with self.assertRaises(built_circuit.NotBuiltError) as said:
            built_circuit.read_built(requirements)
        self.assertEqual((str(refused), refused.code), (str(said.exception), "built_from_other_requirements"))
        self.assertIsInstance(refused, Refusal)

    def test_a_project_copy_edited_after_the_build_gives_other_records(self):
        self.records.copy_of(self.project, "tactile-button")
        self.assertEqual(built_circuit.build_refusal(self.circuit).code, "built_from_other_records")

    def test_no_built_from_gives_not_built(self):
        (self.project / "dist" / "board" / "built-from.json").unlink()
        self.assertEqual(built_circuit.build_refusal(self.circuit).code, "not_built")

    def test_a_circuit_with_no_requirements_is_read_as_given(self):
        board = Path(tempfile.mkdtemp()) / "dist" / "board"
        board.mkdir(parents=True)
        shutil.copy(self.circuit, board / "circuit.json")
        self.assertIsNone(built_circuit.build_refusal(board / "circuit.json"))

    def test_a_damaged_circuit_is_refused_as_unreadable_and_never_stops_its_reader(self):
        for broken in ('[{"type": 5}]', '[{"type": "source_component", "ftype": "simple_chip"}]', "[" * 100000 + "]" * 100000):
            with self.subTest(circuit=broken[:40]):
                self.circuit.write_text(broken)
                self.assertEqual(built_circuit.build_refusal(self.circuit).code, "build_unreadable")

    def test_a_missing_circuit_gives_none(self):
        self.circuit.unlink()
        self.assertIsNone(built_circuit.build_refusal(self.circuit))

    def test_a_build_that_records_no_requirements_of_its_own_is_read_as_given(self):
        (self.project / "dist" / "board" / "built-from.json").unlink()  # a reference design's build writes none
        record = self.project / ".spark" / "build.json"
        record.parent.mkdir(exist_ok=True)
        record.write_text(json.dumps({"schema": 1, "status": "ok", "requirements": "requirements.json"}))
        self.assertEqual(built_circuit.build_refusal(self.circuit).code, "not_built")  # a project's own build is refused
        record.write_text(json.dumps({"schema": 1, "status": "ok", "requirements": None}))
        self.assertIsNone(built_circuit.build_refusal(self.circuit))

    def test_requirements_that_are_not_json_give_the_loader_s_code(self):
        (self.project / "requirements.json").write_text("{")
        refused = built_circuit.build_refusal(self.circuit)
        self.assertEqual(refused.code, "requirements_unreadable")


class TheReadTest(unittest.TestCase):
    def test_the_read_gives_the_design_its_circuit_and_its_resistors(self):
        read = built_circuit.read_built(a_copy() / "requirements.json")
        self.assertEqual(dict(read.resistors), {"LedRed5mmSeriesA": ("R1", "330Ω", "in series with LedRed5mm A")})
        self.assertIsInstance(read.design.board, dict)
        self.assertIsInstance(read.circuit, list)
