"""
check-footprints as an Operation on the core (P2064): will this board be buildable, and will the parts go in it?
`check_footprints.py` is its CLI. The check is `build_check`, which says why it exists. A stale build is refused here, once,
before the circuit is read. Its `--json` is the document the script always printed: one line for a refusal, else indented.
"""

import json

from spark.checks import check_codes
from spark.checks import build_check
from spark.checks.lone_check import found_in, refused
from platform_base.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN
from platform_base.core.renderers import JsonDocument
from platform_base.core.result import OperationResult, Refusal
from spark.design import built_circuit


# --- MVP ---
class RefusalOrDocument(JsonDocument):
    """Renderer: a refusal (`message` and `code`) as one line, the answer of a run as the indented document, as the script printed them, and a crash (no data) as nothing."""

    @staticmethod
    def render(result, tool, op):
        return json.dumps(result.data) if result.data and "message" in result.data else JsonDocument.render(result, tool, op)


class CheckFootprints(Operation):
    """
    Operation: the findings of `build_check.run` over a built circuit and the rules that say what the board house can make.
    Its data is the dict the script prints with --json, its lines the text. A circuit that is missing, stale or not JSON, and
    a rules file that is missing or refused, is one could-not-run Finding. It reads files only.
    """

    name = "check-footprints"
    serves = ("story-check-the-design",)
    summary = "Check that a board can actually be built and populated."
    arguments = (Argument(("circuit",), "circuit", str, "the built netlist, usually dist/board/circuit.json. " + built_circuit.REFUSED_HELP, path_token=0, required=True),
                 Argument(("--rules",), "rules", str, "the project's .spark/rules.json, whose `fabrication` section says what ITS board house can make "
                          "(a value that is no finite number or is below its lowest is refused: exit 2)", path_token=0),
                 COMMON_ARGUMENTS["json"]._replace(help="the result as data"))
    effects = (READS,)
    project_places = ()  # it takes no project folder: the files are its own arguments
    json_renderer = RefusalOrDocument
    #: The keys of an answer that looked; a refusal holds `tool`, `status`, `message` and `code` only.
    data_keys = ("tool", "status", "findings")

    def run(self, circuit, rules=None, *, outside):
        path, refusal = build_check.built_design(circuit)
        refusal = refusal or built_circuit.build_refusal(path)
        asked, why = (None, None) if refusal else build_check.rules_asked(rules)
        refusal = refusal or why
        if not refusal:
            try:
                elements = json.loads(path.read_text())
            except ValueError as broken:  # P688: a circuit that is not JSON is a refusal, not a traceback
                refusal = Refusal("%s is not JSON: %s" % (path.name, broken), check_codes.CIRCUIT_NOT_JSON)
        if refusal:
            said = {"tool": "check_footprints", "status": COULD_NOT_RUN, "message": str(refusal), "code": refusal.code}
            return OperationResult(said, [refused(refusal)], lines=[str(refusal)])
        found = build_check.run(elements, rules=asked)
        rows = [one.as_data() for one in found]
        result = OperationResult(None, found_in(rows), lines=build_check.render(found, path.name).split("\n"))
        return result._replace(data={"tool": "check_footprints", "status": result.status(), "findings": rows})
# --- end MVP ---
