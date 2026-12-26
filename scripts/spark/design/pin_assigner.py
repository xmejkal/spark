"""
Which pin should each signal go on, and why? The CLI `assign_pins.py` asks it.

A check on a finished pin assignment can tell you it is wrong. This works out a right one, and — the
part that matters more — says what each choice cost, so a person can disagree with it.

WHY THIS IS A SCRIPT
Because it is a constraint problem with one right family of answers, and because doing it by hand
is where the expensive mistakes live. On a real board this step took an afternoon and produced a
map that had to be redone from scratch when the microcontroller changed: the old chip could wake
from three usable pins and the new one from twenty-two, so every assignment made under the old
scarcity was the wrong shape under the new one.

THE IDEA IT ENCODES: SPEND THE SCARCE PINS LAST
A pin is not just free or taken. Some pins can do things no other pin can — wake the chip, read a
voltage — and a signal that does not need those abilities should never be given one. Assigning
greedily in the order the signals happen to be listed burns an ADC pin on an LED and then fails
on the sensor that needed it, with no explanation beyond "no pins left".

So signals are placed most-constrained-first, and each is given the LEAST capable pin that can
still do its job. That is the whole algorithm, and it is the same reasoning a careful person
applies — written down, applied consistently, and able to explain itself.

WHAT IT REFUSES TO DO
It does not silently drop a requirement it cannot meet. An impossible set comes back as a
refusal naming the signal, what it needed, and which pins could have served it and why each is
taken. A tool that half-assigns and exits zero is how a board gets built around a pin map that
was never actually satisfiable.
"""

from collections import namedtuple
from dataclasses import dataclass

from platform_base.core.outcomes import PROBLEMS
from spark.records import board_pads, board_records
from spark.design import design_codes
from spark.design import pad_order
from spark.sourcing import part_rules

#: What a signal can ask a pin for, from the contract that validates parts. Anything else in
#: `needs` is refused rather than ignored, because a typo'd requirement silently dropped produces
#: a board wrong in exactly the way the requirement existed to prevent.
#:
#: Imported rather than restated. This file kept its own copy, `("wake", "adc")`, while
#: `parts.py` validated any string at all — so a servo declaring `needs: ["pwm"]` was a good
#: record here and an impossible design there.
CAPABILITIES = part_rules.CAPABILITIES

#: Roles from the board definition that make a pin unusable for general assignment.
#:
#: `strapping` is the important one: a pin the bootloader samples at reset. Put a button on it and
#: holding that button during a reset drops the board into the bootloader instead of running.
UNAVAILABLE_ROLES = ("strapping",)

#: A signal that names a pin with one of those roles (close audit C4), and the way out. --- MVP --- (P513)
NAMED_STRAP_REFUSAL = ("%s asks for %s by name, and GPIO%d is %s — a pin this never offers, because the chip reads it "
                       "at reset; drop `pin` and spark picks another, or see P527 (#726) for a pin a connector fixes")

#: Why a named pin of a chip whose ADC2 the table records as not read lacks adc (P813): the fact and its source.
CHIP_ADC2_REASON = (": it is on ADC2, which ESP-IDF v5.5.1 does not read in oneshot mode on chip %r by default "
                    "(data/chips.json, adc2_oneshot_supported)")

#: Roles that do not disqualify a pin but make it a worse choice, and by how much.
#:
#: Reporting a role is not enough. The first version of this only noted them, and cheerfully put
#: a motor driver input on the console UART — a pin the ROM bootloader drives push-pull on every
#: reset, so the motor would twitch every time the board booted — and an enable line on the
#: module's own button. Both were printed in the output and neither was avoided.
#:
#: So a role costs something, and a pin carrying one is taken only when nothing plainer is free.
#: The numbers are ordinal, not physical: they rank pins against each other and nothing else.
ROLE_PENALTY = {
    "console_uart": 40,               # costs you the serial console, and TX moves at every reset
    "onboard_button": 20,             # something else is already wired to it, and can press it
    "onboard_led": 10,                # it will blink whatever you put on it
    "onboard_display": 30,            # a signal here drives the screen's bus, and the screen shows the noise
    "onboard_battery_sense": 20,      # a divider from the battery is wired to it, so a signal here corrupts the reading
    "spi": 5,                         # a bus: orders a kept bus pin after an equal kept pin; pad_order puts the rest
    "i2c": 5,
    "adc2_unusable_with_wifi": 1,     # orders an ADC2 pin after an equal plain pin; capability_of gives it no ADC (P798)
}
#: The bus penalty is below one ability on purpose (2026-09-29, the bin: at 15 two plain signals went onto ADC1).
#: Since P1010 the order of the bus pads is `pad_order`'s: plain, SPI, I2C, then the kept pads by this cost.
DEFAULT_ROLE_PENALTY = 5

