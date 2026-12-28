"""The start of a command that runs a file of spark's, or `-c` and its text, in a Python child of its own."""

import sys

# --- MVP ---
#: Every `python3 -I -B`: no folder of the caller's on the child's path, no PYTHON variable, and no __pycache__ in the person's folder.
ALONE = ("-I", "-B")
#: Spark's packed program has no `python3`: its own file runs a module, and `servers/desktop/spark_program.py` runs the rest as `-I -B` does.
PACKED = ("-m", "spark_program", "--python")


def child_python(packed=getattr(sys, "frozen", False)):
    """The words before the file: this Python, or the packed program in its place."""
    return [sys.executable, *(PACKED if packed else ALONE)]
# --- end MVP ---
