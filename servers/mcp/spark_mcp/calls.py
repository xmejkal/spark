"""
The spark side of the thin server, with no SDK: the allow-list, the tools it lists and one call. `__main__` only wires
these to the SDK. The scripts of the repository go on `sys.path` here, as parts.py does.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))

from spark import operation_catalogue  # noqa: E402
from spark.core import codes, outcomes  # noqa: E402
from spark.core.cli import run_operation, values_of  # noqa: E402
from spark.core.describe_operations import DescribeOperations  # noqa: E402
from spark.core.events import TerminalReporter  # noqa: E402
from spark.core.operation import JSON_DEST  # noqa: E402
from spark.core.outside import build_bare_outside_world  # noqa: E402
from spark.core.renderers import FullEnvelope  # noqa: E402
from spark.core.result import Finding, OperationResult  # noqa: E402

from spark_mcp.tools import tools_of  # noqa: E402

#: The ops this step serves: each is in the catalogue, has `reads` alone and no `privacy_for` (a test pins all three).
ALLOW = ("list-boards", "needs")
#: The envelope's `tool`, as parts.py names it.
TOOL = "parts"


def allowed():
    """The allow-list's slice of the catalogue, op to class, in the list's order."""
    return {op: operation_catalogue.CATALOGUE[op] for op in ALLOW}


def listed():
    """The tools of the allow-list: `tools_of` over the rows of `DescribeOperations` for its slice."""
    classes = allowed()
    rows = DescribeOperations(classes).run(outside=None).data["operations"]
    return tools_of(rows, classes)


def values_for(operation, given):
    """The values of `operation.run` for a tool call's `arguments`: the parser's defaults, each given dest converted
    to its Argument's kind, and the Operation's own flag on. An unknown name raises KeyError."""
    values, _ = values_of(operation, [])
    values.pop(JSON_DEST, None)
    own = {argument.dest: argument for argument in operation.arguments}
    for dest, value in (given or {}).items():
        values[dest] = value if own[dest].kind is bool or value is None else own[dest].kind(value)
    for argument in operation.arguments:
        if "--" + operation.name in argument.flags:
            values[argument.dest] = True if argument.kind is bool else values[argument.dest]
    return values


def _refused(name, sentence):
    result = OperationResult(findings=[Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT, sentence, "the tool's inputSchema lists the arguments")])
    return FullEnvelope.render(result, TOOL, name), True


def call(name, given):
    """(the envelope text, is_error) of one call: the core's `run_operation`, rendered by FullEnvelope. `isError` is
    true on could-not-run only. A name off the allow-list or a bad argument is a could-not-run envelope."""
    if name not in ALLOW:
        return _refused(name, "%s: not a tool of this server" % name)
    operation = allowed()[name]()
    try:
        values = values_for(operation, given)
    except (KeyError, TypeError, ValueError) as bad:
        return _refused(name, "%s: bad argument %s" % (name, bad))
    reporter = TerminalReporter(sys.stderr)
    result = run_operation(operation, values, build_outside=lambda effects: build_bare_outside_world(None, effects, reporter))
    return FullEnvelope.render(result, TOOL, name), result.status() == outcomes.COULD_NOT_RUN
