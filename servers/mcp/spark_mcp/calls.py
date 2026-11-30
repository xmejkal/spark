"""
The spark side of the MCP server, with no SDK (P1302): the allow-list, the tools it lists, one call and the App's file.
`__main__` only wires these to the SDK. A call runs through the core's `CatalogueRunner`, so the values are checked and
the answer masked there; this module maps names, maps the envelope to what MCP sends, and serves the `ui://` file.
Everything printed goes to stderr: stdout carries protocol frames only.
"""

import sys
from pathlib import Path

from spark import operation_catalogue
from spark.core import codes, outcomes
from spark.core.catalogue_runner import CatalogueRunner, RunPolicy
from spark.core.events import TerminalReporter
from spark.core.renderers import full_envelope
from spark.core.result import Finding, OperationResult
from spark.records.paths_privacy import paths_privacy

from spark_mcp.tools import hints_of

#: The Operations this server serves, by name. P1394 widens the server by editing this one tuple.
ALLOW = ("show-layout",)
#: The App that draws an Operation's answer, by Operation: the tool's `_meta.ui.resourceUri`. Beside ALLOW, so a wider
#: server edits both and nothing else.
APP_FOR = {"show-layout": "ui://spark/viewer.html"}
APP_URI = APP_FOR["show-layout"]
APP_MIME = "text/html;profile=mcp-app"
#: The App's one committed file (`bun screens/build_app.ts` writes it): a person with no bun still serves it.
APP_HTML = Path(__file__).resolve().parents[3] / "screens" / "app" / "viewer.html"
#: The envelope's `tool`: this server's name.
TOOL = "spark-mcp"
#: The one argument a call must give: there is no default project, and the server's working folder is never read.
REQUIRED = ("project",)
#: The key of the picture in the envelope's data. Claude's text leaves it out, because it is 20 to 66 KB.
SVG_KEY = "svg"
NO_PROJECT_SENTENCE = "%s: the call names no project, and this server never reads its own working folder"
NO_PROJECT_FIX = "call again with `project`: the absolute path of the project folder, the one that holds requirements.json"


def runner():
    """The CatalogueRunner of this server: its slice of the catalogue, the area's outside builder, stderr for events and
    the paths' mask on every run."""
    registry = {op: operation_catalogue.CATALOGUE[op] for op in ALLOW}
    return CatalogueRunner(registry, operation_catalogue.outside_builder_for, TerminalReporter(sys.stderr),
                           RunPolicy(privacy_for=paths_privacy), TOOL)


def listed():
    """The tools of the allow-list: the rows of `runner().describe()`, which say what `--describe` says, and the hints
    and `_meta` that MCP adds."""
    classes = runner().registry
    tools = []
    for row in runner().describe()["operations"]:
        schema = {"type": "object", "properties": row["arguments"], "additionalProperties": False, "required": list(REQUIRED)}
        tool = {"name": row["op"], "description": row["summary"], "inputSchema": schema, "annotations": hints_of(classes[row["op"]].effects)}
        if row["op"] in APP_FOR:
            tool["_meta"] = {"ui": {"resourceUri": APP_FOR[row["op"]]}}
        tools.append(tool)
    return tools


def _refused(name, sentence, fix):
    result = OperationResult(findings=[Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, sentence, fix)])
    return full_envelope(result, TOOL, name)


def _for_claude(envelope):
    """The envelope without `data.svg`: the text Claude reads."""
    data = envelope.get("data")
    if not isinstance(data, dict):
        return envelope
    return dict(envelope, data={key: value for key, value in data.items() if key != SVG_KEY})


def result_of(name, given):
    """(the text for Claude, the full envelope for the App, is_error) of one call. The text is the envelope without
    `data.svg`; the App gets the picture too, from the one run, which asks for it. `is_error` is true on could-not-run.
    A call with no project is refused with a fix, before any run."""
    values = {} if given is None else given
    if name in ALLOW and isinstance(values, dict) and not all(values.get(key) for key in REQUIRED):
        envelope = _refused(name, NO_PROJECT_SENTENCE % name, NO_PROJECT_FIX)
    else:
        if name in ALLOW and isinstance(values, dict):
            values = dict(values, **{SVG_KEY: True})
        answer = runner().run(name, values)
        for line in answer.diagnostics:
            print(line, file=sys.stderr)
        envelope = answer.envelope
    return outcomes.dumps(_for_claude(envelope)), envelope, envelope["status"] == outcomes.COULD_NOT_RUN


def app_html(uri, bundle=APP_HTML):
    """The App's file for `uri` (`bundle`, a test's swap), or a ValueError for any other uri."""
    if uri not in APP_FOR.values():
        raise ValueError("no such resource: %s" % uri)
    if not bundle.is_file():
        raise FileNotFoundError("the App's bundle is missing: build it with `bun screens/build_app.ts`")
    return bundle.read_text(encoding="utf-8")
