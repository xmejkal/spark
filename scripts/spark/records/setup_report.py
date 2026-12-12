"""
The setup report: the picture /spark:setup shows and the list of what it would install (moved from tool_finder, P1326).

`status` gives one row per role and per MCP server; `to_install` names the tools a person's yes would install. For a
role whose contract is a MicroPython build, the tool is the one that holds the build the project's board names
(`board_tool`), never the role's default when the board names another.
"""

import os

from spark.records import tool_finder, tool_python, versions
from spark.records.tool_finder import ToolError, entry_problem, find, locate, merged, off_sentence, pin_differences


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
        return None, tool_finder.no_build_holder(build)
    return (held[0] if held and held[0] != lists["roles"].get(role) else None), None


def status(project=None, personal=None):
    """(state, role or name, what to say) for every role and every MCP entry — the picture /spark:setup shows.

    state is "ok", "missing", "off" or "person" (something only the person can do: an account, an instrument).
    """
    lists, rows = merged(project, personal), []
    named = sorted(lists["roles"].items())
    named += sorted((name, name) for name, entry in lists["tools"].items()
                    if entry.get("kind") == "mcp" and name not in lists["roles"].values())
    for label, name in named:
        picked, problem = board_tool(label, lists, project)
        entry = lists["tools"].get(picked or name, {})
        if entry.get("on") is False and not problem:  # the off entry is the one the board needs, never the default it replaced
            rows.append(("off", label, off_sentence(picked or name, project, personal)))
            continue
        try:
            if problem:
                raise problem
            if entry.get("kind") == "mcp":
                for need in entry.get("needs") or []:
                    try:
                        find(need, project, personal)
                    except ToolError as inner:
                        raise ToolError("%s needs %s: %s", name, need, inner, code=inner.code)
                rows.append(("ok", label, "%s (MCP%s)" % (name, ", spark's own" if entry.get("owner") == "spark" else "")))
            else:
                found = find(picked or label, project, personal)
                notes = "".join("; %s %s here, the list pins %s — /spark:setup installs the pinned one"
                                % (field, here or "unknown", pinned)
                                for field, here, pinned in pin_differences(found.entry, found.command))
                rows.append(("ok", label, (tool_python.TOOL_PYTHONS.row(found.name, found.entry, found.command)
                                           or "%s — %s" % (found.name, " ".join(found.command))) + notes))
        except ToolError as missing:
            rows.append(("missing", label, str(missing)))
        if entry.get("needs_account") and not os.environ.get(entry.get("account_env") or "", ""):
            rows.append(("person", label, "needs " + entry["needs_account"]))
        if entry.get("needs_hardware"):
            rows.append(("person", label, "needs " + entry["needs_hardware"]))
    return rows


def to_install(project=None, personal=None):
    """The tools /spark:setup would install: each missing tool or missing need of an entry that is on."""
    lists, names = merged(project, personal), []
    for label, name in list(lists["roles"].items()) + [(n, n) for n, e in lists["tools"].items() if e.get("kind") == "mcp"]:
        picked, problem = board_tool(label, lists, project)
        if problem:
            continue  # its row says why
        name = picked or name
        entry = lists["tools"].get(name, {})
        if entry.get("on") is False:
            continue
        for wanted in list(entry.get("needs") or []) + ([] if entry.get("kind") == "mcp" else [name]):
            want = lists["tools"].get(wanted)
            if want is None or entry_problem(want) or wanted in names:
                continue  # a broken entry is a row in the picture, not something to install
            if (locate(want, project) is None and not tool_python.TOOL_PYTHONS.unusable(want)) or versions.too_old(want):
                names.append(wanted)
    return names
