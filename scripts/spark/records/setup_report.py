"""
The setup report: what /spark:setup shows and would install (P1326).

Its code moved here from tool_finder.

`status` gives one row per role and per MCP server; `to_install` names the tools a person's yes would install. For a
role whose contract is a MicroPython build, the tool is the one that holds the build the project's board names
(`board_tool`), never the role's default when the board names another.
"""

from platform_base.programs import setup_picture
from spark.records import tool_finder, tool_python
from spark.records.tool_finder import ToolError


def board_tool(role, lists, project):
    """(name, problem) for a role in `project`: the entry that holds the build the board names, when the role's contract is
    a MicroPython build and that entry is not the role's own; else (None, None). A board whose build cannot be read or no
    entry holds is a ToolError as the problem, never the role's default."""
    if not project or lists["contracts"].get(role) != tool_finder.BUILD_CONTRACT:
        return None, None
    try:
        build = tool_finder.board_build(project)
    except ToolError as cannot:
        return None, cannot
    held = tool_finder.build_holder(build, lists) if build else None
    if build and not held:
        return None, tool_finder.no_holder_error(build)
    return (held[0] if held and held[0] != lists["roles"].get(role) else None), None


def _programs():
    """The tools list with the board's rule for a role (`board_tool`, read when asked) and the one finder of the tool's Python."""
    return tool_finder.programs(role_entry=lambda role, lists, project: board_tool(role, lists, project), holders=tool_python.TOOL_PYTHONS)


def status(project=None, personal=None):
    """(state, role or name, what to say) for every role and every MCP entry — the picture /spark:setup shows.

    state is "ok", "missing", "off" or "person" (something only the person can do: an account, an instrument).
    """
    return setup_picture.status(_programs(), project, personal)


def to_install(project=None, personal=None):
    """The tools /spark:setup would install: each missing tool or missing need of an entry that is on."""
    return setup_picture.to_install(_programs(), project, personal)
