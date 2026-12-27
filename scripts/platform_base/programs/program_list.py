"""
The programs an app depends on, found and checked from one merged list. This file writes nothing: it only reads, though finding a Python program starts other Pythons on this machine to ask them (`python_holder`). Installing is
`program_install`, which imports this file and is never imported by it.

One list says what each program is for, how to find it, how to install it and which contract it meets: the app's defaults, the person's file and the
project's file, merged entry by entry and field by field, the project winning. An app asks `find` and nothing else names a program. A Python program is
found in the running Python, else in the Python that its `exe` on the PATH runs (`python_holder`).

A missing program is a `ProgramMissingError` whose sentence says what installs it.

What is the app's own is given to `ProgramList` as one `AppPrograms`: its name and its setup and init commands for its sentences, the files and folders, the codes to raise
with, and two hooks, `entry_check(entry)` for what an entry must also satisfy and `role_entry(role, lists, project)` for the entry that a role means
in a project. Everything is read when it is used, so the app may replace what it handed in. The file format is the app's: `tools`, `roles` and `contracts`.
"""

import contextlib
import importlib.util
import json
import os
import platform
import re
import shutil
import stat
import string
import sys
from collections import namedtuple
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from platform_base.core.text_guards import flat_line
from platform_base.programs.program_codes import CODES
from platform_base.programs.program_errors import ProgramError, ProgramMissingError
from platform_base.programs.python_holder import PythonHolders
from platform_base.programs.release_numbers import release

#: What an app says of a program whose `--version` said nothing.
UNKNOWN_VERSION = "unknown version"

#: Keys of a programs file that are not programs.
RESERVED = ("roles", "contracts")
#: The fields a project's own list cannot set, ignored there: a token's variable is the app's or the person's.
PERSON_ONLY_FIELDS = ("account_env",)
#: The install managers tried in order, each with the program that has to be there for it to apply.
#: apt comes last and its lines carry sudo, so they are shown to the person and never run.
MANAGERS = (("npm", "npm"), ("pip", "python3"), ("brew", "brew"), ("download", None), ("apt", "apt-get"))

Program = namedtuple("Program", "name role entry command")


