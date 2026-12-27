#!/usr/bin/env python3
"""
A flash image with MicroPython AND the project's files, for a headless simulation (on the core, P1419, #2036).

    flash_image.py --files firmware -o sim/flash-with-firmware.bin    # the build the project's board names
    flash_image.py --micropython sim/micropython-esp32s3.bin --files firmware -o sim/flash-with-firmware.bin
    flash_image.py ... --config '{"THRESHOLD_PCT": 40}'      # also writes /config.json into the image
    flash_image.py ... --json                                # one envelope, docs/guide/agents/json.md

The image is the Operation `spark/firmware/make_flash_image.MakeFlashImage` (op `flash-image`), and this CLI hands the
arguments to the core, which parses them and prints. Its `--help` is the Operation's text and the EPILOG here.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_base.core.cli import run_cli  # noqa: E402

from spark.records.spark_app import HelpText  # noqa: E402
from platform_base.core.outcomes import EXIT_OK, EXIT_COULD_NOT_RUN  # noqa: E402,F401  (the exit names the tests read)
from spark.firmware.make_flash_image import MakeFlashImage  # noqa: E402
from spark.records.tool_finder import build_tool_outside_world  # noqa: E402

#: What `--help` says after the Operation's text: its exit codes.
EPILOG = "Exit codes: 0 the image is written. 2 the image was refused, or the run crashed."


def main(argv=None, outside_builder=None):
    """Make the image and print the text, or with --json the envelope. `outside_builder` is a test's builder of the world
    (None: `build_tool_outside_world`). Returns the exit code."""
    return run_cli(HelpText("flash_image.py", epilog=EPILOG), MakeFlashImage(), argv,
                   outside_builder=outside_builder or build_tool_outside_world)


if __name__ == "__main__":
    sys.exit(main())
