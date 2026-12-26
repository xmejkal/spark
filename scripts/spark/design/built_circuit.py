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

from platform_base.core.result import Refusal
from spark.records import build_record
from spark.design import board_components
from spark.design import circuit_ends
from spark.design import design_codes
from spark.design import loader
from spark.records import board_records
from spark.records import check_record
from spark.records import store
from spark.sourcing import part_records

#: Where the build keeps what it built, relative to the project (`check_spine.py … --keep .`).
CIRCUIT = Path("dist") / "board" / "circuit.json"
#: What a build that finished was built from, written beside its circuit by `check_spine --keep` (the refuter, P191).
BUILT_FROM = CIRCUIT.parent / "built-from.json"
#: The key of built-from.json that holds {name: sha256} of each part record and the board record the build read (P2111).
RECORDS_SHA256 = "records_sha256"
#: The component every generated design calls its dev board (emit_board, the converter's BOARD mapping).
BOARD_COMPONENT = "Mcu"

#: Value: what one finished build gives a plan: the design (what `loader.load` gives), the circuit's elements, and its
#: resistors ({component name: (tag, value, purpose)}, `circuit_ends.resistors_of`).
BuiltCircuit = collections.namedtuple("BuiltCircuit", "design circuit resistors")


#: Value: one record whose file is not the one the build read: `kind` "part" or "board", its id, and `layer`, the words of the
#: file that wins now ("the project copy parts/x.json", "spark's record ...", "the shelf's record ...", or "gone").
DifferingRecord = collections.namedtuple("DifferingRecord", "kind record_id layer")

AGAIN = "build again in the project folder: `check_spine.py requirements.json --keep .`"
RECORDS_DIFFER_MESSAGE = "%s from the %s %s was built with: " + AGAIN
RECORDS_UNKNOWN_MESSAGE = "%s was built before spark kept record fingerprints: build again in the project folder to check it: `check_spine.py requirements.json --keep .`"
RECORDS_UNREADABLE_MESSAGE = "%s has record fingerprints in built-from.json that cannot be read: " + AGAIN
#: The sentence that a check's help adds (P2120): a check that reads a built circuit refuses a stale one, as the sheet does.
REFUSED_HELP = ("A circuit in `dist/<board>/` beside a requirements.json is refused when it is a stale build of it, with the "
                "sentence and the code of the breadboard sheet; with no requirements.json it is read as given, and its build is not checked.")
LAYER_WORDS = {"": "the project copy ", "store:": "the shelf's record ", "spark:": "spark's record "}


class NotBuiltError(Exception):
    """Error: there is no built circuit to read, or it is not this design's. `code` (design_codes) says which."""

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def _current_records(project, requirements):
    """[(kind, record id, name of the file that wins now or None)] of the board record and each part record the requirements
    name. None is a record that no layer holds now (a board with no id either gives its id as None)."""
    found = []
    try:
        found.append(("board", requirements.get("board"), board_records.definition_path(project, requirements.get("board"))))
    except board_records.BoardError:
        found.append(("board", requirements.get("board"), None))
    for part_id in sorted({part_id for part_id, _ in loader.requested_parts(requirements)}):
        try:
            found.append(("part", part_id, part_records.definition_path(part_id, project)))
        except part_records.PartError:
            found.append(("part", part_id, None))
    return [(kind, path.stem if path else record_id, path and _name(project, path)) for kind, record_id, path in found]


def _name(project, path):
    """The name of a record file (`check_record.input_name`); with no project around the design, spark's own folder is the
    project, and its records are named `spark:`, so that a folder that becomes a project later names them the same."""
    name = check_record.input_name(project, path)
    return "spark:" + name if loader.is_library(project) and not name.startswith("spark:") else name


def hash_records(project, requirements):
    """{name: sha256} of the board record and each part record the requirements name, from the layer that wins now: the
    names of `check_record.input_name`. The build keeps it as `records_sha256` (OSError when a file cannot be read).
    shortcut: taken at keep time, after the build stages, so an edit during those seconds is not seen; hash before the
    build when `check_spine`'s stage order lets it."""
    return check_record.inputs_sha256(project, [name for _, _, name in _current_records(project, requirements) if name])


def _kind_and_id(name):
    """("board" or "part", the record's id) of a record file's name: the kind is the file's parent folder (`boards`)."""
    file = Path(name.split(":")[-1])
    return ("board" if file.parent.name == "boards" else "part"), file.stem


def _layer(name):
    if name is None:
        return "gone"
    prefix = name[:name.index(":") + 1] if ":" in name else ""
    return LAYER_WORDS[prefix] + name[len(prefix):]


