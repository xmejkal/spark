"""
Read the board on USB (it restarts, and nothing is erased or written), and compare it with the project's board record (P219, #201).

A library: `look_at_board.LookAtBoard` calls `looker(platform, outside.run, records).run(project, port, evidence)` and gives
`report_lines(report)`; `records` is the DeployRecordStore the look reads the last deploy from (None: the store's own, P458).
deploy.py calls `looker` and `report_lines` too. It reads the image checks from project_image.py and never imports deploy.py.
The seams are the readers: `BoardReader` is how a board is read, and `EsptoolReader` is the one reader today.

    PortFinder     the boards on USB, from mpremote's list. It never opens a port.
    EsptoolReader  one board's chip, flash size and MAC, from `esptool flash-id`.
    compare        each field of the reading against the record: same, differs or unknown.
    LookService    the project's record, the port, the reading, the LookReport.
    LookReport     the verdict (match, warning or stop), the exit status and the token, as a dict too.
    report_lines   the lines a person reads, for a LookReport, with the MicroPython banner of the image (P779).

esptool restarts the board twice, into its ROM to read it and out again to run (RESETS). Nothing is erased or written.
"""

import functools
import hashlib
import json
import os
import re
import subprocess
from collections import namedtuple
from dataclasses import dataclass

from spark.bench import board_codes
from spark.bench import board_log
from spark.records import board_records
from spark.records import brief
from spark.records import deploy_record_store
from spark.bench import flasher
from spark.bench import image_evidence
from platform_base.core import outcomes
from spark.firmware import image_builder
from spark.firmware import project_image
from spark.firmware import sim_project
from spark.records import tool_finder
from platform_base.core.events import INDENT
from platform_base.core.text_guards import ValueMessageError, flat_line, guard_lines, printable

#: mpremote devs lists these for Bluetooth and the debug console, and they are no board.
NOT_A_BOARD = "0000:0000"
#: What mpremote devs prints in the serial column of a board that reports no USB serial.
NO_SERIAL = "None"
#: The look's port line when the board shows on more than one node (P333).
ALSO_ON = "  (one board on more nodes, also %s: the same USB serial. If these are two boards, unplug one)"
Port = namedtuple("Port", "device serial usb product also_on", defaults=((),))
#: What esptool said, each field None when it could not be parsed. flash_mb is a number of MB.
BoardReading = namedtuple("BoardReading", "chip flash_mb mac")
MB = 1024 * 1024
#: How long a subprocess may take, in seconds: mpremote only lists, esptool connects to a board and may wait for it.
LIST_TIMEOUT_S, READ_TIMEOUT_S = 15, 60

RESTART_NOTICE = "the board restarts while it is read: a running program stops and starts again. Nothing is erased or written."
TOKEN_LINE = "token  %s  for deploy.py --token. It is not your yes: deploy.py asks for that."
# --- MVP ---
#: The look's line above the limits of the project: what the passed runs cannot show, so only the board can.
LIMITS_HEADING_MESSAGE = "what this simulation cannot show, so test it on the board:"
#: The look's line above the must lines of the brief that no passed scenario named in a step's `name:`.
MUST_UNNAMED_HEADING_MESSAGE = "no scenario named these must lines, so test them on the board:"
#: What the deploy question says of those lines (deploy_service adds it after the look's caveats): the count, singular or plural (option C).
MUST_UNNAMED_CAVEAT_MESSAGES = ("%d must line was not named by any scenario (see the look)",
                                "%d must lines were not named by any scenario (see the look)")
#: Why the brief's must lines could not be compared with the step names: the file cannot be read, or the brief.Brief.problem code.
WHY_BRIEF_UNREADABLE = "the project's brief cannot be read"
BRIEF_PROBLEM_WHYS = {brief.PROBLEM_BAD_JSON: "the project's brief is not valid JSON",
                      brief.PROBLEM_NOT_OBJECT: "the project's brief is not a JSON object",
                      brief.PROBLEM_MUST_NOT_LIST: "the brief's must is not a list"}
