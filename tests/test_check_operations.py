"""
P2064 #2927 PR 1: the four checks that ran alone, `check-bom`, `check-footprints`, `check-physics` and `check-vendor-pins`, are
Operations on the core, and each script only hands its arguments to `run_cli`. Their text, their exit codes and their `--json`
documents are held by the tests of each check (test_check_bom.py, test_check_footprints.py, test_check_physics.py,
test_check_vendor_pins.py) and by the golden net. This file holds what is new: the shared Findings, the answer's keys, the
envelope that check-bom has now, and what a frontend is told of each Operation.

    SPARK_HOME=<scratch> python3 -m unittest tests.test_check_operations
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_bom  # noqa: E402
import check_footprints  # noqa: E402
import check_physics  # noqa: E402
import check_vendor_pins  # noqa: E402
from golden_checks import fab_package  # noqa: E402
from spark import operation_catalogue  # noqa: E402
from spark.checks.bom_operation import CheckBom  # noqa: E402
from spark.checks.footprints_operation import CheckFootprints  # noqa: E402
from spark.checks.physics_operation import CheckPhysics  # noqa: E402
from spark.checks.vendor_pins_operation import CheckVendorPins  # noqa: E402
from spark.checks.lone_check import found_in  # noqa: E402
from spark.core.operation import READS, RUNS, WRITES  # noqa: E402

SHIPPED_BOARD = str(ROOT / "boards" / "firebeetle2-esp32s3.json")


class TheLoneChecksAreOperationsTest(unittest.TestCase):
    def _files(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "circuit.json").write_text("[]")
        (folder / "rules.json").write_text("{}")
        (folder / "fab.zip").write_bytes(fab_package("C1,100n,100n,cap0603,C14663"))
        return folder

    def test_each_is_in_the_catalogue_by_its_op_and_its_data_keys_are_the_keys_of_a_real_answer(self):
        folder = self._files()
        circuit, rules = str(folder / "circuit.json"), str(folder / "rules.json")
        answers = {CheckBom: dict(package=str(folder / "fab.zip")), CheckFootprints: dict(circuit=circuit),
                   CheckPhysics: dict(circuit=circuit, rules=rules), CheckVendorPins: dict(boards=[SHIPPED_BOARD], offline=True)}
        for operation, values in answers.items():
            with self.subTest(op=operation.name):
                self.assertIs(operation_catalogue.CATALOGUE[operation.name], operation)
                self.assertEqual(operation_catalogue.AREA_OF[operation.name], "checks")
                self.assertEqual(sorted(operation().run(outside=None, **values).data), sorted(operation.data_keys))

    def test_a_refusal_is_one_could_not_run_finding_with_its_code_whatever_the_check(self):
        folder = self._files()
        missing = str(folder / "gone")
        for operation, values, code in ((CheckBom(), dict(package=missing), "no_package"), (CheckFootprints(), dict(circuit=missing), "no_circuit"),
                                        (CheckPhysics(), dict(circuit=missing), "no_circuit"),
                                        (CheckVendorPins(), dict(boards=[missing], offline=True), "board_file_missing")):
            with self.subTest(op=operation.name):
                result = operation.run(outside=None, **values)
                self.assertEqual(([found.code for found in result.findings], result.status()), ([code], "could-not-run"))

    def test_only_a_problem_and_a_check_that_could_not_look_are_findings(self):
        rows = [dict(rule="r%d" % number, subject="J%d" % number, detail="d", fix=None, severity=severity)
                for number, severity in enumerate(("problem", "could-not-run", "advisory", "needs-measurement", "not-examined"))]
        self.assertEqual([(found.severity, found.subject, found.code, found.sentence) for found in found_in(rows)],
                         [("problems", "J0", "check_found_problems", "[r0] d"), ("could-not-run", "J1", "check_could_not_look", "[r1] d")])

    def test_check_bom_prints_the_envelope_with_json_and_its_problems_are_its_findings(self):
        folder = self._files()
        (folder / "fab.zip").write_bytes(fab_package("C1,100n,100n,cap0603,", "C2,1u,1u,cap0603,"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_bom.main([str(folder / "fab.zip"), "--json"])
        said = json.loads(out.getvalue())
        self.assertEqual((code, said["op"], said["status"], said["data"]), (1, "check-bom", "problems", {"checked": 2}))
        self.assertEqual([item["code"] for item in said["problems"]], ["check_found_problems"] * 2)

    def test_a_crash_under_json_is_exit_2_and_the_renderer_does_not_raise_whatever_the_check(self):
        for script, operation in ((check_bom, CheckBom), (check_footprints, CheckFootprints), (check_physics, CheckPhysics),
                                  (check_vendor_pins, CheckVendorPins)):
            with self.subTest(op=operation.name), mock.patch.object(operation, "run", side_effect=ZeroDivisionError), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(script.main(["some-file", "--json"]), 2)
                self.assertIn("ZeroDivisionError", err.getvalue(), "the crash's traceback is on stderr")

    def test_a_frontend_is_told_what_each_reaches(self):
        self.assertEqual(CheckVendorPins().effects_of({"offline": True}), (READS,))
        self.assertEqual(CheckVendorPins().effects_of({"offline": False}), (READS, RUNS, WRITES))
        self.assertEqual([op for op in operation_catalogue.NETWORK if op.startswith("check-")], [], "the check that runs gh is named off the core in agents.md, as before")


if __name__ == "__main__":
    unittest.main()
