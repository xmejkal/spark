"""P239 PR 2 (#238): the fakes of the deploy area's swappable parts, one per part of spark's core."""

import datetime
import io
import json
import os
import shlex
import sys
import time
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from spark.records import records_codes, store, tool_finder  # noqa: E402
from spark.records.deploy_record_store import Deploys, LastDeploy  # noqa: E402
from spark.core import outcomes  # noqa: E402
from spark.build.board_engine import BuildResult  # noqa: E402
from spark.bench.firmware_platform import FirmwarePlatform, MicroPythonPlatform  # noqa: E402
from spark.bench import image_evidence  # noqa: E402
from spark.core.events import Reporter  # noqa: E402
from spark.core.outside import OutsideWorld, ProgramRunner  # noqa: E402
from spark.core.replies import TYPED_BY, Reply  # noqa: E402

#: The store the suite started with: the constants of board_grant (the grant lines) were made with it, at import (P463).
IMPORT_HOME = os.environ["SPARK_HOME"]
#: The variables the stand-in tools read (fake esptool, mpremote, wokwi-cli and tsci), as the setting `SPARK_PASS_ENV`
#: holds them: a program that spark starts gets only the variables it needs (P1784), so a test names these in the setting.
FAKE_TOOL_VARIABLES = " ".join(("FAKE_ESPTOOL_FLASH_ID_FILE", "FAKE_MPREMOTE_DEVS_FILE", "FAKE_BOARD", "FAKE_WOKWI_SERIAL",
                                "FAKE_WOKWI_NOISE", "FAKE_WOKWI_SEEN", "FAKE_WOKWI_OUT", "FAKE_WOKWI_ERR", "FAKE_WOKWI_EXIT",
                                "FAKE_TSCI_CIRCUIT", "FAKE_TSCI_DANGLING"))


def line_made_at_import(line):
    """`line` led by the store of the import, as board_grant's constants are."""
    with mock.patch.dict(os.environ, {"SPARK_HOME": IMPORT_HOME}):
        return store.prefix_home(line)


class FakeBoardConnection:
    """A fake BoardConnection: run_code and read_file give or raise each of `answers` in turn, and copy_to_board
    raises `copy_raises` (or, given a list, its next entry) or keeps each copy. reset raises `reset_raises` or counts the reset in `resets`.
    Raises IndexError when a test asks for more answers than it gave."""

    def __init__(self, *answers, copy_raises=None, reset_raises=None):
        self.answers, self.copy_raises, self.copied, self.ran = list(answers), copy_raises, [], []
        self.reset_raises, self.resets = reset_raises, 0

    def _next(self):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def run_code(self, code, keep_running_for=None):
        self.ran.append((code, keep_running_for))
        return self._next()

    def read_file(self, remote):
        return self._next()

    def copy_to_board(self, local, remote):
        raises = self.copy_raises.pop(0) if isinstance(self.copy_raises, list) else self.copy_raises
        if raises:
            raise raises
        self.copied.append((local, remote))

    def reset(self):
        if self.reset_raises:
            raise self.reset_raises
        self.resets += 1


class Stream(io.StringIO):
    """A stdin or stdout that is a terminal or not. With `interrupt`, its `readline` raises KeyboardInterrupt: the person pressed Ctrl-C."""

    def __init__(self, text="", tty=True, interrupt=False):
        super().__init__(text)
        self.tty, self.interrupt = tty, interrupt

    def isatty(self):
        return self.tty

    def readline(self, *size):
        if self.interrupt:
            raise KeyboardInterrupt
        return super().readline(*size)


class FakeTicker:
    """A fake ticker of a TerminalSpinner (P478): `tick()` calls the spinner's tick by hand, and `started` and `stopped`
    count the calls. A test that sets `interrupt` makes the next `stop` raise KeyboardInterrupt, as a Ctrl-C during a
    thread's join."""

    def __init__(self):
        self.started, self.stopped, self.interrupt, self.ticks = 0, 0, False, None

    def start(self, tick):
        self.started, self.ticks = self.started + 1, tick

    def stop(self):
        self.stopped += 1
        if self.interrupt:
            self.interrupt = False
            raise KeyboardInterrupt

    def tick(self):
        self.ticks()


