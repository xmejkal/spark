#!/usr/bin/env python3
"""
Turn a board definition into the footprint module its generated design imports.

    emit_footprint.py --board firebeetle2-esp32s3 -o FireBeetle2Esp32S3.tsx
    emit_footprint.py --board firebeetle2-esp32s3            # to stdout

The footprint is `spark/design/footprint_emitter.py`, which says why it sizes the hole from the pin and what it refuses
to guess, and its Operation `spark/design/emit_footprint_operation.EmitFootprint` (P2064). This CLI hands the arguments to the core, which parses them and prints.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_base.core.cli import run_cli  # noqa: E402

from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK as EXIT_OK, EXIT_PROBLEMS as EXIT_PROBLEMS, EXIT_COULD_NOT_RUN as EXIT_COULD_NOT_RUN  # noqa: E402
from platform_base.core.outside import build_bare_outside_world  # noqa: E402
from spark.design.emit_footprint_operation import EmitFootprint  # noqa: E402


def main(argv=None, outside=None):
    """Emit the footprint and print it, or write it to --out. `outside` is the OutsideWorld a test gives. Returns the exit code."""
    return run_cli(HelpText("emit_footprint.py"), EmitFootprint(), argv, outside_builder=build_bare_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
