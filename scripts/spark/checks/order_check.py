"""
Does the fab package order the parts the schematic actually specifies?

    check_bom.py board-gerbers.zip
    check_bom.py board-gerbers.zip --circuit dist/board/circuit.json

Nothing else compares these two. The smart bin's own gate, `make check`, proves the firmware, the
board, the bench scripts and the simulation agree — and every one of those reads the *design*. The BOM
is the one artifact that leaves the design behind and becomes an order, and it was never checked against
anything.

It needed to be. In the exported package, `SenseFilterCap` (1uF) and the four 100nF decoupling
capacitors were all assigned LCSC part **C14663**. One part number cannot be two capacitances, so
at least one of those five components would have arrived wrong — and the 1uF is the one the
design's own comment says sets the sense filter's corner at 159 Hz. With 100nF it is 1.6 kHz, and
the stall detector averages PWM ripple instead of motor current.

The checks here are deliberately the ones that need no supplier lookup, so they run offline and
cannot rot when a catalogue changes:

  * one supplier part number used for two different values is a contradiction on its face;
  * a supplier footprint that disagrees with the footprint in the design is tscircuit telling you
    the part it matched is not the part you drew;
  * a passive with a value but no supplier part is an unbuildable line in the order;
  * a three-pin semiconductor with no supplier part at all, because its FOOTPRINT does not
    say which pad is the gate. That one is not hypothetical: this project's high-side switch
    was drawn as a bare `sot23` with no part number, and the tool bound pad 1 to the drain
    while every real SOT-23 P-FET is gate, source, drain. Fitting any actual part would have
    put the load on the gate and a GPIO on the drain. It had no VALUE either, so the rule
    above exempted it.

What it deliberately does NOT do is claim a part number is correct. Proving that needs the
supplier's catalogue, and a check that silently stops verifying when a network call fails is
worse than no check.
"""

import csv
import io
import json
import zipfile
import zlib
from pathlib import Path

from spark.checks import check_codes
from spark.core.result import Refusal
from spark.design import built_circuit

BOM_NAME = "bom.csv"

#: Design warnings that stop being warnings once the package is an order.
FATAL_AT_FAB = ("supplier_footprint_mismatch_warning",)


# --- MVP --- (P693)
class PackageError(Exception):
    """Error: a fab package this check cannot read an order from. `code` (check_codes) says why."""

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def read_bom(package: Path):
    """Value: the rows of the package's bom.csv. Raises PackageError when it holds none (P688's item 3), or when it is no
    zip or its bom.csv is not text (P117)."""
    try:
        with zipfile.ZipFile(package) as archive:
            names = [n for n in archive.namelist() if n.endswith(BOM_NAME)]
            if not names:
                raise PackageError("no %s in %s" % (BOM_NAME, package.name), check_codes.NO_BOM_IN_PACKAGE)
            text = archive.read(names[0]).decode()
    except (zipfile.BadZipFile, zlib.error, UnicodeDecodeError) as broken:
        raise PackageError("%s cannot be read as a fab package: %s" % (package.name, broken), check_codes.PACKAGE_UNREADABLE) from broken
    return list(csv.DictReader(io.StringIO(text)))


def order_rows(package: Path):
    """Value: (the rows of the package's bom.csv, None), or (None, the Refusal that says why there are none)."""
    if not package.is_file():
        return None, Refusal("no fab package at %s — export it first" % package, check_codes.NO_PACKAGE)
    try:
        return read_bom(package), None
    except PackageError as unreadable:
        return None, Refusal(str(unreadable), unreadable.code)


def order_rows_after(circuit, package: Path):
    """`order_rows`, but (None, the Refusal of a stale build) first when `circuit` (a path, or None) is one (P2120).
    shortcut: each lone check calls build_refusal itself, move it into the Operation when P2064 #2927 lands."""
    if circuit and (stale := built_circuit.build_refusal(circuit)):
        return None, stale
    if circuit:  # P117: check_design_warnings raised on a circuit it could not read, after the package was read
        try:
            elements = json.loads(Path(circuit).read_text())
        except OSError:
            return None, Refusal("no circuit at %s, so the design's own fab warnings cannot be read" % circuit, check_codes.NO_CIRCUIT)
        except ValueError as broken:
            return None, Refusal("%s is not valid JSON: %s" % (circuit, broken), check_codes.CIRCUIT_NOT_JSON)
        if not isinstance(elements, list):
            return None, Refusal("%s holds no list of circuit elements" % circuit, check_codes.CIRCUIT_NOT_JSON)
    return order_rows(package)
