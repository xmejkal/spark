"""
The ends of each connection point of a built circuit, each named as a person finds it on the bench (P1380): the board's
printed label, a part's pin and leg, a resistor's tag. It reads the design's records and the circuit's elements, and it
knows no kind of board: a breadboard's steps and a perfboard's plan both name their ends from here.
"""

import collections
import re

from platform_base.core.disjoint_sets import DisjointSets
from spark.design import board_components
from spark.design import power_rails
from spark.records import board_pads
from spark.sourcing import part_facts

#: What an end is: a pad of the board, a pin of a part, or one end of a resistor a part asks for.
BOARD, PART, RESISTOR = "board", "part", "resistor"
#: The board, as an End's component names it. (The circuit calls the same board `built_circuit.BOARD_COMPONENT`, "Mcu".)
THE_BOARD = "board"
#: A resistor's end in words, filled with its number (P1538): the end of a step and of the End's name.
RESISTOR_END = "end %s"
#: What each kind of passive a part asks for does, said the way a person reads it.
PURPOSE = {"pullup": "pull-up on", "pulldown": "pull-down on", "series": "in series with", "divider": "divider on"}

#: One end of a connection: its kind, the component it belongs to (one diagram box each), its end label (in the
#: diagram, and where another end joins it), the full words that say where the end is on the bench, and its pin on the
#: component (the board's printed label, the part's pin, the resistor's end number), which a drawing looks up. A
#: resistor end also says its job (what the part asks it to do) and its value, which stay the same when its tag renumbers.
#: `display_name` is the end as a person calls it (P1267): the name with the part's real name (`board_components.display_names`);
#: the name stays the key (edges, join edits, sort). `leg` is a part's leg note, " (the anode, the longer leg)", or "": the
#: words are the display name and the note, and the bench record's key is the name and the note.
#: `power_rail` is the rail its record gives the pin ("ground", "logic", ...), "" when the record says it is no power
#: pin, and None when no record says (P947). `label` is the short word a drawing prints for it (a jumper's pill on the
#: breadboard, P953): the board's printed label, the part's printed name, or the resistor's end with its tag ("R1 end 1").
End = collections.namedtuple("End", "kind component name words pin display_name job value power_rail label leg",
                             defaults=("", "", "", "", ""))
#: One connection point: the (component, port) pairs it joins, and the names of the nets on it.
Point = collections.namedtuple("Point", "members nets")


def points(circuit):
    """Every connection point of the built circuit. Traces join ports and nets; a point is what they join, followed through
    both (netlist.py keeps a pin-to-pin trace's net apart from a named one on purpose; a point does not). A port
    alone on a named net is a point too: a supply that comes from off the board, unless a part makes that net
    (`off_board_supplies`)."""
    pairs = []
    for element in circuit:
        if element.get("type") == "source_trace":
            joined = (["port:" + p for p in element.get("connected_source_port_ids") or []]
                      + ["net:" + n for n in element.get("connected_source_net_ids") or []])
            pairs += [(joined[0], other) for other in joined[1:]]
    sets = DisjointSets(pairs)
    components = {e["source_component_id"]: e for e in circuit if e.get("type") == "source_component"}
    members, nets = collections.defaultdict(list), collections.defaultdict(list)
    for port in (e for e in circuit if e.get("type") == "source_port"):
        if "port:" + port["source_port_id"] in sets:
            members[sets.find("port:" + port["source_port_id"])].append((components[port["source_component_id"]], port))
    for net in (e for e in circuit if e.get("type") == "source_net"):
        if "net:" + net["source_net_id"] in sets and net.get("name"):
            nets[sets.find("net:" + net["source_net_id"])].append(net["name"])
    return [Point(found, sorted(nets[root])) for root, found in members.items() if len(found) > 1 or nets[root]]


def off_board_supplies(nets, parts):
    """The named nets of a point with no board pin that a supply from off the board must feed: every one but those a
    part of the design makes from power it draws on the board, such as an amplifier's outputs (P860)."""
    made = power_rails.rails_made_on_board(parts)
    return [net for net in nets if net not in made]


