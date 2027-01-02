"""P1900 #2723: the list to get, the picks whose part you own none of (`to_get.picks`), and its rows and line (`to_get.rows`, `to_get.line`)."""
# story: story-shopping-list

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.design import needs, to_get  # noqa: E402


class TheListToGetTest(unittest.TestCase):
    def setUp(self):
        self.home, self.project = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / "plant-alarm"
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.home / "catalog").mkdir()
        (self.home / "drawer").mkdir()
        for part, name in (("x-gas", "A gas sensor"), ("x-soil", "A soil probe")):
            (self.home / "catalog" / (part + ".json")).write_text(json.dumps({"schema": 1, "id": part, "name": name, "kind": "sensor"}))
        (self.home / "drawer" / "probe.json").write_text(json.dumps({"schema": 1, "label": "probe", "count": 2, "is": {"part": "x-soil"}}))
        (self.home / "drawer" / "gas.json").write_text(json.dumps({"schema": 1, "label": "gas", "count": 0, "is": {"part": "x-gas"}}))
        (self.project / ".spark").mkdir(parents=True)
        (self.project / ".spark" / "needs.json").write_text(json.dumps({"schema": 1, "needs": [
            {"id": "soil", "does": "sense", "what": "soil", "pick": [{"part": "x-soil"}, {"part": "x-gas"}]},
            {"id": "air", "does": "sense", "what": "gas", "pick": [{"part": "x-gas"}]}]}))

    def test_picks_gives_a_pick_at_0_and_leaves_an_owned_pick_out(self):
        plan = needs.PickPlan(self.project)
        self.assertEqual(to_get.picks(plan.current, plan.entries), [("soil", {"part": "x-gas"}), ("air", {"part": "x-gas"})])

    def test_line_names_each_part_once_by_its_name(self):
        self.assertEqual(to_get.line(to_get.rows(needs.PickPlan(self.project))), "To get: A gas sensor. On the needs screen, open the need and press “I have this part now” when you have it.")

    def test_line_is_empty_when_every_pick_is_owned(self):
        (self.home / "drawer" / "gas.json").write_text(json.dumps({"schema": 1, "label": "gas", "count": 1, "is": {"part": "x-gas"}}))
        self.assertEqual(to_get.line(to_get.rows(needs.PickPlan(self.project))), "")


if __name__ == "__main__":
    unittest.main()
