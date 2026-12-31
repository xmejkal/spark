#!/usr/bin/env python3
"""
Does the built board obey physics, or only itself?

    check_physics.py dist/board/circuit.json --rules .spark/rules.json

The check is `spark/checks/physics_check.py`, which says why it exists, and its Operation
`spark/checks/physics_operation.CheckPhysics` (P2064). This CLI hands the arguments to the core, which parses them and prints.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spark.checks.physics_operation import CheckPhysics  # noqa: E402
from platform_base.core.cli import run_cli  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK as EXIT_OK, EXIT_PROBLEMS as EXIT_PROBLEMS, EXIT_COULD_NOT_RUN as EXIT_COULD_NOT_RUN  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402


def main(argv=None, outside=None):
    """Check the circuit and print the text, or with --json the document. `outside` is the OutsideWorld a test gives.
    Returns the exit code."""
    return run_cli(HelpText("check_physics.py"), CheckPhysics(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
