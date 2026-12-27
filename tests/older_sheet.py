"""
The sheets as they lay before the XIAO's plug looked away from the parts and before the rules for short wires. Tests that need those crowded sheets
(a walled wire, wires round the board, a sheet that Wokwi showed) plan them with this patch, in the test's own process. How spark lays them now:
tests/test_breadboard_layout.py, tests/test_short_wires.py and the goldens.
"""

import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard import place_rules, planned_layout  # noqa: E402

PLUG = mock.patch.object(place_rules, "turns_plug_away", lambda part_px, turns: turns)
WAYS = mock.patch.object(planned_layout, "ways", lambda read, ways=planned_layout.ways: ways(read)[:1])


def setUpModule():
    PLUG.start()
    WAYS.start()


def tearDownModule():
    WAYS.stop()
    PLUG.stop()
