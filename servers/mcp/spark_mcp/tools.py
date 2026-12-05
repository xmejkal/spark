"""The MCP annotations of an Operation's effects, as plain dicts: no SDK here, so the spark side tests without it. The
effect words are the core's own (`spark.core.operation`), never defined again."""

from spark.core.operation import DELETES, FETCHES, READS, WRITES


def hints_of(effects):
    """The MCP annotations of an Operation's effects: `readOnlyHint` for `reads` alone, `destructiveHint` for `writes` or
    `deletes` (the SDK's text: false means only additive updates, and a write replaces a kept edit), `openWorldHint` for
    `fetches`. Each is said, true or false. The effects of a dry run (`effects_of`, which the preview tool uses, P1491) are
    `reads` alone, so its hints say read-only; the class's static `effects` of a write Operation still count it as destructive."""
    effects = set(effects)
    return {"readOnlyHint": effects == {READS}, "destructiveHint": bool(effects & {WRITES, DELETES}), "openWorldHint": FETCHES in effects}


def visibility_of(effects):
    """`_meta.ui.visibility` of an Operation's effects: `["model"]` for a tool that is not read-only, so a viewer App cannot
    run it without Claude (the PO's rule: a write needs Claude or the yes card); None for a read, which has no restriction. A write
    that an App may run (`calls.APP_WRITES`, P1577) is listed by its caller, not here: the person's press on Keep on a shown preview is its yes."""
    return None if set(effects) == {READS} else ["model"]