#: Roles where something ELSE is already wired to the pin, so sharing it has a consequence a
#: person needs to be told about. The rest are caveats that may not apply: a pin being on ADC2
#: matters only if you wanted to read a voltage with it, and calling that "another job" when the
#: signal is an LED is noise dressed as a warning.
CONFLICTING_ROLES = (board_records.CONSOLE_UART, board_records.ONBOARD_BUTTON, board_records.ONBOARD_LED,
                     board_records.ONBOARD_DISPLAY, board_records.ONBOARD_BATTERY_SENSE)

#: What one unused capability costs, in the same units as a role penalty.
#:
#: These have to be ONE number, not two sorts. Ranking by capability count first and penalty
#: second meant a zero-capability pin always won — so the console UART, which can do nothing
#: special, beat a plain wake-capable pin. That is backwards: this chip has twenty-two
#: wake-capable pins and one console, and losing the console costs you bring-up.
#:
#: At 8, spending a wake pin is cheaper than the onboard button (20) or the console (40), and
#: spending an ADC pin (16, two capabilities) is still cheaper than the console. Those orderings
#: are the judgement in this file; everything else is bookkeeping.
CAPABILITY_COST = 8


class ImpossibleError(Exception):
    """Error: a requirement no pin on this board can satisfy, with the reason. `code` (design_codes) says which (P700)."""
    status = PROBLEMS  # a design read and found to ask the impossible: problems, exit 1, in every script that says it (P671)

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def capability_of(board, gpio):
    """
    Everything this pin can do, as a set — the basis for "least capable pin that will do".

    `pwm` is read from the board definition if it says anything, and otherwise assumed of every
    pin. That default is deliberate and it is a statement about the chips this tool targets, not
    laziness: an ESP32 routes its LEDC timers through a GPIO matrix, so any output pin can carry
    a PWM. A board where that is NOT true — most STM32 parts, where PWM comes from a fixed timer
    map — says so by listing `pwm_gpio`, and then a servo signal will not land on a pin that
    cannot drive it.

    `adc` is a pin in `adc_gpio` that the record does not put on ADC2 (its `adc2_unusable_with_wifi` role): a pin on
    ADC2 reads no voltage while the radio is on, so a signal that needs adc never lands there, and a plain signal
    spends it before an ADC1 pin (P798). A record with no such role is read as its `adc_gpio` says. Nor is it a pin
    of a chip whose ADC2 `data/chips.json` records as not read in oneshot mode (`adc2_unread_gpio`, P813, the
    ESP32-C3's GPIO5), with or without the role.
    """
    can = set()
    if gpio in board.get("wake_capable_gpio", []):
        can.add("wake")
    not_read = set(_adc2_gpio(board)) | set(board_records.adc2_unread_gpio(board))
    if gpio in board.get("adc_gpio", []) and gpio not in not_read:
        can.add("adc")
    if "pwm_gpio" not in board or gpio in board.get("pwm_gpio", []):
        can.add("pwm")
    return can


def _adc2_gpio(board):
    """The GPIOs the record's ADC2 role names, [] when it names none (a `"gpio": null` too)."""
    role = (board.get("pin_roles") or {}).get(board_records.ADC2_UNUSABLE_WITH_WIFI) or {}
    return role.get("gpio") or []


def roles_of(board, gpio):
    return sorted(role for role, spec in (board.get("pin_roles") or {}).items()
                  if gpio in spec.get("gpio", []))


def candidates(board):
    """
    Every header pin that may be assigned, with what it can do and what else it is.

    Keyed by silkscreen label, because that is what is printed on the board and what a person
    wiring it reads. Two labels may share a GPIO — on one real board both A4 and SS are GPIO10 —
    so assigning one has to take the other out of play, which `assign` handles by GPIO.
    """
    found = {}
    for label, gpio in sorted(board["pins"].items(), key=lambda pin: (pin[1], pin[0])):
        roles = roles_of(board, gpio)
        if any(role in UNAVAILABLE_ROLES for role in roles):
            continue
        found[label] = {"gpio": gpio, "can": capability_of(board, gpio), "roles": roles}
    return found


