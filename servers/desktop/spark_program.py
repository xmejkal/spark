"""Spark as one program (`python3 -m platform_base.desktop . --name spark-window --out DIR`): the start that the platform packs with its Python, inside a
window of its own. The window starts it with `--web --window`. The same program also serves a chat over stdio when a chat app starts it as
`server -m spark_program`, and runs one file of Python as `server -m spark_program --python FILE ARGS`, because a packed program has no other Python."""

import os
import runpy
import subprocess
import sys
import traceback
from pathlib import Path

import platform_base  # noqa: F401  (the whole package, before the scripts go on the path with spark's copy of its public part)

#: spark's files: the checkout, or their place in the packed program.
FILES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
#: Where people have the outside programs that spark runs, for a shell that does not answer.
PROGRAMS = ("/opt/homebrew/bin", "/usr/local/bin", "~/.bun/bin", "~/.local/bin")
#: The seconds that the person's shell gets to say its PATH: a slow start file does not keep the window closed.
SHELL_SECONDS = 5


def program_folders():
    """The PATH of the person's own terminal, then PROGRAMS: a program opened with a double-click gets the system's own folders alone, and a Node of nvm lies in none of them."""
    said = ""
    try:
        said = subprocess.run([os.environ.get("SHELL") or "/bin/sh", "-ilc", "printf '\\nPATH=%s\\n' \"$PATH\""], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              errors="replace", timeout=SHELL_SECONDS).stdout
    except (OSError, subprocess.SubprocessError):
        pass  # PROGRAMS stay
    theirs = [line[5:] for line in said.splitlines() if line.startswith("PATH=")][-1:]
    return os.pathsep.join([*theirs, os.environ.get("PATH", os.defpath), *(os.path.expanduser(folder) for folder in PROGRAMS)])


def packed_too():
    """The modules that only spark's own files import. They go into the program as files, which PyInstaller does not read, so it finds the modules here. The second line is for a person's
    firmware and its tests, which run in this Python. Nothing calls this."""
    import csv, ctypes, decimal, difflib, getpass, glob, html.parser, http.client, sqlite3, statistics, unittest.mock, webbrowser, xml.etree.ElementTree, xml.sax.saxutils, zipfile  # noqa: E401, F401

    import cmath, cProfile, dbm, doctest, fileinput, graphlib, optparse, pdb, sched, shelve, symtable, timeit, trace, wave  # noqa: E401, F401
    import anyio, littlefs, mcp.server.stdio, mcp_types, rich.console, starlette.applications, uvicorn  # noqa: E401, F401


def run_python(words):
    """`--python FILE ARGS` or `--python -c TEXT`: run it as `python3 -I -B` does. A packed program reads no PYTHON variable and no folder of the caller's."""
    sys.dont_write_bytecode = True
    try:
        if words[0] == "-c":
            sys.argv = ["-c", *words[2:]]
            exec(compile(words[1], "<string>", "exec"), {"__name__": "__main__"})
        else:
            sys.argv = words
            runpy.run_path(words[0], run_name="__main__")
    except Exception:  # the packed program adds a line of its own after an error, and spark shows the last line
        traceback.print_exc()
        sys.exit(1)


def main():
    if sys.argv[1:2] == ["--python"]:
        return run_python(sys.argv[2:])
    sys.path.insert(0, str(FILES / "servers" / "mcp"))
    from spark_mcp import spark_calls as calls
    if "--window" not in sys.argv:
        from spark_mcp.app import main as chat
        return chat()
    os.environ["PATH"] = program_folders()
    from platform_base.server.command import serve_app
    from spark.records import store
    from spark_mcp.window import tools_for_window
    serve_app({}, calls.operation_catalogue.outside_builder_for, calls.policy(), "spark-window", store=store.home(), tools=tools_for_window(), page=calls.APP_HTML, title="Spark")


if __name__ == "__main__":
    main()
