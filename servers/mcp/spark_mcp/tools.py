"""The MCP annotations of an Operation's effects, as plain dicts: no SDK here, so the spark side tests without it. The
effect words are the core's own (`spark.core.operation`), never defined again."""

from spark.core.operation import DELETES, FETCHES, READS, WRITES


def hints_of(effects):
    """The MCP annotations of an Operation's effects: `readOnlyHint` for `reads` alone, `destructiveHint` for `writes` or
    `deletes` (the SDK's text: false means only additive updates, and a write replaces a kept edit), `openWorldHint` for
    `fetches`. Each is said, true or false. A dry run still counts as destructive, because EditLayout's effects are
    (READS, WRITES); see P1491."""
    effects = set(effects)
    return {"readOnlyHint": effects == {READS}, "destructiveHint": bool(effects & {WRITES, DELETES}), "openWorldHint": FETCHES in effects}


def visibility_of(effects):
    """`_meta.ui.visibility` of an Operation's effects: `["model"]` for a tool that is not read-only, so a viewer App cannot
    run it without Claude (the PO's rule: a write needs Claude or the yes card); None for a read, which has no restriction."""
    return None if set(effects) == {READS} else ["model"]