class FakeConsent:
    """A fake ConsentStrategy: answers `answer` and keeps each question. A test that must act while the question
    waits subclasses it and overrides `ask`."""

    #: Who said yes, as the store's record keeps it.
    who = "a test"
    #: The kind of yes the envelope says: a typed one (deploy_gate.TYPED).
    yes_kind = "typed"
    #: A typed yes can open the erase (deploy_gate.ConsentStrategy.opens_erase).
    opens_erase = True

    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def require_ready(self):
        """The fake can always ask."""

    def granted_by(self, user_name):
        """The login, as deploy_gate.ConsentStrategy's default."""
        return user_name()

    def ask(self, question):
        self.asked.append(question)
        return self.answer


class FakeClock:
    """A fake clock, one for all of the code's clocks: `now` gives a time with its zone, `monotonic` gives `elapsed`, and
    `sleep` keeps each wait and moves both on at once. `advance` moves them on without a wait."""

    def __init__(self, now=datetime.datetime(2026, 10, 17, 9, 0, tzinfo=datetime.timezone.utc), elapsed=0.0):
        self.moment, self.elapsed, self.slept = now, elapsed, []

    def now(self):
        return self.moment

    def monotonic(self):
        return self.elapsed

    def advance(self, **kw):
        """Move the clock on by a datetime.timedelta's keyword arguments, for example minutes=30."""
        step = datetime.timedelta(**kw)
        self.moment, self.elapsed = self.moment + step, self.elapsed + step.total_seconds()

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.advance(seconds=seconds)


class FakePortFinder:
    """A fake board_look.PortFinder: each `nodes` call gives the next of `looks`, a list of Ports (or a LookStopError to raise),
    and the last one for good."""

    def __init__(self, *looks):
        self.looks = list(looks)

    def nodes(self):
        look = self.looks.pop(0) if len(self.looks) > 1 else self.looks[0]
        if isinstance(look, Exception):
            raise look
        return look


def know_the_board(project, mac, usb_key):
    """P865, P892: the store keeps the board `mac` for `project`, as a yes on an earlier look keeps it. The look's, the deploy's,
    the grant's, live's and reach's tests share it."""
    from spark.bench import known_board  # a late import, as the board area imports this module's neighbours
    known_board.KnownBoardStore().write(known_board.KnownBoard(str(Path(project).resolve()), mac, usb_key, "xiao-esp32-c6",
                                                               "a test", "2026-11-17T18:00:00+01:00"))


def pin_time_zone(case, zone="Europe/Prague"):
    """Run `case` in one time zone, so a time said in the machine's zone reads the same on every machine (P291)."""
    before = os.environ.get("TZ")
    os.environ["TZ"] = zone
    time.tzset()

    def restore():
        if before is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = before
        time.tzset()
    case.addCleanup(restore)


class FakeConsoleProbe:
    """A fake ConsoleProbe: the console prints `printed`, and the console read calls `on_console` (a test's way to make
    the board answer again). With `unread`, the read could not open the port and `unread` says why (P1022). cure() calls
    `on_cure` and gives `cured`, a board_console.Cure. Keeps how often each was asked."""

    def __init__(self, printed="", on_console=None, cured=None, on_cure=None, unread=None):
        self.printed, self.asked, self.unread = printed, [], unread
        self.on_console, self.cured, self.on_cure = on_console, cured, on_cure

    def console(self):
        """The board doctor's read: `printed`, read with the port's lock."""
        self.asked.append("console")
        from spark.bench.board_console import ConsoleReadResult  # scripts/ is on the path once a test imports spark
        return ConsoleReadResult("read", self.printed, None)

    def waits_in_download_mode(self):
        self.asked.append("console")
        if self.on_console:
            self.on_console()
        from spark.bench.download_mode import DOWNLOAD_MODE  # scripts/ is on the path once a test imports spark
        from spark.bench.board_console import UNREAD, ConsoleText
        if self.unread:  # P1022: the port could not be read, and `unread` says why
            return False, ConsoleText(UNREAD % self.unread, read=False)
        return DOWNLOAD_MODE in self.printed, ConsoleText(self.printed)

    def cure(self):
        self.asked.append("cure")
        if self.on_cure:
            self.on_cure()
        return self.cured


class FakeBoardReader:
    """A fake board_look.BoardReader: each `read` gives the next of `readings` (a BoardReading, or a LookStopError to raise), and
    the last one for good. Keeps each port it was asked for in `read_ports`."""

    def __init__(self, *readings):
        self.readings, self.read_ports = list(readings), []

    def read(self, port):
        self.read_ports.append(port)
        reading = self.readings.pop(0) if len(self.readings) > 1 else self.readings[0]
        if isinstance(reading, Exception):
            raise reading
        return reading


