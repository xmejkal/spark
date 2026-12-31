"""
The tool finder: the tools spark depends on, found from one merged list (P82, docs/2026-10-03-tools-design.md).

One list says what each tool is for, how to find it, how to install it and which contract it meets: spark's defaults in
data/tools.json, the person's in ~/.local/share/spark/tools.json, the project's in .spark/tools.json, merged entry by
entry and field by field, the project winning. Every script asks `find`; nothing else names a tool. A Python tool is
found in the running Python, else in the Python that its `exe` on the PATH runs (`tool_python`, P1264).

The finding, the checking and the installing are the platform's (`platform_base.programs`, a copy: docs/guide/platform-copy.md).
This module binds them to spark: its words (`/spark:setup`), its codes, its paths, and what only spark knows, which is the
board's MicroPython build and the flash offset of an entry. Each function below keeps its old name and calls the platform's
`ProgramInstaller`, built when it is called, so what a test replaces here (`PERSONAL`, `DEFAULTS`, `DOWNLOADS`, `PLUGIN`, `platform_key`,
`flash_offset_problem`) is what it reads.

A missing tool is a `ToolMissingError` whose sentence says what installs it. Only `install` installs, for /spark:setup
once the person has said yes, and never with `sudo`. The choices a person makes are in `tool_choices`, the picture
/spark:setup shows is in `setup_report` (P1326), and the CLI `scripts/tools.py` is what /spark:setup runs (P719).
`ToolFinder(project).find` is the Adapter an area's builder (`build_tool_outside_world`, P1078) hands an Operation as
`OutsideWorld.find_tool` (P725); the logic stays in `find`.
"""

import importlib.util  # noqa: F401  (a test replaces `tool_finder.importlib.util.find_spec`)
import json
import os  # noqa: F401  (a test replaces `tool_finder.os.environ`)
import shutil  # noqa: F401  (a test replaces `tool_finder.shutil.which`)
import subprocess  # noqa: F401  (a test reads `tool_finder.subprocess`)
from pathlib import Path

from platform_base.core.outside import build_outside_world
from platform_base.programs import program_codes, program_install, program_list
from platform_base.programs.program_errors import ProgramError, ProgramMissingError
from spark.records import board_records, records_codes, store, tool_python, versions  # noqa: F401  (a test reads `tool_finder.versions`)

#: What spark says of a tool whose `--version` said nothing; check_spine writes it, and both modules read it.
UNKNOWN_VERSION = program_list.UNKNOWN_VERSION

PLUGIN = board_records.PLUGIN_ROOT
DEFAULTS = PLUGIN / "data" / "tools.json"
#: The person's tools list and downloads, in their store. Read once, when the process starts — which for a
#: command is the moment it is asked — and a module constant, so a test can point them elsewhere.
PERSONAL = store.place("tools")
DOWNLOADS = store.place("downloads")
PROJECT_FILE = Path(".spark") / "tools.json"
#: Keys of a tools file that are not tools.
RESERVED = program_list.RESERVED
#: The fields a project's own tools list cannot set, ignored there: a token's variable is spark's or the person's (P1784).
PERSON_ONLY_FIELDS = program_list.PERSON_ONLY_FIELDS
#: The install managers tried in order, each with the program that has to be there for it to apply.
#: apt comes last and its lines carry sudo, so they are shown to the person and never run.
MANAGERS = program_list.MANAGERS
#: What each kind of entry must say for spark to find or run it.
KIND_NEEDS = program_list.KIND_NEEDS
#: What a person needs before a manager's line can run, said when none is here.
FIRST = program_list.FIRST

Tool = program_list.Program
ToolError = ProgramError
ToolMissingError = ProgramMissingError
platform_key = program_list.platform_key
command_for = program_list.command_for
run_checked = program_install.run_checked