def printed_label(board, port):
    """What the board's silkscreen prints beside one of its pads: a label its header rows list, a pad or power pad of its
    file, or the printed spelling of an alias (MISO is printed MI); never a bare pin number. Every ground pad is GND
    (`pad_word`)."""
    physical = board.get("physical") or {}
    rows = [label for row in (physical.get("header_order") or {}).values() if isinstance(row, list) for label in row]
    pads = board_pads.BoardPads.from_record(board)  # --- MVP --- (P512)
    known = set(rows) | set(board.get("pins") or {}) | set(board.get("power_pads") or {}) | pads.alias_pads() | set(pads.aliases)
    hints = port.get("port_hints") or []
    label = next((pads.pad_of(hint) for hint in hints if hint in known), None) or next(
        (hint for hint in hints if not re.fullmatch(r"pin\d+|\d+", hint)), port.get("name"))
    return pad_word(label)


def pad_word(pad):
    """The word the steps say for a board's pad, which the picture prints beside it (P953): a ground pad is GND and a pad
    with no net NC, whatever number its record's key adds; any other key as it is (3V3_2 stays 3V3_2. If a record joins it to
    3V3, `joined_as_one` makes the two one end)."""
    return re.sub(r"^(GND|NC)\d+$", r"\1", pad)


def board_rail(board, port, pad):
    """The rail of a board's pad, from its record's power_pads (P947): the rail of the first of the port's hints or its
    printed label that is a power pad, "" when none is, and None when the record has no power_pads or no rail there."""
    power_pads = board.get("power_pads")
    if not isinstance(power_pads, dict):
        return None
    found = next((name for name in list(port.get("port_hints") or []) + [pad] if name in power_pads), None)
    if found is None:
        return ""
    rail = power_pads[found].get("rail") if isinstance(power_pads[found], dict) else None
    return rail if isinstance(rail, str) and rail else None


def part_rail(record, pin, made=frozenset()):
    """The rail of a part's pin, from its record's power list (P947): the rail of the entry for the pin, "" when the
    list has none for it, and None when the record holds no power list (missing, empty or not a list) or no rail there.
    A side of a driven pair (a `polarity`) on a net made on this board (`made`, `power_rails.rails_made_on_board`) is
    "": an amplifier's speaker outputs carry a signal, never a supply. A regulator's output has no polarity and stays."""
    power = record.get("power")
    if not isinstance(power, list) or not power:
        return None
    entry = next((one for one in power if isinstance(one, dict) and one.get("pin") == pin), None)
    if entry is None or (power_rails.is_pair_side(entry) and power_rails.net_for(entry) in made):
        return ""
    rail = entry.get("rail")
    return rail if isinstance(rail, str) and rail else None


def natural_key(text):
    """D3 before D10: digits compared as numbers. The sort key of the ends and of the lines."""
    return [int(piece) if piece.isdigit() else piece for piece in re.split(r"(\d+)", text)]


# --- MVP --- (P1009, #1468) a group of joined pads takes one jumper
def joined_as_one(ends, joined):
    """The ends of one point with each group of the board's joined pads (`board_pads.JoinedPads`) as one end: the group's
    first end stays and its words name the others ("board 3V3 (joined to 3V3_2 inside the board)"), and the others go.
    A pad in no group, and every end of a part or a resistor, is its own key, so no two of them ever merge."""
    others = collections.OrderedDict()
    for one in ends:
        group = joined.group_of(one.pin) if one.kind == BOARD else ()
        others.setdefault(group if len(group) > 1 else one, (one, []))[1].append(one.pin)
    return [first._replace(words="%s (joined to %s inside the board)" % (first.words, " and ".join(pins[1:])))
            if len(pins) > 1 else first for first, pins in others.values()]
# --- end MVP ---


