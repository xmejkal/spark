"""
Why init cannot set a project up, or says a note on its boards: the refusals of `init_project.py` main, each a Refusal
with its code (build_codes, P701), and the boards a person can choose from.
"""

import os

from spark.build import build_codes
from platform_base.core.result import Refusal
from spark.design import footprint_emitter
from spark.records import board_records, records_codes, tool_finder


def boards_offered(project):
    """
    The boards to choose from, as both "Available:" lines say them: those that build first, then each that stops at the
    footprint stage, said as such (C-7, F12) — offered, never hidden, since such a board is still a choice for pin-map work.
    """
    offered = board_records.available(project)
    stops = {board_id: footprint_emitter.footprint_stop(board_id, project) for board_id in offered}
    said = [", ".join(board_id for board_id in offered if not stops[board_id])]
    said += ["%s %s" % (board_id, stops[board_id]) for board_id in offered if stops[board_id]]
    return "; ".join(part for part in said if part) or "none"


# --- MVP --- main's refusals, each a Refusal with its code (build_codes, P701)
#: What init says when every file it writes is there already.
NOTHING_TO_DO = Refusal("\nnothing to do — everything already exists. --force merges what is derived into rules.json and "
                        "keeps your answers.", build_codes.NOTHING_TO_DO)


def why_project_refused(project, new=False):
    """Value: why `project` cannot be set up, said before anything is written: no folder, a tools file that cannot be read,
    or a selection that cannot be opened (P1099). A Refusal, or None when it can. With `new`, a folder that is missing is
    no reason when the folder it goes in is there (#3189)."""
    if new and not os.path.lexists(project) and project.parent.is_dir():
        return None
    if not project.is_dir():
        return Refusal("no directory at %s" % project, build_codes.NO_PROJECT_FOLDER)
    try:
        tool_finder.merged(project)
    except tool_finder.ToolError as broken:
        return Refusal("init_project.py: %s" % broken, build_codes.TOOLS_FILE_UNREADABLE)
    selection = board_records.selection_file(project)
    try:  # P1099: one that cannot be opened, a folder or a dangling link crashed the listing and the write
        if os.path.lexists(selection):  # F2: exists() is False for a dangling link
            selection.read_bytes()
    except OSError as broken:
        return Refusal("init_project.py: %s cannot be read: %s" % (selection, broken.strerror or broken), records_codes.RECORD_FILE_BROKEN)
    return None


#: What init says when the two files name different boards (P1024): requirements.json's board wins (D35).
BOARD_DIFFERS = ("requirements.json names %s, so %s stays the project's board: the selection in boards/active.json, %s, is "
                 "read only when requirements.json names no board (D35)")


def board_differs(project):
    """[the note] when requirements.json and boards/active.json name different boards (P1024), else []. A requirements.json
    that cannot be read is said too. A selection that cannot be read is not compared."""
    try:
        named = board_records.requirements_board(project)
    except board_records.BoardError as broken:  # the review's R1: a file that cannot be opened is one too (P1099)
        return ["the project's board is not known: %s" % broken]
    try:
        selected = board_records.active_id(project)
    except board_records.BoardError:  # a selection that cannot be read is not compared
        return []
    return [BOARD_DIFFERS % (named, named, selected)] if named and named != selected else []


def why_board_refused(board, project):
    """Value: why `board` cannot be made active, as a Refusal: neither the project nor spark has it. None when one has."""
    if board in board_records.available(project):
        return None
    return Refusal("no board called %r. Available: %s" % (board, boards_offered(project)), build_codes.UNKNOWN_BOARD)
# --- end MVP ---
