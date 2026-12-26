#!/usr/bin/env python3
"""
The tools spark depends on: what is here, what is missing, and the choices. This is what /spark:setup runs:

    tools.py --status [--project DIR]                  the picture: [ok  ] [????] [off ] [!   ]
    tools.py --install NAME... [--project DIR]         install the named tools, their needs first
    tools.py --on NAME | --off NAME                    turn an integration on (and install it) or off
    tools.py --use ROLE=TOOL | --pin NAME=VERSION      point a job at another tool; pin a version

A choice is written to the person's file, or to the project's with --project (--personal overrides). The library is
`spark/records/tool_finder.py` (P719): one merged list of the tools, `find`, `plan` and `install`; `spark/records/setup_report.py`
(P1326): the picture and what it would install (`status`, `to_install`); and
`spark/records/tool_choices.py` (P783): the choice's file, a tool turned on or off, a tool of the person's own written. Its Operation is
`spark/records/manage_tools.ManageTools` (P2064). This CLI hands the arguments to the core, which parses them and prints.
(Not to be confused with the repository's `tools/` folder, which holds the developers' own tools.)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_base.core.cli import run_cli  # noqa: E402

from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK as EXIT_OK, EXIT_COULD_NOT_RUN as EXIT_COULD_NOT_RUN  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402
from spark.records.manage_tools import ManageTools  # noqa: E402


def main(argv=None, run=None, outside=None):
    """Run the mode asked for and print its lines. `run` is how an install command runs (a test gives a fake: default, as given,
    failing loudly), `outside` the OutsideWorld a test gives. Returns the exit code."""
    return run_cli(HelpText("tools.py"), ManageTools(run), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