# --- MVP --- (P971, #1392) a board's joined pads are one pin
@dataclass(frozen=True)
class JoinedPins:
    """
    Value: which GPIOs the board's labels make one pin. Two labels on one GPIO are one pin already; a record's
    `physical.header.joined_pads` also says the pads that the maker's schematic joins inside the board, and a label
    whose pad is in a group is the group's. A board with no groups holds each label's own GPIO.
    """

    pads: board_pads.BoardPads
    joined: board_pads.JoinedPads
    gpio_of: dict

    @classmethod
    def from_record(cls, board):
        return cls(board_pads.BoardPads.from_record(board), board_pads.JoinedPads.from_record(board), dict(board["pins"]))

    def labels(self, label):
        """The labels of the pins that `label` is one with, itself included, in the group's order."""
        group = self.joined.group_of(self.pads.pad_of(label))
        found = [name for name in self.gpio_of if self.pads.pad_of(name) in group]
        return sorted(found, key=lambda name: group.index(self.pads.pad_of(name)))

    def holds(self, label):
        """The GPIOs that taking `label` takes: its own and those of every label joined to it."""
        return {self.gpio_of[name] for name in self.labels(label)}

    def said(self, label, assignments):
        """
        The refusal's added words naming the joined labels, or "" when no label of another pad of the group took a pin:
        a signal twice on one label, or an unjoined label on the same GPIO, is not the join's doing.
        """
        names = self.labels(label)
        pad = self.pads.pad_of(label)
        if not any(entry["pin"] in names and self.pads.pad_of(entry["pin"]) != pad for entry in assignments):
            return ""
        return "; the board joins %s inside itself, so they are one pin" % (", ".join(names[:-1]) + " and " + names[-1])
# --- end MVP ---


#: The lines a bus has, with the names vendors print for them — the parts library's definition,
#: imported, so a record `parts.py --validate` calls fine is one this can place (close audit C6).
BUS_LINES = part_rules.BUSES

#: Lines every device on the bus shares — which is what a bus IS. A chip select is per device:
#: the first takes the board's SS pin and the rest are ordinary signals on any free pin.
SHARED_LINES = frozenset({"SDA", "SCL", "SCK", "MOSI", "MISO"})


def bus_line(signal):
    """
    Which line of its bus a signal is, by the board's label for it — or ImpossibleError, by name.

    The line comes from the part's own name for it (`line`, kept through the instance rename),
    else from the signal's name. Until 2026-09-29 the bus path matched the signal's NAME against
    the board's labels, so `RANGEFINDER_SDA` — a named instance — silently left the bus for D3,
    and `CLK` on `bus: spi` was placed on any pin with no word (audit B2, B3).
    """
    lines = BUS_LINES.get(signal["bus"])
    if lines is None:
        raise ImpossibleError("%s is on bus %r, which is not a bus this knows: %s"
                         % (signal["name"], signal["bus"], ", ".join(BUS_LINES)), design_codes.UNKNOWN_BUS)
    line = part_rules.bus_line_of(signal["bus"], signal.get("line") or signal["name"])
    if line is None:
        raise ImpossibleError("%s is on the %s bus but %r is not one of its lines: %s"
                         % (signal["name"], signal["bus"].upper(), signal.get("line") or signal["name"],
                            ", ".join("%s (%s)" % (line_name, "/".join(names)) for line_name, names in lines.items())),
                         design_codes.NOT_A_BUS_LINE)
    return line


def board_dedicates_pins_to(board, bus):
    """
    Whether this board brings the bus out on labelled pins, which is a fact the board file
    states in `pin_roles`. A bus it does not — I2S on an ESP32, which reaches any pin through
    the GPIO matrix — has no pin to refuse for, and is placed like any signal, saying so.
    """
    return bus in (board.get("pin_roles") or {})


