#!/usr/bin/env python3
"""
Which board this project is built around — resolved in one place, and checked against a contract.

    python3 scripts/boards.py --path        the project's board's definition file
    python3 scripts/boards.py --id          the project's board's id
    python3 scripts/boards.py --list        every board available to switch to (--json: one envelope, op list-boards)
    python3 scripts/boards.py --paths       their file paths, for tools that take a list
    python3 scripts/boards.py --get chip    one field, by dotted path
    python3 scripts/boards.py --validate    check every board file against the contract
    python3 scripts/boards.py --validate --for-fab
                                            also require what the PCB needs, not just the firmware

The command `/spark:init`, `/spark:build` and the review skill call. The library is `spark/records/board_records.py`
(P718). `--list` is design's `list-boards` Operation on `run_cli` (P707), imported only when asked, because it loads the
parts library and the fabrication data, which `--id`, `--path` and `--get` do not need.

The project's board is the board requirements.json names, else the board boards/active.json names (D35, P988).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from platform_base.core.outcomes import EXIT_OK, EXIT_PROBLEMS as EXIT_INVALID  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from spark.records import board_records  # noqa: E402
from spark.records import board_rules  # noqa: E402
from spark.records.board_records import (BoardError, _read_json, project_board_id, available, definition_path,  # noqa: E402
                                         get, project_or_library, project_root, resolve, validate)


def _validate_all(project: Path, for_fab: bool) -> int:
    """Check every board file, not just the project's, and say what is wrong with each."""
    failed = False
    # P989 review: a folder where no file names a board marks none, and every file is still checked. P988, P1098: a broken
    # requirements.json or selection is said once.
    active, note = board_records.marked_board(project)
    if note:
        print("  " + board_records.NOT_MARKED % note)
    for board_id, (where, path) in board_records.records(project).items():  # P989: the layer the records give
        try:
            board = _read_json(path, "board definition")
        except BoardError as broken:
            print(f"  {board_id}: {broken}")
            failed = True
            continue
        problems = validate(board, path, for_fab=for_fab) + board_records.simulation_problems(board, path)
        marker = "active" if board_id == active else "     "
        if problems:
            print(f"  {marker}  {board_id} ({where}): {len(problems)} problem(s)")
            for problem in problems:
                print(f"           - {problem}")
            failed = True
        else:
            print(f"  {marker}  {board_id} ({where}): ok")
        unchecked = board_rules.adc2_role_unchecked(board)  # P809: said, and fails nothing
        if unchecked:
            print(f"           - ADC2 role {outcomes.NOT_CHECKED_MESSAGE % unchecked}")
    return EXIT_INVALID if failed else EXIT_OK


#: The words for the project's board in the help (D35, P988).
PROJECT_BOARD = "requirements.json's board, else boards/active.json's"
#: The flag that picks the Operation on the core. argparse takes a prefix of it too (`--li`), so the pick does (P707).
LIST_FLAG = "--list"
#: The CLI's own text in `boards.py --list --help`, after ListBoards' details (P855, P937): its --json.
LIST_EPILOG = """--json prints one envelope (docs/guide/agents/json.md): data.boards rows with id, layer (library, shelf or project), active
and stops_why (the sentence that names the missing fields, or null)."""


def main(argv=None, outside=None) -> int:
    """The exit code. `outside` is the OutsideWorld a test gives `--list` (a run builds the bare one)."""
    import argparse
    argv = sys.argv[1:] if argv is None else list(argv)
    if any(len(item) > len("--") and LIST_FLAG.startswith(item) for item in argv):
        from platform_base.core.cli import run_cli
        from spark.records.spark_app import HelpText
        from platform_base.core.outside import build_bare_outside_world
        from spark.design.list_boards import ListBoards
        return run_cli(HelpText("boards.py", epilog=LIST_EPILOG, tool="boards"), ListBoards(), argv,
                       outside_builder=build_bare_outside_world, outside=outside)
    parser = argparse.ArgumentParser(
        prog="boards.py", description="Resolve and check the project's board definitions.")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--path", action="store_true", help="the project's board's definition file (%s)" % PROJECT_BOARD)
    what.add_argument("--id", action="store_true", help="the project's board's id (%s)" % PROJECT_BOARD)
    what.add_argument(LIST_FLAG, action="store_true", help="every board available to switch to (--json: one envelope)")
    what.add_argument("--paths", action="store_true",
                      help="every board definition file, for tools that take a list")
    what.add_argument("--validate", action="store_true",
                      help="check every board file, and what its simulation needs (a stand-in must cite its kept Wokwi definition); a check it could not make is said under the board")
    what.add_argument("--get", metavar="KEY.PATH",
                      help="one field from the project's board, e.g. chip or physical.width_mm")
    what.add_argument("--resolve", action="store_true",
                      help="write the project's board, validated, to .spark/board.json")
    parser.add_argument("--for-fab", action="store_true",
                        help="with --validate, also require what the PCB needs")
    parser.add_argument("--project", help="the project to act on (default: found upwards)")
    args = parser.parse_args(argv)

    try:
        # Reading modes may fall back to the plugin's library; the one writing mode may not.
        project = (Path(args.project).resolve() if args.project
                   else project_root() if args.resolve else project_or_library())
        if args.path:
            print(definition_path(project))
        elif args.resolve:
            print(resolve(project))
        elif args.id:
            print(project_board_id(project))
        elif args.paths:
            # Deliberately not `boards/*.json`: that glob also matches active.json, which is a
            # selection rather than a board. Everything that needs the list should ask here.
            print(" ".join(str(definition_path(project, b)) for b in available(project)))
        elif args.get:
            print(get(project, args.get))
        else:
            return _validate_all(project, for_fab=args.for_fab)
    except BoardError as broken:
        print(f"boards.py: {broken}", file=sys.stderr)
        return EXIT_INVALID
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
