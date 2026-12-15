"""
Compare a written rule against the design that was actually built.

    compare_design.py dist/board/circuit.json

Exit 0 if every rule holds, 1 if one does not. Each failure names the net, the parts on it, and
what to add.

This exists because of a pattern that showed up three times in one project, always the same shape:
a rule written down, an artifact that did not implement it, and nothing comparing the two. A
design-rules document required I2C pull-ups; the board carried six resistors and not one was a
pull-up; the two disagreed from the day the rule was written and no check could see it, because
the rule lived in prose and the truth lived in a netlist.

The other checks in this plugin read a design description. This one reads `circuit.json` — the
compiled output of the thing that will actually be fabricated — so what it reports is a property
of the board rather than of somebody's description of the board.
"""

import json
from pathlib import Path

from spark.design import built_circuit
from spark.design import fab
from spark.design import netlist
from spark.design.power_rails import GROUND_NETS
from spark.checks import check_codes
from spark.core.outcomes import OK, COULD_NOT_RUN, status_of
from spark.core.result import Refusal
from spark.sourcing.part_rules import PULLUP_MAX_OHM, PULLUP_MIN_OHM


#: The three answers a caller must be able to tell apart.
#:
#: An autonomous caller cannot act on prose, and it especially cannot act on an exit code that
#: conflates "I looked and everything is fine" with "I could not look". That conflation already
#: cost this project once: an eval scored zero on every run because the files were outside the
#: sandbox, and a zero that means "found nothing" is indistinguishable from a zero that means
#: "could not read the board" — so the obvious reading was that the reviewer did not work.


class Failure:
    """One rule that the built design does not satisfy."""

    def __init__(self, rule, subject, detail, fix=None):
        self.rule = rule
        self.subject = subject
        self.detail = detail
        self.fix = fix

    def as_data(self):
        return {"rule": self.rule, "subject": self.subject,
                "detail": self.detail, "fix": self.fix}

    def __str__(self):
        text = "  [%s] %s: %s" % (self.rule, self.subject, self.detail)
        if self.fix:
            text += "\n      %s" % self.fix
        return text


def could_not_run(reason, code, **detail):
    """A refusal a caller can act on, rather than a message a caller has to read: its `reason` is a Refusal with `code`
    (check_codes)."""
    return dict({"tool": "compare_design", "status": COULD_NOT_RUN, "reason": Refusal(reason, code)}, **detail)


def render(result):
    """
    The human view, built from the result rather than beside it.

    Two code paths would drift, the same way a rule in prose drifts from the board it describes —
    which is the failure this whole script exists to catch.
    """
    if result["status"] == COULD_NOT_RUN:
        return "could not run: %s" % result["reason"]

    lines = ["%s: %d rule(s) checked against the built design"
             % (result["design"], result["checked"])]
    if result["status"] == OK:
        lines.append("\nevery rule holds.")
        return "\n".join(lines)

    lines.append("\n%d rule(s) the board does not satisfy:\n" % len(result["problems"]))
    for problem in result["problems"]:
        line = "  [%s] %s: %s" % (problem["rule"], problem["subject"], problem["detail"])
        if problem.get("fix"):
            line += "\n      %s" % problem["fix"]
        lines.append(line)
    return "\n".join(lines)


#: The one walk over a built netlist (P35). This file's own class was the only one of three that
#: had learned a trace may name no net; `netlist.Netlist` is that class, moved, so the other
#: callers inherit the lesson instead of each rediscovering it.
Netlist = netlist.Netlist


def nets_for_line(netlist, line):
    """
    Which nets a bus line names: a net by its name, or a pin by `Component.PIN`.

    Both, because a bus is written down two ways and neither covers the other. A hand-written
    board.tsx wires SDA to a net actually called SDA — the smart bin does. spark's own generator
    wires every signal PIN TO PIN, so on a board it produced no net is called SDA at all and a
    rule naming one could only ever report "no net of that name" (backlog P45). The pin form
    resolves through the shared walker, which since P29 knows a pad by every name it answers to.
    """
    named = netlist.net_named(line)
    if named is not None:
        return [named]
    component, _, pin = line.partition(".")
    return sorted(netlist.nets_of(component, pin)) if pin else []


