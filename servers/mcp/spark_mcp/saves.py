"""`python -m spark_mcp.saves`: every version of the person's project folders, as text files in a private git repository beside the store's folder. The
platform's `store save-text` keeps the versions; spark says what its files are. It sends nothing, and needs the whole platform-base package, as `app.py` does."""

import contextlib
import hashlib
import os
import re
import stat
import sys
import unicodedata
from pathlib import Path

from platform_base.core.cli import run_cli
from platform_base.core.errors import SparkError
from platform_base.core.outside import build_bare_outside_world
from platform_base.core.text_guards import printable
from platform_base.memory.store import MemoryStore, is_made_again
from spark.records import store
from spark.records.spark_app import HelpText

try:
    from platform_base.memory.store_text import KEYS, StoreSaveText, TextRepository
    from platform_base.versions import Versions
except ImportError as missing:
    sys.exit("The saves need the whole platform-base package (%s): run servers/mcp/setup.sh with its checkout beside this one." % missing)

LARGEST = 2 ** 20
#: The platform refuses a name with a dot in front, so a project's own records take this name.
RECORDS, KEPT_RECORDS = ".spark", "_spark"
PASSWORDS = re.compile(r"(?i)secret|credential|password")
GITS = re.compile(r"(?i)^\.|\.part$|git~\d|\\\.git")
UNREADABLE, GONE = "it cannot be read", "its folder is not there"


def text_of(path):
    """(the text of the file, None), or (None, why it is left out)."""
    try:
        kind = path.lstat()
        if stat.S_ISLNK(kind.st_mode):
            return None, "a link"
        if not stat.S_ISREG(kind.st_mode):
            return None, UNREADABLE if stat.S_ISDIR(kind.st_mode) else "no plain file"
        if kind.st_size > LARGEST:
            return None, "larger than 1 MB"
        text = path.read_bytes().decode("utf-8")
    except OSError:
        return None, UNREADABLE
    except UnicodeDecodeError:
        return None, "not a text"
    return (None, "it looks as if it holds a key") if KEYS.search(text) else (text, None)


def mark_of(folder):
    """What is the same for each way to one folder, or None when it is not there."""
    try:
        found = os.stat(folder)
    except OSError:
        return None
    return found.st_dev, found.st_ino


def paths_in(folder, not_in):
    """Each file of a project that a person or spark wrote, each link, and each folder that cannot be read, spark's own records first. What programs make again
    and a name with a dot in front are left out, but not those records. The walk goes into no folder with a mark in `not_in`."""
    found = []
    for here, folders, names in os.walk(folder, onerror=lambda failed: found.append(Path(failed.filename))):
        here = Path(here)
        plain = {name for name in folders + names if not name.startswith(".") or here == folder and name == RECORDS}
        links = [name for name in folders if os.path.islink(here / name)]
        folders[:] = [name for name in folders if name in plain and name not in ("node_modules", "__pycache__") and mark_of(here / name) not in not_in and not is_made_again(here / name)]
        found.extend(here / name for name in names + links if name in plain)
    return sorted(found, key=lambda path: (path.relative_to(folder).parts[:1] != (RECORDS,), path))


def why_no_name(name, taken):
    """Why the platform cannot keep a thing with this name beside those `taken` ({name: whether it is a file}), or None, and then `taken` has it."""
    try:
        # the platform writes to `<name>.<more>.part` first, a Mac takes a path of 1,024 bytes, and git takes names such as `git~1` for its own folder
        plain = len(name.encode("utf-8")) < 800 and not any(
            len(part.encode("utf-8")) > 200 or GITS.search("".join(one for one in part if unicodedata.category(one) != "Cf")) for part in Versions.checked(name).split("/"))
    except (SparkError, UnicodeEncodeError):
        plain = False
    if not plain:
        return "its name cannot be kept"
    parts = unicodedata.normalize("NFC", name).casefold().split("/")
    plain, *above = ["/".join(parts[:count]) for count in range(len(parts), 0, -1)]
    if plain in taken or any(taken.get(folder) for folder in above):
        return "another file has this name on some disks"
    taken.update({**dict.fromkeys(above, False), plain: True})
    return None


