"""
The setup picture: what a setup step shows and would install.

`status` gives one row per role and per MCP server of a `ProgramList`; `to_install` names the programs a person's yes would install. For a role that
the app resolves in a project by its own rule (`ProgramList.role_entry`, such as the entry that holds the build a project names), the program is that entry, never
the role's default when the project names another.
"""

import os

from platform_base.programs.program_errors import ProgramError


def status(programs, project=None, personal=None):
    """(state, role or name, what to say) for every role and every MCP entry — the picture a setup step shows.

    state is "ok", "missing", "off" or "person" (something only the person can do: an account, an instrument).
    """
    lists, rows = programs.merged(project, personal), []
    named = sorted(lists["roles"].items())
    named += sorted((name, name) for name, entry in lists["tools"].items()
                    if entry.get("kind") == "mcp" and name not in lists["roles"].values())
    for label, name in named:
        picked, problem = programs.role_entry(label, lists, project)
        entry = lists["tools"].get(picked or name, {})
        if entry.get("on") is False and not problem:  # the off entry is the one the project needs, never the default it replaced
            rows.append(("off", label, programs.off_sentence(picked or name, project, personal)))
            continue
        try:
            if problem:
                raise problem
            if entry.get("kind") == "mcp":
                for need in entry.get("needs") or []:
                    try:
                        programs.find(need, project, personal)
                    except ProgramError as inner:
                        raise ProgramError("%s needs %s: %s", picked or name, need, inner, code=inner.code)
                rows.append(("ok", label, "%s (MCP%s)" % (picked or name, ", %s's own" % programs.app if entry.get("owner") == programs.app else "")))
            else:
                found = programs.find(picked or label, project, personal)
                notes = "".join("; %s %s here, the list pins %s — %s installs the pinned one"
                                % (field, here or "unknown", pinned, programs.setup)
                                for field, here, pinned in programs.pin_differences(found.entry, found.command))
                rows.append(("ok", label, (programs.holders.row(found.name, found.entry, found.command)
                                           or "%s — %s" % (found.name, " ".join(found.command))) + notes))
        except ProgramError as missing:
            rows.append(("missing", label, str(missing)))
        if entry.get("needs_account") and not os.environ.get(entry.get("account_env") or "", ""):
            rows.append(("person", label, "needs " + entry["needs_account"]))
        if entry.get("needs_hardware"):
            rows.append(("person", label, "needs " + entry["needs_hardware"]))
    return rows


def to_install(programs, project=None, personal=None):
    """The programs a setup step would install: each missing tool or missing need of an entry that is on."""
    lists, names = programs.merged(project, personal), []
    for label, name in list(lists["roles"].items()) + [(n, n) for n, e in lists["tools"].items() if e.get("kind") == "mcp"]:
        picked, problem = programs.role_entry(label, lists, project)
        if problem:
            continue  # its row says why
        name = picked or name
        entry = lists["tools"].get(name, {})
        if entry.get("on") is False:
            continue
        for wanted in list(entry.get("needs") or []) + ([] if entry.get("kind") == "mcp" else [name]):
            want = lists["tools"].get(wanted)
            if want is None or programs.entry_problem(want) or wanted in names:
                continue  # a broken entry is a row in the picture, not something to install
            if (programs.locate(want, project) is None and not programs.holders.unusable(want)) or programs.holders.too_old(want):
                names.append(wanted)
    return names
