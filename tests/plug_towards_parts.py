"""
The XIAO as it lay before its plug looked away from the parts. Tests that need that crowded sheet (its walled wire, its wires round the board, a sheet
that Wokwi showed) plan it with this patch, in the test's own process. How spark lays it now: tests/test_breadboard_layout.py and the goldens.
"""

import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard import place_rules  # noqa: E402

PATCH = mock.patch.object(place_rules, "turns_plug_away", lambda part_px, turns: turns)


def setUpModule():
    PATCH.start()


def tearDownModule():
    PATCH.stop()
