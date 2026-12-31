"""
emit-board as an Operation on the core (P2064): a pin map and a module list, as a board file you can build. `emit_board.py` is its
CLI. The board file is `board_emitter`, which says what it is honest about: this Operation hands the file to stdout and its notes to
stderr, as the build does in process (P706).
"""

from platform_base.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN
from platform_base.core.result import Finding, OperationResult
from spark.design import loader
from spark.design.board_emitter import BoardEmitter, RefusedInputError

# --- MVP ---
EXIT_CODES = ("Exit codes: 0 written. 1 problems: the pins cannot be placed, or a signal's name cannot go in the pin map (the same as assign_pins.py). "
              "2 could not run: the input was refused or could not be read.")


class EmitBoard(Operation):
    """
    Operation: the board file of a requirements file (`BoardEmitter`): its lines are the file, its diagnostics the library note and the
    design's notes, each one line on stderr, and its data the file. A refused input is one Finding of its own status and code, and a file
    that cannot be emitted one could-not-run Finding. It reads files only.
    """

    name = "emit-board"
    serves = ("story-build-the-design",)
    summary = "Turn a module list and a pin map into a board file."
    details = (EXIT_CODES + " The project, with its parts and its rules, is the one found up from the requirements file's own directory unless "
               "`--project` says otherwise: where the command is typed does not matter.")
    arguments = (Argument(("requirements",), "requirements", str, "the requirements file: the board and the modules", path_token=0, required=True),
                 Argument(("--project",), "project", str, "the project folder, its parts and its rules (default: found up from the requirements file)", path_token=0),
                 Argument(("--board",), "board", str, "the board's id, when the requirements name none"),
                 Argument(("--assume-missing-sizes",), "assume_missing_sizes", bool, "lay out around a guessed size for any part whose outline nobody "
                          "recorded, saying so in the generated file"),
                 COMMON_ARGUMENTS["json"])
    effects = (READS,)
    project_places = ()  # the project is found from the requirements file unless the call names it
    data_keys = ("board_file",)

    def run(self, requirements, project=None, board=None, assume_missing_sizes=False, *, outside):
        emitter = BoardEmitter(assume_missing_sizes)
        try:
            inputs = emitter.read(requirements, project, board)
        except RefusedInputError as refused:
            return OperationResult(None, [Finding.of(refused.status, None, refused.code, str(refused))], diagnostics=[str(refused)])
        # Said only when the library was fallen into, not asked for: `check_spine` passes `--project` to build the reference design
        # from it on purpose, and it reads every line here as a note about the design.
        said = [loader.LIBRARY_NOTE] if not project and loader.is_library(inputs.design.project) else []
        text, refusal = emitter.emit(inputs)
        if refusal:
            return OperationResult(None, [Finding.of(COULD_NOT_RUN, None, refusal.code, str(refusal))], diagnostics=said + [str(refusal)])
        return OperationResult({"board_file": text}, lines=text.removesuffix("\n").split("\n"), diagnostics=said + emitter.notes(inputs))
# --- end MVP ---
