"""
The simulation project a design implies (backlog P31, ordered by the PO 2026-09-29).

Each part record says how it is simulated — `simulation.wokwi` names a Wokwi part standing in or
a custom chip kept beside the record, `simulation.skip` gives the reason a part is absent. This
turns a design into what the converter and the simulator need: a mapping per component name,
the chips staged and compiled to WebAssembly, and the `wokwi.toml` that names them. The chain's
simulation stage calls it; nothing here knows about tscircuit.
"""

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple, Optional

from spark.records import onboard_parts
from spark.design import board_components
from spark.design import board_sections
from platform_base.core import outcomes
from platform_base.core.outside import ProgramRunner
from platform_base.core.text_guards import flat_line
from spark.sourcing import part_records
from spark.sourcing import part_rules
from spark.firmware.scenario_steps import WHY_LOG_UNREADABLE
from spark.records import tool_finder

#: Why the ids of a diagram.json are outcomes.NOT_CHECKED, one sentence each (P399).
WHY_DIAGRAM_UNREADABLE = "sim/diagram.json cannot be read as JSON"
WHY_DIAGRAM_NO_PARTS = "sim/diagram.json has no list of parts"
WHY_DIAGRAM_PART_NO_ID = "a part in sim/diagram.json has no id"
#: The converter's mapping from each component name to its Wokwi part, in the simulation project (`mapping_for`, P31).
MAPPING_FILE = "wokwi-mapping.json"


def find_wokwi_cli(project=None, find_tool=None):
    """wokwi-cli, wherever the tools list says to look (PATH, ~/.local/bin, spark's downloads), else None. `find_tool`
    (a name, a project -> tool_finder.Tool) finds it; `tool_finder.find` when None (P725)."""
    try:
        return (find_tool or tool_finder.find)("simulator", project).command[0]
    except tool_finder.ToolError:
        return None


def simulator_problem(project=None, find_tool=None):
    """Why there is no wokwi-cli, in the tools list's own words with its install line — or None when it is here.
    `find_tool` as `find_wokwi_cli`'s."""
    try:
        (find_tool or tool_finder.find)("simulator", project)
    except tool_finder.ToolError as missing:
        return str(missing)
    return None


def mapping_for(design):
    """
    What the converter needs, from the records: (mapping by component name, chips to stage as
    (source folder, chip name), components whose record says nothing as (name, part id)).
    """
    mapping, chips, unmapped = {}, [], []
    for part in design.parts:
        name = board_components.component_name(part)
        # The passives spark itself placed for this part (P6): a resistor is a resistor, whatever
        # the record says about the module — its own skip must not skip them.
        for host_part in part.get("host_parts") or []:
            values = ((host_part.get("top_ohms"), host_part.get("bottom_ohms")) if host_part["kind"] == "divider"
                      else (board_sections.series_ohms(part, host_part, design.board)[0],) if host_part["kind"] == "series"
                      else (host_part.get("ohms"),))
            for resistor, ohms in zip(board_components.host_part_names(part, host_part), values):
                mapping[resistor] = {"wokwiType": "wokwi-resistor", "attrs": {"value": str(ohms)},
                                     "pins": {"anode": "1", "cathode": "2", "pin1": "1", "pin2": "2"}}
        simulation = part.get("simulation")
        if not isinstance(simulation, dict):
            unmapped.append((name, part["id"]))
            continue
        if simulation.get("skip"):
            mapping[name] = {"skip": simulation["skip"]}
            continue
        wokwi = simulation.get("wokwi") or {}
        entry = {"pins": wokwi.get("pins") or {}}
        if wokwi.get("attrs"):
            entry["attrs"] = wokwi["attrs"]
        if wokwi.get("chip"):
            entry["wokwiType"] = "chip-" + wokwi["chip"]
            record = part_records.definition_path(part["id"], design.project)
            chips.append((part_rules.chip_folder(part, record), wokwi["chip"]))
        else:
            entry["wokwiType"] = wokwi.get("part")
        mapping[name] = entry
    return mapping, list(dict.fromkeys(chips)), unmapped


