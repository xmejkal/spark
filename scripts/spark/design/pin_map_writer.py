"""
The pin map as the module the firmware imports (`firmware/pins.py`, P36): one line per signal with its pad, why it was
chosen and what the board record says of the pin, the lines of the board's own LED, button, display and battery pin, and the
facts it lacks. `pin_assigner` works out which pin each signal goes on; this writes the answer down. The build
(`board_emitter`, `kept_files`) and `assign_pins.py --emit-pins` (`pin_assignment`) call it, so a name it refuses stops each.
"""

import keyword
from collections import namedtuple
from pathlib import Path

from platform_base.core.text_guards import one_line
from spark.design import design_codes
from spark.design import loader
from spark.design.pin_assigner import ImpossibleError, assign
from spark.records import board_pads, board_records
from spark.records import missing_facts
from spark.records import provenance


def role_note(board, role):
    """The board record's own first sentence about a pin role — what a firmware author must know."""
    note = ((board.get("pin_roles") or {}).get(role) or {}).get("note") or ""
    return "%s: %s" % (role, note.split(". ")[0].rstrip(".")) if note else role


def pin_module(board, assignments, source, pulled_up=(), directions=None):
    """
    The pin map as a module the firmware imports (P36), instead of numbers typed by hand.

    Plain integers, so CPython (the fake-`machine` tests) and MicroPython read it alike (P60); one
    line per signal with its pad, why it was chosen, and what the board record says about the pin
    (P60: a short note fixed every failing run it was tried on). A name Python cannot spell is
    refused, not mangled: a renamed constant is a pin the firmware silently stops finding. A signal in `pulled_up`
    gets a `<SIGNAL>_PULL = "up"` line: the board's internal pull-up holds it, set by the firmware (P204). A board
    record that names an on-board LED, button, display or battery-level pin adds its lines (`onboard_lines`), so a project with no parts
    can use them (P236, P353, P389). A signal in `directions` ({signal: in, out or bidirectional}, the records' own) says
    who drives its line, from the part's side; one with no record says nothing (P377).
    """
    lines = ["%s from %s" % (PIN_MODULE_HEADER, one_line(source)),
             "# for the %s. Regenerate it; do not edit it." % one_line(board["name"]), ""]
    for entry in assignments:
        if not entry["signal"].isidentifier() or keyword.iskeyword(entry["signal"]):  # `class = 5` is no Python
            raise ImpossibleError("signal %r is not a Python name, so no firmware could import it", entry["signal"], code=design_codes.SIGNAL_NAME_UNUSABLE)
        pad = board_pads.BoardPads.from_record(board).pad_of(entry["pin"])  # --- MVP --- (P512)
        said = ["pad %s" % pad, entry["why"]] + [role_note(board, role)
                                                          for role in entry["roles"]]
        if directions and entry["signal"] in directions:
            said.insert(1, DIRECTION_WORDS[directions[entry["signal"]]])
        lines.append("%s = %d  # %s" % (entry["signal"], entry["gpio"], one_line("; ".join(said))))
        if entry["signal"] in pulled_up:
            lines.append('%s%s = "up"  # no resistor: Pin(%s, Pin.IN, Pin.PULL_UP) uses the board\'s internal one'
                         % (entry["signal"], PULL_SUFFIX, entry["signal"]))
    written = {entry["signal"] for entry in assignments}
    written |= {entry["signal"] + PULL_SUFFIX for entry in assignments if entry["signal"] in pulled_up}
    for role, spec, record in board_records.onboard_entries(board):
        lines += onboard_lines(written, role, spec.constant, record)
    return "\n".join(lines) + "\n"


