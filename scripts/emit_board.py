#!/usr/bin/env python3
"""
A pin map and a module list, as a board file you can build.

    emit_board.py requirements.json > board.tsx
    emit_board.py requirements.json --project ~/my-project --board xiao-esp32-c6

The project — its parts, its rules — is the one found up from the requirements file's own
directory unless `--project` says otherwise. Where the command is typed does not matter.

The board file is `spark/design/board_emitter.py`, which says what it is honest about, and its Operation
`spark/design/emit_board_operation.EmitBoard` (P2064). This CLI hands the arguments to the core, which parses them and prints the
file on stdout and the notes on stderr, as the build does in process (P706).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_base.core.cli import run_cli  # noqa: E402

from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK as EXIT_OK, EXIT_COULD_NOT_RUN as EXIT_COULD_NOT_RUN  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402
from spark.design.emit_board_operation import EmitBoard  # noqa: E402


def main(argv=None, outside=None):
    """Emit the board file and print it. `outside` is the OutsideWorld a test gives. Returns the exit code."""
    return run_cli(HelpText("emit_board.py"), EmitBoard(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
