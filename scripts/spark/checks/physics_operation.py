"""
check-physics as an Operation on the core (P2064): does the built board obey physics, or only itself? `check_physics.py` is
its CLI. The check is `physics_check`, which says why it exists. A stale build is refused here, once, before the rules are
read. Its `--json` is the document the script always printed.
"""

from spark.checks.lone_check import found_in, refused
from spark.checks.physics_check import refused_run, render, run_on_files
from platform_base.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation
from platform_base.core.renderers import JsonDocument
from platform_base.core.result import OperationResult
from spark.design import built_circuit


# --- MVP ---
class CheckPhysics(Operation):
    """
    Operation: a built circuit against the rules that name its rails, currents and voltages (`physics_check.run_on_files`). Its
    data is the dict the script prints with --json, its lines the text. A circuit or rules that are missing or refused, or a
    stale build, is one could-not-run Finding. It reads files only.
    """

    name = "check-physics"
    serves = ("story-refuse-a-wrong-board",)
    summary = "Check a built board against physics rather than against itself."
    arguments = (Argument(("circuit",), "circuit", str, "the built netlist, usually dist/board/circuit.json. " + built_circuit.REFUSED_HELP, path_token=0, required=True),
                 Argument(("--rules",), "rules", str, "JSON naming rails, currents and voltages. Run alone, physics "
                          "reads no part records, so a pull-up counts only to a net tscircuit marks as power, no resistor clears by the rail-span bound and no bus line or analogue input is named as not examined; "
                          "check_all --project reads them. A top level that is no object, a value that is no finite number or is below its lowest, or physics of the wrong shape: exit 2, naming the file", path_token=0),
                 COMMON_ARGUMENTS["json"]._replace(help="the result as data"))
    effects = (READS,)
    project_places = ()  # it takes no project folder: the files are its own arguments
    json_renderer = JsonDocument
    #: The keys of an answer that looked; a refusal holds `tool`, `status` and `reason` only.
    data_keys = ("tool", "status", "design", "findings")

    def run(self, circuit, rules=None, *, outside):
        stale = built_circuit.build_refusal(circuit)
        result = refused_run(stale) if stale else run_on_files(circuit, rules)
        found = [refused(result["reason"])] if "reason" in result else found_in(result["findings"])
        return OperationResult(result, found, lines=render(result).split("\n"))
# --- end MVP ---