# --- end MVP ---


def check_duplicate_parts(rows):
    """One supplier part number standing for two different values cannot be right."""
    problems = []
    values_by_part = {}
    for row in rows:
        part = (row.get("JLCPCB Part #") or "").strip()
        value = (row.get("Value") or "").strip()
        if not part or not value:
            continue
        values_by_part.setdefault(part, {}).setdefault(value, []).append(row["Designator"])

    for part, by_value in sorted(values_by_part.items()):
        if len(by_value) > 1:
            detail = "; ".join(
                "%s = %s" % (", ".join(sorted(designators)), value)
                for value, designators in sorted(by_value.items()))
            problems.append(
                "supplier part %s is ordered for %d different values: %s. "
                "At most one of them can be the part that arrives."
                % (part, len(by_value), detail))
    return problems


#: Packages whose FOOTPRINT does not say what each pad does, so the part number is the only
#: thing that can. A 0603 is symmetric and a header is mechanical — either is safe to fit from
#: the drawing alone. A three-pin semiconductor is not: SOT-23 MOSFETs are gate-source-drain,
#: SOT-23 BJTs are base-emitter-collector, and a regulator is something else again.
SEMICONDUCTOR_PACKAGES = (
    "sot23", "sot-23", "sot223", "sot-223", "sot89", "sot323", "sot363",
    "sod123", "sod323", "sod523", "to220", "to-220", "to252", "dpak", "to92", "to-92",
)


def check_missing_parts(rows):
    """
    A line with a value nobody can source.

    Deliberately keyed on having a VALUE rather than on a list of component names. Hand-fitted
    things — plug-in modules, connectors, a header — carry no value, and a part the designer
    marked as not-placed is not in the BOM at all. So "has a value but no supplier part" is
    exactly the unbuildable line, on any project, with nothing to configure.

    The first version of this carried a regex of one project's component names. It was dead
    code: every designator it listed was already skipped for having no value.
    """
    problems = []
    for row in rows:
        supplier = (row.get("JLCPCB Part #") or "").strip()
        value = (row.get("Value") or "").strip()
        footprint = (row.get("Footprint") or "").strip().lower()

        if value and not supplier:
            problems.append(
                "%s has a value (%s) but no supplier part, so it cannot be ordered or placed"
                % (row["Designator"], value))
        elif not supplier and any(package in footprint for package in SEMICONDUCTOR_PACKAGES):
            # The exemption above is for hand-fitted things whose footprint says everything:
            # a header, a connector, a module. A semiconductor is the opposite — its FOOTPRINT
            # does not say which pad is the gate. A real SOT-23 P-FET is gate-source-drain, and
            # the tool that drew this board bound pad 1 to the drain, so fitting any actual part
            # puts the load on the gate and a GPIO on the drain. Nothing else catches that,
            # because the line has no value either and so was exempt from the rule above.
            problems.append(
                "%s is a %s with no supplier part. Its footprint does not say which pad is "
                "which — a SOT-23 MOSFET is gate, source, drain in an order the package does "
                "not encode — so until a real part is named, nothing can check that the design "
                "connects to the pads that part actually has"
                % (row["Designator"], footprint))
    return problems


def check_design_warnings(circuit_path: Path):
    """
    Warnings the design already emitted that are fatal once this becomes an order.

    A missing circuit raises rather than returning nothing. It returned `[]`, so a mistyped path
    dropped every fatal-at-fab warning in silence — and the test named
    `test_a_missing_circuit_is_not_treated_as_clean` asserted precisely that empty list, under a
    comment saying it must not report zero problems as if it had looked. The name was right and
    the assertion was its opposite.
    """
    if not circuit_path.is_file():
        raise FileNotFoundError(
            "no circuit at %s, so the design's own fab warnings were never read" % circuit_path)
    problems = []
    for element in json.loads(circuit_path.read_text()):
        if element.get("type") in FATAL_AT_FAB:
            problems.append("the design itself warns: %s" % element.get("message", element["type"]))
    return problems
