#!/usr/bin/env python3
"""
Compare a written rule against the design that was actually built.

    compare_design.py dist/board/circuit.json

The check is `spark/checks/rules_check.py`, which says why it exists, and its Operation
`spark/checks/compare_operation.CompareDesign` (P2064). This CLI hands the arguments to the core, which parses them and prints.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spark.checks.compare_operation import CompareDesign  # noqa: E402
from platform_base.core.cli import run_cli  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_FOR as EXIT_FOR  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402


def main(argv=None, outside=None):
    """Compare the rules and print the text, or with --json the document. `outside` is the OutsideWorld a test gives. Returns the exit code."""
    return run_cli(HelpText("compare_design.py"), CompareDesign(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