def onboard_lines(written, role, name, record):
    """
    The lines for one on-board part a board record names, each a name that pins.py gives it (P389):
    - one GPIO and no `labels`: `<NAME>` with the record's whole note;
    - `labels`: `<NAME>_<LABEL>` per label whose GPIO is a number, in the record's order, the note on the first;
    - `active_level`, with one GPIO or labels: `<NAME>_ON`, the level that lights the LED or that the pressed button reads;
    - each fact whose value is a finite number or a word: `<NAME>_<FACT>`, with its source and "not verified" when it is not.
    `board_records.names_pins` says whether the part has a name for its pins at all. An LED with no level says so.
    `written` is every name pins.py writes for a signal, its `_PULL` line too: a part that would write one of them is
    refused, since the later line would win. A `gpio` that is no list gives no lines.
    """
    gpio = record.get("gpio")
    if not isinstance(gpio, list):
        return []
    labels = board_records.pin_labels(record)
    level = provenance.read_value(record, "active_level")
    note = one_line("%s: %s" % (role, str(record.get("note", "")).rstrip(".")))
    named = []
    if board_records.names_pins(record) and labels:
        named = label_lines(role, name, note, labels)
    elif board_records.names_pins(record):
        gap = ". Its active level is missing" if role in missing_facts.ACTIVE_LEVEL_MEANING and level is None else ""
        named.append((name, "%d  # %s%s" % (gpio[0], note, gap)))
    if level is not None and named:
        held = record["active_level"]
        origin = ("source: %s%s" % (one_line(str(held.get("source"))), "" if held.get("verified") is True else "; not verified")
                  if isinstance(held, dict) else "the source is on the line above")
        named.append((name + "_ON", "%d  # the active level in the board record, %s" % (level, origin)))
    named += fact_lines(role, name, record)
    taken = sorted(written & {each for each, _ in named})
    if taken:
        raise ImpossibleError("%s is a name pins.py gives a signal and the board's own %s: rename the signal, or the part whose name gives it", taken[0], role.replace("onboard_", ""), code=design_codes.SIGNAL_NAME_UNUSABLE)
    return ["%s = %s" % each for each in named]


def label_lines(role, name, note, labels):
    """(`<NAME>_<LABEL>`, its GPIO and comment) for each label whose GPIO is a number, in the record's order, the note on the first."""
    numbered = [(label, number) for label, number in labels.items() if board_records.is_gpio(number)]
    return [("%s_%s" % (name, label), "%d  # %s" % (number, note if first == 0 else "%s: the note is on the first line of this part" % role))
            for first, (label, number) in enumerate(numbered)]


def fact_lines(role, name, record):
    """(`<NAME>_<FACT>`, its value and comment) for each fact of an on-board part whose value is a finite number or a word,
    with its source and "not verified" when it is not, for `onboard_lines`."""
    facts = record["facts"] if isinstance(record.get("facts"), dict) else {}
    named = []
    for fact, said in facts.items():
        value = said.get("value") if isinstance(said, dict) else None
        if board_records.is_pin_map_constant(value):
            source = one_line(str(said.get("source")))
            named.append(("%s_%s" % (name, fact.upper()), "%r  # %s: %s, source: %s%s" % (
                value, role, fact, source, "" if said.get("verified") is True else "; not verified")))
    return named


#: What follows a signal's name in the line that sets its internal pull-up (P204).
PULL_SUFFIX = "_PULL"

#: Who drives a signal's line, by the record's `direction`, which is the part's side (P377).
DIRECTION_WORDS = {"out": "the part drives it", "in": "the board drives it", "bidirectional": "the part and the board both drive it"}

#: How every pin module begins, so a build can tell one spark wrote from a person's own `pins.py` (P196).
PIN_MODULE_HEADER = "# The pin map: written by spark's assign_pins.py"


#: Result: the pin module's text, and the Findings (`missing_facts`) of the facts the board record lacks, which it names in a comment (P464).
PinModuleResult = namedtuple("PinModuleResult", "module missing_facts")


def pin_module_of_design(design, assignments, source):
    """The pin module for a loaded design: the build, assign_pins and `pin_module_for` call it, so a name it refuses stops each (P2129)."""
    return pin_module(design.board, assignments, source, loader.pulled_up(design.parts), loader.directions(design.parts))


def pin_module_for(requirements):
    """A PinModuleResult for a requirements file path, resolved as `--emit-pins` resolves it (P196), and what the board record
    lacks that a stage needs (P464). Raises DesignError or ImpossibleError, each saying why."""
    loaded = loader.load(requirements, None, None)
    assignments, _ = assign(loaded.board, loaded.signals)
    return PinModuleResult(pin_module_of_design(loaded, assignments, Path(requirements).name), missing_facts.list_missing_facts(loaded.board))
