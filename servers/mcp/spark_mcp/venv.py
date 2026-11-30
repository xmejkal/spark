"""The one owner of the MCP venv's path (P1302 review), with no `mcp` package needed: the gate (`tools/check_commit.py`), the
test and `servers/mcp/setup.sh` all ask it, and `python3 -m spark_mcp.venv` prints the folder for the shell."""

from pathlib import Path

from spark.records import store


def venv_dir():
    """The folder of the venv, in the default store, never SPARK_HOME: a test run sets SPARK_HOME to a scratch store (P88)."""
    return store.default_store() / "venvs" / "mcp"


def venv_python():
    """The Python of the venv: the one Claude Desktop's entry names."""
    return venv_dir() / "bin" / "python"


if __name__ == "__main__":
    print(venv_dir())
