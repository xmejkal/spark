#!/usr/bin/env python3
"""
The breadboard sheet: from the board that was built, what to put on a breadboard and how to wire it.

    breadboard.py requirements.json                 print the sheet and write breadboard.md beside the file
    breadboard.py requirements.json --out FILE      write it there instead (refused while another run holds the write lock of that folder)

Example, in a project after `/spark:build` (`check_spine.py requirements.json --keep .` writes the sheet itself):

    python3 "$CLAUDE_PLUGIN_ROOT/scripts/breadboard.py" requirements.json

The sheet is `spark/breadboard/sheet.py`, which says what it writes, and its Operation
`spark/breadboard/sheet_operation.WriteBreadboardSheet` (P2064). This CLI hands the arguments to the core, which parses them, holds the
write lock of the sheet's folder and prints: the sheet on stdout, the rest on stderr.

Exit 0: the sheet was written; 2: it could not be (nothing built, a stale or failed build, a file it cannot write, a point that joins ground to power, or one power rail to another, or another run holds the write lock of that folder; the core calls this refusal write_running).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from spark.breadboard.sheet_operation import WriteBreadboardSheet  # noqa: E402
from platform_base.core.cli import run_cli  # noqa: E402
from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK as EXIT_OK  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402


def main(argv=None, outside=None):
    """Write the sheet and print it. `outside` is the OutsideWorld a test gives. Returns the exit code."""
    return run_cli(HelpText("breadboard.py"), WriteBreadboardSheet(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
