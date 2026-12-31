"""
check-vendor-pins as an Operation on the core (P2064): does the board definition match what the vendor says, or only what
somebody typed? `check_vendor_pins.py` is its CLI. The check is `vendor_pins_check`, which says why it exists. Its answer holds
one entry per board, and its `--json` is that list, indented, as the script always printed it. A live run runs the GitHub CLI
`gh`, as a program of its own, and writes the header it fetched into the project's cache.
"""

import json
from pathlib import Path

from spark.checks import check_codes
from spark.checks.lone_check import refused
from spark.checks.vendor_pins_check import ARDUINO_ESP32_REPO, check_board, notes, wrote_note
from platform_base.core.operation import COMMON_ARGUMENTS, READS, RUNS, WRITES, Argument, Operation
from platform_base.core.outcomes import PROBLEMS
from platform_base.core.renderers import JsonDocument
from platform_base.core.result import Finding, OperationResult

# --- MVP ---
#: The text of `--help`, after the one sentence.
DETAILS = ("Without --offline it fetches the header with the GitHub CLI gh and keeps it in .spark/cache/ of the project that "
           "owns the board file (the nearest folder up from it holding boards/active.json or .spark/), and "
           "a line that kept a header ends with the file it wrote. "
           "A board spark ships is owned by spark, so a live run refreshes spark's own copy: check those "
           "with --offline unless asked to refresh them. "
           "A live run on a board file no project owns is refused before anything is fetched. "
           "A label that is its own GPIO number, as on a board whose silkscreen prints GPIO numbers, is held "
           "to that number and named in a note. The vendor's header can name D<N> as another GPIO. Then the "
           "check cannot tell the two apart, and it ends could-not-run.")


class BoardList(JsonDocument):
    """Renderer: the boards' answers as the indented list the script printed."""

    @staticmethod
    def render(result, tool, op):
        return "" if result.data is None else json.dumps(result.data["boards"], indent=2)  # a crash has no data: nothing is printed, as JsonDocument


class CheckVendorPins(Operation):
    """
    Operation: each board definition against the vendor's own pin header (`vendor_pins_check.check_board`). Its data is
    `boards`, one answer per board, its lines the text. A mismatch is a problem, and a board the check could not look at is
    could-not-run, with its own code. A live run writes the header into the project's cache; `--offline` only reads.
    """

    name = "check-vendor-pins"
    serves = ("story-check-the-design",)
    summary = "Compare a board definition against the vendor's own pin header: the Arduino core's pins_arduino.h for the variant its vendor.arduino_variant names."
    details = DETAILS
    arguments = (Argument(("boards",), "boards", str, "board definition files", nargs="+", path_token=0, required=True),  # shortcut: only the first board is marked a path, a list of paths waits for a path_token that takes all, when a frontend serves this
                 Argument(("--offline",), "offline", bool, "never fetch: read the header a live run kept, the project's first, then spark's own; could-not-run if neither has it"),
                 Argument(("--repo",), "repo", str, "the GitHub repository holding the variant headers (default: %s)" % ARDUINO_ESP32_REPO, ARDUINO_ESP32_REPO),
                 COMMON_ARGUMENTS["json"]._replace(help="a JSON list, one entry per board, for a caller that is not a person; a live run "
                                                   "that kept a header adds wrote, the path of that file; by_number lists the labels held to "
                                                   "their own GPIO number"))
    effects = (READS, RUNS, WRITES)
    project_places = ()  # it takes no project folder: the board files are its own arguments
    data_keys = ("boards",)
    json_renderer = BoardList

    def effects_of(self, values):
        """`--offline` only reads."""
        return (READS,) if values.get("offline") else self.effects

    def run(self, boards, offline=False, repo=ARDUINO_ESP32_REPO, *, outside):
        results = [check_board(Path(board), offline, repo) for board in boards]
        lines = []
        for result in results:
            if result["status"] == "could-not-run":
                lines.append("  %-24s could not run: %s%s" % (result["board"], result["reason"], wrote_note(result)))
                continue
            lines.append("  %-24s %s  (%d pins against %s%s)" % (result["board"], "ok" if result["status"] == "ok" else "MISMATCH",
                                                                 result["compared"], result["source"], wrote_note(result)))
            lines += ["      - %s" % problem for problem in result.get("problems", [])]
            lines += ["      note: " + note for note in notes(result)]
        found = [Finding.of(PROBLEMS, one["board"], check_codes.CHECK_FOUND_PROBLEMS, "%d problem(s)" % len(one["problems"]))
                 if one["status"] == "mismatch" else refused(one["reason"], one["board"])
                 for one in results if one["status"] in ("mismatch", "could-not-run")]
        return OperationResult({"boards": results}, found, lines=lines)
# --- end MVP ---