def last_saved(store, kept, run):
    """{name: text} of what the folder `kept` has: the files as the last save wrote them, also one that was cut before its version, and from the newest version what somebody
    else changed since."""
    if not (kept / ".git").exists():
        return {}
    files, texts = TextRepository.opened(store, None, run), {}
    written = files.written()
    newest = files.kept(last=1)
    versions = files.listed(newest[0].id, "projects") if newest else {}
    for name in written or versions:  # a new clone has no record of what was written
        data = files.held(name)
        if (hashlib.sha256(data).hexdigest() if isinstance(data, bytes) else data) not in written.get(name, ()):
            data = files.read(name, newest[0].id) if name in versions else None
        with contextlib.suppress(UnicodeDecodeError):
            if data is not None and not KEYS.search(data.decode("utf-8")):
                texts[name] = data.decode("utf-8")
    return texts


def things_of(projects, home, kept, saved):
    """({name: text}, {name: why it is left out}) of the {name: folder} `projects`. What is not there or cannot be read keeps what `saved`
    ({name: text}) has of it. Neither `kept` nor the store in `home` is taken in."""
    things, left_out, taken, own = {}, {}, {}, {mark_of(home), mark_of(kept)} - {None}
    for project, folder in sorted(projects.items()):
        if not re.fullmatch(r"[^./][^/]*", project):
            left_out[project] = "its name cannot be the name of a folder"
            continue
        folder = Path(os.path.realpath(folder))
        if mark_of(folder) in own or mark_of(kept) in map(mark_of, folder.parents) and kept.is_dir():
            left_out[project] = "spark keeps its own files there"
            continue
        gone = not os.path.isdir(folder)
        for path in [folder] if gone else paths_in(folder, own):
            inside = path.relative_to(folder).as_posix()
            name = "projects/%s/%s" % (project, KEPT_RECORDS + inside[len(RECORDS):] if inside.split("/")[0] == RECORDS else inside)
            text, why = (None, GONE) if gone else (None, "a file for passwords") if PASSWORDS.search(inside) else text_of(path)
            found = {name: text} if why is None else {}
            if why in (GONE, UNREADABLE):
                above = name.removesuffix("/.")
                found = {one: words for one, words in saved.items() if one == above or one.startswith(above + "/")}
            for one, words in found.items():
                clash = why_no_name(one, taken)
                if clash:
                    why = clash
                else:
                    things[one] = words
            if why:
                left_out[project if inside == "." else "%s/%s" % (project, inside)] = why
    return things, left_out


class SaveProjects(StoreSaveText):
    """Operation: the platform's `store save-text` for spark's projects, and the names of what it leaves out."""

    name = "save-projects"
    summary = "Save every version of your project folders, in a private git repository on this computer."
    details = ("It keeps the text files of each project on your list and its records, in a folder beside spark's own. Your projects stay as they are, and nothing is sent anywhere. It leaves "
               "out names with a dot in front and what programs make again. It also leaves out, and names, links, files that are no text or larger than 1 MB, and each file with secret, "
               "credential or password in its name or its folder's: keep your passwords in such a file, because git keeps what it once had. It is no copy on another disk.")
    ux = "One line: how many files, and how many changed; then what is left out, and why."
    then = ()
    examples = ({"why": "the lamp works"},)
    arguments = tuple(one for one in StoreSaveText.arguments if one is not StoreSaveText.TO)
    data_keys = StoreSaveText.data_keys + ("left_out",)

    def done(self, run, **values):
        home, kept = self.store.home, self.store.home.with_name(self.store.home.name + "-text")
        things, left_out = things_of(self.store.projects(), home, kept, last_saved(self.store, kept, run))
        self.store.texts = lambda: things
        said = super().done(run, **values)
        said.data["left_out"] = left_out
        said.lines.extend("left out: %s, %s" % (printable(name), why) for name, why in left_out.items())
        return said


def main(argv=None):
    operation = SaveProjects()
    operation.store = MemoryStore("spark", store.home())
    return run_cli(HelpText("python -m spark_mcp.saves", tool="saves"), operation, argv, outside_builder=build_bare_outside_world)


if __name__ == "__main__":
    sys.exit(main())
