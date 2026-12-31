"""
check-bom as an Operation on the core (P2064): does the fab package order the parts the schematic actually specifies?
`check_bom.py` is its CLI. The check is `order_check`, which says why it exists. A stale build is refused first, here,
and its `--json` is the envelope: its Findings are the refusal or each problem.
"""

from pathlib import Path

from spark.checks import check_codes
from spark.checks.lone_check import refused
from spark.checks.order_check import (BOM_NAME, check_design_warnings, check_duplicate_parts, check_missing_parts,
                                      order_rows_after)
from platform_base.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation
from platform_base.core.outcomes import PROBLEMS
from platform_base.core.result import Finding, OperationResult
from spark.design import built_circuit


# --- MVP ---
class CheckBom(Operation):
    """
    Operation: the problems of a fab package's bom.csv against the schematic: a supplier part ordered for two values, a
    value nobody can source, and the design's own warnings that are fatal at fab. Its lines are the text the CLI prints.
    A package or a circuit that cannot be read, or a stale build, is one could-not-run Finding. It reads files only.
    """

    name = "check-bom"
    serves = ("story-order-a-board",)
    summary = "Check that a fab package orders the parts the schematic specifies."
    arguments = (Argument(("package",), "package", str, "the exported fab package, e.g. board-gerbers.zip", path_token=0, required=True),
                 Argument(("--circuit",), "circuit", str, "the built netlist, for warnings that are fatal at fab. " + built_circuit.REFUSED_HELP, path_token=0),
                 COMMON_ARGUMENTS["json"])
    effects = (READS,)
    project_places = ()  # it takes no project folder: the files are its own arguments
    #: The keys of an answer that looked; a refusal has no data.
    data_keys = ("checked",)

    def run(self, package, circuit=None, *, outside):
        stale = built_circuit.build_refusal(circuit) if circuit else None
        rows, refusal = (None, stale) if stale else order_rows_after(circuit, Path(package))
        if refusal:
            return OperationResult(None, [refused(refusal)], lines=[str(refusal)])
        problems = check_duplicate_parts(rows) + check_missing_parts(rows) + (check_design_warnings(Path(circuit)) if circuit else [])
        lines = ["%s: %d line(s) checked against the design" % (BOM_NAME, len(rows))]
        lines += (["", "%d problem(s) — this package would build a different circuit:" % len(problems), ""] + ["  - %s" % one for one in problems]
                  if problems else ["   the order matches the schematic."])
        return OperationResult({"checked": len(rows)}, [Finding.of(PROBLEMS, None, check_codes.CHECK_FOUND_PROBLEMS, one) for one in problems], lines=lines)
# --- end MVP ---