class FakeFirmwarePlatform(FirmwarePlatform):
    """A fake FirmwarePlatform: each part is the object a test gives, or the exception it raises when the code asks for
    it. A part left out raises AssertionError when asked for. `hints` keeps the hint of each `make_board_reader`, and
    `roles` the role of each `find_tool`."""

    def __init__(self, project=Path("."), flasher=None, shell_command=None, port_finder=None, board_reader=None,
                 connection=None, ready_probe=None, console_probe=None, tool=None):
        super().__init__(project)
        self.parts = {"flasher": flasher, "shell_command": shell_command, "port_finder": port_finder,
                      "board_reader": board_reader, "connection": connection, "ready_probe": ready_probe,
                      "console_probe": console_probe, "tool": tool}
        self.hints, self.roles = [], []

    def _part(self, name):
        part = self.parts[name]
        assert part is not None, "the test gave no %s, and the code asked for it" % name
        if isinstance(part, Exception):
            raise part
        return part

    def find_tool(self, role):
        self.roles.append(role)
        return self._part("tool")

    def make_flasher(self):
        return self._part("flasher")

    def make_shell_command(self):
        return self._part("shell_command")

    def make_port_finder(self, run):
        return self._part("port_finder")

    def make_board_reader(self, run, hint):
        self.hints.append(hint)
        return self._part("board_reader")

    def make_connection(self, command, port, run, usb=None):
        return self._part("connection")

    def make_ready_probe(self, connection):
        return self._part("ready_probe")

    def make_console_probe(self, port, run):
        return self._part("console_probe")


class FakeProbePlatform(MicroPythonPlatform):
    """A fake MicroPythonPlatform for a test that runs the real finder, reader and flasher over a fake `run`: the console
    probe is `probe` (or raised, when it is an exception), and the tools come from `find_tool` (a role -> Tool; the
    project's tools list when None)."""

    def __init__(self, project, probe, find_tool=None):
        super().__init__(project, find_tool)
        self.probe = probe

    def make_console_probe(self, port, run):
        if isinstance(self.probe, Exception):
            raise self.probe
        return self.probe


class FakeDeployRecordStore:
    """A fake deploy_record_store.DeployRecordStore: `write_deploy` keeps each call in `written` and gives `path`, or raises
    `raises` (for example store.StoreError); `read_last_deploy(mac)` keeps each `mac` in `asked` and gives `last` (default: a
    LastDeploy with nothing recorded) (P458). It goes in as `LookAtBoard(records=)`,
    `DeployImage(records=)` or `DeployService(records=)`. `read_deploys(mac)` keeps each `mac` in `asked_deploys` and gives
    `deploys` (default: none recorded), for `ShowBench(records=)`, and `find_path(mac)` a path (P919)."""

    def __init__(self, path=Path("record.json"), raises=None, last=None, deploys=None):
        self.path, self.raises, self.written = path, raises, []
        self.last, self.asked = last or LastDeploy(outcomes.NONE_RECORDED), []
        self.deploys, self.asked_deploys = deploys or Deploys(outcomes.NONE_RECORDED), []

    def write_deploy(self, facts, verdict, who):
        if self.raises:
            raise self.raises
        self.written.append((facts, verdict, who))
        return self.path

    def read_last_deploy(self, mac):
        self.asked.append(mac)
        return self.last

    def read_deploys(self, mac):
        self.asked_deploys.append(mac)
        return self.deploys

    @staticmethod
    def find_path(mac):
        """Where the record of `mac` would be: the view names it for a state that is not checked."""
        return Path("boards") / (mac + ".json")


class FakeStoreFetch:
    """A fake `store.fetch` (P952): the bytes of each URL in `answers`, the store's StoreError with `url_unreachable` for
    any other URL, and each URL it was asked for in `asked`, in order."""

    def __init__(self, answers):
        self.answers, self.asked = dict(answers), []

    def __call__(self, url):
        self.asked.append(url)
        if url not in self.answers:
            raise store.StoreError("%s does not answer (a made-up page)", url, code=records_codes.URL_UNREACHABLE)
        return self.answers[url]


