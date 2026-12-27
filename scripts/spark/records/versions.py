"""
Version numbers compared: a pin against the release installed (P214), and an installed release against the oldest one
spark runs (P471, #642).

The compare is the platform's `release_numbers` (`platform_base.programs`, a copy). Reads only the metadata of an installed module, here or in the tool's Python.
"""

import importlib.metadata  # noqa: F401  (a test replaces `versions.importlib.metadata.version`)
import importlib.util  # noqa: F401

from platform_base.programs import release_numbers
from spark.records import tool_python

release, release_tuple, is_older = release_numbers.release, release_numbers.release_tuple, release_numbers.is_older


def installed_release(entry):
    """A Python tool's module version as installed for this interpreter, or None without metadata. A module that this
    interpreter does not hold has the release of the tool's Python (P1264): the one `locate` kept, with no second probe."""
    return tool_python.TOOL_PYTHONS.installed_release(entry)


def too_old(entry):
    """The installed release of a Python tool that is older than its `oldest_version`, else None."""
    return tool_python.TOOL_PYTHONS.too_old(entry)
