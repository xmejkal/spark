"""The MCP annotations of an Operation's effects, as plain dicts: no SDK here, so an app's side tests without it. The
effect words are the core's own (`platform_base.core.operation`), never defined again."""

from platform_base.core.operation import DELETES, FETCHES, READS, WRITES


def hints_of(effects, read=None, adds=False):
    """The MCP annotations of an Operation's effects: `readOnlyHint` for `reads` alone, or what `read` says when the
    caller's policy decides which runs are reads; `destructiveHint` for `writes` or `deletes` (the SDK's text: false means
    only additive updates, and a write replaces a kept edit), unless `adds`, a write that only adds a record;
    `openWorldHint` for `fetches`. Each is said, true or false. A dry run's effects are `reads` alone, so its hints say
    read-only."""
    effects = set(effects)
    return {"readOnlyHint": effects == {READS} if read is None else read,
            "destructiveHint": not adds and bool(effects & {WRITES, DELETES}), "openWorldHint": FETCHES in effects}