def check_i2c_pullups(netlist, buses, supply_nets=(), voltages=None):
    """
    Every I2C line has a pull-up to a power rail, of a plausible value.

    I2C has no push-pull high side: every device only ever pulls down, so without a pull-up the
    bus never leaves logic 0 and nothing answers. Breakout boards often carry their own, which is
    exactly why this gets left off a board — it works on the bench with one module and fails when
    that module is swapped for one without them.

    `buses` names the nets to check, because no netlist format records that a net is an I2C line. With `voltages` from the
    records (`pull_up_voltages`), a pull-up to a net above the board's logic voltage fails too (P2115).
    """
    failures = []

    for line in buses:
        net_ids = nets_for_line(netlist, line)
        if not net_ids:
            failures.append(Failure(
                "i2c-pullups", line, "nothing of that name in the built design",
                "nets present: %s" % ", ".join(
                    sorted(n.get("name", "?") for n in netlist.nets.values()))))
            continue

        pulled_up = pull_ups_on(netlist, net_ids, supply_nets)
        if not pulled_up:
            on_the_net = sorted({name for net_id in net_ids
                                 for name, _ in netlist.members[net_id]})
            failures.append(Failure(
                "i2c-pullups", line,
                "nothing pulls it up: no resistor on it reaches a power net",
                "on this net: %s. Add a resistor from %s to a supply."
                % (", ".join(on_the_net) or "nothing", line)))
            continue
        failures += out_of_band(line, pulled_up)
        if voltages is not None:
            failures += pull_up_voltages(netlist, ("i2c-pullups", line), net_ids, supply_nets, voltages)[0]
    return failures


def resistor_far_ends(netlist, net_ids):
    """Value: (name, resistance, ids of the nets at its far end) of each resistor on the nets `net_ids`; the line's own nets are no far end."""
    for component_name, _ in sum((netlist.members[net_id] for net_id in net_ids), []):
        component = netlist.component(component_name)
        if component and component.get("ftype") == "simple_resistor":
            other_ends = set()
            for port_name in ("pin1", "pin2"):
                other_ends |= netlist.nets_of(component_name, port_name)
            yield component_name, component.get("resistance"), other_ends - set(net_ids)


def pull_ups_on(netlist, net_ids, supply_nets):
    """Value: (name, resistance) of each resistor on the nets `net_ids` whose far end is on a power net, so a series resistor is none (P1898)."""
    return [(name, ohms) for name, ohms, far in resistor_far_ends(netlist, net_ids) if far & netlist.power_nets(supply_nets)]


def pull_up_voltages(netlist, about, net_ids, supply_nets, voltages):
    """
    `(refusals, unknown)` for the supply nets that the nets `net_ids` reach through a resistor or sit on themselves (P2115,
    P2116): a pin wired straight to a supply is pulled up the hardest. `about` is `(rule, subject)`, what a refusal is
    filed under. `voltages` is `(io_volts, net_volts)` from the records (`power_rails.logic_volts`, `power_rails.supply_volts`). A net above the logic voltage is a refusal,
    from its held or its expected figure. A net with no held figure, or a board with no logic voltage, is unknown, never a
    pass. A `net_volts` of None (a project with no design that matches) leaves every net unknown.
    """
    io_volts, net_volts = voltages
    power = netlist.power_nets(supply_nets)
    far = set().union(set(net_ids), *(ends for _, _, ends in resistor_far_ends(netlist, net_ids)))
    reached = sorted({netlist.nets[net_id].get("name") for net_id in far & power})
    refusals, unknown = [], []
    for name in reached:
        stated = (net_volts or {}).get(name) or {}
        highest = max([value for value in (stated.get("held"), stated.get("expected")) if value is not None], default=None)
        if io_volts is not None and highest is not None and highest > io_volts:
            refusals.append(Failure(
                *about, "pulled up to %s at %g V, above the board's %g V logic, so %g V reaches the pin%s"
                % (name, highest, io_volts, highest, "" if not stated["unverified"] else " (no record verifies it: %s)" % "; ".join(stated["unverified"])),
                "move the pull-up to V33, the board's %g V rail" % io_volts))
        elif io_volts is None or stated.get("held") is None:
            unknown.append(name)
    return refusals, unknown


