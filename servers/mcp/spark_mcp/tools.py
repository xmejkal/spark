"""
The MCP tools of spark's Operations, as plain dicts: no SDK here, so the spark side tests without it. `tools_of` maps
the rows of `DescribeOperations` (`op`, `summary`) with the Operation classes (their `input_schema` and full effects:
the rows print `network` for `fetches` and leave `reads`, `runs`, `asks` and `board` out, so they cannot give the hints).
"""

READS, DELETES, FETCHES = "reads", "deletes", "fetches"


def hints_of(effects):
    """The MCP annotations of an Operation's effects: `readOnlyHint` for `reads` alone, `destructiveHint` for `deletes`,
    `openWorldHint` for `fetches`. Each is said, true or false."""
    effects = set(effects)
    return {"readOnlyHint": effects == {READS}, "destructiveHint": DELETES in effects, "openWorldHint": FETCHES in effects}


def tools_of(rows, classes):
    """One MCP tool dict per row: `name`, `description` (the row's summary), `inputSchema` (the Operation's own
    `input_schema()`) and `annotations` (`hints_of` its `effects`). `classes` maps an op to its Operation class."""
    return [{"name": row["op"], "description": row["summary"], "inputSchema": classes[row["op"]]().input_schema(),
             "annotations": hints_of(classes[row["op"]].effects)} for row in rows]
