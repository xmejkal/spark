#!/usr/bin/env python3
"""
Does the fab package order the parts the schematic actually specifies?

    check_bom.py board-gerbers.zip
    check_bom.py board-gerbers.zip --circuit dist/board/circuit.json

The check is `spark/checks/order_check.py`, which says why it exists, and its Operation `spark/checks/bom_operation.CheckBom`
(P2064). This CLI hands the arguments to the core, which parses them and prints.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spark.checks.bom_operation import CheckBom  # noqa: E402
from platform_base.core.cli import run_cli  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK as EXIT_OK, EXIT_PROBLEMS as EXIT_PROBLEMS, EXIT_COULD_NOT_RUN as EXIT_COULD_NOT_RUN  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402


def main(argv=None, outside=None):
    """Check the fab package and print the text, or with --json the envelope. `outside` is the OutsideWorld a test gives.
    Returns the exit code."""
    return run_cli(HelpText("check_bom.py"), CheckBom(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
