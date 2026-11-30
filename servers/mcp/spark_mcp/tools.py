"""The MCP annotations of an Operation's effects, as plain dicts: no SDK here, so the spark side tests without it. The
effect words are the core's own (`spark.core.operation`), never defined again."""

from spark.core.operation import DELETES, FETCHES, READS


def hints_of(effects):
    """The MCP annotations of an Operation's effects: `readOnlyHint` for `reads` alone, `destructiveHint` for `deletes`,
    `openWorldHint` for `fetches`. Each is said, true or false."""
    effects = set(effects)
    return {"readOnlyHint": effects == {READS}, "destructiveHint": DELETES in effects, "openWorldHint": FETCHES in effects}
