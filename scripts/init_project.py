#!/usr/bin/env python3
"""
Everything a project needs before any check can run, among it spark's section of the project's `.gitignore` (P1150).

    init_project.py                        # here
    init_project.py --project ../thing --board firebeetle2-esp32s3
    init_project.py --project . --answers answers.json   # the brief's answers, in the person's words

The run is the Operation `spark/build/project_init.InitProject` (op `init-project`, P1419), and this CLI hands the
arguments to the core, which parses them and prints. The library is `spark/build/project_setup.py` (P705).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spark.build.project_init import InitProject  # noqa: E402
from platform_base.core.cli import run_cli  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK, EXIT_COULD_NOT_RUN, EXIT_PROBLEMS as EXIT_NOTHING_TO_DO  # noqa: E402,F401
from platform_base.core.outside import build_bare_outside_world  # noqa: E402

#: The CLI's own text in `--help`, after the Operation's details: its exit codes.
EPILOG = """Exit codes: 0 set up, or a dry run with something to write. 1 nothing to do: every file is there, and none of --board,
--answers and --goal was given. 2 refused: two built designs, or a stale build (the requirements or a part record changed); the rails stay empty. The name
waits on a reply (--ask-name, needs_reply), or a crash."""


def main(argv=None):
    """Set the project up and print the text, or with --json the envelope. Returns the exit code."""
    return run_cli(HelpText("init_project.py", epilog=EPILOG), InitProject(), argv, outside_builder=build_bare_outside_world)


if __name__ == "__main__":
    sys.exit(main())