class FakeTextFileWriter:
    """A fake replies.TextFileWriter: `write(path, text)` keeps the text in `written` by path and writes nothing (P825)."""

    def __init__(self):
        self.written = {}

    def write(self, path, text):
        self.written[Path(path)] = text


class FakePartPictures:
    """Fake: stands in for part_pictures.PartPictures, giving every type the same marked square, so a test sees which
    parts of a drawing come from the pictures source and which do not."""

    def picture(self, part):
        from spark.breadboard import part_pictures
        return part_pictures.Picture('<rect width="10" height="10" fill="#123456"/>', (0.0, 0.0, 10.0, 10.0),
                                     "fake picture of %s" % part.type)


def placed_part(wokwi_type, record=None, holes=None, left=0, top=0, rotate=0):
    """A drawing.PlacedPart of one Wokwi type with the given record and holes {pin: Hole}, for a test of what a picture
    source gives a part (P1450 L1)."""
    from spark.breadboard import drawing
    return drawing.PlacedPart("part1", wokwi_type, {}, left, top, rotate, holes or {}, record)


def amplifier_alone(circuit):
    """
    `circuit`, the elements of the amplifier fixture's real build (tests/data/breadboard/amplifier), cut by hand to the board and
    the DFR0954 alone: the speaker terminal, its ports, both SPEAKER nets and the traces on them are gone (P864). It is no real
    build of the amplifier alone, and the real tscircuit build of that board is not proved.
    """
    terminal = next(element["source_component_id"] for element in circuit if element.get("name") == "SpeakerTerminal")
    nets = {element["source_net_id"] for element in circuit if element["type"] == "source_net" and element["name"].startswith("SPEAKER_")}
    traces = {element["source_trace_id"] for element in circuit
              if element["type"] == "source_trace" and nets & set(element["connected_source_net_ids"])}
    return [element for element in circuit
            if element.get("source_component_id") != terminal
            and element.get("source_net_id") not in nets and element.get("source_trace_id") not in traces]


def fake_tsci(root, builds_when, circuit=(), binary=None):
    """
    A `tsci` (at `binary`, or root/fake-tsci) that answers `--version` and builds — writes a circuit.json holding the
    elements of `circuit`, or the file FAKE_TSCI_CIRCUIT names — only when `builds_when` (a shell test on the working
    directory) holds. With FAKE_TSCI_DANGLING set it also leaves a link to nothing in dist/board, which no copy of dist/ can
    copy (P1088). Any other command (`export`) fails. Instant, so the build stage can be driven without tscircuit
    installed. It calls /bin/mkdir and /bin/cp by their absolute paths, so it builds on a PATH that names neither (P699).
    """
    binary = binary or root / "fake-tsci"
    binary.parent.mkdir(parents=True, exist_ok=True)
    (root / "canned-circuit.json").write_text(json.dumps(list(circuit)))
    binary.write_text("#!/bin/sh\n"
                      "[ \"$1\" = \"--version\" ] && { echo 0.0.0-fake; exit 0; }\n"
                      "[ \"$1\" = build ] || { echo \"fake tsci: only --version and build\" >&2; exit 1; }\n"
                      "circuit=${FAKE_TSCI_CIRCUIT:-%s}\n"
                      "if %s; then /bin/mkdir -p dist/board; /bin/cp \"$circuit\" dist/board/circuit.json; "
                      "[ -z \"$FAKE_TSCI_DANGLING\" ] || /bin/ln -s no-such-file dist/board/dangling; exit 0; fi\n"
                      "echo \"Cannot find package 'react'\" >&2\n"
                      "exit 1\n" % (shlex.quote(str(root / "canned-circuit.json")), builds_when))
    binary.chmod(0o755)
    return binary


class FakeTscircuitEngine:
    """
    Fake: stands in for board_engine.TscircuitEngine in process (P706), where `fake_tsci` above makes a `tsci` script for a
    child. `build` writes `circuit` (a list of elements) as dist/board/circuit.json, or nothing when `circuit` is None, and
    returns a BuildResult with `stderr`; `version` and `probe` answer what the test gave; `found_from` returns self, or None
    when `found` is False (the engine nobody has). What it was asked is kept in `built_in` and `looked_from`.
    """

    toolchain = "fake-tsci"

    def __init__(self, circuit=(), stderr="", version="0.0.0-fake", probe=(True, ""), found=True):
        self.circuit, self.stderr, self._version, self._probe, self.found = circuit, stderr, version, probe, found
        self.built_in, self.looked_from = [], []

    def found_from(self, start):
        self.looked_from.append(start)
        return self if self.found else None

    def build(self, workdir):
        self.built_in.append(workdir)
        circuit_path = workdir / "dist" / "board" / "circuit.json"
        if self.circuit is not None:
            circuit_path.parent.mkdir(parents=True, exist_ok=True)
            circuit_path.write_text(json.dumps(list(self.circuit)))
        return BuildResult(circuit_path, self.stderr)

    def version(self):
        return self._version

    def probe(self, workdir):
        return self._probe