def programs(**given):
    """The platform's list over spark's own words, codes and files, built when asked: a test that replaces `PERSONAL`, `DEFAULTS`, `DOWNLOADS`,
    `PLUGIN`, `platform_key` or `flash_offset_problem` is read. `given` is `role_entry`, which `setup_report` gives, or `holders`."""
    mine = {"file_refused": records_codes.FILE_REFUSED, "list_broken": records_codes.TOOLS_LIST_BROKEN, "entry_broken": records_codes.TOOL_ENTRY_BROKEN,
            "unknown": records_codes.UNKNOWN_TOOL, "contract_not_met": records_codes.CONTRACT_NOT_MET, "off": records_codes.TOOL_OFF,
            "needs_loop": records_codes.NEEDS_LOOP, "missing": records_codes.TOOL_MISSING, "too_old": records_codes.TOOL_TOO_OLD,
            "no_build": records_codes.NO_BUILD_FOR_PLATFORM, "install_failed": records_codes.INSTALL_FAILED, "pin_refused": records_codes.PIN_REFUSED}
    keywords = {"holders": tool_python.TOOL_PYTHONS, "entry_check": lambda entry: flash_offset_problem(entry),
                "platform_key": lambda: platform_key(), "locked_for": lambda where: store.locked_for(where), **given}
    return program_install.ProgramInstaller(program_list.AppPrograms("spark", "/spark:setup", "/spark:init", DEFAULTS, PERSONAL, PROJECT_FILE,
                                                                     DOWNLOADS, PLUGIN, codes=program_codes.ProgramCodes(**mine), **keywords))


class ToolFinder:
    """Adapter: `find(name)` gives the `Tool` for a role or a tool's name in `project`, or raises `ToolError` (P725)."""

    def __init__(self, project=None):
        self.project = project

    def find(self, name):
        return find(name, self.project)


def build_tool_outside_world(project, effects, reporter, values=None, **slots):
    """The OutsideWorld of an Operation on `project` (P1078): `find_tool` is `ToolFinder(project).find` (the project here when None), `slots` go to `build_outside_world`."""
    return build_outside_world(effects, reporter, find_tool=ToolFinder(board_records.project_here(project)).find, **slots)


def _read(path):
    """A tools file as a dict; {} when there is none. A ToolError when it cannot be read (P1041) or is no tools file."""
    return programs()._read(path)


def merged(project=None, personal=None):
    """The three layers as one list: tools merged field by field, roles key by key, the project winning but PERSON_ONLY_FIELDS."""
    return programs().merged(project, personal)


def install_line(entry):
    """The one command that installs this tool here, with its version filled in — or None."""
    return programs().install_line(entry)


def install_hint(entry):
    """The line to tell a person: the one that runs here, else the first one listed with what it needs first."""
    return programs().install_hint(entry)


def fetch_of(entry):
    """(file, url, sha256, executable) of what spark downloads for this tool here, or None when it downloads nothing."""
    return programs().fetch_of(entry)


def _file_here(path, refused=None):
    """Whether `path` is a regular file; a refusal is a ToolError, or goes in the list `refused` when one is given."""
    return programs()._file_here(path, refused)


def locate(entry, project, refused=None):
    """The command that runs this tool, by its kind — or None when it is not here."""
    return programs().locate(entry, project, refused)


def installed_versions(entry, command):
    """{field: version} of an npm or a pinned Python tool as installed here; None for a version nobody can read."""
    return programs().installed_versions(entry, command)


def _npm_versions(entry, command):
    """{field: version} of an npm tool's packages as installed beside the command found ({} when not from node_modules)."""
    return programs()._npm_versions(entry, command)


def pin_differences(entry, command):
    """[(field, installed, pinned)] for each package whose installed version is not the one the list pins."""
    return programs().pin_differences(entry, command)


def version_note(name, reported, field="version", project=None, personal=None):
    """'' when the reported version is the one the list states for this field, else the one line to print."""
    return programs().version_note(name, reported, field, project, personal)


def setter_of(tool_name, field, project=None, personal=None):
    """The tools file whose value of this field wins, or None when no file sets it."""
    return programs().setter_of(tool_name, field, project, personal)


def off_sentence(tool_name, project=None, personal=None):
    """Why a tool is off and how to turn it on in the file that turned it off — a project's file wins over the person's."""
    return programs().off_sentence(tool_name, project, personal)


def find(name, project=None, personal=None, _seen=()):
    """A role or a tool's name -> the Tool to run, or a ToolError saying why not and what to do."""
    return programs().find(name, project, personal, _seen)


def plan(names, project=None, personal=None):
    """What installing these names would do, in order, needs first: [{name, argv, problem, fetch, here, from_project}]. Nothing runs here."""
    return programs().plan(names, project, personal)


