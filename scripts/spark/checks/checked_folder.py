"""
The folder `--project` names and the project the build reads for it (P319), moved out of check.py (P1325) to keep
that module inside its line budget. No behaviour changed.
"""

from dataclasses import dataclass
from pathlib import Path

from spark.records import board_records, records_codes
from spark.design import design_codes, loader
from spark.checks import check_codes
from platform_base.core.result import Refusal

#: Each input is read in one of two roots (P319): the FOLDER `--project` names, where the build and the requirements
#: are, or the PROJECT the build reads, where the records are.
FOLDER, PROJECT = "folder", "project"
#: The inputs that only the folder itself gives (P117): the project's rules alone check nothing.
OWN_INPUTS = ("circuit", "package")


@dataclass(frozen=True)
class CheckedFolder:
    """
    Value: the folder `--project` names and the project the build reads for it (P319): one job, to say where each input is
    read. A board folder with no `.spark/` builds with its parent's records, so its checks read the parent's too.
    """
    folder: Path
    project: Path

    @classmethod
    def at(cls, folder):
        """The folder and its project, found the way `loader.project_for` finds a requirements file's."""
        folder = Path(folder)
        if not folder.is_dir():
            # a folder that is not there walked up to a project nobody named
            raise loader.DesignError("no directory at %s — `--project` names a project directory", folder,
                                     code=design_codes.NO_PROJECT_FOLDER)
        project = board_records.project_or_library(folder.resolve())
        return cls(folder, folder if project == folder.resolve() else project)  # the folder as given, when it is one

    @classmethod
    def named(cls, project):
        """Value: (the CheckedFolder of `--project`, None), (None, None) when none is named, or (None, the Refusal that
        says why the folder cannot be read)."""
        try:
            return (cls.at(project) if project else None), None
        except loader.DesignError as broken:
            return None, Refusal(str(broken), check_codes.PROJECT_UNUSABLE)

    def boards(self):
        """
        The ids of the folder's boards (P1325), as a list: each `*requirements.json` of the folder names one in its `board`
        (a folder can hold several, the car and its remote, as `matched_design_in` reads them), and a file that names none
        takes the project's board (D35, P988). The build of the folder reads the folder's own file (loader.py:466), so a
        sub-folder's board wins over its project's. Empty when no file and no project names a board. A requirements file
        that cannot be read, or the build refuses (signals, parts), or whose `board` is no text, is a DesignError with its
        own sentence, and a board choice of the project that cannot be read a BoardError (P117, the PO 2026-12-14).
        """
        try:
            marked = board_records.project_board_id(self.project)
        except board_records.BoardError as broken:
            if broken.code == records_codes.RECORD_FILE_BROKEN:
                raise
            marked = None  # no file names a board: a normal state
        boards = []
        for requirements in sorted(self.folder.glob(board_records.REQUIREMENTS_GLOB)):
            named = loader.read(requirements).get("board")
            if named is not None and not isinstance(named, str):
                raise loader.DesignError("%s holds %r where one board id belongs", requirements, named,
                                         code=records_codes.RECORD_FILE_BROKEN)
            boards.append(named or marked)
        return list(dict.fromkeys(board for board in boards or [marked] if board))

    def board_refusal(self):
        """None, or the Refusal of a board file of the folder or its project that cannot be read, with the file's own
        sentence and code (P117: the PO, 2026-12-14, "Refuse, exit 2": never an ok from every board instead)."""
        try:
            self.boards()
        except (loader.DesignError, board_records.BoardError) as broken:
            return Refusal(str(broken), broken.code)
        return None

    def empty_refusal(self, found, given):
        """None, or the Refusal (project_unusable) of a folder that gives the checks nothing (P117): no input flag
        `given`, no circuit or fab package `found` in it (an ambiguous one is found too: its check says so), no chosen
        board and no requirements file. A board choice that cannot be read counts: vendor-truth names it (P1325)."""
        if given or any(found.get(name) for name in OWN_INPUTS) or any(board_records.marked_board(self.folder)):
            return None
        if any(self.folder.glob(board_records.REQUIREMENTS_GLOB)):
            return None
        return Refusal("nothing to check in %s: no build, fab package, requirements file or chosen board in it, and no input "
                       "given with its own flag" % self.folder.resolve(), check_codes.PROJECT_UNUSABLE)

    def root(self, where):
        """The root a `CONVENTIONS` entry is read in."""
        return self.project if where == PROJECT else self.folder

    def elsewhere(self):
        """Whether the records come from a project other than the folder itself."""
        return self.project != self.folder