#: The reason of a bus line that shares the pin of the first device on the same bus, on a board that labels none (P1610).
BUS_LINE_SHARED_WHY = "on the same pin as %s, shared with everything else on the %s bus"
BUS_LINE_SPLIT_WHY = "the %s bus is split: the pin of %s lacks what this line needs, so it has a pin of its own; "
#: Value: the pin map `assign` works out. `assignments` holds one dict per placed signal (signal, pin, gpio, why, roles), and
#: `leftover` the free pins by label. It unpacks as `assignments, leftover`. The pin map as a module the firmware imports is
#: another thing: the text of `pin_map_writer.pin_module`. The board is not the map's, so `pin_module` and `pin_assignment.render` take it.
PinMap = namedtuple("PinMap", "assignments leftover")


def assign(board, signals):
    """
    Place every signal, most-constrained first, on the least capable pin that will do.

    Returns a PinMap (assignments, leftover). Raises `ImpossibleError` rather than returning a partial map.
    """
    placement = PinPlacementService(board)
    _refuse_unknown_needs(signals)
    named, rest = _split_named(board, signals)
    for signal in named:
        placement.place_named(signal)
    placement.place_rest(rest)
    return PinMap(placement.assignments, placement.leftover())


def _refuse_unknown_needs(signals):
    """ImpossibleError for the first signal that asks a pin for something no pin can do."""
    for signal in signals:
        unknown = set(signal.get("needs", [])) - set(CAPABILITIES)
        if unknown:
            raise ImpossibleError("%s asks for %s, which is not something a pin can be asked for. Known: %s"
                             % (signal["name"], ", ".join(sorted(unknown)), ", ".join(CAPABILITIES)), design_codes.UNKNOWN_NEED)


def _split_named(board, signals):
    """(the signals that name their pin, the signals left to place), each in the order given."""
    # A signal on a named bus is dedicated hardware: the board's pin for that line of that bus,
    # shared with every other device on the bus, and no optimisation applies. Without this the
    # assigner put I2C on two arbitrary GPIOs and then gave the pin actually labelled SDA to an
    # analogue input — the bus lost its hardware peripheral and the silkscreen lied. A bus line
    # the board does not label is refused, not placed somewhere quiet.
    placed_by_name, to_place = [], []
    for signal in signals:
        if not signal.get("bus") or signal.get("pin"):
            (placed_by_name if signal.get("pin") else to_place).append(signal)
            continue
        line = bus_line(signal)
        if line in board["pins"]:
            placed_by_name.append(dict(signal, pin=line, line=line))
        elif line == "SS" or not board_dedicates_pins_to(board, signal["bus"]):
            # A select can go anywhere (see below); so can every line of a bus this board routes
            # through its matrix rather than to labelled pins — I2S on the ESP32. Refusing those
            # made the shipped MAX98357A unplaceable for an evening (close audit C6).
            to_place.append(dict(signal, line=line))
        else:
            raise ImpossibleError("%s needs the %s bus's %s line and this board labels no %s pin — "
                             "add it to the board file's pins, or use another board"
                             % (signal["name"], signal["bus"].upper(), line, line), design_codes.BUS_LINE_NOT_ON_BOARD)
    return placed_by_name, to_place