#: What the person does about a brief that exists and cannot give its must lines.
BRIEF_ADVICE = "fix .spark/project.json, then look again"
#: The start of the no_port stop's sentence, before its cable check: beside the asleep fix it stands alone (P1022).
NO_BOARD = "no board found."
# --- end MVP ---


def board_token(mac):
    """The board half of the look's token: 4 hex of sha256(MAC). It shows a look was made on this board; it is no secret."""
    return hashlib.sha256(mac.encode()).hexdigest()[:4]


#: How esptool 5.5.0 starts the line of its failure on stderr; the lines after it are a URL or a hint (P282's research).
ESPTOOL_ERROR = "ERROR: "


# --- MVP ---
class LookStopError(ValueMessageError):
    """Error: the look cannot go on. The message is the whole sentence, its values flattened (P444). `reason` is the board_codes code that names why, a
    required keyword, so no raise site goes without one (P433). When esptool could not read the board, `port` is its
    port and `tool_said` esptool's own line of the failure, shown to the person and never decided on (P282)."""

    def __init__(self, template, *values, port=None, tool_said=None, reason):
        super().__init__(template, *values)
        self.port, self.tool_said, self.reason = port, tool_said, reason


#: Value. One thing the look found that deploy.py will refuse: its board_codes code and the sentence a person reads.
Stop = namedtuple("Stop", "code sentence")
#: Value. Why the look gave no token: a board_codes code and the sentence a person reads.
NoToken = namedtuple("NoToken", "code sentence")
#: Why there is no token when the image file is gone or unreadable since the look found it (P1111), with the same
#: reason, no_image, as the deploy gate gives.
IMAGE_GONE_REASON = "the image file is gone or unreadable since the look found it"
# --- end MVP ---


def esptool_said(stderr):
    """esptool's own line of the failure in `stderr`: the first that starts with ESPTOOL_ERROR, else None."""
    return next((line.strip() for line in (stderr or "").splitlines() if line.startswith(ESPTOOL_ERROR)), None)


#: macOS lists a USB serial port twice, as /dev/cu.<name> (the one mpremote lists) and /dev/tty.<name>.
TTY_PREFIX, CU_PREFIX = "/dev/tty.", "/dev/cu."


def node_name(device):
    """`device` as the list names it: a macOS /dev/tty.<name> becomes /dev/cu.<name>, the same port (P865, the alias), and
    a link, as Linux's /dev/serial/by-id/<name>, is the port it points to (P1087)."""
    device = os.path.realpath(device) if os.path.islink(device) else device
    return CU_PREFIX + device[len(TTY_PREFIX):] if device.startswith(TTY_PREFIX) else device


def listed_devices(rows):
    """The devices of `rows` (Port rows) on one line, or "none": the list that a stop and the doctor name (P1087)."""
    return ", ".join(row.device for row in rows) or "none"