class FakeBuildService:
    """Fake: stands in for `build_service.BuildService` in `requirements_build` (P706, P783): `for_toolchain` gives itself, and `build(inputs)` hands the
    requirements, the work folder and the firmware to the callable the test gave."""

    def __init__(self, build):
        self._build = build
        self.report = None  # the `report` the last `build` was given (P1700); the callable's signature stays as it was

    def for_toolchain(self, toolchain):
        return self

    def build(self, inputs, report=None):
        self.report = report
        return self._build(inputs.requirements, inputs.workdir, firmware=inputs.firmware)


class FakeRequirementsBuild:
    """Fake: stands in for `requirements_build.RequirementsBuildService` in `build_board.BuildBoard` (P804): `build` gives
    the diagnostics lines the test gave to `add_diagnostics` (P938), then answers with the stages, the work folder and the
    requirements the test gave, and no toolchain."""

    def __init__(self, stages, workdir=None, requirements=None, diagnostics=(), begun=()):
        self.stages, self.workdir, self.requirements, self.diagnostics = list(stages), workdir, requirements, list(diagnostics)
        self.begun = begun  # the codes it reports as BEGINs (P1700), before the stages

    def build(self, requirements_path=None, firmware=None, simulation=None, add_diagnostics=None, report=None):
        from spark.build.requirements_build import RequirementsBuildResult
        from spark.core.events import Event
        for code in self.begun:
            report(Event.begin(code))
        if self.diagnostics:
            add_diagnostics(list(self.diagnostics))
        return RequirementsBuildResult(self.stages, self.workdir, self.requirements, None)


def run_build_board(stages, args, workdir=None):
    """`check_spine.py` run through the core with a FakeRequirementsBuild of `stages` in `workdir` (P804): `args` holds
    `json`, `keep`, `sim_dir` and `requirements`, each as the CLI's flag would. It prints what check_spine prints and returns the
    exit code, so a test of the old `report(stages, args, workdir)` keeps its assertions."""
    import check_spine
    from spark.build.build_board import BuildBoard
    from spark.core.cli import run_cli
    from spark.core.outside import build_bare_outside_world
    argv = [str(args.requirements)] if getattr(args, "requirements", None) else []
    argv += ["--keep", str(args.keep)] if getattr(args, "keep", None) else []
    argv += ["--sim-dir", str(args.sim_dir)] if getattr(args, "sim_dir", None) else []
    argv += ["--json"] if args.json else []
    return run_cli(check_spine.HELP, BuildBoard(FakeRequirementsBuild(stages, workdir)), argv,
                   outside_builder=build_bare_outside_world)


#: The fake pdf-text tool: one canned page for `-f 1`, and exit 1 for any other page, so a read stops after page 1.
PDFTOTEXT = """#!/bin/sh
# A fake pdftotext (P715): page 1 is a canned table, every other page is past the end.
[ "$1" = "-v" ] && { echo "pdftotext version 0.0.0-fake" >&2; exit 0; }
case " $* " in
  *" -f 1 "*) printf 'Forward voltage   VF   2.0 V\nForward current   IF   20 mA\n'; exit 0 ;;
esac
exit 1
"""


def fake_pdftotext(binary):
    """A `pdftotext` at `binary` that prints one canned page and ends at page 2, with shell builtins alone, so it runs
    on a PATH that holds nothing else (P715). Returns `binary`."""
    Path(binary).write_text(PDFTOTEXT)
    Path(binary).chmod(0o755)
    return binary


class FakeTscircuitExport:
    """Fake: stands in for tabbed_page.TscircuitExport, giving each form the result a test sets, or a small marked SVG,
    and keeping the circuit paths it was asked for."""

    def __init__(self, results=None):
        self.results = results or {}
        self.asked = []

    def export_svg(self, circuit_path, form):
        from spark.breadboard import tabbed_page
        self.asked.append((str(circuit_path), form))
        return self.results.get(form, tabbed_page.SvgExportResult(
            '<svg xmlns="http://www.w3.org/2000/svg"><title>fake %s</title></svg>' % form, None))