def platform_key():
    """This machine as a build is named in a `fetch` block: macos-arm64, macos-x64, linux-x64, linux-arm64 — or None."""
    system = {"Darwin": "macos", "Linux": "linux"}.get(platform.system())
    machine = {"x86_64": "x64", "amd64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(platform.machine().lower())
    return "%s-%s" % (system, machine) if system and machine else None


def command_for(tool):
    """The command that runs a Program: a Python package as `python -m <module>`, anything else as it was found."""
    if tool.entry.get("kind") == "python":
        return tool.command + ["-m", tool.entry["module"]]
    return list(tool.command)


def walk_up(start):
    """`start` and every directory above it, nearest first."""
    return [start, *start.parents]


#: What a person needs before a manager's line can run, said when none is here.
FIRST = {"npm": "Node (nodejs.org)", "pip": "Python 3", "brew": "Homebrew (brew.sh)", "apt": "a Debian or Ubuntu system"}
#: What each kind of entry must say for the app to find or run it.
KIND_NEEDS = {"path": ("exe",), "npm": ("exe",), "python": ("module",), "download": ("file", "url", "sha256"), "bundled": ("file",), "mcp": ()}


def name_or_whole_path(word):
    """A path from the current folder is the project's own program, and the project must not start it."""
    return isinstance(word, str) and (os.path.basename(word) == word or os.path.isabs(word))


def shape_problem(entry):
    """None, or which field of `entry` has a form that no command can take."""
    exe, server, lines = entry.get("exe"), entry.get("mcp") or {}, entry.get("install") or {}
    if exe and not name_or_whole_path(exe):  # a look for a Python program runs the Python beside it before any yes
        return flat_line("its exe %r must be a program's name or a whole path", exe)
    also = entry.get("also") or []
    if not isinstance(also, list) or not all(isinstance(path, str) and os.path.isabs(os.path.expanduser(path)) for path in also):
        return flat_line("its also %r must be a list of whole paths", also)
    file = entry.get("file")
    if entry.get("kind") == "bundled" and (not isinstance(file, str) or ".." in Path(file).parts):
        return flat_line("its file %r must be a file of the app's own folder or a whole path", file)
    if not isinstance(server, dict) or not isinstance(server.get("command") or "", str) \
            or not (isinstance(server.get("args") or [], list) and all(isinstance(word, str) for word in server.get("args") or [])):
        return "its mcp block needs a command that is text and args that are a list of texts"
    if server.get("command") and not name_or_whole_path(server["command"]):
        return flat_line("its mcp command %r must be a program's name or a whole path", server["command"])
    if not isinstance(lines, dict) or not all(isinstance(line, str) for line in lines.values()):
        return "its install block needs one line of text per manager"
    return None


def install_line_problem(entry):
    """None, or which field an install line of `entry` names that is not filled."""
    for manager, line in (entry.get("install") or {}).items():
        try:
            unknown = [field for _, field, _, _ in string.Formatter().parse(str(line)) if field not in (None, "version", "core")]
        except ValueError:
            unknown = ["a stray brace"]
        if unknown:
            return flat_line("its %s install line names {%s}; only {version} and {core} are filled", manager, unknown[0])
    return None


@dataclass
class AppPrograms:
    """Value: what is the app's own in a list of programs. `app` is its name, `setup` and `init` its commands, in the sentences the list prints.
    `project_file` is a path inside a project, `downloads` and `bundled` are folders. `holders` is its `PythonHolders`, `platform_key` is asked when
    used, and `locked_for(path)` holds the app's own store for a file that is in it (nothing to hold by default)."""
    app: str
    setup: str
    init: str
    defaults: Any
    personal: Any
    project_file: Any
    downloads: Any
    bundled: Any
    codes: Any = CODES
    holders: Optional[PythonHolders] = None
    entry_check: Optional[Callable] = None
    role_entry: Callable = lambda role, lists, project: (None, None)
    platform_key: Callable = platform_key
    locked_for: Callable = lambda path: contextlib.nullcontext()


class ProgramList:
    """Service: the merged list of one app's programs. `find` gives the `Program` for a role or a name, or says why not. `own` is the app's
    `AppPrograms`."""

    def __init__(self, own):
        self.app, self.setup, self.init, self.codes = own.app, own.setup, own.init, own.codes
        self.holders = own.holders or PythonHolders(own.app, lambda project, name: "give %s an empty `exe` in a programs file" % name)
        self.defaults, self.personal, self.project_file = Path(own.defaults), Path(own.personal), Path(own.project_file)
        self.downloads, self.bundled = Path(own.downloads), Path(own.bundled)
        self.entry_check, self.role_entry, self.platform_key, self.locked_for = own.entry_check, own.role_entry, own.platform_key, own.locked_for

    def _read(self, path):
        """A tools file as a dict; {} when there is none. A ProgramError when it cannot be read or is no tools file."""
        try:
            if not stat.S_ISREG(path.stat().st_mode):  # a folder or a FIFO: a read of a FIFO would wait for a writer
                raise ProgramError("%s cannot be read (not a regular file) — fix it or delete it", path, code=self.codes.file_refused)
            data = json.loads(path.read_text())
        except (FileNotFoundError, NotADirectoryError):  # no file, a broken link, a parent that is a file: no layer, as before
            return {}
        except OSError as cannot:  # a file, or a folder on its way, that the app may not read, or a link loop
            raise ProgramError("%s cannot be read (%s) — fix it or its permissions", path, cannot.strerror or cannot,
                            code=self.codes.file_refused)
        except ValueError as broken:
            raise ProgramError("%s is not JSON (%s) — fix it or delete it", path, broken, code=self.codes.list_broken)
        if not isinstance(data, dict):
            raise ProgramError("%s holds a %s; a tools file is an object", path, type(data).__name__, code=self.codes.list_broken)
        return data

    def merged(self, project=None, personal=None):
        """The three layers as one list: tools merged field by field, roles key by key, the project winning but PERSON_ONLY_FIELDS."""
        lists = {"tools": {}, "roles": {}, "contracts": {}}
        paths = [self.defaults, Path(personal) if personal else self.personal]
        if project:
            paths.append(Path(project) / self.project_file)
        for layer, path in enumerate(paths):
            data = self._read(path)
            for key, value in data.items():
                if key.startswith("//") or key in RESERVED:
                    continue
                if not isinstance(value, dict):
                    raise ProgramError("%s: the entry %r is not an object", path, key, code=self.codes.list_broken)
                # a tool's name, and each name in its `needs`, is put into sentences that scripts print, one line each
                needs = value.get("needs")
                hidden = [name for name in [key] + (needs if isinstance(needs, list) else []) if isinstance(name, str) and not name.isprintable()]
                if hidden:
                    raise ProgramError("%s: the entry %r has a name with a character a terminal cannot print: %r", path, key, hidden[0], code=self.codes.list_broken)
                lists["tools"].setdefault(key, {}).update({field: given for field, given in value.items() if layer < 2 or field not in PERSON_ONLY_FIELDS})
            if not isinstance(data.get("roles") or {}, dict):
                raise ProgramError("%s: `roles` is not an object — it maps a job to a tool, e.g. {\"pdf-text\": \"pdftotext\"}", path, code=self.codes.list_broken)
            for role, given in (data.get("roles") or {}).items():
                if not isinstance(given, str):
                    raise ProgramError("%s: the role %r must name one program, as a text", path, role, code=self.codes.list_broken)
                lists["roles"][role] = given
            if path == self.defaults:
                lists["contracts"].update(data.get("contracts") or {})
        return lists

    def _filled(self, line, entry):
        """An install line with {version} and {core} filled from the entry; any other placeholder is the entry's fault."""
        try:
            return line.format(version=entry.get("version", ""), core=entry.get("core", ""))
        except (KeyError, IndexError, ValueError) as unknown:
            raise ProgramError("the install line %r names %s; only {version} and {core} are filled", line, unknown, code=self.codes.entry_broken)

    def install_line(self, entry):
        """The one command that installs this tool here, with its version filled in — or None."""
        install = entry.get("install") or {}
        for manager, needs in MANAGERS:
            if manager in install and (needs is None or shutil.which(needs)):
                return self._filled(install[manager], entry)
        return None

    def install_hint(self, entry):
        """The line to tell a person: the one that runs here, else the first one listed with what it needs first."""
        line = self.install_line(entry)
        if line:
            return line
        install = entry.get("install") or {}
        for manager, _ in MANAGERS:
            if manager in install:
                return "%s — needs %s first" % (self._filled(install[manager], entry), FIRST[manager])
        return None

    def fetch_of(self, entry):
        """(file, url, sha256, executable) of what the app downloads for this tool here, or None when it downloads nothing.
        A `download` entry is one file for every machine; a `fetch` block names one build per platform. No build here is a ProgramError."""
        if entry.get("kind") == "download":
            return entry["file"], entry["url"], entry["sha256"], bool(entry.get("executable"))
        fetch = entry.get("fetch")
        if not fetch:
            return None
        build = fetch["platforms"].get(self.platform_key())
        if not build:
            raise ProgramError("there is no build of it for %s — its list has %s",
                              self.platform_key() or "this machine", ", ".join(sorted(fetch["platforms"])), code=self.codes.no_build)
        return fetch["file"], build["url"], build["sha256"], bool(fetch.get("executable"))

    def _file_here(self, path, refused=None):
        """Whether `path` is a regular file. A refusal raises a ProgramError unless a list `refused` is given: then it is
        not here, and its sentence goes in the list."""
        try:
            return stat.S_ISREG(path.stat().st_mode)
        except (FileNotFoundError, NotADirectoryError):
            return False
        except OSError as cannot:
            refusal = ProgramError("%s cannot be read (%s) — fix it or its permissions", path, cannot.strerror or cannot,
                                code=self.codes.file_refused)
            if refused is None:
                raise refusal
            refused.append(str(refusal))
            return False

    def locate(self, entry, project, refused=None):
        """The command that runs this tool, by its kind — or None when it is not here. A place the app cannot read is not
        here, and a given list `refused` collects its sentence (a caller with no list passes over such a place
        silently); a download the app cannot read is a ProgramError."""
        refused = [] if refused is None else refused
        kind = entry.get("kind", "path")
        if kind == "mcp":
            return None  # Claude Code runs a server; the app has no command for it
        if kind == "python":
            if importlib.util.find_spec(entry["module"]):
                return [sys.executable]
            found = self.holders.find(entry)
            return [found.python] if found else None
        if kind == "download":
            path = self.downloads / entry["file"]
            return [str(path)] if self._file_here(path) else None
        if kind == "bundled":
            path = self.bundled / entry["file"]
            return [str(path)] if self._file_here(path, refused) else None
        exe = entry["exe"]
        if kind == "npm" and project:
            for directory in walk_up(Path(project).absolute()):
                local = directory / "node_modules" / ".bin" / exe
                if self._file_here(local, refused):
                    return [str(local)]
        found = shutil.which(exe)
        if found:
            return [found]
        for also in entry.get("also") or []:
            path = Path(also).expanduser()
            if self._file_here(path, refused):
                return [str(path)]
        if entry.get("fetch"):
            path = self.downloads / entry["fetch"]["file"]
            if self._file_here(path) and os.access(str(path), os.X_OK):
                return [str(path)]
        return None

    def installed_versions(self, entry, command):
        """{field: version} of an npm or a pinned Python tool as installed here; None for a version nobody can read."""
        if entry.get("kind") == "python":  # the distribution is named like its module, as esptool and mpremote are
            return {"version": self.holders.installed_release(entry)} if entry.get("version") else {}
        return self._npm_versions(entry, command)

    def _npm_versions(self, entry, command):
        """{field: version} of an npm tool's packages as installed beside the command found ({} when not from node_modules)."""
        packages = entry.get("packages") or {}
        bin_dir = Path(command[0]).parent if command else None
        if not packages or bin_dir is None or bin_dir.name != ".bin" or bin_dir.parent.name != "node_modules":
            return {}
        found = {}
        for field, package in packages.items():
            try:
                found[field] = json.loads((bin_dir.parent / package / "package.json").read_text()).get("version")
            except (OSError, ValueError):
                found[field] = None
        return found

    def pin_differences(self, entry, command):
        """[(field, installed, pinned)] for each package whose installed version is not the one the list pins."""
        return [(field, here, entry.get(field)) for field, here in self.installed_versions(entry, command).items()
                if entry.get(field) and (here is None or release(here) != release(entry.get(field)))]

    def version_note(self, name, reported, field="version", project=None, personal=None):
        """'' when the reported version is the one the list states for this field, else the one line to print."""
        stated = self.merged(project, personal)["tools"].get(name, {}).get(field)
        if not stated or reported in (None, UNKNOWN_VERSION) or str(reported) == str(stated):
            return ""
        return "; %s was measured on %s %s %s" % (self.app, name, field, stated)

    def setter_of(self, tool_name, field, project=None, personal=None):
        """The tools file whose value of this field wins, or None when no file sets it."""
        paths = [self.defaults, Path(personal) if personal else self.personal] + ([Path(project) / self.project_file] if project else [])
        found = None
        for path in paths:
            if field in (self._read(path).get(tool_name) or {}):
                found = path
        return found

    def off_sentence(self, tool_name, project=None, personal=None):
        """Why a tool is off and how to turn it on in the file that turned it off — a project's file wins over the person's."""
        setter = self.setter_of(tool_name, "on", project, personal)
        if project and setter == Path(project) / self.project_file:
            return flat_line("%s is turned off in this project's %s — turn it on there: %s add %s --project .",
                             tool_name, self.project_file, self.setup, tool_name)
        if setter == self.defaults:
            return flat_line("%s is off unless you turn it on — %s add %s", tool_name, self.setup, tool_name)
        return flat_line("%s is turned off in %s — turn it on: %s add %s", tool_name, setter, self.setup, tool_name)

    def find(self, name, project=None, personal=None, _seen=()):
        """A role or a tool's name -> the Tool to run, or a ProgramError saying why not and what to do."""
        lists = self.merged(project, personal)
        role = name if name in lists["roles"] else None
        tool_name = lists["roles"].get(name, name)
        entry = lists["tools"].get(tool_name)
        if entry is None:
            raise ProgramError("%s: no tool called %r in any tools file", name, tool_name, code=self.codes.unknown)
        contract = lists["contracts"].get(role) if role else None
        if contract and contract not in (entry.get("meets") or []):
            raise ProgramError("%s: %s does not say it meets %r, so this step will not use it", role, tool_name, contract, code=self.codes.contract_not_met)
        problem = self.entry_problem(entry)
        if problem:
            raise ProgramError("%s: %s", tool_name, problem, code=self.codes.entry_broken)
        if entry.get("on") is False:
            raise ProgramError("%s", self.off_sentence(tool_name, project, personal), code=self.codes.off)
        if tool_name in _seen:
            raise ProgramError("%s: its needs go round in a loop — %s", tool_name, " → ".join(_seen + (tool_name,)), code=self.codes.needs_loop)
        for need in entry.get("needs") or []:
            try:
                self.find(need, project, personal, _seen + (tool_name,))
            except ProgramError as inner:
                raise type(inner)("%s needs %s: %s", tool_name, need, inner, code=inner.code)
        refused = []
        command = self.locate(entry, project, refused)
        if command is None:
            hint = self.install_hint(entry) or "see its entry in %s" % self.defaults
            raise ProgramMissingError("%s", self.holders.on_path(entry, hint, tool_name, project) or "%s (%s) is not installed — install: %s%s%s"
                                   % (role or tool_name, tool_name, hint, self.holders.looked(entry),
                                      "".join("; " + line for line in refused)), code=self.codes.missing)
        here = self.holders.too_old(entry)
        if here:
            raise ProgramError("%s %s is too old: %s needs %s or newer. Install: %s", tool_name, here, self.app,
                              entry["oldest_version"], self.install_hint(entry) or "see its entry in %s" % self.defaults, code=self.codes.too_old)
        return Program(tool_name, role, entry, command)

    def entry_problem(self, entry):
        """None for an entry the app can find and install from; else what it lacks, as the end of a sentence."""
        if not isinstance(entry, dict):
            return "an entry is a JSON object"
        kind = entry.get("kind", "path")
        if kind not in KIND_NEEDS:
            return "kind %r is not one of %s" % (kind, ", ".join(KIND_NEEDS))
        misshapen = shape_problem(entry)
        if misshapen:
            return misshapen
        lacking = [field for field in KIND_NEEDS[kind] if not entry.get(field)]
        if kind == "mcp" and entry.get("owner") != self.app and not (entry.get("mcp") or {}).get("command"):
            lacking.append("mcp.command")
        if lacking:
            return "no way to find it — a %s entry needs %s" % (kind, ", ".join(lacking))
        if "module" in entry and not (isinstance(entry["module"], str) and entry["module"].isidentifier()):
            # a dotted name makes find_spec import the package above it, which runs that package's code
            return flat_line("its module %r is not a plain name; a dotted one makes Python run the package above it", entry["module"])
        for field in ("version", "core"):
            if entry.get(field) and not re.fullmatch(r"[A-Za-z0-9._+-]+", str(entry[field])):  # an empty one pins nothing
                return flat_line("its %s %r holds a character other than letters, digits and . _ + -, and it is filled into install lines", field, entry[field])
        files = [entry["file"]] if kind == "download" else []
        fetch = entry.get("fetch")
        if fetch is not None:
            if not isinstance(fetch, dict) or not fetch.get("file") or not isinstance(fetch.get("platforms"), dict) \
                    or not all(isinstance(b, dict) and b.get("url") and b.get("sha256") for b in fetch["platforms"].values()):
                return "its fetch block needs a file and, per platform, a url and a sha256"
            files.append(fetch["file"])
        for file in files:
            if not isinstance(file, str) or Path(file).name != file or file in (".", ".."):
                return "%r must be a plain file name — %s keeps every download in %s" % (file, self.app, self.downloads)
        # curl takes the address as its argument, so one that starts with a dash is an option, and an option can make curl write where it says
        for url in ([entry.get("url")] if kind == "download" else []) + [b.get("url") for b in ((fetch or {}).get("platforms") or {}).values()]:
            if not (isinstance(url, str) and url.startswith(("https://", "file://"))):
                return flat_line("a download's address must start with https:// or file://, not %r", url)
        extra = self.entry_check(entry) if self.entry_check else None
        if extra:
            return extra
        return install_line_problem(entry)
