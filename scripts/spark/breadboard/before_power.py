"""
What must be true before power is applied to one build (P191, P826): each supply from off the board, whose voltage the
sheet does not set, and what each part's record says: its CONFLICTs, the pins the firmware must pull up (P204), the pins
that must not float, the outputs that end in its own socket (P864) and its host requirements, in the record's own words. `BeforePower` holds them as facts, which a
page reads; `BeforePowerList` gives the sheet's "Before you power it" lines from them and decides nothing again.
"""

import collections
import html
import itertools
import re

from spark.design import board_components, power_rails
from spark.sourcing import part_rules

#: What one item is: a supply from off the board, a CONFLICT, a pin the firmware must pull up, a pin that must not float,
#: the outputs that end in the part's own socket (as the record says, with and without a look at a real module), or one of
#: a record's host requirements.
OFF_BOARD_SUPPLY, CONFLICT, FIRMWARE_PULL, UNUSED_PIN, OWN_SOCKET, OWN_SOCKET_UNVERIFIED, HOST_REQUIREMENT = (
    "off-board-supply", "conflict", "firmware-pull", "unused-pin", "own-socket", "own-socket-unverified", "host-requirement")
#: One item: its kind; its subject, the name its line opens with (a supply's net, the component of a CONFLICT, a firmware
#: pull or an unused pin, the record's name for a host requirement); its pin (None for a supply and a host requirement);
#: its record id (None for a supply, which the circuit gives); the record's own words (the CONFLICT's line, the pin's note
#: or "" with none, the requirement, the rail of the pins of an own socket; None for a supply and a firmware pull); and a supply's users, the components on it,
#: sorted (() for every other kind).
BeforePowerItem = collections.namedtuple("BeforePowerItem", "kind subject pin record said users")
#: The heading over the lines, on the sheet and on a page.
HEADING = "Before you power it"


def own_socket_items(part, ends, name):
    """The one item for the pins of `part` that end in its own socket (`ends`, from `power_rails.own_socket_ends`), or none.
    `name` is what the line calls the part (`board_components.display_names`)."""
    pins = [(supply["pin"], supply.get("rail")) for owner, supply, _ in ends if owner is part]
    if not pins:
        return []
    kind = OWN_SOCKET if part["own_socket"].get("verified") is True else OWN_SOCKET_UNVERIFIED
    return [BeforePowerItem(kind, name, ", ".join(pin for pin, _ in pins), part["id"], pins[0][1], ())]


class BeforePower:
    """Value: the items, in the sheet's order, and the design's record ids, each of which `parts.py --show` shows whole;
    `of` sorts them."""

    def __init__(self, items, records):
        self.items = list(items)
        self.records = list(records)

    def as_data(self):
        """The JSON form, `{items: [{kind, subject, pin, record, said, users}], records}` (P888): a `users` tuple is a list."""
        return {"items": [dict(item._asdict(), users=list(item.users)) for item in self.items], "records": self.records}

    @classmethod
    def of(cls, design_parts, supplies):
        """From the design's parts and `supplies` ({net: the components on it}): the supplies first, then for each part
        its CONFLICTs, its firmware pulls and its unused pins, and its record's host requirements once per record."""
        names = board_components.display_names(design_parts)  # P1267: words only; the supply's users are component names, the keys
        items = [BeforePowerItem(OFF_BOARD_SUPPLY, net, None, None, None, tuple(sorted(names.get(user, user) for user in users)))
                 for net, users in supplies.items()]
        seen, ends = set(), power_rails.own_socket_ends(design_parts)
        for part in design_parts:
            name = names[board_components.component_name(part)]
            items += [BeforePowerItem(CONFLICT, name, conflict["pin"], part["id"], conflict["line"], ())
                      for conflict in part_rules.conflicts_of(part)]
            items += [BeforePowerItem(FIRMWARE_PULL, name, pin, part["id"], None, ())
                      for pin in part.get("_firmware_pulls", [])]
            items += [BeforePowerItem(UNUSED_PIN, name, pin["pin"], part["id"], pin.get("note", ""), ())
                      for pin in part.get("unused_pins") or []]
            items += own_socket_items(part, ends, name)
            if part["id"] not in seen:
                seen.add(part["id"])
                items += [BeforePowerItem(HOST_REQUIREMENT, board_components.record_short_name(part), None, part["id"], requirement, ())
                          for requirement in part.get("host_requirements") or []]
        return cls(items, sorted({part["id"] for part in design_parts}))


