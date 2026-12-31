"""
write-breadboard-sheet as an Operation on the core (P2064): from the board that was built, what to put on a breadboard and how to wire
it. `breadboard.py` is its CLI. The sheet and its drawings are `sheet.write`. The sheet goes to stdout, and the drawings, the list of
changes, what was not kept and what differs go to stderr, one line each. The core holds the write lock of the sheet's folder while the
Operation runs (P1909), whichever place `--out` names, and refuses a second run with the code `write_running`.
"""

from pathlib import Path

from spark.breadboard import planned_layout
from spark.breadboard.sheet import CHANGE_LIST, REFUSALS, SHEET, write
from platform_base.core.operation import READS, WRITES, Argument, Operation
from platform_base.core.renderers import JsonDocument
from platform_base.core.result import Finding, OperationResult

# --- MVP ---
#: The text of `--help`, after the arguments.
DETAILS = """What it writes, each time from scratch (it reads back only the parts you moved in breadboard.json, and
wiring-record.json, which it keeps beside the sheet):
  - the parts: the board, each part with how many, each resistor a part asks for (R1, R2, …, through-hole) and what
    it is for, and whether you have each: yours (your drawer holds it for this project), in your drawer (you own it,
    not held here), to get; blank when the project is not on your list (/spark:init puts it there);
  - the wiring (P202): numbered steps, one connection each, by the board's printed label, each part's real name (its record's short_name, else its name) and pin and leg
    (the board and each part in first, each pin in its own row, then each wire to its point's anchor: a part's pin row,
    else a resistor end's row, else a free row for a board pin's jumper, or a rail for a point with more ends than a row
    holds); a mermaid diagram whose numbered lines are those steps; and the points, one per
    line, as the check list after wiring (spark/breadboard/wiring_steps.py holds the step rule);
  - beside the sheet, breadboard.json (P267): the steps on a Wokwi half breadboard, each jumper in the color of what
    it carries (red for power, black for ground, another color for each signal),
    to paste into a new project on wokwi.com; and breadboard.svg (P268), the same layout as a picture the sheet
    shows, each part as its kept picture, spark's drawing of its family (a circuit's resistor at true
    scale, its bands from its ohms, and a part whose record names its family, such as the 5 mm LED and the 6 mm button, P1467)
    or of its measured features, else a dashed 'no top view' box that names the field to fill. A part, a resistor or a jumper you moved in
    breadboard.json stays where you put it at the next build (P273, P287), if it still fits: a resistor with its
    joined pin in the row it joins, a jumper between the two rows the new layout joins (it keeps its holes and bends,
    not its color). What it cannot keep is named on stderr, with why. The XIAO ESP32-C6 is drawn on a half breadboard. A board with a
    complete record (the FireBeetle) is drawn from the record on 63 columns, as breadboard.svg alone (P412). Rails are not drawn.
    Otherwise the sheet says why, and an old drawing is removed. The code is in check_spine's kept entries and in WriteResult;
  - after a rebuild (P300), "Changes since the sheet spark wrote on <time>" before the steps: one line for each thing to change on
    the bench, so you do not read the whole sheet again. A line says what to put in, take out, move or swap, and names
    a jumper by its two ends and the color the earlier sheet showed. It never names holes: you pick your own free rows.
    The same lines go to stderr as `change: …`. `wiring-record.json` holds what the last sheet said, the sheet the list counts from with the time of the sheet that last changed the list, and which jumpers
    spark drew itself. Spark never names a jumper it drew itself when a new circuit leaves it out. A jumper you moved
    is named when the build cannot keep it. A first build has no such section;
  - before you power it: each part's CONFLICT lines, the pins its record says must not float, and its warnings.

It reads the built circuit (dist/board/circuit.json), the same file every check reads, so the sheet is the board that
was built. A circuit from a failed build, from another requirements file, or from a part or board record that differs from the one it was built with, is refused: build again. A build from before spark kept its records' sha256 cannot be checked: build again.

It holds the write lock of the sheet's folder while it writes (P1909), and is refused while another run holds the write lock
of that folder: wait for the running one to end, then run it again.

Exit 0: the sheet was written; 2: it could not be (nothing built, a stale or failed build, a file it cannot write, a point that joins ground to power, or one power rail to another, or another run holds the write lock of that folder; the core calls this refusal write_running)."""


class WriteBreadboardSheet(Operation):
    """
    Operation: the breadboard sheet of a built design, written beside the requirements file or at `--out`, with the drawings beside it
    (`sheet.write`). Its lines are the sheet, its diagnostics what was written, changed, not kept and not written, each one line. A build
    that is missing, stale or failed, a point that joins ground to power, or a file it cannot write is one could-not-run Finding. It
    writes the sheet's folder, which the core locks.
    """

    name = "write-breadboard-sheet"
    serves = ("story-wire-from-the-sheet",)
    summary = "The breadboard sheet: from the board that was built, what to put on a breadboard and how to wire it."
    details = DETAILS
    arguments = (Argument(("requirements",), "requirements", Path, "the project's requirements.json, after a build with --keep", required=True),
                 Argument(("--out",), "out", str, "where to write the sheet (default: breadboard.md beside the requirements file; refused while another "
                          "run holds the write lock of that folder)", path_token=0))
    effects = (READS, WRITES)
    json_renderer = JsonDocument  # it has no --json: a bad argument under it gets the usage, as before
    data_keys = ("sheet",)
    project_places = ()  # the requirements file is no folder: the sheet's own folder is locked, `written_project`

    def written_project(self, values):
        """The folder the sheet goes to, the one the core locks (P1909): the requirements file's, or `--out`'s."""
        return Path(values["out"]).parent if values["out"] else values["requirements"].resolve().parent

    def run(self, requirements, out=None, *, outside):
        try:
            written = write(requirements, Path(out) if out else requirements.resolve().parent / SHEET)
        except REFUSALS as stopped:  # each has a code (refusal_code)
            answer = planned_layout.refused(stopped)
            fix = "\n  fix: %s" % getattr(stopped, "fix", None) if getattr(stopped, "fix", None) and stopped.fix not in str(stopped) else ""  # a fix: the layout record's (P1237 L3); one the message already holds is not repeated (P1897)
            return OperationResult(None, [Finding.of(answer.status, None, answer.code, str(answer), answer.fix)], diagnostics=["breadboard.py: could not run — %s%s" % (stopped, fix)])
        said = ["wrote %s" % written.sheet]
        said += ["wrote %s — %s" % (path, renderer.PURPOSE_MESSAGE) for path, renderer in written.drawings]
        said += ["change: %s" % CHANGE_LIST.line(change) for change in written.changes]
        said += ["not kept: %s" % named.line for named in written.not_kept]
        said += ["drawing differs: %s" % differs.why for differs in written.differs]
        said += ["%s not written: %s" % (not_written.renderer.FILE_NAME, not_written.why) for not_written in written.not_written]
        return OperationResult({"sheet": str(written.sheet)}, lines=written.sheet.read_text().removesuffix("\n").split("\n"), diagnostics=said)
# --- end MVP ---