class PortFinder:
    """The boards on USB. It runs mpremote's `devs`, which only lists, never opens a port or runs code on a board."""

    def __init__(self, shell, run=subprocess.run):
        self.command, self.run = tool_finder.command_for(shell) + ["devs"], run

    def nodes(self):
        try:
            done = self.run(self.command, capture_output=True, text=True, timeout=LIST_TIMEOUT_S)
        except OSError as cannot:
            raise LookStopError("could not list the boards on USB: %s", cannot, reason=board_codes.LIST_FAILED)
        except subprocess.TimeoutExpired:
            raise LookStopError("could not list the boards on USB: mpremote took more than %d s. %s",
                           LIST_TIMEOUT_S, flasher.EsptoolFlasher.boot_hint_for(board_records.ButtonPlaces.EMPTY),
                           reason=board_codes.LIST_TIMEOUT)
        if done.returncode:
            lines = (done.stderr or "").strip().splitlines()
            raise LookStopError("could not list the boards on USB: %s", lines[-1] if lines else "mpremote exited with %d" % done.returncode,
                           reason=board_codes.LIST_FAILED)
        rows = [line.split(None, 3) for line in done.stdout.splitlines()]
        return [Port(*(row + [""])[:4]) for row in rows if len(row) >= 3 and row[2] != NOT_A_BOARD]

    def require_one_port(self, script):
        """The port of the one board on USB. LookStopError when there is none, or when there are two or more: it lists them
        and names `script`'s --port (P218's D25)."""
        return self.require_one_board(script).device

    def find_row(self, port):
        """The Port row the look reads (P865): find_listed's, for look.py. A named port is found softly: None when the list does
        not hold it or cannot be read, and it is read as before."""
        if not port:
            return self.find_listed("look.py")
        try:
            return self.find_listed("look.py", port)
        except LookStopError:
            return None

    def find_listed(self, script, port=None):
        """The Port row of the one board on USB as require_one_board gives it for `script`, or the row of `port` when it is
        named (P892): None when the list does not hold it, and LookStopError when the list fails. A tty. port is its cu. port."""
        if not port:
            return self.require_one_board(script)
        return next((row for row in self.nodes() if node_name(row.device) == node_name(port)), None)

    def require_one_board(self, script, port=None):
        """The Port row of the one board on USB, or of `port` when it is given. LookStopError as require_one_port says, and
        when `port` is not in the list. A tty. port is its cu. port (P892)."""
        found = self.nodes()
        if port:
            named = [each for each in found if node_name(each.device) == node_name(port)]
            if not named:
                raise LookStopError("no board on %s: mpremote devs does not list it (it lists: %s).", port, listed_devices(found),
                                reason=board_codes.PORT_NOT_LISTED)
            return named[0]
        on_usb = boards_of(found)
        if not on_usb:
            raise LookStopError("no board found. No USB port is listed (mpremote devs). Plug it straight into the computer with a data cable, not a hub that gives power only. "
                           "If the plug is USB-C, turn it around, or use a USB-A to USB-C cable.", reason=board_codes.NO_PORT)
        if len(on_usb) > 1:
            lines = [_listed(board) for board in on_usb]
            raise LookStopError.of_lines(["%d boards on USB:" % len(on_usb)] + lines
                                     + ["%s --port %s  (unplug one to tell them apart)" % (script, port_of(on_usb[0]).device)],
                                     reason=board_codes.TWO_BOARDS)
        return port_of(on_usb[0])


def boards_of(ports):
    """The boards behind `ports`, each a list of its Port rows, in the order listed (P333). Rows with one USB serial, USB
    id and product are one board only when one of them is named by that serial: macOS shows a CP2104 as
    /dev/cu.SLAB_USBtoUART and /dev/cu.usbserial-<serial>. Every other row is a board of its own, so two clones that share
    a serial (/dev/ttyUSB0 and /dev/ttyUSB1, both `0001`) still stop as two boards, and so do rows with no serial
    (mpremote prints `None`)."""
    grouped = {}
    for port in ports:
        known = port.serial not in ("", NO_SERIAL)
        grouped.setdefault((port.serial, port.usb, port.product) if known else ("device", port.device), []).append(port)
    return [board for rows in grouped.values() for board in ([rows] if len(rows) > 1 and _named_by_serial(rows) else [[row] for row in rows])]


def _named_by_serial(rows):
    return any(row.device.endswith(row.serial) for row in rows)


def port_of(board):
    """The Port a board is used on: the node named by its serial (the one the T-Display was read on), or the board's only
    node. Its `also_on` names the board's other nodes."""
    chosen = next((port for port in board if len(board) > 1 and port.device.endswith(port.serial)), board[0])
    return chosen._replace(also_on=tuple(port.device for port in board if port is not chosen))


def _listed(board):
    port = port_of(board)
    return "  %s  %s  %s%s" % (port.device, port.serial, port.product, "  (also %s)" % ", ".join(port.also_on) if port.also_on else "")


