"""P1568: the gate's step times, kept in the store and shown by tools/gate_times.py."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gate_times  # noqa: E402


def line(step, seconds, start="2026-12-05T21:14:03+01:00"):
    return json.dumps({"step": step, "s": seconds, "start": start, "commit": "abc1234", "run": "story"})


class GateTimesTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="gate-times-"))
        self.addCleanup(__import__("shutil").rmtree, self.dir, True)
        self.path = self.dir / "store" / gate_times.FILE

    def test_two_steps_give_two_lines_in_order(self):
        times = gate_times.GateTimes()
        with times.step("archive"):
            pass
        with times.step("suite"):
            pass
        self.assertIsNone(times.append(self.path, "abc1234", "story"))
        written = [json.loads(text) for text in self.path.read_text().splitlines()]
        self.assertEqual([entry["step"] for entry in written], ["archive", "suite"])
        self.assertEqual(sorted(written[0]), ["commit", "run", "s", "start", "step"])
        self.assertEqual((written[0]["commit"], written[0]["run"]), ("abc1234", "story"))

    def test_a_step_that_returns_early_is_still_timed(self):
        times = gate_times.GateTimes()

        def early():
            with times.step("rows"):
                return 1

        early()
        self.assertEqual([name for name, _, _ in times.steps], ["rows"])

    def test_a_path_under_a_file_gives_a_reason_and_raises_nothing(self):
        (self.dir / "file").write_text("x")
        times = gate_times.GateTimes()
        with times.step("suite"):
            pass
        self.assertTrue(times.append(self.dir / "file" / gate_times.FILE, "abc1234", "story"))

    def test_old_lines_stay_and_a_torn_last_line_is_ended(self):
        self.path.parent.mkdir()
        self.path.write_text(line("suite", 1) + "\n" + '{"step": "tor')
        times = gate_times.GateTimes()
        with times.step("size"):
            pass
        times.append(self.path, "abc1234", "quick")
        kept = self.path.read_text().splitlines()
        self.assertEqual(len(kept), 3)
        self.assertEqual(kept[0], line("suite", 1))
        self.assertEqual(json.loads(kept[2])["step"], "size")

    def test_the_report_sorts_by_total_and_the_largest_bar_is_30_wide(self):
        self.path.parent.mkdir()
        self.path.write_text("\n".join([line("board", 20), line("suite", 300), line("board", 22), line("suite", 100), line("gate", 450)]) + "\n")
        rows = gate_times.table(gate_times.read(self.path)[0])
        self.assertEqual([row[0] for row in rows], ["gate", "suite", "board"])
        self.assertEqual(dict((row[0], (row[1], row[2])) for row in rows)["suite"], (2, 400.0))  # a total is a sum, not a max
        self.assertEqual(len(rows[0][5]), 30)
        self.assertEqual(len(rows[1][5]), round(30 * 400 / 450))
        self.assertIn("suite", "\n".join(gate_times.report(self.path)))

    def test_a_broken_line_is_counted_and_not_dropped_in_silence(self):
        self.path.parent.mkdir()
        self.path.write_text(line("suite", 5) + "\nnot json\n" + '{"step": "x"}\n')
        self.assertEqual(gate_times.read(self.path)[1], 2)
        self.assertEqual(gate_times.report(self.path)[-1], "2 line(s) did not parse and are not counted")

    def test_days_keeps_only_the_recent_lines(self):
        self.path.parent.mkdir()
        self.path.write_text(line("suite", 5, "2020-01-01T10:00:00+01:00") + "\n" + line("board", 3, "2026-12-05T10:00:00+01:00") + "\n")
        now = gate_times.datetime.fromisoformat("2026-12-06T10:00:00+01:00")
        records, broken = gate_times.read(self.path, days=7, now=now)
        self.assertEqual(([r["step"] for r in records], broken), (["board"], 0))

    def test_no_file_says_so_and_exits_0(self):
        said = io.StringIO()
        with mock.patch.dict(os.environ, {"SPARK_HOME": str(self.dir)}), contextlib.redirect_stdout(said):
            self.assertEqual(gate_times.main([]), 0)
        self.assertEqual(said.getvalue().strip(), "no gate times yet in %s" % (self.dir / gate_times.FILE))


if __name__ == "__main__":
    unittest.main()
