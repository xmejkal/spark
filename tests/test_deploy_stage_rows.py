"""P1692: deploy's `data.stages` lists the stages the run reached, each with its status, in build's row shape."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.bench import board_envelope  # noqa: E402
from spark.bench.deploy_stages import stage_rows  # noqa: E402
from platform_base.core import outcomes  # noqa: E402


def names_and_statuses(rows):
    return [(row["name"], row["status"]) for row in rows]


class StageRowsTest(unittest.TestCase):
    def test_an_ok_dry_run_has_the_plan_stage_alone(self):
        rows = stage_rows({"stage": "plan", "dry_run": True}, outcomes.OK)
        self.assertEqual(names_and_statuses(rows), [("plan", "ok")])
        self.assertTrue(rows[0]["detail"])
        self.assertNotIn("code", rows[0])

    def test_a_refusal_in_plan_marks_the_plan_stage_with_the_run_s_status_and_code(self):
        rows = stage_rows({"stage": "plan", "reason": "no_sim_toml"}, outcomes.COULD_NOT_RUN)
        self.assertEqual(names_and_statuses(rows), [("plan", "could-not-run")])
        self.assertEqual(rows[0]["code"], "no_sim_toml")

    def test_a_stop_at_the_gate_has_three_rows_and_the_earlier_ones_are_ok(self):
        rows = stage_rows({"stage": "gate", "reason": "chip_differs"}, outcomes.PROBLEMS)
        self.assertEqual(names_and_statuses(rows), [("plan", "ok"), ("look", "ok"), ("gate", "problems")])
        self.assertEqual([row.get("code") for row in rows], [None, None, "chip_differs"])

    def test_a_crash_in_the_flash_has_four_rows_the_last_could_not_run(self):
        rows = stage_rows({"stage": "flash"}, outcomes.COULD_NOT_RUN)
        self.assertEqual(names_and_statuses(rows)[-2:], [("gate", "ok"), ("flash", "could-not-run")])
        self.assertEqual(len(rows), 4)

    def test_the_look_is_the_next_step_only_after_a_dry_run_whose_plan_passed(self):
        passed = {"stage": "plan", "dry_run": True, "project": "p", "evidence": {}}
        steps = board_envelope._steps(passed)
        self.assertEqual([(step.op, step.why) for step in steps], [("look", "the dry run checks only the plan, not the board: look at the board for its token next, then run the real deploy in your own terminal")])
        self.assertIn("checks only the plan, not the board", steps[0].why)
        self.assertEqual(board_envelope._steps(dict(passed, reason="no_image")), [])

    def test_deploy_data_carries_the_rows(self):
        reached = {"stage": "plan", "dry_run": True}
        self.assertEqual(board_envelope.deploy_data(reached, outcomes.OK)["stages"], stage_rows(reached, outcomes.OK))


if __name__ == "__main__":
    unittest.main()