def limits_of(design):
    """
    What this simulation cannot show, as (component, sentence) — from the records, in their words.

    Every stand-in record is REQUIRED to carry one of these (`parts.py` refuses a built-in
    stand-in without it), and until P37 no command printed a single one. So a green scenario read
    exactly like a bench result. The irrigation controller's valve driver says it plainly: *"an
    LED on the gate drive: lit means the valve is commanded open. No opto, no MOSFET, no 12 V load
    and no flyback."* A passing run over that proves the firmware commanded the valve, and nothing
    whatever about the thing that switches 12 V.

    A custom chip's `note` counts too: a chip is closer to the part than a stand-in is, and still
    not the part. `part_records.limits_of_part` reads each record (P778: the pick and the look read it too).
    """
    said = [limit for part in design.parts for limit in part_records.limits_of_part(part, board_components.component_name(part))]
    # Grouped by the sentence, because three identical soil probes printed three identical
    # paragraphs and a finding that long gets scrolled past — which is how this one was invisible
    # in the first place.
    together = {}
    for component, sentence in said:
        together.setdefault(sentence, []).append(component)
    return sorted((", ".join(sorted(names)), sentence) for sentence, names in together.items())


# --- MVP ---
#: The note's file name, in the simulation project's folder: `write_limits` writes it, run_scenario.py copies it into a log and
#: `kept_files.keep_simulation` removes an older one.
LIMITS_NOTE = "WHAT-THIS-CANNOT-SHOW.md"
#: How a limit line of the note begins, how its component is marked and what comes between the component and the sentence:
#: `limits_note` writes `- **component** — sentence`, and `limits_in` reads it back.
LIMIT_PREFIX, LIMIT_MARK, LIMIT_DASH = "- ", "**", " — "


class Limit(NamedTuple):
    """Value: one limit of the note, what the simulation cannot show of a `component`. The component is "" when a line has no shape of `limits_note`'s."""

    component: str
    sentence: str


def limits_in(note_text):
    """
    The Limits a note's text holds, in order, as `limits_note` wrote them; it never raises. The lines before the first limit line
    are skipped. A limit line that does not continue the shape `- **component** — sentence` gives the component "" and the text
    after the prefix. A line without the prefix after the first limit joins the limit above it with a space, since
    `limits_note` writes a sentence with a line break as it is. A blank line ends the limit above it, so a closing paragraph that
    a person adds is no part of it. A limit whose sentence is empty is dropped.
    """
    found, open_limit = [], False
    for line in note_text.splitlines():
        if line.startswith(LIMIT_PREFIX):
            found.append(_limit_of(line[len(LIMIT_PREFIX):]))
            open_limit = True
        elif not line.strip():
            open_limit = False
        elif open_limit:
            found[-1] = Limit(found[-1].component, ("%s %s" % (found[-1].sentence, line.strip())).strip())
    return [limit for limit in found if limit.sentence]


#: Why SimulationLimits is outcomes.NOT_CHECKED when the log has the section: it holds no limit line.
WHY_NO_LIMIT_LINE = "the log's limits section has no limit line"
#: Why SimulationLimits is outcomes.NOT_CHECKED when the section never reaches the scenario's section: the log is cut off.
WHY_LIMITS_CUT_OFF = "the log's limits section is cut off"
#: The log's section that holds the simulation's limits note, when the project has one (P396).
LIMITS_SECTION = "--- what this simulation cannot show ---"
#: The log's section that holds the scenario as run: it ends the limits section above it.
SCENARIO_SECTION = "--- the scenario as run ---"


class SimulationLimits:
    """
    Value: what no simulation can show of the project, from the log of a run (P345). `limits` is a list of sim_project.Limit.
    `state` is an outcomes word: RECORDED (the log's limits section holds at least one limit), NONE_RECORDED (the log has no
    section: a project with no note, or a log older than P396) or NOT_CHECKED (the log cannot be read, or its section has no
    limit line, and `why` says which). `from_log` only cuts the section out of the log, and limits_in reads its text.
    """

    def __init__(self, limits, state=outcomes.RECORDED, why=None):
        self.limits, self.state, self.why = list(limits), state, why

    @classmethod
    def from_log(cls, log):
        """
        The SimulationLimits of a log; it never raises. The section counts only where `write_log` puts it: right after the
        header, so the scenario or the board's output, which come later, cannot forge a limit. It ends at the scenario's section.
        """
        try:
            _, _, body = Path(log).read_text(errors="replace").partition("\n\n")
        except OSError:
            return cls([], outcomes.NOT_CHECKED, WHY_LOG_UNREADABLE)
        if not body.startswith(LIMITS_SECTION + "\n"):
            if body and (LIMITS_SECTION + "\n").startswith(body):  # a log cut off inside the heading line
                return cls([], outcomes.NOT_CHECKED, WHY_LIMITS_CUT_OFF)
            return cls([], outcomes.NONE_RECORDED)
        section, ended, _ = body[len(LIMITS_SECTION):].partition(SCENARIO_SECTION)
        if not ended:
            return cls([], outcomes.NOT_CHECKED, WHY_LIMITS_CUT_OFF)
        limits = limits_in(section)
        return cls(limits) if limits else cls([], outcomes.NOT_CHECKED, WHY_NO_LIMIT_LINE)


