"""Who may run a tool, by an Operation's effects, as plain data: no SDK here, so the spark side tests without it. The
effect words are the core's own (`platform_base.core.operation`), never defined again. The MCP annotations are in the copy
`platform_base.server.hints`."""

from platform_base.core.operation import READS


def visibility_of(effects):
    """`_meta.ui.visibility` of an Operation's effects: `["model"]` for a tool that is not read-only, so a viewer App cannot
    run it without Claude (the PO's rule: a write needs Claude or the yes card); None for a read, which has no restriction. A write
    that an App may run (`calls.APP_WRITES`, P1577) is listed by its caller, not here: the person's press
    is its yes: Keep on a shown preview, Undo, Redo, or Save on a note to the team (P2135)."""
    return None if set(effects) == {READS} else ["model"]
