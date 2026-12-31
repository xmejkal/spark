"""
assign-pins as an Operation on the core (P1436 #2057, epic P1422 #2039): which pin each signal goes on, and why. The library
is `loader` (the design) and `pin_assigner` (the pins, and why it spends the scarce ones last); `assign_pins.py` is its CLI.
`--emit-pins` writes the map as a module the firmware imports, which `kept_files` writes from the same code in a build.

    AssignPins().run(requirements=..., board=..., project=..., emit_pins=...)  ->  data: tool, board, unverified, assignments, free
"""

from pathlib import Path

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN
from platform_base.core.replies import TextFileWriter
from platform_base.core.renderers import JsonDocument, JsonEnvelope
from platform_base.core.result import Finding, OperationResult
from spark.design import design_codes, loader
from spark.design.pin_assigner import ImpossibleError, assign
from spark.design.pin_map_writer import pin_module_of_design
from spark.records import board_records
from spark.records import spark_store
from spark.sourcing import part_facts

# --- MVP ---
#: The words of a refusal and of the unverified part of the text, as assign_pins.py said them before it moved.
NOT_LOADED, NOT_PLACED, NOT_WRITTEN = ("could not load the design: %s", "cannot place every signal on this board:\n\n  %s",
                                       "cannot write the pin map:\n\n  %s")
NOT_SAVED = "could not write the pin map to %s: %s"
UNVERIFIED_HEADING, UNVERIFIED_LINE, WHY_LINE = "\n  still unverified about these parts:", "    %s.%s", "      %s"
EMIT_HELP = ("also write the map as a module the firmware imports (P36), with ONBOARD_LED, ONBOARD_BUTTON and ONBOARD_BATTERY_SENSE "
             "for a part on one pin, ONBOARD_<PART>_<LABEL> per label (ONBOARD_BUTTON_S1), ONBOARD_<PART>_<FACT> per fact "
             "(ONBOARD_DISPLAY_WIDTH) and the _ON levels, when the board record names them; each part signal's line says who drives it, from the part's side, when its record says")


def render(board, assignments, leftover):
    lines = ["%s — %d signal(s) placed\n" % (board["name"], len(assignments))]
    width = max((len(a["signal"]) for a in assignments), default=0)
    for entry in assignments:
        note = ("  [%s]" % ", ".join(entry["roles"])) if entry["roles"] else ""
        lines.append("  %s  %-5s GPIO%-3d %s%s"
                     % (entry["signal"].ljust(width), entry["pin"], entry["gpio"],
                        entry["why"], note))

    lines.append("\n  still free:")
    if not leftover:
        lines.append("    nothing — every assignable pin is spent")
    for label, pin in sorted(leftover.items(), key=lambda item: item[1]["gpio"]):
        can = ", ".join(sorted(pin["can"])) or "plain"
        lines.append("    %-5s GPIO%-3d %s" % (label, pin["gpio"], can))
    return "\n".join(lines)


class PinMapDocument(JsonDocument):
    """Renderer: the indented document of the answer's data, and the envelope when a run has none (a refusal), so that
    `--json` always answers in JSON."""

    @staticmethod
    def render(result, tool, op):
        return JsonDocument.render(result, tool, op) if result.data is not None else JsonEnvelope.render(result, tool, op)


def refused(severity, error, template, notes=()):
    """The answer of a refusal: one Finding of `severity` with the error's code and sentence, which is also the text, and
    the `notes` (the library note) as diagnostics, so they are on stderr in text and with --json (P673)."""
    return OperationResult(None, [Finding.of(severity, None, error.code, str(error))], lines=[template % error],
                           diagnostics=list(notes))


class AssignPins(Operation):
    """
    Operation: place each signal of a design on a pin of its board, the scarce pins last, and say why. Its data is the
    `assignments`, the `free` pins and what is `unverified` about the parts. A signal no pin can take, or a signal whose
    name the pin map cannot hold, is a problem, and nothing is placed. A design that cannot be loaded is could-not-run. With `--emit-pins` it writes one file.
    """

    name = "assign-pins"
    serves = ("story-build-the-design",)
    summary = "Work out which pin each signal should go on, and say why."
    arguments = (Argument(("requirements",), "requirements", str, "the requirements file (a board and a list of parts)", required=True, path_token=0),
                 Argument(("--board",), "board", str, "board id (default: the requirements file's board, else boards.py --id's)"),
                 Argument(("--project",), "project", Path, "the project to resolve the board from"),
                 COMMON_ARGUMENTS[JSON_DEST]._replace(help="the pin map as one JSON document; a refusal prints the envelope"),
                 Argument(("--emit-pins",), "emit_pins", Path, EMIT_HELP, metavar="FILE"))
    effects = (READS, WRITES)
    json_renderer = PinMapDocument
    data_keys = ("tool", "board", "unverified", "assignments", "free")
    privacy_for = staticmethod(lambda project: spark_store.privacy_for(board_records.project_here(project)))

    def effects_of(self, values):
        return self.effects if values.get("emit_pins") else (READS,)

    def run(self, *, outside, requirements, board=None, project=None, emit_pins=None):
        try:
            loaded = loader.load(requirements, project, board)
        except loader.DesignError as broken:
            return refused(COULD_NOT_RUN, broken, NOT_LOADED)
        notes = [loader.LIBRARY_NOTE] if not project and loader.is_library(loaded.project) else []
        try:
            pin_map = assign(loaded.board, loaded.signals)
        except ImpossibleError as impossible:
            return refused(impossible.status, impossible, NOT_PLACED, notes)
        try:  # with or without --emit-pins: a name the pin map refuses is a problem (P2129)
            module = pin_module_of_design(loaded, pin_map.assignments, Path(requirements).name)
        except ImpossibleError as impossible:
            return refused(impossible.status, impossible, NOT_WRITTEN if emit_pins else NOT_PLACED, notes)
        if emit_pins:
            try:
                TextFileWriter().write(emit_pins, module)
            except OSError as why:  # the person's file: read-only, a folder, a folder that cannot be made
                sentence = NOT_SAVED % (emit_pins, why.strerror or why)
                return OperationResult(None, [Finding.of(COULD_NOT_RUN, None, design_codes.PIN_MAP_NOT_WRITTEN, sentence)],
                                       lines=[sentence], diagnostics=notes)
        # What the parts do not know about themselves travels with the answer: a map resting on unmeasured numbers must not look complete.
        open_questions = part_facts.unverified(list(dict.fromkeys(part["id"] for part in loaded.parts)), loaded.project)
        lines = [render(loaded.board, pin_map.assignments, pin_map.leftover)]
        if open_questions:
            lines.append(UNVERIFIED_HEADING)
            for question in open_questions:
                lines.append(UNVERIFIED_LINE % (question["part"], question["fact"]))
                lines += [WHY_LINE % question["why_it_matters"]] if question["why_it_matters"] else []
        free = [{"pin": label, **pin} | {"can": sorted(pin["can"])} for label, pin in pin_map.leftover.items()]
        return OperationResult({"tool": "assign_pins", "board": loaded.board["id"], "unverified": open_questions,
                                "assignments": pin_map.assignments, "free": free}, lines=lines,
                               diagnostics=notes)
# --- end MVP ---