def _limit_of(text):
    """The Limit of one limit line, after its prefix."""
    end = text.find(LIMIT_MARK, len(LIMIT_MARK))
    if text.startswith(LIMIT_MARK) and end > 0 and text[end + len(LIMIT_MARK):].startswith(LIMIT_DASH):
        return Limit(text[len(LIMIT_MARK):end], text[end + len(LIMIT_MARK) + len(LIMIT_DASH):].strip())
    return Limit("", text.strip())
# --- end MVP ---


def _one_paragraph(sentence):
    """The sentence with its blank and whitespace-only lines removed and the rest joined by one space, so the reader never meets a blank line inside a limit."""
    return " ".join(line for line in sentence.splitlines() if line.strip())


def limits_note(limits):
    """The same, as the file a person finds beside the diagram rather than in a terminal they closed."""
    lines = ["# What this simulation cannot show", "",
             "Generated beside the diagram by spark. Most lines come from a part record's own words, or from",
             "the board's Wokwi definition: the JSON file of the Wokwi part type that spark keeps in its store.",
             "The rest say what spark did not check or leaves out of the diagram.",
             "A scenario passing over any of these proves what the FIRMWARE did, and nothing about",
             "the hardware the stand-in replaced or the board's part that Wokwi lacks.", ""]
    for component, sentence in limits:
        lines.append(LIMIT_PREFIX + LIMIT_MARK + component + LIMIT_MARK + LIMIT_DASH + _one_paragraph(sentence))
    return "\n".join(lines) + "\n"


def write_limits(sim_dir, design, board, wired=None):
    """
    Put the note beside the diagram and hand back what it said, or [] when there is nothing. The design's records and the
    board's own GPIOs both count (P396). A board-only build passes no design, and its wired GPIOs as `wired` (P484,
    `onboard_parts.say_wired_gpios`); the full build passes those its diagram holds (P792). `board` has no default: no test reaches the full build's simulation stage
    (`build_service.simulation_detail`), so a call that drops it fails at once.
    """
    limits = (limits_of(design) if design is not None else []) + onboard_parts.limits_of_board(board, None, wired)
    if limits:
        (Path(sim_dir) / LIMITS_NOTE).write_text(limits_note(limits))
    return limits


def unmapped_detail(unmapped):
    """The could-not-run message: which records to finish, and what to write."""
    return ("no simulation in the record for %s — add `simulation.wokwi` (a stand-in part or a "
            "chip beside the record) or `simulation.skip` with a reason; the design built"
            % ", ".join("%s (%s)" % pair for pair in unmapped))


def stage_chips(chips, sim_dir, compiler=None, find_tool=None):
    """
    Copy each chip's sources into `sim_dir/chips/` and see that a binary exists there: a
    binary beside the record no older than its source is reused, anything else is compiled
    with wokwi-cli and the result kept beside the record too. Returns (staged, problems), where
    staged maps each chip to "compiled" or "reused" — the spine printed "2 chip(s) compiled"
    over two binaries from a week before (audit D5), the shape W1 forbids. `compiler` is wokwi-cli's path, else
    `find_tool` (as `find_wokwi_cli`'s) finds it.
    """
    target = sim_dir / "chips"
    staged, problems = {}, []
    for folder, chip in chips:
        target.mkdir(parents=True, exist_ok=True)
        source, binary = folder / (chip + ".chip.c"), folder / (chip + ".chip.wasm")
        for suffix in part_rules.CHIP_SOURCE_SUFFIXES:
            shutil.copy2(folder / (chip + suffix), target / (chip + suffix))
        if binary.is_file() and binary.stat().st_mtime >= source.stat().st_mtime:
            shutil.copy2(binary, target / binary.name)
            staged[chip] = "reused"
        else:
            cli = compiler or find_wokwi_cli(find_tool=find_tool)
            if cli is None:
                problems.append("chip %s has no compiled binary — %s; `chip compile` runs locally and needs no account"
                                % (chip, simulator_problem(find_tool=find_tool) or "wokwi-cli was not found"))
                continue
            made = subprocess.run([cli, "chip", "compile", chip + ".chip.c", "-o", chip + ".chip.wasm"],
                                  cwd=str(target), capture_output=True, text=True, env=ProgramRunner().environment())
            if made.returncode != 0 or not (target / binary.name).is_file():
                problems.append("chip %s did not compile:\n%s" % (chip, (made.stderr or made.stdout)[-600:]))
                continue
            shutil.copy2(target / binary.name, binary)
            staged[chip] = "compiled"
    return staged, problems


