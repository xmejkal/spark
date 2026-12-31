#!/usr/bin/env python3
"""
Which pin should each signal go on, and why?

    assign_pins.py requirements.json
    assign_pins.py requirements.json --board firebeetle2-esp32s3 --json

The run is the Operation `spark/design/pin_assignment.AssignPins` (op `assign-pins`, P1436), and this CLI hands the
arguments to the core, which parses them and prints. The pins are `spark/design/pin_assigner.py`, which says why it spends
the scarce pins last, and the map for the firmware is `spark/design/pin_map_writer.py`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_base.core.cli import run_cli  # noqa: E402

from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK, EXIT_COULD_NOT_RUN, EXIT_PROBLEMS as EXIT_IMPOSSIBLE  # noqa: E402,F401  (the exit names the tests read)
from platform_base.core.outside import build_bare_outside_world  # noqa: E402
from spark.design.pin_assignment import AssignPins  # noqa: E402

#: What `--help` says after the Operation's text: its exit codes.
EPILOG = "Exit codes: 0 placed. 1 no pin can take a signal, or a signal's name cannot go in the pin map (nothing is placed). 2 the design could not be loaded, or the run crashed."


def main(argv=None):
    """Place the pins and print the text, or with --json the document. Returns the exit code."""
    return run_cli(HelpText("assign_pins.py", epilog=EPILOG), AssignPins(), argv, outside_builder=build_bare_outside_world)


if __name__ == "__main__":
    sys.exit(main())