class PinPlacementService:
    """
    Service: the pins taken so far while `assign` places its signals. `place_named` takes each signal that names its pin,
    then `place_rest` the others, hardest first. `assignments` holds one dict per placed signal, `taken_gpio` the GPIOs
    spent (a joined pad's too), `bus_holders` {gpio: (bus, line)} for each shared line's pin, and `deferred` the selects
    that a named signal passes on to `place_rest`.
    """

    def __init__(self, board):
        self.board = board
        self.available, self.joined = candidates(board), JoinedPins.from_record(board)
        self.assignments, self.taken_gpio, self.bus_holders, self.deferred = [], set(), {}, []

    def leftover(self):
        """The free pins by label."""
        return {label: pin for label, pin in self.available.items() if pin["gpio"] not in self.taken_gpio}

    def place_named(self, signal):
        """A signal that names its own pin is honoured first and without argument."""
        label = signal["pin"]
        if label not in self.board["pins"]:
            raise ImpossibleError("%s asks for pin %r, which this board does not bring out"
                             % (signal["name"], label), design_codes.NO_SUCH_PIN)
        gpio = self.board["pins"][label]
        roles = roles_of(self.board, gpio)
        self._refuse_unsuitable(signal, label, gpio, roles)
        line = signal.get("line") if signal.get("bus") else None
        if gpio in self.taken_gpio:
            self._share_or_defer(signal, label, gpio, line, roles)
            return
        self.taken_gpio |= self.joined.holds(label)
        if line in SHARED_LINES:
            self.bus_holders[gpio] = (signal["bus"], line)
        self.assignments.append({
            "signal": signal["name"], "pin": label, "gpio": gpio,
            "why": ("on the board's own %s pin — dedicated hardware, not a choice"
                    % signal["bus"].upper()) if signal.get("bus")
                   else "asked for by name — dedicated hardware, not a choice",
            "roles": roles})

    def _refuse_unsuitable(self, signal, label, gpio, roles):
        # Named is not exempt. A signal that names its pin was honoured without a look at what it
        # asked for or what the pin is: a wake button on GPIO47 (not wake-capable), an ADC sense on
        # GPIO38, a button on the BOOT strap — all "dedicated hardware, not a choice", exit 0,
        # while the same signals without `pin` landed right (close audit C4).
        blocked = [role for role in roles if role in UNAVAILABLE_ROLES]
        if blocked:
            raise ImpossibleError(NAMED_STRAP_REFUSAL % (signal["name"], label, gpio, ", ".join(blocked)),
                             design_codes.NAMED_PIN_UNSUITABLE)
        cannot = set(signal.get("needs", [])) - capability_of(self.board, gpio)
        if cannot:
            raise ImpossibleError("%s asks for %s by name and needs %s, which GPIO%d cannot do%s" % (signal["name"], label, ", ".join(
                sorted(cannot)), gpio, _why_not_adc(cannot, roles, self.board, gpio)), design_codes.NAMED_PIN_UNSUITABLE)

    def _share_or_defer(self, signal, label, gpio, line, roles):
        """A named signal whose GPIO is taken: a shared line of the same bus shares it, a select goes anywhere, else refused."""
        if line in SHARED_LINES and self.bus_holders.get(gpio) == (signal["bus"], line):
            self.assignments.append({
                "signal": signal["name"], "pin": label, "gpio": gpio,
                "why": "on the board's own %s pin, shared with everything else on the %s bus"
                       % (line, signal["bus"].upper()),
                "roles": roles})
        elif line == "SS":
            # Every SPI device has its own select; the first took SS, this one goes anywhere.
            self.deferred.append(dict(signal, pin=None))
        else:
            raise ImpossibleError("%s asks for %s (GPIO%d), which is already taken"
                             % (signal["name"], label, gpio) + self.joined.said(label, self.assignments), design_codes.PIN_TAKEN)

    def place_rest(self, to_place):
        """The rest: hardest to place first, so a scarce pin is never spent on a signal that could have used any pin at all."""
        for signal in sorted([s for s in to_place + self.deferred if not s.get("pin")], key=lambda s: -len(set(s.get("needs", [])))):
            self._place_free(signal)

    def _place_free(self, signal):
        needs = set(signal.get("needs", []))
        # A shared line (SDA, SCL, SCK, MOSI, MISO) on a bus this board does not label reuses the pin of the bus's first device (P1610)
        first = next((a for a in self.assignments if self.bus_holders.get(a["gpio"]) == (signal.get("bus"), signal.get("line"))), None)
        if first and needs <= capability_of(self.board, first["gpio"]):
            self.assignments.append(dict(first, signal=signal["name"], why=BUS_LINE_SHARED_WHY % (first["signal"], signal["bus"].upper())))
            return
        usable = {label: pin for label, pin in self.available.items()
                  if pin["gpio"] not in self.taken_gpio and needs <= pin["can"]}
        if not usable:
            raise ImpossibleError(_why_not(self.board, signal, needs, self.available, self.taken_gpio), design_codes.NO_PIN_LEFT)

        # The least capable, least encumbered pin that still does the job, a bus pad after the plain ones (PAD_ORDER,
        # P1010) — so abilities stay available for the signals that need them, and pins with another job stay free for
        # as long as possible. Ties break on GPIO number, for a stable answer. The free pads ride along for the why.
        label = min(usable, key=lambda name: PAD_ORDER.rank(usable[name], needs))
        pin = dict(usable[label], free=usable)
        self.taken_gpio |= self.joined.holds(label)
        why = _any_pin_why(self.board, signal, _why(needs, pin), first)
        if signal.get("line") in SHARED_LINES:
            self.bus_holders[pin["gpio"]] = (signal["bus"], signal["line"])
        self.assignments.append({
            "signal": signal["name"], "pin": label, "gpio": pin["gpio"],
            "why": why, "roles": pin["roles"]})


