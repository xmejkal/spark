"""
compare-design as an Operation on the core (P2064): does the design that was built keep the rules that were written? `compare_design.py`
is its CLI. The check is `rules_check`, which says why it exists. A stale build is refused here, once, before the rules are read. Its
`--json` is the document the script always printed.
"""

from pathlib import Path

from spark.checks import check_codes
from spark.checks.lone_check import refused
from spark.checks.rules_check import compare, render
from platform_base.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN, PROBLEMS
from platform_base.core.renderers import JsonDocument
from platform_base.core.result import Finding, OperationResult
from spark.design import built_circuit

# --- MVP ---
#: The `--help` text: what a run alone cannot read (P2116).
DETAILS = ("Run alone, it reads no part records: a must_not_float pin pulled to a supply that tscircuit does not flag (MOTOR6V) reads "
           "as floating, and no pull-up's voltage is compared. check_all.py --project reads the records.")


class CompareDesign(Operation):
    """
    Operation: a built circuit against the rules written for it (`rules_check.compare`). Its data is the dict the script prints with
    --json, its lines the text. A circuit or rules that are missing or refused, a rules file that states no rule, or a stale build, is
    one could-not-run Finding; each rule the board breaks is a problem. It reads files only.
    """

    name = "compare-design"
    serves = ("story-check-my-own-design",)
    summary = "Compare written rules against the design that was built."
    details = DETAILS
    arguments = (Argument(("circuit",), "circuit", str, "the built netlist, usually dist/board/circuit.json. " + built_circuit.REFUSED_HELP, path_token=0, required=True),
                 Argument(("--rules",), "rules", str, "JSON naming what to check (default: .spark/rules.json); a file that is refused (no finite number, below its lowest, "
                          "or physics of the wrong shape) exits 2", path_token=0),
                 COMMON_ARGUMENTS["json"]._replace(help="the result as data, for a caller that is not a person"))
    effects = (READS,)
    project_places = ()  # it takes no project folder: the files are its own arguments
    json_renderer = JsonDocument
    #: The keys of an answer that looked; a refusal holds `tool`, `status` and `reason`, and the fix of its code when it has one.
    data_keys = ("tool", "status", "design", "checked", "problems")

    def run(self, circuit, rules=None, *, outside):
        stale = built_circuit.build_refusal(circuit)
        result = {"tool": "compare_design", "status": COULD_NOT_RUN, "reason": stale} if stale else compare(circuit, rules or Path(circuit).parent.parent.parent / ".spark/rules.json")
        found = [refused(result["reason"])] if "reason" in result else [
            Finding.of(PROBLEMS, one["subject"], check_codes.CHECK_FOUND_PROBLEMS, "[%s] %s" % (one["rule"], one["detail"])) for one in result["problems"]]
        return OperationResult(result, found, lines=render(result).split("\n"))
# --- end MVP ---