class BoardReader:
    """How a board is read. `read(port)` returns a BoardReading, or raises LookStopError when the board cannot be read."""

    def read(self, port):
        raise NotImplementedError


class EsptoolReader(BoardReader):
    """esptool 5.5.0's `flash-id` output, parsed with anchored lines. A field that does not parse is None."""

    #: Into the ROM to read, and out again: two restarts. The flags override ESPTOOL_BEFORE and ESPTOOL_AFTER (esptool 5.5.0),
    #: and `--after no-reset` would leave the chip in the ROM, with the program stopped.
    RESETS = ["--before", "default-reset", "--after", "hard-reset"]

    def __init__(self, flasher_tool, run=subprocess.run,
                 boot_hint=flasher.EsptoolFlasher.boot_hint_for(board_records.ButtonPlaces.EMPTY)):
        self.flasher_tool, self.run, self.boot_hint = flasher_tool, run, boot_hint

    def read(self, port):
        if self.flasher_tool.name != "esptool":
            raise LookStopError("could not read: the look reads only esptool, and the flasher is %s", self.flasher_tool.name,
                           reason=board_codes.FLASHER_NOT_ESPTOOL)
        command = flasher.build_esptool_prefix(self.flasher_tool, port) + self.RESETS + ["flash-id"]
        try:
            done = self.run(command, capture_output=True, text=True, timeout=READ_TIMEOUT_S)
        except OSError as cannot:
            raise LookStopError("could not read the board on %s: %s", port, cannot, port=port, reason=board_codes.BOARD_NOT_READ)
        except subprocess.TimeoutExpired:
            raise LookStopError("could not read the board on %s: esptool took more than %d s. %s",
                           port, READ_TIMEOUT_S, self.boot_hint, port=port, reason=board_codes.READ_TIMEOUT)
        if done.returncode:
            raise LookStopError("could not read the board on %s. %s", port, self.boot_hint, port=port,
                           tool_said=esptool_said(done.stderr), reason=board_codes.BOARD_NOT_READ)
        return self.parse(done.stdout)

    @staticmethod
    def parse(text):
        """The BoardReading in esptool's output. The chip is the last `Detecting chip type...` line, as the record writes it."""
        def found(pattern):
            return re.findall(pattern, text, re.MULTILINE)

        chips = found(r"^Detecting chip type\.\.\. (ESP32(?:-\w+)?)\s*$")
        flash = found(r"^Detected flash size: (\d+)(MB|KB)\s*$")
        macs = found(r"^BASE MAC:\s+(\S+)") or found(r"^MAC:\s+(\S+)")
        size = None
        if flash:
            size = int(flash[0][0]) / (1024 if flash[0][1] == "KB" else 1)
            size = int(size) if size == int(size) else size
        return BoardReading(chips[-1].lower().replace("-", "") if chips else None, size, macs[0] if macs else None)


def _flash_same(read, recorded):
    return read in (recorded if isinstance(recorded, list) else [recorded])


#: The fields the look compares: (name, the reading's field, the record's key, how they match). A new field is a row.
FIELDS = (("chip", "chip", "chip", lambda read, recorded: read == recorded),
          ("flash", "flash_mb", "flash_mb", _flash_same))


def compare(reading, record):
    """{field: same | differs | unknown}. A field the board did not say, or the record does not hold, is unknown."""
    result = {}
    for name, read_key, record_key, matches in FIELDS:
        read, recorded = getattr(reading, read_key), record.get(record_key)
        result[name] = "unknown" if read is None or recorded is None else ("same" if matches(read, recorded) else "differs")
    return result


def _recorded(value):
    return " or ".join(str(each) for each in (value if isinstance(value, list) else [value]))


#: The look's verdicts: a stop refuses, a warning or an unknown field asks the person, a match asks nothing more.
VERDICT_STOP, VERDICT_WARNING, VERDICT_MATCH = "stop", "warning", "match"