def unknown_pull_up_voltages(circuit, rules, supply_nets, voltages):
    """Value: a Failure for each I2C line (P2115) and each watched pin (P2116) pulled up to a supply net whose voltage no
    record gives (`pull_up_voltages`), flagged by tscircuit or not; none for `voltages` None (no project: nothing was
    asked of the records)."""
    if voltages is None:
        return []
    netlist = Netlist(circuit)
    io_volts, net_volts = voltages
    why = ("no requirements file of the project describes this circuit" if net_volts is None
           else "the board's record states no power.io_volts" if io_volts is None else "no record states its voltage")
    failures = []
    pulled = [(line, nets_for_line(netlist, line), "i2c-pullups") for line in rules.get("i2c_buses") or []]
    pulled += [("%s.%s" % pin, netlist.nets_of(*pin), "floating-input") for pin in watched_pins(rules)]
    for line, net_ids, rule in pulled:
        unknown = pull_up_voltages(netlist, (rule, line), net_ids, supply_nets, voltages)[1]
        if unknown:
            failures.append(Failure(
                rule, line, "pulled up to %s, whose voltage was not compared with the board's logic voltage: %s"
                % (", ".join(unknown), why),
                "state the voltage on the output pin that supplies it (`volts` in its part record), or compare it by hand "
                "with the board's logic voltage (power.io_volts in its record): no higher is safe"))
    return failures


def out_of_band(line, pulled_up):
    """Value: a Failure for each pull-up of `line` with a stated value outside the band a pull-up usually wants."""
    return [Failure(
        "i2c-pullups", line,
        "%s is %g ohm, outside the %g-%g band a pull-up usually wants"
        % (name, ohms, PULLUP_MIN_OHM, PULLUP_MAX_OHM),
        "too weak and the bus never rises; too strong and a device cannot pull it "
        "down. Worth checking against the bus capacitance rather than taking this "
        "band as the answer.")
        for name, ohms in pulled_up if ohms is not None and not PULLUP_MIN_OHM <= ohms <= PULLUP_MAX_OHM]


def check_floating_inputs(netlist, watch, supply_nets=(), voltages=None):
    """
    A named pin with no defined level: joined to nothing, or only to what does not hold it (a GPIO, a series resistor).

    A floating CMOS input drifts, and on a motor driver both halves of a bridge can conduct. This
    asked only "is it connected", so the quickstart's two buttons — each wired to a GPIO and to
    nothing else — read [ok] (B13). A pin holds when its net is a supply net or a ground, or a resistor on its net reaches
    one. A supply net is one in `supply_nets`, from the records (P2116, P2134); with none named, one tscircuit flags as power: the rules
    file's rails are not read, because the build writes every named net there, signal nets too. A ground is one
    tscircuit flags or a name in GROUND_NETS. `watch` names the pins worth caring about. With `voltages` from the
    records, a pin pulled up above the board's logic voltage fails too (`pull_up_voltages`): spark wires each watched
    input it writes to a GPIO, so the pull-up's voltage reaches the board. A pin a person adds by hand that reaches no
    GPIO can get a false refusal here, never a silent pass.
    """
    held = netlist.power_nets(supply_nets) | {net_id for net_id, net in netlist.nets.items()
                                              if net.get("is_ground") or net.get("name") in GROUND_NETS}
    failures = []
    for component_name, port_name in watch:
        if netlist.component(component_name) is None:
            continue
        nets = netlist.nets_of(component_name, port_name)
        subject = "%s.%s" % (component_name, port_name)
        if not nets:
            failures.append(Failure(
                "floating-input", subject,
                "connects to nothing",
                "an input left floating has no defined level; tie it, or say in the design why "
                "it is deliberately open"))
        elif not nets & held and not any(far & held for _, _, far in resistor_far_ends(netlist, nets)):
            joined = sorted({"%s.%s" % (owner, netlist.printed_name(owner, pad)) for net_id in nets
                             for owner, pad in netlist.members.get(net_id, [])} - {subject})
            failures.append(Failure(
                "floating-input", subject,
                "joined to %s and no resistor to a rail" % (", ".join(joined) or "nothing else"),
                "it has no defined level at reset or whenever its driver lets go; add a pull-up or "
                "pull-down, or remove the rule if the part pulls it itself. If pins.py pulls it up "
                "(P204), run init_project.py --force"))
        elif voltages is not None:
            failures += pull_up_voltages(netlist, ("floating-input", subject), nets, supply_nets, voltages)[0]
    return failures