#: How `why` begins when the file itself cannot be read, and not one of its lines.
CANNOT_READ = "cannot be read: "

#: How a wokwi.toml line names the flash image: `wokwi_toml` writes it, and `firmware_in` reads it.
FIRMWARE_LINE = "firmware = "


# --- MVP ---
@dataclass(frozen=True)
class FirmwareLine:
    """
    Value: what a wokwi.toml says of its flash image (P429). `state` is one of the three words of `outcomes` (the reader
    rule, OC4): `name` holds the file name only when it is RECORDED, and `why` says what stopped the reader only when it
    is NOT_CHECKED, as a sentence without the file's name (a caller puts that first). `name` is whatever non-empty string the
    file holds: where it may point is `why_outside_sim`'s rule, which the run and the project's image apply, not the reader.
    """

    state: str
    name: Optional[str] = None
    why: Optional[str] = None

    def fix(self):
        """What to add after `why` when a person can rewrite the line: the form to write, or "" when the file cannot be read."""
        return "" if self.why is None or self.why.startswith(CANNOT_READ) else ' To fix it, write it as firmware = "name.bin".'


# --- MVP --- (P399)
@dataclass(frozen=True)
class DiagramIds:
    """Value: the component ids of a diagram.json, in its order (P399). `state` is RECORDED, or NOT_CHECKED when `why` says they could not be read."""

    ids: tuple = ()
    state: str = outcomes.RECORDED
    why: Optional[str] = None


def component_ids_in(diagram):
    """The DiagramIds of a diagram.json: its `parts`, each with an `id`. It never raises."""
    try:
        parts = json.loads(Path(diagram).read_text()).get("parts")
    except (OSError, ValueError, AttributeError, RecursionError):
        return DiagramIds(state=outcomes.NOT_CHECKED, why=WHY_DIAGRAM_UNREADABLE)
    if not isinstance(parts, list):
        return DiagramIds(state=outcomes.NOT_CHECKED, why=WHY_DIAGRAM_NO_PARTS)
    ids = [part.get("id") if isinstance(part, dict) else None for part in parts]
    if not all(isinstance(each, str) and each for each in ids):
        return DiagramIds(state=outcomes.NOT_CHECKED, why=WHY_DIAGRAM_PART_NO_ID)
    return DiagramIds(tuple(ids))


def firmware_in(toml):
    """
    The flash image a kept wokwi.toml names, as a FirmwareLine; never raises (P196's refuter, P429). A rebuild with no
    --firmware keeps running it, where it used to rewrite the line commented out. `wokwi_toml` writes the value as a JSON
    string after `firmware = ` at the start of the line, and only that form is read. No file, or no line that starts with
    `firmware`: NONE_RECORDED. A file that cannot be read, or a first such line in any other form (indented, no spaces
    around the `=`, a value that is no JSON string, or an empty one): NOT_CHECKED, because wokwi-cli reads full TOML and
    would take an image that this does not.
    """
    try:
        lines = Path(toml).read_text().splitlines()
    except FileNotFoundError:
        return FirmwareLine(outcomes.NONE_RECORDED)
    except (OSError, ValueError) as cannot:  # ValueError: bytes that are no text
        reason = getattr(cannot, "strerror", None) or "it is not text in UTF-8"
        return FirmwareLine(outcomes.NOT_CHECKED, why=CANNOT_READ + reason + ".")
    for number, line in enumerate(lines, 1):
        if not line.strip().startswith("firmware"):
            continue
        try:
            name = json.loads(line[len(FIRMWARE_LINE):]) if line.startswith(FIRMWARE_LINE) else None
        except (ValueError, RecursionError):
            name = None
        if isinstance(name, str) and name:
            return FirmwareLine(outcomes.RECORDED, name)
        if name == "":
            return FirmwareLine(outcomes.NOT_CHECKED, why="line %d names no file." % number)
        return FirmwareLine(outcomes.NOT_CHECKED, why="line %d names the firmware in a form spark cannot read." % number)
    return FirmwareLine(outcomes.NONE_RECORDED)