# --- MVP ---
@dataclass(frozen=True)
class RunGaps:
    """Value: what the evidence says of the image, which is nothing when it refused the image. `simulation` is None or its word, `caveats` are sentences,
    `limits` are sim_project.Limit and `unnamed_must` are the must lines that no passed scenario named."""

    simulation: str = None
    caveats: tuple = ()
    limits: tuple = ()
    unnamed_must: tuple = ()
# --- end MVP ---


class LookReport:
    """Value. What the look found. `stops` are Stops (a code and a sentence), `warnings` are sentences, `unknown` maps a field to why; the verdict is match,
    warning or stop. `gaps` is the RunGaps of the image; `simulation`, `caveats`, `limits` and `unnamed_must` read it as they were (None and lists when the evidence refused the image).
    `last_deploy` is the deploy_record_store.LastDeploy of the board's MAC, whatever the evidence said."""

    def __init__(self, port, reading, record, image, image_why, gaps, last_deploy, also_on=None,
                 image_code=board_codes.EVIDENCE_REFUSES):
        self.port, self.reading, self.record = port, reading, record
        self.also_on = None if also_on is None else tuple(also_on)  # None: a --port was named, so no node list was read
        self.image, self.image_why = image, image_why  # the image Path or None; why the evidence refuses it, or None
        self.image_code = image_code  # the board_codes code of image_why
        self.gaps = gaps
        self.last_deploy = last_deploy
        self.fields = compare(reading, record)
        self.stops, self.warnings = [], []
        if self.fields["chip"] == "differs":
            self.stops.append(Stop(board_codes.CHIP_DIFFERS, flat_line("this board is an %s, the project is for an %s", reading.chip, record["chip"])))
        if image and reading.flash_mb is not None and reading.flash_mb * MB < image.stat().st_size:  # whatever compare said
            self.stops.append(Stop(board_codes.FLASH_TOO_SMALL, flat_line("the flash is %s MB, the image needs %d MB",
                                                                          reading.flash_mb, -(-image.stat().st_size // MB))))
        elif self.fields["flash"] == "differs":
            self.warnings.append(flat_line("the flash differs: %s MB, the record says %s", reading.flash_mb, _recorded(record["flash_mb"])))
        self.unknown = {name: "the board did not say" if getattr(reading, read_key) is None else "the record does not hold it"
                        for name, read_key, _, _ in FIELDS if self.fields[name] == "unknown"}
        self.verdict = (VERDICT_STOP if self.stops else
                        VERDICT_WARNING if self.warnings or self.unknown else VERDICT_MATCH)

    @property
    def simulation(self):
        return self.gaps.simulation

    @property
    def caveats(self):
        return list(self.gaps.caveats)

    @property
    def limits(self):
        return list(self.gaps.limits)

    # --- MVP ---
    @property
    def unnamed_must(self):
        return list(self.gaps.unnamed_must)

    def question_caveats(self):
        """The caveats for the deploy question: the look's own, then (option C) one sentence that counts the unnamed must lines. The look lists them once."""
        count = len(self.gaps.unnamed_must)
        return self.caveats + ([MUST_UNNAMED_CAVEAT_MESSAGES[count != 1] % count] if count else [])
    # --- end MVP ---

    @property
    def status(self):
        """The one outcome. A stop is a problem even when every field is `same` (the image does not fit a flash the
        record lists). A look with no token went unchecked, since deploy.py cannot go on without one, and so did a look
        whose last deploy could not be checked (P416)."""
        return outcomes.status_of([n for n, s in self.fields.items() if s == "differs"] + self.stops,
                                  list(self.unknown) + (["token"] if self.no_token_reason() else [])
                                  + (["last_deploy"] if self.last_deploy_not_checked() else []))

    def last_deploy_not_checked(self):
        """True when spark's record of this board's last deploy could not be read: a fact not checked, never a pass."""
        return self.last_deploy.state == outcomes.NOT_CHECKED

    def last_deploy_fix(self):
        """What the person does about a last deploy that was not checked: the record's path comes with the LastDeploy (P458)."""
        if self.last_deploy.why == deploy_record_store.WHY_UNREADABLE:
            return "repair or remove %s, then run look.py again" % self.last_deploy.record_path
        return "reconnect the board so that its MAC can be read, then run look.py again"

    def exit_code(self):
        """What the shell sees: the exit for `status`."""
        return outcomes.EXIT_FOR[self.status]

    def no_token_reason(self):
        """Why there is no token, as a NoToken (code and sentence), or None when there is one."""
        if self.verdict == VERDICT_STOP:
            return NoToken(board_codes.STOP_FOUND, "the look found a stop")
        if not self.reading.mac:
            return NoToken(board_codes.NO_MAC, "the board's MAC could not be read")
        if self.image_why:
            return NoToken(self.image_code, self.image_why)
        if self.image and not os.access(self.image, os.R_OK):  # P1111: token() reads the file, and the answer keeps its data
            return NoToken(board_codes.NO_IMAGE, IMAGE_GONE_REASON)
        return None

    @functools.cached_property
    def micropython_banner(self):
        """The MicroPython banner the image file holds (image_builder.banner_in), None when it holds none, there is no image,
        or the file cannot be read now (P779). It is read even when the evidence refused the image, which may not have read
        the file (NoSimulationEvidence), so a file gone or unreadable since the look found it is None, never a crash."""
        try:
            return image_builder.banner_in(self.image.read_bytes()) if self.image else None
        except OSError:
            return None

    def token(self, data=None):
        """4 hex of sha256(MAC), a dash, 4 hex of sha256(image): this board, this image. None when there is no_token_reason.
        `data` is the image's bytes the deploy read once (P1723); with None the file is read."""
        if self.no_token_reason():
            return None
        return "%s-%s" % (board_token(self.reading.mac), hashlib.sha256(self.image.read_bytes() if data is None else data).hexdigest()[:4])

    def to_dict(self):
        """The facts of the look as plain JSON values, for `--json` (P213). `board` is the record's id. Of the image it holds
        the token and `micropython_banner`, the banner read from the image file (null when it holds none or there is no
        image), never its path; `last_deploy` holds the banner the store's record kept (P779)."""
        return {"port": self.port, "also_on": None if self.also_on is None else list(self.also_on), "chip": self.reading.chip, "flash_mb": self.reading.flash_mb, "mac": self.reading.mac,
                "micropython_banner": self.micropython_banner, "board": self.record["id"], "fields": dict(self.fields), "stops": [stop.sentence for stop in self.stops],
                "warnings": list(self.warnings), "unknown": dict(self.unknown), "verdict": self.verdict,
                "status": self.status, "token": self.token(),
                "no_token_reason": self.no_token_reason() and self.no_token_reason().sentence,
                "simulation": self.simulation, "caveats": list(self.caveats),
                "limits": [{"component": limit.component, "sentence": limit.sentence} for limit in self.limits],
                "unnamed_must": self.unnamed_must,
                "last_deploy": self.last_deploy.to_dict()}


# --- MVP ---
#: The look's words for a board with no deploy in its store record, and what the record keeps (P920).
NONE_RECORDED_NOTE = "none in its store record (it keeps its own deploys and those that a registered project recorded)"
#: The look's words for a last deploy whose flash did not finish after the yes (P1097): its project and its time.
NOT_FINISHED_NOTE = "a flash of %s that did not finish, %s: the board may be erased (its store record, not read from the board)"


def say_last_deploy(last):
    """The look's line for `last`, a deploy_record_store.LastDeploy. `deploy_gate.say_last_deploy_in_question` says the same
    deploy in the deploy question's words."""
    if last.state == outcomes.RECORDED and last.made_by:  # P920: a registered project recorded it, and spark read nothing
        said = printable("%s, made by %s and not by spark, %s (its store record, not read from the board)" % (
            last.project, last.made_by, last.time_said()))
    elif last.state == outcomes.RECORDED and last.verdict == board_log.FLASH_NOT_FINISHED:
        said = printable(NOT_FINISHED_NOTE % (last.project, last.time_said()))
    elif last.state == outcomes.RECORDED:
        said = printable("%s, %s, %s%s (its store record, not read from the board)" % (
            last.project, board_log.STORE_VERDICT_WORDS.get(last.verdict, last.verdict), last.time_said(), last.banner_said()))
    elif last.state == outcomes.NONE_RECORDED:
        said = NONE_RECORDED_NOTE
    else:
        said = outcomes.NOT_CHECKED_MESSAGE % last.why
    return "spark's last deploy here: " + said
# --- end MVP ---


def say_image_banner(report):
    """The look's line for the MicroPython banner of the image it would flash, a LookReport's (P779): read from the file, never
    from the board. `say_last_deploy` says the banner the store's record kept; an equal one is not the same image."""
    if report.image is None or not os.access(report.image, os.R_OK):  # none, or gone or unreadable since the look found it
        return "micropython  no image"
    if report.micropython_banner:
        return "micropython  %s (in the image)" % report.micropython_banner
    return "micropython  no banner in the image"


# --- MVP ---
def say_limit(limit):
    """The look's line for a sim_project.Limit: `- component — sentence`, or `- sentence` when the line had no component."""
    if not limit.component:
        return sim_project.LIMIT_PREFIX + limit.sentence
    return sim_project.LIMIT_PREFIX + limit.component + sim_project.LIMIT_DASH + limit.sentence
# --- end MVP ---


def report_lines(report, token=True, indent=INDENT):
    """The lines a person reads, for a LookReport, each through `printable`. deploy.py prints them without the token line."""
    reading, name = report.reading, report.record["id"]
    shown = {"chip": reading.chip, "flash": "%s MB" % reading.flash_mb if reading.flash_mb is not None else None}
    out = [RESTART_NOTICE, "port   %s%s" % (report.port, ALSO_ON % ", ".join(report.also_on) if report.also_on else ""), "mac    %s" % (reading.mac or "not read"),
           say_last_deploy(report.last_deploy), say_image_banner(report)]
    out += ["%-6s %-9s %s" % (field, report.fields[field], shown[field] or "not read") for field in shown]
    out += ["%s: deploy.py will refuse." % stop.sentence for stop in report.stops]
    out += ["%s. deploy.py will ask you to accept it." % warning for warning in report.warnings]
    if report.unknown:
        out.append("%d field%s unknown (%s): deploy.py will ask you to accept it."
                   % (len(report.unknown), "" if len(report.unknown) == 1 else "s",
                      ", ".join("%s: %s" % each for each in report.unknown.items())))
    if report.last_deploy_not_checked():
        out.append("last deploy not checked: %s: %s." % (report.last_deploy.why, report.last_deploy_fix()))
    if report.simulation:
        out.append("simulation: %s" % report.simulation)
    out += report.caveats
    # --- MVP ---
    if report.limits:
        out += [LIMITS_HEADING_MESSAGE] + [say_limit(limit) for limit in report.limits]
    # --- end MVP ---
    # --- MVP ---
    if report.unnamed_must:
        out += [MUST_UNNAMED_HEADING_MESSAGE] + [sim_project.LIMIT_PREFIX + line for line in report.unnamed_must]
    # --- end MVP ---
    if report.verdict == VERDICT_MATCH:
        out.append("all fields match the board record %s." % name)
    if token:
        mine = report.token()
        out += [TOKEN_LINE % mine] if mine else guard_lines("no token: %s" % report.no_token_reason().sentence).split("\n")  # P1293: its own line breaks stay
    return [indent + printable(line) for line in out]  # P423: one line each, so a newline in a port or a name shows as `?`


class LookService:
    """Service: the look at one project: its record, the port, the reading, and the last deploy of the board from `records`,
    the deploy_record_store.DeployRecordStore it was given (P458)."""

    def __init__(self, finder, reader, records):
        self.finder, self.reader, self.records = finder, reader, records

    def run(self, project, port, evidence, listed=None):
        """A LookReport. LookStopError says why not: no record, no board, two boards without a port, a read that failed.
        `listed` is the Port row of the one board when the caller listed it already (the look's gate, P865); with a named
        `port` no list is read and none is used."""
        record = self.record_of(project)
        listed = None if port else listed or self.finder.require_one_board("look.py")
        port = port or listed.device
        reading = self.reader.read(port)
        image, why, code, gaps = None, None, board_codes.EVIDENCE_REFUSES, RunGaps()
        try:
            found = image_evidence.image_of(project, evidence)
            image = found.path
            why = evidence.why_not_ready(found)
            # --- MVP ---
            if why is None:  # what tested an image is stated only for one the evidence passes
                caveats = list(evidence.caveats(found))
                unnamed = self.find_unnamed_must(evidence, found, project)
                caveats += unnamed.caveats
                gaps = RunGaps(evidence.simulation, tuple(caveats), tuple(evidence.find_limits(found)), tuple(unnamed.lines))
        except project_image.DeployError as cannot:
            why, code = str(cannot), cannot.reason  # image stays set when only the logs could not be read: the fit check needs it
        # --- MVP --- P436: the image check needs a tool that is missing; image stays set, there is no token
        except tool_finder.ToolError as cannot:
            why, code = str(cannot), board_codes.TOOL_MISSING
        # --- end MVP ---
        # --- MVP --- an erase follows any evidence, so the last deploy is read whatever the evidence said
        return LookReport(port, reading, record, image, why, gaps, self.records.read_last_deploy(reading.mac),
                          listed.also_on if listed else None, code)

    # --- MVP ---
    @staticmethod
    def find_unnamed_must(evidence, found, project):
        """The brief.UnnamedMust of the project's brief for this evidence. A brief that cannot be read, or has no must list, is a not-checked caveat, never a crash."""
        try:
            read = brief.Brief.from_project(project)
        except (OSError, RecursionError):
            return brief.UnnamedMust([], (outcomes.NOT_CHECKED_MESSAGE % WHY_BRIEF_UNREADABLE,))
        if read.problem:
            return brief.UnnamedMust([], ("%s; %s" % (outcomes.NOT_CHECKED_MESSAGE % BRIEF_PROBLEM_WHYS[read.problem], BRIEF_ADVICE),))
        return evidence.find_unnamed_must(found, list(read.must))
    # --- end MVP ---

    @staticmethod
    def record_of(project):
        """The board record requirements.json names, or a LookStopError pointing to P230 (D36: two records only)."""
        try:  # its own read (P1024): no board in requirements.json stops the look, no_board_named, never the selection
            name = json.loads((project / "requirements.json").read_text()).get("board")
        except (OSError, ValueError, AttributeError):
            name = None
        if not name:
            raise LookStopError("requirements.json names no board", reason=board_codes.NO_BOARD_NAMED)
        try:
            return board_records.load(project, name)
        except board_records.BoardError:
            raise LookStopError("no board record for %s: P230 will research one.", name, reason=board_codes.NO_BOARD_RECORD)


def looker(platform, run=subprocess.run, records=None):
    """A LookService with the platform's port finder and board reader, whose hint names the project's buttons, over
    `records` (None: the store's own DeployRecordStore). tool_finder.ToolError becomes a LookStopError."""
    try:
        hint = flasher.EsptoolFlasher.boot_hint_for(board_records.ButtonPlaces.of_project(platform.project))
        return LookService(platform.make_port_finder(run), platform.make_board_reader(run, hint),
                           records or deploy_record_store.DeployRecordStore())
    except tool_finder.ToolError as cannot:
        raise LookStopError("%s", cannot, reason=board_codes.TOOL_MISSING)