def watched_pins(rules):
    """The `must_not_float` pins less those the firmware pulls up (P204): their pull has no resistor to find."""
    pulled = {tuple(pair) for pair in rules.get("pulled_by_firmware") or []}
    return [tuple(pair) for pair in rules.get("must_not_float") or [] if tuple(pair) not in pulled]


def run(circuit, rules, supply_nets=(), voltages=None):
    netlist = Netlist(circuit)
    failures = []
    if rules.get("i2c_buses"):
        failures += check_i2c_pullups(netlist, rules["i2c_buses"], supply_nets, voltages)
    pulled = {tuple(pair) for pair in rules.get("pulled_by_firmware") or []}
    if rules.get("must_not_float"):
        failures += check_floating_inputs(netlist, watched_pins(rules), supply_nets, voltages)
    # P204: the board's internal pull-up holds these, set by the firmware. A netlist cannot show that, only that the
    # pin reaches something at all.
    for component_name, port_name in sorted(pulled):
        if netlist.component(component_name) is not None and not netlist.nets_of(component_name, port_name):
            failures.append(Failure("floating-input", "%s.%s" % (component_name, port_name), "connects to nothing",
                                    "the firmware can pull up only a pin that is wired to the board"))
    return failures


def read_inputs(circuit_path, rules_path):
    """Value: ((the circuit, the rules), None), or (None, the could-not-run answer that says which of the two cannot be read)."""
    if not circuit_path.is_file():
        return None, could_not_run("no built design at %s" % circuit_path, check_codes.NO_CIRCUIT,
                                   fix=check_codes.NO_CIRCUIT.fix)
    if stale := built_circuit.build_refusal(circuit_path):  # shortcut: each lone check calls build_refusal itself, move it into the Operation when P2064 #2927 lands
        return None, could_not_run(str(stale), stale.code)
    if not rules_path.is_file():
        return None, could_not_run(
            "no rules at %s" % rules_path, check_codes.NO_RULES_FILE,
            fix=check_codes.NO_RULES_FILE.fix)
    try:
        rules = fab.read_rules(rules_path)  # --- MVP --- (P455): the one reader, so a refused file is a sentence naming it
    except fab.RulesError as refused:
        return None, could_not_run(str(refused), check_codes.RULES_REFUSED)
    try:
        return (json.loads(circuit_path.read_text()), rules), None
    except ValueError as broken:
        return None, could_not_run("not valid JSON: %s" % broken, check_codes.CIRCUIT_NOT_JSON)


def compare(circuit_path, rules_path, supply_nets=(), voltages=None):
    """Everything main() does except deciding how to say it."""
    circuit_path = Path(circuit_path)
    read, refused = read_inputs(circuit_path, Path(rules_path))
    if refused:
        return refused
    circuit, rules = read
    failures = run(circuit, rules, supply_nets, voltages)
    checked = len(rules.get("i2c_buses", [])) + len(rules.get("must_not_float", []))
    if not checked:
        # "0 rule(s) checked against the built design" and then "every rule holds", exit 0 —
        # printed over the RC car, whose H-bridge's floating inputs are this project's canonical
        # defect, by the tool written because "a rule written down, an artifact that did not
        # implement it, and nothing comparing the two". Comparing nothing is not agreement.
        return could_not_run(
            "the rules file states no rule to compare: i2c_buses and must_not_float are both "
            "empty, which is what `/spark:init` writes and where they have stayed", check_codes.NO_RULE_STATED,
            design=circuit_path.name, checked=0,
            fix=check_codes.NO_RULE_STATED.fix)
    return {
        "tool": "compare_design",
        "status": status_of(failures),
        "design": circuit_path.name,
        "checked": checked,
        "problems": [f.as_data() for f in failures],
    }
