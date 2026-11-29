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

from spark_mcp.tools import hints_of, tools_of  # noqa: E402

#: The ops this step serves: each is in the catalogue, has `reads` alone and no `privacy_for` (a test pins all three).
ALLOW = ("list-boards", "needs")
#: The envelope's `tool`, as parts.py names it.
TOOL = "parts"

# The spike's screen (P1302 C4): one tool that returns a fixed mock, never a spark call.
SCREENS = Path(__file__).resolve().parents[3] / "screens"
MOCK_TOOL = "show-breadboard-mock"
MOCK_SVG = SCREENS / "tests" / "fixtures" / "button-light-xiao.svg"
APP_URI = "ui://spark/screens.html"
APP_MIME = "text/html;profile=mcp-app"
APP_HTML = SCREENS / "dist" / "app.html"
MOCK_TEXT = "A mock breadboard sheet of the button-light-xiao fixture. It is a mock, no spark call was made."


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


def spike_tools():
    """The spike's one tool beside the allow-list: no arguments, read only, bound to the App's `ui://` resource."""
    return [{"name": MOCK_TOOL, "description": "Show a mock breadboard sheet in an App (a fixture, no spark call).",
             "inputSchema": {"type": "object", "properties": {}}, "annotations": hints_of(("reads",)),
             "_meta": {"ui": {"resourceUri": APP_URI}}}]


def result_of(name, given):
    """(text, structured content or None, is_error) of one call: the mock tool, else `call` for the allow-list."""
    if name == MOCK_TOOL:
        return MOCK_TEXT, {"svg": MOCK_SVG.read_text(encoding="utf-8")}, False
    text, is_error = call(name, given)
    return text, None, is_error


def screens_html():
    """The App's one built file (`bun screens/build_app.ts` writes it)."""
    if not APP_HTML.is_file():
        raise FileNotFoundError("build it first: bun screens/build_app.ts")
    return APP_HTML.read_text(encoding="utf-8")
