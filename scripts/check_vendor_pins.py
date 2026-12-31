#!/usr/bin/env python3
"""
Does the board definition match what the vendor says, or only what somebody typed?

    check_vendor_pins.py boards/firebeetle2-esp32s3.json
    check_vendor_pins.py boards/*.json --offline      # use the cache, never the network

The check is `spark/checks/vendor_pins_check.py`, which says why it exists, and its Operation
`spark/checks/vendor_pins_operation.CheckVendorPins` (P2064). This CLI hands the arguments to the core, which parses them and prints.
Its own word for "ran, and the answer is no" is `mismatch`; the exit code is the shared rule all the same (P42).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spark.checks.vendor_pins_operation import CheckVendorPins  # noqa: E402
from platform_base.core.cli import run_cli  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK as EXIT_OK, EXIT_COULD_NOT_RUN as EXIT_COULD_NOT_RUN, EXIT_PROBLEMS as EXIT_MISMATCH  # noqa: E402, F401
from platform_base.core.outside import build_bare_outside_world  # noqa: E402


def main(argv=None, outside=None):
    """Check the boards and print the text, or with --json the list. `outside` is the OutsideWorld a test gives. Returns the exit code."""
    return run_cli(HelpText("check_vendor_pins.py"), CheckVendorPins(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