class BeforePowerList:
    """Renderer: the items as Markdown lines, one template per kind, then the line that names each record whole."""

    #: The line of each kind, filled from an item's fields; a supply's users are joined by commas.
    TEMPLATES = {
        OFF_BOARD_SUPPLY: "- {subject} comes from off the board, and this sheet does not say its voltage: check it "
                          "against the supply range of {users} (`parts.py --show`) before you connect it",
        CONFLICT: "- **CONFLICT** on {subject}: {said}",
        FIRMWARE_PULL: "- {subject} {pin} has no resistor: the firmware must pull it up with Pin.PULL_UP, as `pins.py` "
                       "says (P204)",
        UNUSED_PIN: "- {subject} {pin}: {said}",
        OWN_SOCKET_UNVERIFIED: "- {subject} {pin}: the record says that the module has its own socket for the {said}, and nobody "
                               "has looked at a real module yet. Look for it first. If it is there, plug only the {said} into it: "
                               "never a supply, and never ground. If it is not there, wire the {said} to the pads {pin}.",
        OWN_SOCKET: "- {subject} {pin}: in the module's own socket. Plug only the {said} into it, never a supply and never ground.",
        HOST_REQUIREMENT: "- {subject}: {said}",
    }

    def render(self, before_power):
        lines = [self.TEMPLATES[item.kind].format(**item._replace(users=", ".join(item.users))._asdict())
                 for item in before_power.items]
        shows = ", ".join("`parts.py --show %s`" % record for record in before_power.records)
        return lines + ["", "Each record whole, with what it asks of the board: %s." % shows]


class BeforePowerHtmlList:
    """
    Renderer: the items as HTML, the same words as `BeforePowerList`: its TEMPLATES, turned into HTML once (the leading
    "- " goes, `**x**` becomes `<strong>`, a backticked word `<code>`), and then each html-escaped field is formatted into
    them. A mark is never converted on a filled line, so a record's own `2**8 or 2**9` or a lone backtick stays text. It takes
    the items as plain dicts with the fields of a BeforePowerItem, as a page holds them.
    """

    #: What each template starts with: a Markdown bullet.
    BULLET = "- "
    MARKS = ((re.compile(r"\*\*(.+?)\*\*"), r"<strong>\1</strong>"), (re.compile(r"`([^`]+)`"), r"<code>\1</code>"))

    def __init__(self):
        self.templates = {kind: self._html(template) for kind, template in BeforePowerList.TEMPLATES.items()}

    def _html(self, template):
        text = html.escape(template.removeprefix(self.BULLET))
        for mark, tag in self.MARKS:
            text = mark.sub(tag, text)
        return "<li>%s</li>" % text

    def items(self, items):
        """One `<li>` line for each item (a dict), in the order given. A run, the host requirements of one record that
        stand together, is one `<li>` (P828 step 2): the part's name once, then the run's lines, so a long name is not
        read eight times. Any other kind stands alone, so a CONFLICT never joins a run."""
        lines = []
        for _key, run in itertools.groupby(items, key=self._run_key):
            run = list(run)
            lines.append(self._host_run(run) if len(run) > 1 else self.templates[run[0]["kind"]].format(**self._fields(run[0])))
        return lines

    @staticmethod
    def _run_key(item):
        """The key that joins neighbours into a run: a host requirement's record and name, else a key of its own."""
        return (HOST_REQUIREMENT, item["record"], item["subject"]) if item["kind"] == HOST_REQUIREMENT else object()

    @staticmethod
    def _host_run(run):
        """A run as one `<li>`: the part's name in `<strong>`, then a list of the run's lines."""
        said = "".join("<li>%s</li>" % html.escape(str(item["said"])) for item in run)
        return "<li><strong>%s</strong><ul>%s</ul></li>" % (html.escape(str(run[0]["subject"])), said)

    @staticmethod
    def _fields(item):
        """The item's fields as html-escaped text, a supply's users joined by commas."""
        return {key: html.escape(str(value)) for key, value in dict(item, users=", ".join(item["users"])).items()}

    @staticmethod
    def records_line(records):
        """The paragraph that names each record whole, as the sheet's last line does."""
        shows = ", ".join("<code>parts.py --show %s</code>" % html.escape(str(record)) for record in records)
        return "<p>Each record whole, with what it asks of the board: %s.</p>" % shows
