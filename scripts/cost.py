#!/usr/bin/env python3
"""
What one run cost, read from its transcript (P97; docs/2026-10-04-store-design.md §6.7):

    cost.py <transcript.jsonl>      what one run cost — a research agent's, for instance

The library is `spark/sourcing/run_cost.py` (W6-S3a, P720): the steps of a project, their windows, and what each cost. Its Operation
is `spark/sourcing/show_run_cost.ShowRunCost` (P2064). This CLI hands the arguments to the core, which parses them and prints.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from platform_base.core.cli import run_cli  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402
from spark.sourcing.show_run_cost import ShowRunCost  # noqa: E402


def main(argv=None, outside=None):
    """Count the transcript and print the lines, or with --json the envelope. `outside` is the OutsideWorld a test gives. Returns the exit code."""
    return run_cli(HelpText("cost.py"), ShowRunCost(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