class FakeReporter(Reporter):
    """Fake Reporter (spark.core.events): keeps every event it is given in `events`, in order, and shows nothing."""

    def __init__(self):
        self.events = []

    def report(self, event):
        self.events.append(event)


class TypedReplies:
    """Fake ReplyStrategy (P1785): the person at a terminal. It answers the key of each `answers` entry (a bool, or any value
    a test wants judged), and every question when `to_all` is a value. It gives no AGENT question an answer, and its
    `answered_by` is `TYPED_BY`. `asked` keeps each Question it is asked."""

    def __init__(self, answers=None, to_all=None):
        self.answers, self.to_all, self.asked = dict(answers or {}), to_all, []

    def reply(self, question):
        self.asked.append(question)
        value = self.answers.get(question.key, self.to_all)
        if value is None or question.asked_of == "agent":
            return None
        return Reply(question.key, value, TYPED_BY % "a test")


class FakeOutsideWorld:
    """Fake OutsideWorld (spark.core.outside): `run` answers a command as `subprocess.run` would, with the callable a test
    gives, and keeps each command in `ran`; `find_tool` gives a Tool by its name with the callable given (a
    `FakeToolFinder(answers).find`, or test_deploy's `found`). A test that gives neither gets an AssertionError on the first call, never a program.
    `report` is its `reporter`'s, a FakeReporter of its own unless the test gives one (P507). `clock` is a FakeClock unless
    given, and `make_consent` the callable given, or one that fails the test on its first call (P655). `replies` is the
    given ReplyStrategy's `reply`, or one that fails the test on its first call (P737). `fetch` answers a URL with the
    bytes the callable given returns (or raises what it raises), keeps each URL in `fetched`, and fails the test when none was given.
    `add_diagnostics` is the core's slot (P840): `run_operation` fills it, so a direct `.run()` has none (an AttributeError)."""

    def __init__(self, run=None, find_tool=None, reporter=None, clock=None, make_consent=None, replies=None, fetch=None):
        self.ran, self._run, self._find_tool = [], run, find_tool
        self.reporter = reporter or FakeReporter()
        self.report = self.reporter.report
        self.clock, self._make_consent, self._replies = clock or FakeClock(), make_consent, replies
        self.fetched, self._fetch = [], fetch

    def fetch(self, url):
        self.fetched.append(url)
        assert self._fetch, "the test gave no fetch, and the Operation asked for %r" % (url,)
        return self._fetch(url)

    def make_consent(self, line):
        assert self._make_consent, "the test gave no make_consent, and the Operation asked for the yes"
        return self._make_consent(line)

    def replies(self, question):
        assert self._replies, "the test gave no replies, and the Operation asked %r" % (question.key,)
        return self._replies.reply(question)

    def _replace(self, **changes):
        """As the OutsideWorld namedtuple's: the same world with `changes`, a real OutsideWorld."""
        return OutsideWorld(self.run, self.find_tool, self.report, self.clock, self.make_consent, self.replies, self.fetch)._replace(**changes)

    def run(self, command, **options):
        """Keeps `command` in `ran` and gives it to the test's `run` with every option, `pass_env` too: a fake that starts a
        real program gives it to `ProgramRunner().run`, which cuts its environment (P1784)."""
        self.ran.append(command)
        assert self._run, "the test gave no run, and the Operation asked to run %r" % (command,)
        return self._run(command, **options)

    def find_tool(self, name, **where):
        assert self._find_tool, "the test gave no find_tool, and the Operation asked for %r" % (name,)
        return self._find_tool(name, **where)


def program_world(project, run=None, find_tool=None):
    """The FakeOutsideWorld of a scenario run in `project` (P1078): `run` is the given fake, or `ProgramRunner().run`,
    which starts the program the test names, the fake wokwi-cli and never a paid one; `find_tool` is the given one-name
    finder, or the project's real one, `ToolFinder(project).find`."""
    return FakeOutsideWorld(run=run or ProgramRunner().run, find_tool=find_tool or tool_finder.ToolFinder(project).find)