def install(names, project=None, personal=None, run=None):
    """Install each named tool that is not here (or not at its pin), its needs first; return the commands run. Never sudo."""
    return programs().install(names, project, personal, run)


def settle_download(file, url, sha256, executable=False):
    """`<file>.part` becomes `<file>` only when its checksum is the one the entry states; otherwise it is deleted and named."""
    return programs().settle_download(file, url, sha256, executable)


def choose(field_path, value, where):
    """Write one field (`["sigrok", "on"]` → true) into a tools file, keeping the rest: whole, and under the store's lock when it is the store's (P1817)."""
    return programs().choose(field_path, value, where)


def pin(target, value, project, where):
    """Write a pin: `NAME` or `NAME.FIELD`. A version below the entry's `oldest_version`, or one with no digits, is refused. -> (name, field, file)."""
    return programs().pin(target, value, project, where)


def use(role, tool_name, project=None, personal=None):
    """Point a role at another tool — refused before anything is written if the tool does not meet the role's contract."""
    return programs().use(role, tool_name, project, personal)


def entry_problem(entry):
    """None for an entry spark can find and install from; else what it lacks, as the end of a sentence."""
    return programs().entry_problem(entry)


#: What a MicroPython build must meet to be an interpreter (a role's contract in data/tools.json): the entry that meets it and holds the board's build is the one (P229).
BUILD_CONTRACT = "micropython-esp32-bin"


def board_build(project):
    """
    The MicroPython build the project's board names (its record's `micropython_port`), or None when the project names
    no board. A named board whose record cannot give its build is a ToolError, never the default build.
    """
    requirements = Path(project) / "requirements.json"
    if not requirements.is_file():
        return None
    try:  # its own read (P1024): no board in requirements.json gets the firmware-image default (scripts.md), never the selection's
        board = json.loads(requirements.read_text()).get("board")
    except (OSError, ValueError, AttributeError) as cannot:
        raise ToolError("%s cannot be read, so its board's MicroPython build is not known: %s",
                        requirements, cannot, code=records_codes.TOOL_MISSING)
    if not board:
        return None
    try:
        return board_records.get(Path(project), "micropython_port", board)
    except board_records.BoardError as cannot:
        first, *rest = str(cannot).split("\n")  # the problem's own lines stay lines; the board's name is a value
        raise ToolError.of_lines(["the board %s names no MicroPython build that can be read: %s" % (board, first)] + rest, code=cannot.code)


def no_holder_error(build, then="", code=records_codes.TOOL_MISSING):
    """The ToolError for a MicroPython `build` that no entry of the tools list holds; `then` goes after its sentence."""
    return ToolError("no tool on the tools list holds the MicroPython build %s that the board names; add one from "
                     "https://micropython.org/download/%s/%s", build, build, then, code=code)


def build_holder(build, lists):
    """The (name, entry) of the tools list that holds the MicroPython `build` and meets the contract, or None."""
    for name, entry in lists["tools"].items():
        if entry.get("micropython_port") == build and BUILD_CONTRACT in (entry.get("meets") or []):
            return name, entry
    return None


def build_entry(project):
    """
    (build, holder): the build the project's board names and its holder, the tools list's (name, entry) that holds
    it. (None, None) with no board, (build, None) when no entry holds it.
    """
    build = board_build(project) if project else None
    if not build:
        return None, None
    return build, build_holder(build, merged(project))


# --- MVP ---
def flash_offset_problem(entry):
    """
    None when the entry has no `flash_offset` or a good one: a string such as "0x1000", 0 or more, on a download. It
    says where a MicroPython build starts in the flash (P335). The image builder refuses one that runs into the files.
    """
    if "flash_offset" not in entry:
        return None
    value = entry["flash_offset"]
    if entry.get("kind", "path") != "download":
        return "its flash_offset belongs on a download entry, where the interpreter file is"
    try:
        good = isinstance(value, str) and int(value, 0) >= 0
    except ValueError:
        good = False
    return None if good else "its flash_offset %r must be a string with a number of 0 or more, such as \"0x1000\"" % (value,)



new_entry_problem = entry_problem  # what `--new` checks is what every step checks