# --- end MVP ---


# --- MVP ---
#: The copy of the person's kept `sim/diagram.json` that `requirements_build.RequirementsBuildService` puts in the build's work folder (P482).
KEPT_DIAGRAM = "kept-diagram.json"


def copy_kept_diagram(kept, sim):
    """
    Copy `kept`, the copy of the person's `sim/diagram.json`, into the build's `sim/`, so the converter merges into it
    (P482, #661) instead of overwriting it. Returns "" when it copied or there is none, else a short note: it is not a
    Wokwi diagram (a JSON object with a `parts` list of objects and a `connections` list), so the build starts fresh.
    """
    kept = Path(kept)
    if not kept.is_file():
        return ""
    try:
        diagram = json.loads(kept.read_text())
    except (OSError, ValueError):
        diagram = None
    parts = diagram.get("parts") if isinstance(diagram, dict) else None
    if not isinstance(parts, list) or not all(isinstance(part, dict) for part in parts) \
            or not isinstance(diagram.get("connections"), list):
        return "your diagram.json is not a Wokwi diagram (valid JSON with parts and connections lists), so it was built fresh"
    Path(sim).mkdir(exist_ok=True)
    shutil.copy(kept, Path(sim) / "diagram.json")
    return ""


KEPT_SUMMARY = re.compile(r"kept from the existing diagram: (\d+) positions, (\d+) wire routes(?:, hand-added parts: (.+))?")


def kept_note(stdout):
    """The converter's own merge summary (tools/circuit-to-wokwi/cli.ts) as one clause, or "" when it printed none."""
    found = KEPT_SUMMARY.search(stdout or "")
    if not found:
        return ""
    positions, routes, added = found.groups()
    return "kept from your diagram: %s part positions, %s wire routes%s" % (positions, routes, ", hand-added: " + added.strip() if added else "")


CONVERTER_WARNING = re.compile(r"^warning\[[a-z-]+\]: (.+)$", re.MULTILINE)


def converter_warnings(stdout):
    """The converter's tagged warning lines (cli.ts prints `warning[code]: sentence`, P497), the sentence only."""
    return CONVERTER_WARNING.findall(stdout or "")
# --- end MVP ---


def why_outside_sim(sim, image, absolute=False):
    """The sentence that refuses an image outside the sim folder, or None when it is inside. A run writes its image, so it
    only writes inside sim/, and the look and the deploy refuse the same image: they would flash a file no run made. The
    image is on one line (P1320), so a folder part with a line break fakes no line. With `absolute` it is named absolute,
    so Privacy masks a relative project: the look and the deploy ask it; a scenario run has no Privacy and keeps its path."""
    try:
        outside = Path(sim).resolve() not in Path(image).resolve().parents
    except (OSError, ValueError, RuntimeError):  # a null byte in the name, a link loop
        outside = True
    named = Path(image).absolute() if absolute else image
    return flat_line("wokwi.toml names %s, outside sim/, and a run writes its image only inside sim/", named) if outside else None


#: The image named in wokwi.toml when the build named none (moved here from run_scenario.py, P685).
DEFAULT_IMAGE = "flash-with-firmware.bin"
#: The line wokwi_toml writes when no image is named yet. wokwi-cli refuses such a file, so run_scenario.py names one here.
UNNAMED_FIRMWARE = '# firmware = "%s"  # no image named yet: MicroPython plus the project\'s files' % DEFAULT_IMAGE


def firmware_lines(firmware):
    """The two lines that name the flash image. Each value is a JSON string, which TOML reads as its basic string: a quote
    or a line break in the person's own --firmware stays inside its value, and the file keeps the structure written here."""
    return [FIRMWARE_LINE + json.dumps(firmware), "elf = %s" % json.dumps(firmware)]


def wokwi_toml(chips, firmware=None):
    """The simulator's project file: the firmware image, and every chip by name and binary."""
    lines = ["# Written by spark from the part records. The chips stand in for parts Wokwi has no model of.",
             "[wokwi]", "version = 1"]
    lines += firmware_lines(firmware) if firmware else [UNNAMED_FIRMWARE]
    for chip in chips:
        lines += ["", "[[chip]]", "name = %s" % json.dumps(chip), "binary = %s" % json.dumps("chips/%s.chip.wasm" % chip)]
    return "\n".join(lines) + "\n"