def differing_records(project, built_from):
    """None when `built_from` has no `records_sha256` (a build from before P2111, which cannot be checked), else the sorted
    DifferingRecord list of each record whose name or sha256 is not the one the build read: [] when none is."""
    recorded = built_from.get(RECORDS_SHA256)
    if not isinstance(recorded, dict) or not isinstance(built_from.get("requirements"), dict):
        return None
    before, now, layers = {}, {}, {}
    for name, digest in recorded.items():
        before.setdefault(_kind_and_id(name), {})[name] = digest
    for kind, record_id, name in _current_records(project, built_from["requirements"]):
        key = (kind, record_id or next((i for k, i in before if k == kind), None))
        now[key] = check_record.inputs_sha256(project, [name]) if name else {}
        layers[key] = _layer(name)
    return sorted(DifferingRecord(kind, record_id, layers.get((kind, record_id), "gone"))
                  for kind, record_id in set(before) | set(now) if before.get((kind, record_id), {}) != now.get((kind, record_id), {}))


def record_refusal(project, built_from, subject):
    """None when every part and board record is the one the build read, else the NotBuiltError that says so: one place for
    both sentences. `subject` is what was built (dist/board/circuit.json, breadboard.md)."""
    differing = differing_records(project, built_from)
    if differing is None:
        message = RECORDS_UNREADABLE_MESSAGE if RECORDS_SHA256 in built_from else RECORDS_UNKNOWN_MESSAGE
        return NotBuiltError(message % subject, design_codes.BUILT_FROM_UNKNOWN_RECORDS)
    if not differing:
        return None
    kinds = {record.kind for record in differing}
    named = ["%s (%s)" % (record.record_id, record.layer) if len(kinds) == 1 else "the %s record %s (%s)" % (record.kind, record.record_id, record.layer)
             for record in differing]
    listed = named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]
    lead = "the %s record%s " % (kinds.pop(), "s" if len(named) > 1 else "") if len(kinds) == 1 else ""
    verb, which = ("differs", "one") if len(named) == 1 else ("differ", "ones")
    return NotBuiltError(RECORDS_DIFFER_MESSAGE % (lead + listed + " " + verb, which, subject), design_codes.BUILT_FROM_OTHER_RECORDS)


def _check_fresh(circuit, design_parts, circuit_path, requirements_path, project):
    """Refuse a circuit that is not a finished build of this design: not a circuit, a failed build, a build of other
    requirements (the board swapped, a part added), or one that never recorded what it was built from."""
    again = "build again: `check_spine.py %s --keep .`" % requirements_path.name
    built_from = circuit_path.parent / BUILT_FROM.name
    if not built_from.is_file():
        raise NotBuiltError("%s records no finished build (no %s beside it): %s" % (circuit_path, BUILT_FROM.name, again),
                            design_codes.NOT_BUILT)
    try:
        kept = json.loads(built_from.read_text())
        recorded = kept.get("requirements")
        current = json.loads(requirements_path.read_text())
    except (ValueError, AttributeError) as broken:
        raise NotBuiltError("%s cannot be read (%s): %s" % (built_from, broken, again),
                            design_codes.BUILD_UNREADABLE) from broken
    if recorded != current:
        raise NotBuiltError("%s was built from other requirements than %s: %s" % (circuit_path, requirements_path.name, again),
                            design_codes.BUILT_FROM_OTHER_REQUIREMENTS)
    if refusal := record_refusal(project, kept, CIRCUIT.as_posix()):
        raise refusal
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
    _check_fresh(circuit, design.parts, circuit_path, requirements_path, design.project)
    return BuiltCircuit(design, circuit, circuit_ends.resistors_of(circuit, design.parts))


def _built_without_requirements(project):
    """Whether the last build of `project` records that it had no requirements of its own (a reference design, `"requirements":
    null` in `.spark/build.json`): its circuit is read as given, as one with no requirements.json is (P2120, O1)."""
    try:
        record = build_record.BuildRecordStore(project).read() or {}
    except (OSError, store.StoreError):
        return False
    return "requirements" in record and record["requirements"] is None


def build_refusal(circuit_path):
    """The Refusal (the core's, with read_built's sentence and code) for a circuit at `<folder>/dist/<board>/circuit.json` that
    is not a finished build of `<folder>/requirements.json`, else None. None too for a path that is no such circuit or has no
    requirements.json, or whose last build records that it had none of its own (a reference design): a check reads that
    circuit as given (P2120)."""
    circuit_path = Path(circuit_path).resolve()
    if not circuit_path.is_file() or circuit_path.parent.parent.name != CIRCUIT.parts[0]:
        return None
    requirements = circuit_path.parents[2] / board_records.REQUIREMENTS_NAME  # <folder>/dist/<board>/circuit.json: [0] <board>, [1] dist, [2] the project folder
    if not requirements.is_file() or _built_without_requirements(requirements.parent):
        return None
    try:
        read_built(requirements, circuit_path)
    except (NotBuiltError, loader.DesignError) as refused:
        return Refusal(str(refused), refused.code)
    except (KeyError, TypeError, RecursionError) as broken:  # a damaged circuit (no name, a type that is no text, nested too deep): P2121
        return Refusal("%s cannot be read (%s): build again" % (circuit_path, type(broken).__name__), design_codes.BUILD_UNREADABLE)
    return None
