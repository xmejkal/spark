#!/usr/bin/env python3
"""
Check a project's firmware for free: import it on this machine, run the project's own tests and compare the pin names with firmware/pins.py (P59, #7; P1208, #1757).

    check_firmware.py [--project PROJECT] [--json]

Example, in a project after `/spark:build` and the firmware are written:

    python3 "$CLAUDE_PLUGIN_ROOT/scripts/check_firmware.py"

The check is the Operation `spark/firmware/firmware_check.CheckFirmware` (op `check-firmware`), which says what it checks, and
this CLI hands the arguments to the core, which parses them and prints. Its `--help` is the Operation's text and the EPILOG
here. It needs no sim/, no board and no token. It writes one file, `.spark/check-firmware.json`, the check record that
`flow.py show` and the page read (P1209). No gate reads it, so it blocks no deploy. When the project has a page.html, it
writes that page again (`PageFollowUp`, as `deploy.py`).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_base.core.cli import run_cli  # noqa: E402

from spark.records.spark_app import HelpText  # noqa: E402
from spark.firmware.firmware_check import CheckFirmware  # noqa: E402
from spark.flow.now_follow_up import PageFollowUp  # noqa: E402
from spark.records.tool_finder import build_tool_outside_world  # noqa: E402

#: The CLI's own text in `--help`, after the Operation's details: its exit codes.
EPILOG = """Exit codes: 0 every module imported, every test passed and every pin name is in the pin map, or the project has no tests/;
1 a module did not import, there is nothing to import, a test failed or raised, or a firmware file uses a pin name that
firmware/pins.py lacks; 2 there is no firmware/ folder, the tests gave no count or ran no test (an empty tests/, or every test
skipped), or a firmware file or the pin map does not parse."""


def main(argv=None, outside=None, operation=None):
    """Check the firmware, for free, and print the text, or with --json the envelope. `outside` is the OutsideWorld a test gives,
    `operation` the CheckFirmware a test gives with its own timeouts. Returns the exit code."""
    return run_cli(HelpText("check_firmware.py", epilog=EPILOG, follow_up=PageFollowUp()), operation or CheckFirmware(), argv,
                   outside_builder=build_tool_outside_world, outside=outside)


if __name__ == "__main__":
    sys.exit(main())