class FakeToolFinder:
    """Fake tool_finder.ToolFinder (P725): `find(name, project=None)` answers from `answers` (a role or a name -> a Tool,
    or an exception to raise), keeps each `(name, project)` asked in `asked`, and for a name it lacks calls `fall_back(name,
    project)` when given (the real `tool_finder.find`, for a test that lets littlefs be real), else raises a
    `ToolMissingError` with its own sentence, never the real one. It goes in as `FakeOutsideWorld(find_tool=...find)`,
    a Platform's `find_tool`, or the `find_tool` keyword of a Service or a function."""

    def __init__(self, answers, fall_back=None):
        self.answers, self.fall_back, self.asked = answers, fall_back, []

    def find(self, name, project=None):
        self.asked.append((name, project))
        if name in self.answers:
            answer = self.answers[name]
            if isinstance(answer, BaseException):
                raise answer
            return answer
        if self.fall_back:
            return self.fall_back(name, project)
        raise tool_finder.ToolMissingError("%s is not installed — the test gave no entry for it", name, code=records_codes.TOOL_MISSING)


class RealChildRun:
    """Decorator (GoF) of a fake `run`: the compile child of `image_evidence.CompileCheck` (the command that carries its
    `COMPILE_CHILD` script) goes to the real `ProgramRunner().run`, so it runs isolated as in production, and every other
    command goes to `run`, the fake: the board doctor's console read is a `-c` child too, in the board shell's Python, and
    it stays the fake's. A `--no-simulation` test that drives a FakeOutsideWorld wraps its `run` in it (P458); the world's
    `ran` still keeps the child."""

    def __init__(self, run):
        self.run = run

    def __call__(self, command, **options):
        if image_evidence.COMPILE_CHILD in command:
            return ProgramRunner().run(command, **options)
        return self.run(command, **options)


class FakeFollowUp:
    """Fake of the core's FollowUp Strategy (P1035): `steps(project)` gives the NextSteps `added` it was made with and keeps
    each project it was asked for in `asked`, `line(step)` gives `line of <op>`. `raises` is an exception class that
    `steps` raises, `line_raises` one that `line` raises (for the op `raising_op` only, or every op when None), each with
    a message that names a home path. `refresh(project, result)` (PR 2) keeps each project in `refreshed_at` and gives
    the sentence `refreshed` (None: it wrote nothing), or raises `refresh_raises`. `closing_line(project)` (P1292) keeps
    each project in `closed_at` and gives `closing` (None: no line), or raises `closing_raises`."""

    #: The file its refresh names (P1035 PR 2).
    refreshes = "the page"

    def __init__(self, added, raises=None, line_raises=None, raising_op=None, refreshed=None, refresh_raises=None,
                 closing=None, closing_raises=None):
        self.added, self.raises, self.line_raises, self.raising_op, self.asked = list(added), raises, line_raises, raising_op, []
        self.refreshed, self.refresh_raises, self.refreshed_at = refreshed, refresh_raises, []
        self.closing, self.closing_raises, self.closed_at = closing, closing_raises, []

    def steps(self, project):
        self.asked.append(project)
        if self.raises:
            raise self.raises("the follow-up at /opt/someone failed")
        return list(self.added)

    def line(self, step):
        if self.line_raises and self.raising_op in (None, step.op):
            raise self.line_raises("the line at /opt/someone failed")
        return "line of %s" % step.op

    def refresh(self, project, result):
        self.refreshed_at.append(project)
        if self.refresh_raises:
            raise self.refresh_raises("the refresh at /opt/someone failed")
        return self.refreshed

    def closing_line(self, project):
        self.closed_at.append(project)
        if self.closing_raises:
            raise self.closing_raises("the closing line at /opt/someone failed")
        return self.closing


class FakePageRenderer:
    """Fake of the flow page's Renderer (P1035 PR 2): `text(page)` gives `text`, or raises `raises`, an exception class."""

    FILE_NAME = "page.html"
    PURPOSE_MESSAGE = "a page of a test"

    def __init__(self, text="a page", raises=None):
        self.given, self.raises = text, raises

    def text(self, page):
        if self.raises:
            raise self.raises("the renderer at /opt/someone failed")
        return self.given


class FakeFullDiskPageStore:
    """Fake of the flow's FlowPageStore Adapter (P1035 PR 2): a disk with no space left, so every write raises OSError."""

    def write(self, project, file_name, text):
        raise OSError(28, "No space left on device")
