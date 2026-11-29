"""
The read of a finished build (P1380): `spark.design.built_circuit` reads the circuit a build kept and the design it was
built from, and refuses a build that is missing, stale, failed or unreadable, with a design code that holds a fix.

    python3 -m unittest tests.test_built_circuit
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import breadboard_codes  # noqa: E402
from spark.breadboard import sheet  # noqa: E402
from spark.core.codes import Code  # noqa: E402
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
        for word in ("not_built", "built_from_other_requirements", "build_failed", "build_unreadable"):
            with self.subTest(word):
                self.assertIn(word, design_codes.CODES)
                self.assertNotIn(word, breadboard_codes.CODES)


class TheReadTest(unittest.TestCase):
    def test_the_read_gives_the_design_its_circuit_and_its_resistors(self):
        read = built_circuit.read_built(a_copy() / "requirements.json")
        self.assertEqual(dict(read.resistors), {"LedRed5mmSeriesA": ("R1", "330Ω", "in series with LedRed5mm A")})
        self.assertIsInstance(read.design.board, dict)
        self.assertIsInstance(read.circuit, list)