def passives(design_parts, names=None):
    """{component name of a passive a part asks for: what it is for, the part said by `names` (`board_components.short_names`,
    the keys, unless a caller gives the display names, P1267)}, from the parts' records."""
    found, shorts = {}, names or board_components.short_names(design_parts)
    for part in design_parts:
        for host_part in part.get("host_parts") or []:
            phrase = PURPOSE.get(host_part["kind"], host_part["kind"] + " on")
            for name in board_components.host_part_names(part, host_part):
                found[name] = "%s %s %s" % (phrase, shorts[board_components.component_name(part)], host_part["pin"])
    return found


def resistors_of(circuit, design_parts):
    """{component name of a resistor in the circuit: (its tag R1, R2 and so on, its value, what it is for)}, in the order of
    the circuit. The purpose is empty for a resistor no part asks for."""
    purposes = passives(design_parts)
    return collections.OrderedDict(
        (c["name"], ("R%d" % number, c.get("display_resistance") or "", purposes.get(c["name"], "")))
        for number, c in enumerate((c for c in circuit if c.get("type") == "source_component"
                                    and c.get("ftype") == "simple_resistor"), 1))


def ends_of(point, end, joined):
    """[End] of one point, each end named by `end` (a callable from (component, port) to an End) once: the board's
    first, the others in natural order of their names, and each group of joined pads as one end."""
    ends = list(dict.fromkeys(end(component, port) for component, port in point.members))
    ends.sort(key=lambda one: (one.kind != BOARD, natural_key(one.name)))
    return joined_as_one(ends, joined)


class CircuitEnds:
    """Value: how one design names the ends of its circuit's points, from the board, the design's parts, the resistors'
    tags (component name to (tag, value, purpose)) and the circuit's name for the board. `records`, `shorts`, `made` and
    `joined` are what it read once."""

    def __init__(self, board, design_parts, resistors, board_component):
        self.board = board
        self.resistors = resistors
        self.board_component = board_component
        self.records = {board_components.component_name(part): part for part in design_parts}
        self.shorts = board_components.short_names(design_parts)
        self.display_names = board_components.display_names(design_parts)
        self.purposes = passives(design_parts, self.display_names)
        self.made = power_rails.rails_made_on_board(design_parts)
        self.joined = board_pads.JoinedPads.from_record(board)

    def end(self, component, port):
        """One end of a connection, as a person finds it on the bench. Every end of a part or a resistor reads
        differently (a resistor by its tag), so the board's ground pads are the only ends that read the same, and they
        are one."""
        if component["name"] == self.board_component:
            pad = printed_label(self.board, port)
            label = "board %s" % pad
            return End(BOARD, THE_BOARD, label, label, pad, label, power_rail=board_rail(self.board, port, pad), label=pad)
        if component["name"] in self.resistors:
            tag, value, purpose = self.resistors[component["name"]]
            number = re.sub(r"\D", "", port.get("name") or "") or port.get("name")
            name = "%s %s" % (tag, RESISTOR_END % number)
            said = self.purposes.get(component["name"], purpose)  # the words say the real name, the job stays the key
            return End(RESISTOR, tag, name, "%s (%s %s), %s" % (tag, value, said, RESISTOR_END % number), number, name, purpose, value,
                       label=name)
        record = self.records.get(component["name"]) or {}
        leg = record.get("legs", {}).get(port.get("name"))
        # a pin is said by the label printed beside it; its port name stays the key the drawing looks it up by
        printed = part_facts.printed_names(record).get(port.get("name"), port.get("name"))
        short = "%s %s" % (self.shorts.get(component["name"], component["name"]), printed)
        said = "%s %s" % (self.display_names.get(component["name"], component["name"]), printed)
        note = " (%s)" % leg if leg else ""
        return End(PART, component["name"], short, said + note, port.get("name"), said,
                   power_rail=part_rail(record, port.get("name"), self.made), label=printed, leg=note)

    def of(self, point):
        """[End] of one point (`ends_of`), named by this design."""
        return ends_of(point, self.end, self.joined)
