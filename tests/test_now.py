"""P1749: tools/now.py prints the Prague time, to paste into a message (R12.2 "Stamp, never type")."""

import contextlib
import datetime as dt
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, fakes
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from fakes import FakeClock, pin_time_zone  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import now  # noqa: E402

WINTER = dt.datetime(2026, 12, 8, 8, 14, 3, 500000, tzinfo=dt.timezone.utc)
SUMMER = dt.datetime(2026, 7, 1, 8, 0, 0, tzinfo=dt.timezone.utc)


class TheNowStampTest(unittest.TestCase):
    def setUp(self):
        pin_time_zone(self, "UTC")  # the machine is not in Prague, the stamp still is

    def test_the_stamp_is_the_clock_s_time_in_the_prague_zone_to_the_second_with_the_zone(self):
        self.assertEqual(now.stamp_now(FakeClock(WINTER)), "2026-12-08T09:14:03+01:00")

    def test_a_summer_stamp_carries_the_prague_summer_offset(self):
        self.assertEqual(now.stamp_now(FakeClock(SUMMER)), "2026-07-01T10:00:00+02:00")

    def test_main_prints_the_one_stamp_and_exits_0(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(now.main([], clock=FakeClock(WINTER)), 0)
        self.assertEqual(out.getvalue(), "2026-12-08T09:14:03+01:00\n")


if __name__ == "__main__":
    unittest.main()
