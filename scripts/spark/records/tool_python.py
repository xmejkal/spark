"""
The tool's Python (P1264): the Python that holds a Python tool's module, when it is not the Python that runs spark.

The code is the platform's `python_holder` (`platform_base.programs`, a copy). This module gives it spark's name for its sentences and the line that turns the
PATH lookup off (`tools.py --pin NAME.exe=`), and keeps the one finder `TOOL_PYTHONS`, which `tool_finder.programs` and `versions.installed_release` read.
`ToolPythonFinder.find` looks for the entry's `exe` on the PATH, asks the Python that the executable's first line names, then the `python3` beside it (a
pyenv shim), and keeps the answer. One child asks each Python, started as a run starts it, in the same folder and environment and without `-I`.
`tool_finder`, `setup_report` and `versions` read the one instance `TOOL_PYTHONS` and nothing else imports this.
"""

from pathlib import Path

from platform_base.programs import python_holder
from platform_base.programs.python_holder import PIP_USER_INSTALL, PROBE, PROBE_TIMEOUT_S  # noqa: F401  (a test reads them as `tool_python.PROBE`)
from spark.records import store

#: The words that /spark:setup keys on: the tool is on the PATH, and no Python spark can use holds its module (P1264, C3).
NO_PYTHON_HOLDS_IT = python_holder.no_python_holds_it("spark")
#: The words of a Python that spark could not ask: a could-not-run, never a "holds no module" (learned rule 2.1).
CANNOT_ASK = python_holder.cannot_ask("spark")
#: The script a step to copy runs, by its whole path (`tools.py` beside the `spark` package).
TOOLS_SCRIPT = Path(__file__).resolve().parents[2] / "tools.py"

#: The Python that holds the module (the child's own `sys.executable`, never a shim), its release or None, and the
#: executable on the PATH that it was found through.
ToolPython = python_holder.PythonHolder


class ModuleReader(python_holder.ModuleReader):
    """Adapter: `probe(python, module)` asks one Python whether it holds a module, in one child process."""

    def __init__(self, run=None, timeout_s=PROBE_TIMEOUT_S):
        super().__init__("spark", run, timeout_s)


def unpin_line(project, name):
    """The line a person runs to turn the PATH lookup off for the tool `name`: `tools.py --pin NAME.exe=`, led by the store this run used."""
    return store.format_rerun_line(TOOLS_SCRIPT, (["--project", project] if project else []) + ["--pin", "%s.exe=" % name])


class ToolPythonFinder(python_holder.PythonHolders):
    """Adapter: the platform's `PythonHolders` with spark's name and its `unpin_line`."""

    def __init__(self, reader=None, which=None):
        super().__init__("spark", unpin_line, reader, which)


#: The one finder that `tool_finder`, `setup_report` and `versions` read.
TOOL_PYTHONS = ToolPythonFinder()
