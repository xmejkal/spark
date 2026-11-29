"""
The read of a finished build (P1380): the circuit that `check_spine.py --keep` wrote, the design it was built from and the
resistors the circuit holds, for a plan that lays the circuit out on a board of holes. `read_built` refuses a build that
is missing, stale, failed or unreadable with a `NotBuiltError` whose code is one of `design_codes`. It knows no kind of
board: the breadboard's sheet and a perfboard's plan both read the build from here.
"""

import collections
import json
import re
from pathlib import Path

from spark.design import board_components
from spark.design import circuit_ends
from spark.design import design_codes
from spark.design import loader

#: Where the build keeps what it built, relative to the project (`check_spine.py … --keep .`).
CIRCUIT = Path("dist") / "board" / "circuit.json"
#: What a build that finished was built from, written beside its circuit by `check_spine --keep` (the refuter, P191).
BUILT_FROM = CIRCUIT.parent / "built-from.json"
#: The component every generated design calls its dev board (emit_board, the converter's BOARD mapping).
BOARD_COMPONENT = "Mcu"

#: Value: what one finished build gives a plan: the design (what `loader.load` gives), the circuit's elements, and its
#: resistors ({component name: (tag, value, purpose)}, `circuit_ends.resistors_of`).
BuiltCircuit = collections.namedtuple("BuiltCircuit", "design circuit resistors")


class NotBuiltError(Exception):
    """Error: there is no built circuit to read, or it is not this design's. `code` (design_codes) says which."""

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def _check_fresh(circuit, design_parts, circuit_path, requirements_path):
    """Refuse a circuit that is not a finished build of this design: not a circuit, a failed build, a build of other
    requirements (the board swapped, a part added), or one that never recorded what it was built from."""
    again = "build again: `check_spine.py %s --keep .`" % requirements_path.name
    built_from = circuit_path.parent / BUILT_FROM.name
    if not built_from.is_file():
        raise NotBuiltError("%s records no finished build (no %s beside it): %s" % (circuit_path, BUILT_FROM.name, again),
                            design_codes.NOT_BUILT)
    try:
        recorded = json.loads(built_from.read_text()).get("requirements")
        current = json.loads(requirements_path.read_text())
    except (ValueError, AttributeError) as broken:
        raise NotBuiltError("%s cannot be read (%s): %s" % (built_from, broken, again),
                            design_codes.BUILD_UNREADABLE) from broken
    if recorded != current:
        raise NotBuiltError("%s was built from other requirements than %s: %s" % (circuit_path, requirements_path.name, again),
                            design_codes.BUILT_FROM_OTHER_REQUIREMENTS)
    if not isinstance(circuit, list) or not all(isinstance(element, dict) for element in circuit):
        raise NotBuiltError("%s is not a built circuit: %s" % (circuit_path, again), design_codes.BUILD_UNREADABLE)
    failed = sorted({e["type"] for e in circuit if re.fullmatch(r"source_\w+_error", e.get("type") or "")})
    if failed:
        raise NotBuiltError("the last build failed (%s): %s" % (", ".join(failed), again), design_codes.BUILD_FAILED)
    wanted = ({BOARD_COMPONENT} | {board_components.component_name(part) for part in design_parts}
              | set(circuit_ends.passives(design_parts)))
    built = {e["name"] for e in circuit if e.get("type") == "source_component"
             and e.get("ftype") in ("simple_chip", "simple_resistor")}
    if wanted != built:
        raise NotBuiltError("%s was built from other requirements (in the build only: %s; in the file only: %s): %s"
                            % (circuit_path, ", ".join(sorted(built - wanted)) or "nothing",
                               ", ".join(sorted(wanted - built)) or "nothing", again),
                            design_codes.BUILT_FROM_OTHER_REQUIREMENTS)


def read_built(requirements_path, circuit_path=None):
    """BuiltCircuit for a requirements file whose project has been built with --keep, or for the circuit at
    `circuit_path`. It raises NotBuiltError when the build is missing, stale, failed or unreadable."""
    requirements_path = Path(requirements_path)
    circuit_path = Path(circuit_path) if circuit_path else requirements_path.resolve().parent / CIRCUIT
    if not circuit_path.is_file():
        raise NotBuiltError("nothing is built at %s yet: run `check_spine.py %s --keep .` first"
                            % (circuit_path, requirements_path.name), design_codes.NOT_BUILT)
    design = loader.load(requirements_path)
    try:
        circuit = json.loads(circuit_path.read_text())
    except ValueError as broken:
        raise NotBuiltError("%s is not JSON (%s): build again" % (circuit_path, broken), design_codes.BUILD_UNREADABLE) from broken
    _check_fresh(circuit, design.parts, circuit_path, requirements_path)
    return BuiltCircuit(design, circuit, circuit_ends.resistors_of(circuit, design.parts))