def _any_pin_why(board, signal, why, first):
    """`why`, with the reason a select or a bus line went to a pin of its own put before it; `first` is the bus's holder."""
    if first:
        return BUS_LINE_SPLIT_WHY % (signal["bus"].upper(), first["signal"]) + why
    if signal.get("line") == "SS" and board_dedicates_pins_to(board, signal.get("bus", "")):
        return "a chip select — every SPI device has its own, and the board's SS pin is taken, so any pin serves; " + why
    if signal.get("bus") and signal.get("line"):
        return ("on the %s bus, which this board routes through its GPIO matrix rather than "
                "to labelled pins, so any pin serves; " % signal["bus"].upper()) + why
    return why


def _why_not_adc(cannot, roles, board, gpio):
    """
    The refusal's reason when the pin lacks adc for being on ADC2, or "": in the chip fact's words when the table
    records the chip's ADC2 as not read (P813), which win over the role's, since the fact is the stronger one; else in
    the role's own words (P798).
    """
    if "adc" in cannot and gpio in board_records.adc2_unread_gpio(board):
        return CHIP_ADC2_REASON % (board.get("chip"),)
    if "adc" in cannot and board_records.ADC2_UNUSABLE_WITH_WIFI in roles:
        return ": it is %s, so spark keeps an adc signal off it; pick an ADC1 pin" % (
            board_records.PIN_ROLES[board_records.ADC2_UNUSABLE_WITH_WIFI])
    return ""


def _penalty(roles):
    """How reluctant we should be to spend this pin, from its roles."""
    return sum(ROLE_PENALTY.get(role, DEFAULT_ROLE_PENALTY) for role in roles
               if role != "not_wake_capable")


def _cost(pin, needs=frozenset()):
    """
    What spending this pin costs: the abilities it wastes, plus the job it already has.

    One number, so the two can be traded against each other. `needs` are not wasted — a signal
    that asked for `wake` is not squandering the wake pin it gets.
    """
    wasted = len(pin["can"] - set(needs))
    return wasted * CAPABILITY_COST + _penalty(pin["roles"])


#: The order the free pads are offered in, and the why of a bus pad (P1010).
PAD_ORDER = pad_order.PadOrder(_cost, CONFLICTING_ROLES)


def _why(needs, pin):
    """One sentence a person can disagree with. `pin` may carry `free`, the free pads that could serve it (P1010)."""
    said = PAD_ORDER.why(needs, pin, pin["free"]) if "free" in pin else None
    if said:
        return said
    if needs:
        spare = sorted(pin["can"] - needs)
        if spare:
            # "because nothing else was available" was said here while pins with the same ability
            # sat free below it — a reason a person can disagree with must first be true (I8).
            return ("needs %s; the cheapest pin that has it, though it also does %s, which is spent here"
                    % (", ".join(sorted(needs)), ", ".join(spare)))
        return "needs %s, and this pin does exactly that and no more" % ", ".join(sorted(needs))
    shared = [role for role in pin["roles"] if role in CONFLICTING_ROLES]
    if shared:
        return ("needs nothing special, but something else is already wired here (%s) — taken "
                "only because nothing free was left" % ", ".join(shared))
    if pin["can"]:
        return ("needs nothing special; the cheapest pin left could still %s, which is spent here"
                % " and ".join(sorted(pin["can"])))
    return "needs nothing special, and this pin can do nothing special — the right trade"


def _why_not(board, signal, needs, available, taken_gpio):
    """An impossibility, explained by naming who has the pins it wanted."""
    could_have = {label: pin for label, pin in available.items() if needs <= pin["can"]}
    if not could_have:
        return ("%s needs %s, and no pin on this board can do that at all"
                % (signal["name"], ", ".join(sorted(needs)) or "a pin"))
    return ("%s needs %s. %d pin(s) could have served it — %s — and every one is already taken. "
            "Free a pin, or move this signal to a board with more of them."
            % (signal["name"], ", ".join(sorted(needs)) or "a pin",
               len(could_have), ", ".join(sorted(could_have))))
