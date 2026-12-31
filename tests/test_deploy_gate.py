"""P219 step 4 (#201): deploy.py erases a board only after the look agrees, the token is this board's and this image's,
and the person types yes in their own terminal."""
# story: story-flash-after-my-yes

import contextlib
import datetime
import hashlib
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from fakes import environ_without  # noqa: E402
from suite_runs import needs_littlefs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.bench import board_connection  # noqa: E402
from spark.bench import board_console  # noqa: E402
from spark.bench import board_doctor  # noqa: E402
from spark.bench import board_facts  # noqa: E402
from spark.bench import board_look  # noqa: E402
from spark.records import deploy_record_store  # noqa: E402
import deploy  # noqa: E402
from spark.bench import deploy_service  # noqa: E402
from spark.bench.deploy_stages import PHASE_WHY, DeployPhase  # noqa: E402
from spark.bench import board_grant  # noqa: E402
from spark.bench import deploy_gate  # noqa: E402
from spark.firmware import image_builder  # noqa: E402
from spark.bench import flasher  # noqa: E402
from spark.records import store  # noqa: E402
from spark.bench import image_evidence  # noqa: E402
from spark.bench import known_board  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from fakes import (FakeBoardReader, FakeClock, FakeConsent, FakeConsoleProbe, FakeFirmwarePlatform, FakeReporter,  # noqa: E402
                   FakeOutsideWorld, FakeProbePlatform, Stream,
                   RealChildRun, line_made_at_import, pin_time_zone)
from spark.bench.firmware_platform import MicroPythonPlatform  # noqa: E402
from spark.bench import build_project_outside_world, deploy_image  # noqa: E402
from platform_base.core.cli import run_operation  # noqa: E402
from platform_base.core.events import Event, TerminalReporter  # noqa: E402
from platform_base.core.cli import view_for  # noqa: E402
from platform_base.core.operation import ASKS  # noqa: E402
from platform_base.core.outside import build_outside_world  # noqa: E402
from platform_base.core.privacy import MaskingReporter, Privacy  # noqa: E402
from platform_base.core.replies import AGENT, EITHER, PERSON, VALUE, YES_NO, Question, Reply, ReplyStrategy  # noqa: E402
from spark.bench.deploy_image import DeployImage  # noqa: E402
from test_board_look import BANNER, C6_MAC, FOUND, INTERPRETER_WITH_BANNER, LookCase, data, done, found  # noqa: E402


def line_after(said, start):
    """The rest of the line of `said` that holds `start`, after it (P478: the status line follows the store record's line)."""
    return said.split(start, 1)[1].split("\n", 1)[0].strip()


def find_fake_tool(name, **where):
    """The tests' tools: the fake flasher for its role, and test_board_look's `found` for every other name."""
    return FOUND["flasher"] if name == "flasher" else found(name)

#: The words the erase sentence has for a board the store holds no deploy of (P401).
NONE_RECORDED = "spark's store record names no deploy here"

#: A fixed zone for a deploy moment, so a test reads the same on every machine (P291).
PRAGUE_SUMMER = datetime.timezone(datetime.timedelta(hours=2))
#: The XIAO C6's console after a deploy in the P934 walk, 2026-11-22 23:22 CET: its last line is `ready, cpu 80 MHz` (P1025).
C6_CONSOLE = (ROOT / "tests" / "data" / "ready_line" / "c6-console-2026-11-22.txt").read_text()


class GateCase(LookCase):
    #: What the fake board prints when its firmware starts, or the exception mpremote raises then.
    prints = "ready\n"
    #: The fake board's files {path: bytes}, or None for the firmware the image holds.
    files_on_board = None
    #: The exception mpremote raises when it hashes the board's files, or None.
    unread = None
    #: The exception mpremote raises when it copies the facts file (a list: one per call, then none), or None; what
    #: `fs cat` adds to the copy.
    uncopied, garbled = None, ""
    #: The call of `mpremote devs` (the look is the first) after which the fake board answers: unread and uncopied end. None: never.
    answers_after_devs = None
    #: The listing with the board on its port, a listing with nothing, and the board on another port under MicroPython's serial.
    LISTED, GONE = data("mpremote-devs-one.txt"), ""
    MOVED = "/dev/cu.usbmodem2101 8CBFEAXXXXXX00FF 303a:4001 MicroPython"

    def fs(self, command):
        """mpremote fs cp and fs cat on the fake board, which keeps the copied files in self.copied."""
        raises = (self.uncopied.pop(0) if self.uncopied else None) if isinstance(self.uncopied, list) else self.uncopied
        if raises:
            raise raises
        if command[-3] == "cp":
            self.copied[command[-1].lstrip(":")] = Path(command[-2]).read_text()
            return done("")
        return done(self.copied[command[-1].lstrip(":")] + self.garbled)

    def on_board(self, command):
        """What mpremote exec prints on the fake board: the firmware's start, or a line per file."""
        if command[-1] == "import main":
            if isinstance(self.prints, Exception):
                raise self.prints
            return done(self.prints)
        if self.unread:
            raise self.unread
        files = self.files_on_board if self.files_on_board is not None else dict(image_builder.files_under(self.project / "firmware"))
        return done("".join("file %s %s\n" % (hashlib.sha256(data).hexdigest(), path) for path, data in files.items()))

    def deploy(self, *argv, consent=None, esptool="c6-flash-id.txt", text=None, devs="mpremote-devs-one.txt", devs_text=None, fails=0, fail_code=2, write_fails=False, probe=None, clock=None, grant_service=None, look_fails=False, platform=None, reporter=None):
        """(exit code, stdout, stderr) of deploy.py with fake tools, through a FakeOutsideWorld: `consent` is the yes its
        `make_consent` gives (None: the terminal, which the tests' stdout is not), `platform` the FirmwarePlatform the
        DeployImage builds (None: the project's MicroPython one, over `probe` when given). self.ran keeps every command. The first flash command
        exits with `fail_code` (or raises it, an exception) its first `fails` times, a later one always when `write_fails`. self.slept keeps each wait.
        `devs_text` may be a list: the listing of each `mpremote devs` call (the look's first), then the last for good.
        `reporter` keeps the Events instead of the terminal when given."""
        run = self.fake_tools_run(esptool, text, devs, devs_text, fails, fail_code, write_fails, look_fails)
        out, err = io.StringIO(), io.StringIO()
        operation = DeployImage(platform_for=lambda project, find_tool: platform or (FakeProbePlatform(project, probe, find_tool) if probe
                                                                                     else MicroPythonPlatform(project, find_tool)),
                                grant_service=grant_service)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            outside = self.outside_world(run, consent, reporter or view_for(operation, "--json" in argv, (sys.stdout, sys.stderr), {}).reporter, clock)  # P478: as run_cli shows it
            code = deploy.main(["--project", str(self.project), *argv], outside=outside, operation=operation)
        return code, out.getvalue(), err.getvalue()

    def find_tool(self, name, **where):
        """The deploy's tools: `find_fake_tool`; a case that needs another tool answers it here."""
        return find_fake_tool(name, **where)

    def outside_world(self, run, consent, reporter, clock=None):
        """The FakeOutsideWorld of a deploy: `run`, the fake tools, `reporter`, a clock whose waits self.slept keeps, and
        `consent` as the yes (None: the terminal, which the tests' stdout is not)."""
        self.deploy_clock = clock or FakeClock()
        self.slept = self.deploy_clock.slept  # every wait: the flasher's retry, the facts file's and the start wait's polls
        return FakeOutsideWorld(run, find_tool=self.find_tool, reporter=reporter, clock=self.deploy_clock,
                                make_consent=lambda line: consent or deploy_gate.TerminalConsentStrategy(line))

    def fake_tools_run(self, esptool="c6-flash-id.txt", text=None, devs="mpremote-devs-one.txt", devs_text=None, fails=0, fail_code=2, write_fails=False, look_fails=False):
        """The `run` of the fake tools: esptool answers from the fixture, mpremote from the fake board. self.ran keeps every command."""
        self.copied = getattr(self, "copied", {})
        self.copies = getattr(self, "copies", {})
        flash, self.devs_calls = [], 0
        devs_text = list(devs_text) if isinstance(devs_text, list) else devs_text

        def run(command, **kw):
            self.ran.append(command)
            if "write-flash" in command and Path(command[-1]).is_file():  # P1723: the bytes esptool got, read while it runs
                self.copies[command[-1]] = Path(command[-1]).read_bytes()
            if "fs" in command:
                return self.fs(command)
            if "devs" in command:
                self.devs_calls += 1
                if self.devs_calls == self.answers_after_devs:
                    self.unread = self.uncopied = None
                if not isinstance(devs_text, list):
                    return done(devs_text or data(devs))
                return done(devs_text.pop(0) if len(devs_text) > 1 else devs_text[0])
            if "flash-id" in command:
                return done(text or data(esptool), 2 if look_fails else 0)
            if "exec" in command:
                return self.on_board(command)
            flash.append(command)
            first = command == flash[0]
            if (first and flash.count(command) <= fails) or (not first and write_fails):
                raise subprocess.CalledProcessError(fail_code, command) if isinstance(fail_code, int) else fail_code
            return done("")
        return RealChildRun(run)  # P458: --no-simulation's compile child comes through the world's `run`, and runs for real

    def token(self, **kw):
        return self.look(**kw).token()

    def own_record(self, **changes):
        """The project's own copy of its board's record, with `changes`: the project's own record wins over the library's."""
        record = json.loads((ROOT / "boards" / (json.loads((self.project / "requirements.json").read_text())["board"] + ".json")).read_text())
        (self.project / "boards").mkdir(exist_ok=True)
        (self.project / "boards" / (record["id"] + ".json")).write_text(json.dumps(dict(record, **changes)))

    def ends_during_the_wait(self):
        """A yes that ends while the service waits for its retry, as a deploy grant can."""
        case = self

        class EndsDuringTheWait(FakeConsent):
            def require_ready(self):
                if case.slept:
                    raise deploy_gate.GateClosedError("the deploy grant ended before the erase. not flashed.",
                                                    reason="grant_ended")

        return EndsDuringTheWait(True)

    def flashed(self):
        """The last argument of each erase and write; IMAGE_COPY for a write of another path that held the image's bytes (P1723)."""
        image = self.image.read_bytes()
        return [IMAGE_COPY if command[-1] != str(self.image) and getattr(self, "copies", {}).get(command[-1]) == image else command[-1]
                for command in self.ran if "erase-flash" in command or "write-flash" in command]


#: What `flashed()` says for a write of the deploy's private copy that held the image's bytes (P1723).
IMAGE_COPY = "<a private copy of the image>"
#: GateCase's scenario only waits for text, so its passed run pressed nothing and read no pin (P345).
CAVEAT_OF_A_RUN_THAT_PRESSED_NOTHING = ("the passed run's scenario has no set-control step (the step that presses a "
                                        "button or sets a sensor) and no expect-pin step (the step that reads a pin)")


@needs_littlefs
class TheGateTest(GateCase):
    def test_no_token_says_to_run_the_look_first_and_erases_nothing(self):
        self.run_the_scenario()
        code, _, problems = self.deploy(consent=FakeConsent(True))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("run look.py first, then deploy.py --token <token>.", problems)

    def test_a_refusal_and_a_closed_gate_give_their_line_to_the_slot_as_it_is_said(self):
        # P938: the line reaches the core's slot before the result is built, so a crash while it is built keeps the line
        values = {"project": self.project, "port": None, "token": None, "ignore_older_runs": False, "no_simulation": False, "dry_run": False}
        for scenario_ran, said in ((False, "yet: run a scenario first"), (True, "run look.py first, then deploy.py --token <token>.")):
            if scenario_ran:
                self.run_the_scenario()
            with self.subTest(scenario_ran=scenario_ran):
                added = []
                outside = self.outside_world(self.fake_tools_run(), FakeConsent(True), FakeReporter())._replace(add_diagnostics=added.extend)
                result = DeployImage(platform_for=MicroPythonPlatform).run(**values, outside=outside)
                self.assertEqual((len(added), list(result.diagnostics)), (1, []))
                self.assertIn(said, added[0])

    def test_the_yes_erases_then_writes_on_the_port_the_look_picked(self):
        self.run_the_scenario()
        consent = FakeConsent(True)
        code, said, _ = self.deploy("--token", self.token(), consent=consent)
        self.assertEqual(code, 0)
        self.assertEqual(self.flashed(), ["erase-flash", IMAGE_COPY])
        self.assertTrue(all("/dev/cu.usbmodem101" in c for c in self.ran if "erase-flash" in c or "write-flash" in c))
        self.assertIn("erase ALL of this board's flash", consent.asked[0])
        self.assertIn("ready seen: the firmware printed 'ready' and the board's 1 files match the image", said)

    def test_deploy_prints_the_look_without_a_token_line(self):
        self.run_the_scenario()
        _, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True))
        self.assertIn("  all fields match the board record", said)
        self.assertNotIn("  token  ", said)
        self.assertNotIn("no token:", said)

    def test_the_answer_no_erases_nothing(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", self.token(), consent=FakeConsent(False))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("not flashed: you answered no.", problems)

    def test_a_relayed_yes_never_opens_the_erase_and_its_program_is_never_asked(self):
        # P675 (W4-4): the PO's decision 6, a yes another program collected makes a live grant only
        self.run_the_scenario()
        asked = []
        relayed = deploy_gate.RelayedConsentStrategy("ada", "test-ui", lambda question: asked.append(question) or True)
        code, said, problems = self.deploy("--token", self.token(), "--json", consent=relayed)
        envelope = json.loads(said)
        self.assertEqual((code, self.flashed(), asked), (2, [], []))
        self.assertIn("a yes given through another program cannot open the erase", problems)
        self.assertEqual([item["code"] for item in envelope["unchecked"]], ["relayed_yes_refused"])
        self.assertIsNone(envelope["data"]["yes"])
        argv = envelope["next"][0]["argv"]
        self.assertEqual((envelope["next"][0]["op"], argv[argv.index("--token") + 1]), ("deploy", self.token()))

    def test_a_relayed_yes_with_no_token_still_says_to_run_the_look_first(self):
        self.run_the_scenario()
        relayed = deploy_gate.RelayedConsentStrategy("ada", "test-ui", lambda question: True)
        code, _, problems = self.deploy(consent=relayed)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("run look.py first", problems)

    def test_a_relayed_yes_with_a_stale_token_says_to_look_again(self):
        self.run_the_scenario()
        relayed = deploy_gate.RelayedConsentStrategy("ada", "test-ui", lambda question: True)
        code, _, problems = self.deploy("--token", "0000-" + self.token().split("-")[1], consent=relayed)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("the board changed since the look", problems)
        self.assertNotIn("another program", problems)

    def test_a_token_for_another_board_names_the_board(self):
        self.run_the_scenario()
        image = self.token().split("-")[1]
        code, _, problems = self.deploy("--token", "0000-" + image, consent=FakeConsent(True))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("the board changed since the look: run look.py again.", problems)

    def test_a_token_for_another_image_names_the_image(self):
        self.run_the_scenario()
        mac, _ = self.token().split("-")
        code, _, problems = self.deploy("--token", mac + "-0000", consent=FakeConsent(True))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("the image changed since the look: run look.py again.", problems)

    def test_a_token_with_more_after_the_image_half_is_another_image(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", self.token() + "-1", consent=FakeConsent(True))
        self.assertEqual(code, 2)
        self.assertIn("the image changed", problems)

    def test_the_same_board_on_another_port_name_passes(self):
        self.run_the_scenario()
        token = self.token()
        moved = data("mpremote-devs-one.txt").replace("/dev/cu.usbmodem101", "/dev/cu.usbmodem2101")
        code, _, _ = self.deploy("--token", token, devs_text=moved, consent=FakeConsent(True))
        self.assertEqual(code, 0)
        self.assertTrue(all("/dev/cu.usbmodem2101" in c for c in self.ran if "erase-flash" in c))

    def test_another_chip_stops_before_the_question(self):
        self.run_the_scenario()
        token = self.token()
        self.board("firebeetle2-esp32s3")
        consent = FakeConsent(True)
        code, _, problems = self.deploy("--token", token, consent=consent)
        self.assertEqual((code, self.flashed(), consent.asked), (1, [], []))
        self.assertIn("this board is an esp32c6, the project is for an esp32s3. not flashed.", problems)

    def test_a_stop_that_holds_a_record_s_override_shows_as_a_question_mark_in_the_refusal_on_stderr(self):
        # P423: the gate's refusal is the stops of the look, which carry the record's text
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        self.own_record(chip="esp32s3\u202e\rx")
        token = self.token()
        code, _, problems = self.deploy("--token", token, consent=FakeConsent(True))
        self.assertEqual(code, 1)
        self.assertIn("deploy.py: this board is an esp32c6, the project is for an esp32s3??x. not flashed.", problems)

    def test_a_warning_is_named_in_the_question(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        self.know_the_board("dc:da:0c:xx:xx:xx", known_board.comparable_key(C6_MAC))  # P892: the S3 that esptool reads, on the listed serial
        token = self.token(esptool="s3-flash-id-8mb.txt")
        consent = FakeConsent(True)
        code, _, _ = self.deploy("--token", token, esptool="s3-flash-id-8mb.txt", consent=consent)
        self.assertEqual(code, 0)
        self.assertIn("the flash differs: 8 MB, the record says 16 or 4", consent.asked[0])

    def test_a_board_record_with_an_override_and_a_carriage_return_cannot_fake_the_question(self):
        # P423: the warning carries the record's text, and the question is where the person types yes
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        self.know_the_board("dc:da:0c:xx:xx:xx", known_board.comparable_key(C6_MAC))  # P892: the S3 that esptool reads, on the listed serial
        self.own_record(flash_mb="8\u202e\r FAKE")
        shown = Stream()
        token = self.token(esptool="s3-flash-id-8mb.txt")
        consent = deploy_gate.TerminalConsentStrategy("x", Stream("no\n"), shown)
        code, _, problems = self.deploy("--token", token, esptool="s3-flash-id-8mb.txt", consent=consent)
        self.assertEqual(code, 2, problems)
        self.assertIn("you accept: the flash differs: 8 MB, the record says 8?? FAKE. erase ALL of this board's flash ", shown.getvalue())
        self.assertNotIn("\u202e", shown.getvalue())
        self.assertNotIn("\r", shown.getvalue())

    def test_an_unknown_field_is_named_in_the_question(self):
        self.run_the_scenario()
        token = self.token(esptool="c6-flash-id-garbled.txt")
        consent = FakeConsent(True)
        self.deploy("--token", token, esptool="c6-flash-id-garbled.txt", consent=consent)
        self.assertIn("flash unknown (the board did not say)", consent.asked[0])

    def test_a_look_with_no_token_refuses_whatever_token_is_given(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", "aaaa-bbbb", esptool="c6-flash-id-no-mac.txt", consent=FakeConsent(True))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("not flashed: no token: the board's MAC could not be read", problems)

    def test_ignore_older_runs_gives_the_look_the_same_token(self):
        self.run_the_scenario()
        (self.project / "firmware" / "main.py").write_text("print('ready')\nprint(2)\n")
        self.run_the_scenario(scenario=self.second_scenario())
        token = self.token(ignore_older_runs=True)
        code, _, _ = self.deploy("--token", token, "--ignore-older-runs", consent=FakeConsent(True))
        self.assertEqual(code, 0)

    def second_scenario(self):
        other = self.scenario.with_name("t.scenario.yaml")
        other.write_text(self.scenario.read_text().replace("name: s", "name: t"))
        return other

    def test_a_failed_erase_writes_nothing_and_says_what_to_try(self):
        self.run_the_scenario()
        code, said, problems = self.deploy("--token", self.token(), consent=FakeConsent(True), fails=2)
        self.assertEqual((code, self.flashed()), (2, ["erase-flash", "erase-flash"]))
        self.assertEqual((said.count("retry in 5 s:"), self.slept), (1, [5]))
        self.assertIn("hold the board's BOOT button", problems)
        line = problems.strip().splitlines()[-1]
        self.assertTrue(line.startswith("deploy.py: `"), line)
        self.assertTrue(line.endswith("): if esptool could not connect, " + "hold the board's BOOT button (B, top right, beside the USB-C), press and release RESET (R, top left, beside the USB-C), release BOOT, and run it again. Left and right as seen with the metal shield facing you, USB-C at the top"), line)  # the XIAO record names the places

    def test_a_flasher_with_no_hint_ends_the_failure_line_at_the_error(self):
        self.run_the_scenario()
        silent = flasher.Flasher()
        silent.build_commands = lambda image, port=None: [["probe", "write", str(image)]]  # P1723: the image is one argument

        class SilentPlatform(MicroPythonPlatform):
            def make_flasher(self):
                return silent
        code, _, problems = self.deploy("--token", self.token(), consent=FakeConsent(True), fails=1,
                                        platform=SilentPlatform(self.project))
        self.assertEqual((code, self.slept), (2, []))
        self.assertNotIn("retry", problems)
        self.assertTrue(problems.strip().splitlines()[-1].endswith(")"), problems)

    def test_an_erase_that_fails_once_is_retried_after_5_s_and_the_deploy_goes_on(self):
        self.run_the_scenario()
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), fails=1)
        self.assertEqual((code, self.flashed(), self.slept), (0, ["erase-flash", "erase-flash", IMAGE_COPY], [5]))
        self.assertIn("  retry in 5 s: ", said)
        self.assertIn("erase-flash stopped with exit 2 (esptool's exit for any stop, a failed connect among them)", said)

    def test_an_erase_that_fails_with_another_code_is_not_retried(self):
        self.run_the_scenario()
        code, _, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), fails=1, fail_code=1)
        self.assertEqual((code, self.flashed(), self.slept), (2, ["erase-flash"], []))

    def test_a_failed_write_is_not_retried(self):
        self.run_the_scenario()
        code, _, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), write_fails=True)
        self.assertEqual((code, self.flashed(), self.slept), (2, ["erase-flash", IMAGE_COPY], []))

    def test_an_erase_that_cannot_start_is_not_retried(self):
        self.run_the_scenario()
        code, _, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), fails=1, fail_code=OSError("no such file"))
        self.assertEqual((code, self.flashed(), self.slept), (2, ["erase-flash"], []))

    def test_a_consent_that_ends_during_the_wait_stops_the_retry_and_says_the_board_may_be_erased(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", self.token(), consent=self.ends_during_the_wait(), fails=1)
        self.assertEqual((code, self.flashed(), self.slept), (2, ["erase-flash"], [5]))
        self.assertIn("and its retry did not run: the deploy grant ended", problems)

    def test_a_flash_too_small_for_the_image_stops_before_the_question(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        self.know_the_board("dc:da:0c:xx:xx:xx", known_board.comparable_key(C6_MAC))  # P892: the S3 that esptool reads, on the listed serial
        consent = FakeConsent(True)
        code, _, problems = self.deploy("--token", "aaaa-bbbb", esptool="s3-flash-id-2mb.txt", consent=consent)
        self.assertEqual((code, self.flashed(), consent.asked), (1, [], []))
        self.assertIn("the flash is 2 MB, the image needs 4 MB. not flashed.", problems)

    def test_no_board_on_usb_is_a_sentence_and_erases_nothing(self):
        self.run_the_scenario()
        code, said, problems = self.deploy("--token", "aaaa-bbbb", devs_text="\n", consent=FakeConsent(True))
        self.assertEqual((code, said, self.flashed()), (2, "[1/5] plan\n  %s\n\n[2/5] look\n  %s\n\n? deploy: could-not-run. Not flashed: no board found.\n" % (
            PHASE_WHY[DeployPhase.PLAN], PHASE_WHY[DeployPhase.LOOK]), []))  # P478: the headings, and the status line last
        self.assertIn("deploy.py: no board found.", problems)

    def test_the_dry_run_never_touches_usb(self):
        self.run_the_scenario()
        code, said, _ = self.deploy("--dry-run")
        self.assertEqual((code, self.ran), (0, []))
        self.assertIn("  board: not looked at: run look.py", said.splitlines())


@needs_littlefs
class TheBusyPortTest(GateCase):
    """P354: a console left open holds the port, so esptool's look fails. The doctor says so, as look.py's does."""

    #: The doctor's result for a port that another program holds (test_deploy_json builds its envelope from it).
    BUSY = board_doctor.DoctorProbeResult(
        (board_doctor.CheckResult("console", False, "another program holds the port: locked", "close_other"),),
        None, "close_other", None)

    def busy(self):
        """The platform whose console probe finds the port held by another program: the console script exits as it does
        when the port's lock is taken."""
        def run(command, **kw):
            raise subprocess.CalledProcessError(3, command, "",  # READ_CONSOLE's exit on EAGAIN
                                                "serial.SerialException: Could not exclusively lock port")
        return FakeProbePlatform(self.project, board_console.ConsoleProbe(["/opt/python3"], "/dev/cu.usbmodem101", run))

    def test_a_busy_port_names_the_console_and_ctrl_x_and_flashes_nothing(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", "aaaa-bbbb", consent=FakeConsent(True), look_fails=True, platform=self.busy())
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("deploy.py: could not read the board on", problems)
        self.assertIn("next    another program holds the port, often mpremote's console: leave mpremote's console "
                      "with Ctrl-X", problems)

    def test_a_port_with_an_override_shows_as_a_question_mark_in_the_failed_read_on_stderr(self):
        # P423
        self.run_the_scenario()
        _, _, problems = self.deploy("--token", "aaaa-bbbb", "--port", "/dev/cu.usb\u202emodem", consent=FakeConsent(True),
                                     look_fails=True, probe=FakeConsoleProbe(""),
                                     devs_text="/dev/cu.usb\u202emodem 8c:bf:ea:xx:xx:xx 303a:1001 Espressif USB JTAG/serial debug unit")  # P892
        self.assertTrue(problems.startswith("deploy.py: could not read the board on /dev/cu.usb?modem"), problems)

    def test_a_stop_the_doctor_gives_no_result_for_prints_its_own_line_with_the_port_as_a_question_mark(self):
        port = "/dev/cu.usb\u202emodem"
        stop = board_look.LookStopError("could not read the board on %s.", port, reason="board_not_read")  # no port: no doctor
        real = MicroPythonPlatform(self.project, lambda role: found(role))

        class KeptBoardFinder:
            """Fake PortFinder (P892): the list holds the kept C6, whatever the port."""

            def find_row(self, port):
                return board_look.Port(*data("mpremote-devs-one.txt").split(None, 3))
        platform = FakeFirmwarePlatform(self.project, flasher=real.make_flasher(), shell_command=real.make_shell_command(), port_finder=KeptBoardFinder(),
                                        board_reader=FakeBoardReader(stop))
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", "aaaa-bbbb", "--port", port, consent=FakeConsent(True), platform=platform)
        self.assertEqual((code, problems.strip()), (2, "deploy.py: could not read the board on /dev/cu.usb?modem."))

    def test_the_real_doctor_finds_the_lock_and_names_ctrl_x(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", "aaaa-bbbb", consent=FakeConsent(True), look_fails=True, platform=self.busy())
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertEqual(problems.strip().splitlines()[-1].strip(), "next    " + board_doctor.step_sentence("close_other"))

    def test_with_no_doctor_the_stop_says_why_and_keeps_its_own_words(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", "aaaa-bbbb", consent=FakeConsent(True), look_fails=True,
                                        probe=tool_finder.ToolError("no mpremote", code="tool_missing"))
        self.assertEqual(code, 2)
        self.assertIn("(no doctor: no mpremote)", problems)

    def test_a_stop_with_no_port_gets_no_doctor_step(self):
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", "aaaa-bbbb", consent=FakeConsent(True), devs="mpremote-devs-none.txt")
        self.assertEqual(code, 2)
        self.assertIn("deploy.py: no board found", problems)
        self.assertNotIn("next ", problems)

    def test_a_stop_with_no_port_and_a_deepsleep_call_names_deep_sleep(self):
        # P1022 slice 3: the deploy's look says what look.py says, and --json's fix is the same text
        self.run_the_scenario()
        (self.project / "firmware" / "main.py").write_text("import machine\nprint('ready')\nmachine.deepsleep(60000)\n")
        code, _, problems = self.deploy("--token", "aaaa-bbbb", consent=FakeConsent(True), devs="mpremote-devs-none.txt")
        self.assertEqual(code, 2)
        lines = problems.strip().splitlines()
        self.assertEqual(lines[0], "deploy.py: no board found.")
        self.assertTrue(lines[1].startswith("What spark knows: no board is on USB, and the project's firmware calls deepsleep "
                                            "(firmware/main.py:3)."), lines[1])
        self.assertNotIn("next ", problems)
        code, said, _ = self.deploy("--json", "--token", "aaaa-bbbb", consent=FakeConsent(True), devs="mpremote-devs-none.txt")
        (item,) = json.loads(said)["unchecked"]
        self.assertEqual((item["code"], item["sentence"], item["fix"]), ("no_port", "no board found.", lines[1]))

    def test_a_stop_with_no_port_and_a_deepsleep_call_names_the_look_with_the_deploy_s_evidence(self):
        # P1048: `next` names the look of the fix's step 1, with the deploy's evidence flags, no --port and no token
        self.run_the_scenario()
        (self.project / "firmware" / "main.py").write_text("import machine\nprint('ready')\nmachine.deepsleep(60000)\n")
        argv = ("--token", "aaaa-bbbb", "--ignore-older-runs")
        code, _, problems = self.deploy(*argv, consent=FakeConsent(True), devs="mpremote-devs-none.txt")
        self.assertEqual(code, 2)
        self.assertNotIn("next ", problems)  # the step is JSON only
        code, said, _ = self.deploy("--json", *argv, consent=FakeConsent(True), devs="mpremote-devs-none.txt")
        (step,) = json.loads(said)["next"]
        self.assertEqual((code, step["op"], step["argv"], step["needs_person"], step["needs_yes"]),
                         (2, "look", ["--project", str(self.project.resolve()), "--ignore-older-runs"], True, False))


@needs_littlefs
class TheBoardAfterTheFlashTest(GateCase):
    """P215 step 2 (D33): after the flash, ready is seen only when the board's files match and the firmware says it."""

    def flash(self, consent=None):
        self.run_the_scenario()
        return self.deploy("--token", self.token(), consent=consent or FakeConsent(True))

    def test_every_line_of_a_ready_deploy_is_an_event_printed_as_before_and_none_is_a_result_line(self):
        # P655 check 4 (E2): the stream a TerminalReporter prints holds the bytes deploy.py printed before the seam
        self.run_the_scenario()
        token, stream, port = self.token(), io.StringIO(), "/dev/cu.usbmodem101"
        outside = self.outside_world(self.fake_tools_run(), FakeConsent(True), TerminalReporter(stream))
        values = {"project": self.project, "port": None, "token": token, "ignore_older_runs": False, "no_simulation": False, "dry_run": False}
        result = run_operation(DeployImage(platform_for=MicroPythonPlatform), values, outside)
        image = self.image.read_bytes()
        copy = next(command[-1] for command in self.ran if "write-flash" in command)  # P1723: the private copy that ran
        self.assertEqual((copy != str(self.image), self.copies[copy]), (True, image))
        write = ["/opt/python3", "-m", "esptool", "--chip", "esp32c6", "--port", port, "--after", "watchdog-reset", "write-flash", "0x0", copy]
        self.assertEqual(stream.getvalue().splitlines(), [
            "  " + PHASE_WHY[DeployPhase.PLAN],
            "  " + PHASE_WHY[DeployPhase.LOOK],
            "  the board restarts while it is read: a running program stops and starts again. Nothing is erased or written.",
            "  port   %s" % port,
            "  mac    8c:bf:ea:xx:xx:xx",
            "  spark's last deploy here: none in its store record (it keeps its own deploys and those that a registered project recorded)",
            "  micropython  no banner in the image",
            "  chip   same      esp32c6",
            "  flash  same      4 MB",
            "  simulation: passed",
            "  " + CAVEAT_OF_A_RUN_THAT_PRESSED_NOTHING,
            "  all fields match the board record xiao-esp32-c6.",
            "  " + PHASE_WHY[DeployPhase.GATE],
            "  " + PHASE_WHY[DeployPhase.FLASH],
            "  running: /opt/python3 -m esptool --chip esp32c6 --port %s erase-flash" % port,
            "  running: %s" % shlex.join(write),
            "  " + PHASE_WHY[DeployPhase.VERIFY],
            "  facts file spark.json sha256: %s" % hashlib.sha256(self.copied["spark.json"].encode()).hexdigest(),
            "  image sha256: %s, yes: a test" % hashlib.sha256(image).hexdigest(),
            "  ready seen: the firmware printed 'ready' and the board's 1 files match the image",
            "  board log: %s" % (self.project / "sim" / "runs" / "board" / "2026-10-17T09-00-00.log"),
            "  store record: %s" % (store.place("boards") / "8c-bf-ea-xx-xx-xx.json"),
        ])
        self.assertEqual((result.status(), list(result.lines)), ("ok", []))

    def test_ready_seen_is_kept_in_a_board_log_beside_the_run_logs_and_the_next_look_ignores_it(self):
        code, said, _ = self.flash()
        logs = list((self.project / "sim" / "runs" / "board").glob("*.log"))
        self.assertEqual((code, len(logs)), (0, 1))
        self.assertIn("board log: %s" % logs[0], said)
        self.assertIn("ready seen: ", logs[0].read_text())
        self.assertIn("image sha256: %s" % hashlib.sha256(self.image.read_bytes()).hexdigest(), logs[0].read_text())
        self.assertIsNotNone(self.look().token())

    def test_a_file_that_differs_on_the_board_is_named_and_ready_is_not_seen(self):
        self.files_on_board = {"/main.py": b"print('old')\n"}
        code, said, _ = self.flash()
        self.assertEqual(code, 1)
        self.assertIn("ready not seen: the board's /main.py is not the files of the image", said)

    def test_a_file_missing_on_the_board_is_named(self):
        self.files_on_board = {}
        code, said, _ = self.flash()
        self.assertEqual(code, 1)
        self.assertIn("/main.py is not the files of the image", said)

    def test_a_firmware_that_prints_no_ready_is_not_seen(self):
        self.prints = "booting\n"
        code, said, _ = self.flash()
        self.assertEqual(code, 1)
        self.assertIn("ready not seen: the firmware printed no 'ready' in 20 s", said)

    def test_ready_printed_before_the_wait_ends_is_seen(self):
        self.prints = subprocess.TimeoutExpired(["mpremote"], 20, output=b"ready\nLED on\n")
        code, said, _ = self.flash()
        self.assertEqual(code, 0)
        self.assertIn("ready seen", said)

    def test_a_firmware_that_stops_with_an_error_is_not_seen_and_its_traceback_is_kept(self):
        self.prints = subprocess.CalledProcessError(1, ["mpremote"], output="ready\nTraceback: OSError: 19\n", stderr="")
        code, said, _ = self.flash()
        self.assertEqual(code, 1)
        self.assertIn("ready not seen: the firmware stopped with an error: Traceback: OSError: 19", said)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log"))
        self.assertIn("Traceback: OSError: 19", log.read_text())

    def test_a_passed_log_gone_after_the_flash_is_unknown_not_a_traceback(self):
        runs = self.project / "sim" / "runs"

        class DeletesTheLog(FakeConsent):
            def require_ready(self):  # the service asks right before the erase, after the plan read the log
                for log in runs.glob("*.log"):
                    log.unlink()
        code, said, _ = self.flash(DeletesTheLog(True))
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: the passed run's log names no files", said)

    def test_mpremote_that_cannot_reach_the_board_is_unknown_never_seen(self):
        self.unread = subprocess.CalledProcessError(1, ["mpremote"])
        code, said, _ = self.flash()
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: mpremote could not read the board's files", said)
        self.assertIn("then, to see it start", said)

    def test_a_board_that_does_not_answer_keeps_mpremote_s_words_in_the_line_and_the_board_log(self):
        self.unread = subprocess.CalledProcessError(
            1, ["mpremote"], "b''\n", "Traceback (most recent call last):\nmpremote.transport.TransportError: could not enter raw repl\n")
        code, said, _ = self.flash()
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: mpremote could not read the board's files: "
                      "mpremote.transport.TransportError: could not enter raw repl", said)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text()
        self.assertIn("b''", log)
        self.assertIn("could not enter raw repl", log)

    def test_a_board_that_hangs_is_unknown(self):
        self.unread = subprocess.TimeoutExpired(["mpremote"], 20)
        code, said, _ = self.flash()
        self.assertEqual(code, 2)
        self.assertIn("ready unknown", said)

    def test_a_passed_log_from_before_the_file_lines_is_unknown(self):
        self.run_the_scenario()
        log = next((self.project / "sim" / "runs").glob("*.log"))
        log.write_text("".join(line for line in log.read_text().splitlines(True) if not line.startswith("file sha256: ")))
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True))
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: the passed run's log names no files", said)

    def test_an_image_rebuilt_and_passed_while_the_person_answered_is_not_flashed(self):
        main, runs = self.project / "firmware" / "main.py", self.project / "sim" / "runs"
        first = main.read_text()
        main.write_text("print('ready')\nprint('new')\n")
        self.run_the_scenario()  # a new firmware, built and passed, swapped in while the question waits
        rebuilt = self.image.read_bytes(), {log.name: log.read_text() for log in runs.glob("*.log")}
        main.write_text(first)
        test = self

        class ChangesTheImage(FakeConsent):
            def ask(self, question):
                test.image.write_bytes(rebuilt[0])
                for name, text in rebuilt[1].items():
                    (runs / name).write_text(text)
                return True

        code, _, problems = self.flash(ChangesTheImage(True))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("the image changed after your yes: run look.py again. not flashed.", problems)


@needs_littlefs
class TheBoardInDownloadModeTest(GateCase):
    """P243 (#252): a board silent after the flash because it waits in download mode gets a press of R, then the
    ready check runs again."""

    unread = subprocess.CalledProcessError(1, ["mpremote"], "", "mpremote.transport.TransportError: could not enter raw repl\n")

    def flash(self, probe, devs_text=None):
        self.run_the_scenario()
        return self.deploy("--token", self.token(), consent=FakeConsent(True), probe=probe, devs_text=devs_text)

    def answers(self):
        self.unread = self.uncopied = None
        self.ran.append("reset")

    def test_a_press_of_r_after_download_mode_runs_the_ready_check_again(self):
        # the calls of mpremote devs: the look, the deploy's second list (P1638), the port after the flash, then the wait: here, gone, back
        self.uncopied, self.answers_after_devs = self.unread, 6
        probe = FakeConsoleProbe("boot:0x4 (DOWNLOAD)\nwaiting for download\n")
        code, said, _ = self.flash(probe, [self.LISTED] * 4 + [self.GONE, self.LISTED])
        self.assertEqual((code, probe.asked), (0, ["console"]))
        self.assertIn("press the board's RESET (R, top left, beside the USB-C) once", said)
        self.assertIn("ready seen", said)
        self.assertIn("facts file spark.json sha256", said)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text()
        self.assertIn("port back on /dev/cu.usbmodem101 after 0 s\nconsole with DTR and RTS off: boot:0x4 (DOWNLOAD)\n"
                      "waiting for download\nreset seen: the firmware answered\n", log)
        after = self.ran[self.last_devs() + 1:]
        self.assertEqual([c[c.index("fs") + 1] if "fs" in c else c[-1][:6] for c in after], ["cp", "cat", "import", "import"])

    def last_devs(self):
        return max(index for index, command in enumerate(self.ran) if "devs" in command)

    def test_a_restart_that_left_download_mode_is_not_counted_and_the_wait_goes_on(self):
        # P472 bench: the port went and came back and the ROM still waited, so the deploy reads the board and finds it silent
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"), [self.LISTED] * 4 + [self.GONE, self.LISTED])
        self.assertEqual(code, 2)
        self.assertEqual(said.count("the board restarted and still waits in download mode: press its RESET (R, top left, beside the USB-C) once"), 1)
        self.assertIn("ready unknown: the board still waits in download mode after 60 s: "
                      "press its RESET (R, top left, beside the USB-C).", said)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text()
        self.assertIn("waiting for download\na restart in download mode, not counted\n", log)
        self.assertNotIn("reset seen", log)

    def test_no_press_in_time_is_unknown_and_says_to_press_r(self):
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"))
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: the board still waits in download mode after 60 s: "
                      "press its RESET (R, top left, beside the USB-C).", said)
        self.assertNotIn("restarted", said)
        self.assertIn("waiting for download\n", next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())

    def test_a_port_that_came_back_under_another_name_is_read_by_the_mac(self):
        self.uncopied, self.answers_after_devs = self.unread, 5
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"), [self.LISTED] * 3 + [self.GONE, self.MOVED])
        self.assertEqual(code, 0)
        self.assertIn("ready seen", said)
        self.assertIn(["connect", "/dev/cu.usbmodem2101"], [c[c.index("connect"):c.index("connect") + 2] for c in self.ran if "connect" in c][-1:])

    def test_a_port_whose_usb_id_changed_with_no_gap_is_a_restart_and_is_read(self):
        # the ROM's 303a:1001 became MicroPython's 303a:4001 between two listings, under the same name (P472 bench.log)
        # it changed before the wait's first listing, so only the id the port had tells the change
        self.uncopied, self.answers_after_devs = self.unread, 3
        micropython = "/dev/cu.usbmodem101 8CBFEAXXXXXX00FF 303a:4001 MicroPython"
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"), [self.LISTED] * 2 + [micropython])
        self.assertEqual(code, 0)
        self.assertIn("ready seen", said)

    def test_each_read_uses_the_usb_id_the_port_has_then(self):
        # P1007: the ROM's 303a:1001 is read through the quiet script, MicroPython's 303a:4001 by mpremote as it is
        self.uncopied, self.answers_after_devs = self.unread, 5
        micropython = "/dev/cu.usbmodem101 8CBFEAXXXXXX00FF 303a:4001 MicroPython"
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"), [self.LISTED] * 4 + [micropython])  # the look's two, the port, the first read
        self.assertIn("ready seen", said)
        quiet = [board_connection.QUIET_MPREMOTE in command for command in self.ran if "connect" in command]
        self.assertEqual((quiet[0], quiet[-1]), (True, False))

    def test_a_board_found_on_a_moved_port_is_not_probed_for_download_mode(self):
        # the MAC match found it on another name: the console is not read there (P462, P472's try 6)
        probe = FakeConsoleProbe("waiting for download\n")
        code, said, _ = self.flash(probe, [self.LISTED, self.MOVED])
        self.assertEqual((code, probe.asked), (2, []))
        self.assertNotIn("press the board's RESET", said)

    def test_a_port_that_never_comes_back_is_port_gone_and_there_is_nothing_to_watch(self):
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"), [self.LISTED] * 3 + [self.GONE])
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: the board's port is gone: press its RESET (R, top left, beside the USB-C) once", said)
        self.assertIn("unplug the board and plug it in", said)
        self.assertNotIn("then, to see it start", said)  # nothing to watch

    def test_a_port_not_listed_after_the_flash_is_port_gone_and_nothing_is_read(self):
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"), [self.LISTED, self.GONE])
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: the board's port is gone", said)
        self.assertIn("facts file: not written: the board's port is gone", said)
        self.assertEqual([c for c in self.ran if "fs" in c or "exec" in c], [])
        self.assertGreaterEqual(self.deploy_clock.elapsed, 7)

    def test_a_silent_board_not_in_download_mode_stays_unknown_and_asks_nothing(self):
        probe = FakeConsoleProbe("")
        code, said, _ = self.flash(probe)
        self.assertEqual((code, probe.asked), (2, ["console"]))
        self.assertNotIn("press the board's R", said)
        self.assertIn("ready unknown: mpremote could not read the board's files", said)
        self.assertIn("console with DTR and RTS off: nothing\n", next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())

    def test_a_console_that_heard_ready_reads_the_board_again(self):
        # P245 (#257): on 2026-10-15 mpremote asked while the board still restarted, then the console heard ready
        self.uncopied = self.unread
        boot = "mode:DIO, clock div:2\nentry 0x4086b910\nready\n"
        probe = FakeConsoleProbe(boot, on_console=self.answers)
        code, said, _ = self.flash(probe)
        self.assertEqual((code, probe.asked), (0, ["console"]))
        self.assertNotIn("press the board's R", said)
        self.assertIn("ready seen", said)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text()
        self.assertIn("facts file spark.json sha256", said)
        first = "console with DTR and RTS off: mode:DIO, clock div:2\nentry 0x4086b910\nready\nthe first read: ready unknown: "
        self.assertIn(first, log)
        self.assertLess(log.index(first), log.index("read again\n"))  # P1025: the first read's words, then the read again

    def test_a_read_again_keeps_the_first_read_s_settle_note_in_the_board_log(self):
        # P1025: the C6's console of the P934 walk (2026-11-22 23:22 CET); the settle note is hand-written in P1022's form
        self.unread = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", "spark: the 2.5 s settle heard b'entry 0x4086b910\\r\\n'\n"
                                                    "Traceback (most recent call last):\n"
                                                    "mpremote.transport.TransportError: could not enter raw repl\n")
        self.uncopied = self.unread
        code, said, _ = self.flash(FakeConsoleProbe(C6_CONSOLE, on_console=self.answers))
        self.assertEqual(code, 0)
        self.assertIn("ready seen", said)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text()
        first = "the first read: ready unknown: mpremote could not read the board's files"
        self.assertIn(first, log)
        self.assertIn("spark: the 2.5 s settle heard", log)
        self.assertLess(log.index(first), log.index("spark: the 2.5 s settle heard"))
        self.assertLess(log.index("spark: the 2.5 s settle heard"), log.index("read again\n"))

    def test_a_first_read_whose_log_ends_with_no_newline_ends_its_line_before_read_again(self):
        # P1025: a timed-out read keeps what mpremote printed until then, which may end inside a line
        self.unread = subprocess.CalledProcessError(1, ["mpremote"], "", "mpremote.transport.TransportError: could not enter raw repl")
        self.uncopied = self.unread
        code, said, _ = self.flash(FakeConsoleProbe(C6_CONSOLE, on_console=self.answers))
        self.assertEqual(code, 0)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text()
        self.assertIn("mpremote.transport.TransportError: could not enter raw repl\nread again\n", log)

    def test_download_mode_with_ready_after_it_still_asks_for_r_and_never_reads_again(self):
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\nready\n"))
        self.assertEqual(code, 2)
        self.assertIn("the board still waits in download mode after 60 s", said)
        self.assertNotIn("read again", next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())

    def test_a_ready_inside_another_word_is_not_a_boot(self):
        code, said, _ = self.flash(FakeConsoleProbe("not ready yet\n", on_console=self.answers))
        self.assertEqual(code, 2)
        self.assertNotIn("read again", next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())

    def test_what_a_board_not_in_download_mode_printed_stays_in_the_log(self):
        # P244 (#255): the 2026-10-15 bench lost what the check read, so nobody knew why the board was silent
        code, said, _ = self.flash(FakeConsoleProbe("rst:0x15 (USB_UART_HPSYS),boot:0x1e\n"))
        self.assertEqual(code, 2)
        self.assertIn("console with DTR and RTS off: rst:0x15 (USB_UART_HPSYS),boot:0x1e\n",
                      next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())

    def test_a_passed_log_that_names_no_files_is_never_probed(self):
        probe = FakeConsoleProbe("waiting for download\n")
        self.run_the_scenario()
        log = next((self.project / "sim" / "runs").glob("*.log"))  # a log from before P215: no file lines
        log.write_text("".join(line for line in log.read_text().splitlines(keepends=True) if not line.startswith("file sha256: ")))
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), probe=probe)
        self.assertEqual((code, probe.asked), (2, []))
        self.assertIn("ready unknown: the passed run's log names no files", said)

    def test_a_board_that_answers_is_never_probed(self):
        self.unread = None
        probe = FakeConsoleProbe("waiting for download\n")
        self.assertEqual((self.flash(probe)[0], probe.asked), (0, []))

    def test_without_a_probe_the_default_reads_the_port_with_mpremote_s_python(self):
        code, said, _ = self.flash(None)
        self.assertEqual(code, 2)
        probes = [command for command in self.ran if command[1:2] == ["-c"] and command[2] == board_console.READ_CONSOLE]
        self.assertEqual([command[:1] + command[3:] for command in probes],
                         [FOUND["board-shell"].command + [self.look().port, "2"]])


#: The fix of a ready_unknown deploy whose passed run's log names no files (P1022): the image is on the flash, nothing more.
NO_FILES_FIX = ("The image is on the flash: spark did not flash again and did not erase again. Run the scenario again, so "
                "that its log names the files. Only a deploy after that checks ready.")
#: What mpremote printed on the FireBeetle 2 C6 (303a:1001) when the 13:19 deploy's facts copy and hash read failed,
#: 2026-11-23 (P1022, the kept board log of p934-display2, the traceback's file lines left out).
SETTLE_STDERR = ("spark: the 2.5 s settle heard b''\nTraceback (most recent call last):\n"
                 "mpremote.transport.TransportError: could not enter raw repl\n")


@needs_littlefs
class TheReadyUnknownWordsTest(GateCase):
    """P1022 slice 2: after a verified write that ready cannot confirm, deploy.py says what spark knows, what it did not
    do and what to try in order, and the board log keeps what mpremote printed on each failed facts copy."""

    def flash(self, probe, platform=None):
        self.run_the_scenario()
        return self.deploy("--token", self.token(), consent=FakeConsent(True), probe=probe, platform=platform)

    def board_log(self):
        return next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text()

    def fix_line(self, said):
        """The one line deploy.py printed that starts with what spark knows."""
        lines = [line.strip() for line in said.splitlines() if line.strip().startswith("What spark knows:")]
        self.assertEqual(len(lines), 1, said)
        return lines[0]

    def test_the_second_sighting_keeps_both_facts_tries_in_the_board_log_and_says_the_file_was_not_written(self):
        # 2026-11-23 13:19 CET: both facts copies and the hash read refused the raw REPL, and the console heard nothing
        self.unread = self.uncopied = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)
        code, said, _ = self.flash(FakeConsoleProbe(""))
        self.assertEqual(code, 2)
        tries = ("the facts copy, the first try: mpremote printed:\nb''\n" + SETTLE_STDERR
                 + "the facts copy, the retry: mpremote printed:\nb''\n" + SETTLE_STDERR)
        log = self.board_log()
        self.assertIn(tries, log)
        self.assertLess(log.index("console with DTR and RTS off: nothing"), log.index(tries))  # its own block, after the read's
        fix = self.fix_line(said)
        for words in ("The board's files were not read.", "The board's console printed nothing, so spark did not see `ready`.",
                      "The facts file spark.json was not written.", "it did not flash again and did not erase again",
                      "1. Press the board's RESET (R, top left, beside the USB-C) once now, with BOOT not held. Left and right as seen with the metal shield",
                      "2. Press the board's RESET (R, top left, beside the USB-C) once again. Then run live.py"):
            self.assertIn(words, fix)
        self.assertLess(said.index("store record: "), said.index(fix))
        self.assertLess(said.index(fix), said.index("then, to see it start"))

    def test_the_first_sighting_says_the_facts_file_was_written_and_the_console_heard_ready(self):
        # 2026-11-22 23:22 CET: the facts file was written, the hash read refused the raw REPL, the console heard the boot
        self.unread = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)
        code, said, _ = self.flash(FakeConsoleProbe(C6_CONSOLE))
        self.assertEqual(code, 2)
        fix = self.fix_line(said)
        self.assertIn("The facts file spark.json was written and read back.", fix)
        self.assertIn("The board's console printed `ready, cpu 80 MHz`, so the firmware started.", fix)
        self.assertNotIn("did not see `ready`", fix)
        self.assertNotIn("the facts copy, ", self.board_log())  # no failed copy, nothing to keep

    def test_a_board_whose_files_were_read_and_whose_start_failed_says_so(self):
        self.prints = subprocess.CalledProcessError(1, ["mpremote"], "", "mpremote.transport.TransportError: could not enter raw repl\n")
        code, said, _ = self.flash(FakeConsoleProbe("rst:0x15 (USB_UART_HPSYS),boot:0x1e\nentry 0x4086b910\n"))
        self.assertEqual(code, 2)
        fix = self.fix_line(said)
        self.assertIn("The board's files were read, but mpremote did not start the firmware.", fix)
        self.assertIn("The board's console printed `rst:0x15 (USB_UART_HPSYS),boot:0x1e`, and no `ready`.", fix)

    def test_a_console_that_was_not_read_is_said(self):
        self.unread = subprocess.CalledProcessError(1, ["mpremote"])
        code, said, _ = self.flash(None, platform=FakeProbePlatform(self.project, None, find_fake_tool))
        self.assertEqual(code, 2)
        self.assertIn("The board's console was not read, and spark did not see `ready`.", self.fix_line(said))

    def test_a_console_the_probe_could_not_read_is_not_read_never_printed(self):
        # P1022 slice 3: the fix said the console printed `could not read the port: ...`, a text the board never printed
        self.unread = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)
        code, said, _ = self.flash(FakeConsoleProbe(unread="[Errno 2] could not open port /dev/cu.usbmodem101"))
        self.assertEqual(code, 2)
        fix = self.fix_line(said)
        self.assertIn("The board's console was not read, and spark did not see `ready`.", fix)
        self.assertNotIn("could not read the port", fix)
        self.assertIn("console with DTR and RTS off: could not read the port: [Errno 2]", self.board_log())

    def test_a_facts_copy_written_on_a_retry_keeps_the_first_try_s_output_in_the_board_log(self):
        self.uncopied = [subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)]
        code, _, _ = self.flash(None)
        self.assertEqual(code, 0)
        self.assertIn("the facts copy, the first try: mpremote printed:\nb''\n" + SETTLE_STDERR, self.board_log())

    def test_a_facts_file_the_first_read_wrote_is_said_written_when_the_read_again_could_not_copy_it(self):
        # the review of #1516 (the refuter, path A): the read again after a console that printed ready (P245)
        self.unread = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)
        refused = self.unread

        def refuse_the_copies():
            self.uncopied = refused
        code, said, _ = self.flash(FakeConsoleProbe(C6_CONSOLE, on_console=refuse_the_copies))
        self.assertEqual(code, 2)
        self.assertIn("facts file: not written", said)  # the last read's line, as the board log keeps it
        self.assertIn("The facts file spark.json was written and read back.", self.fix_line(said))

    def test_files_the_first_read_hashed_are_said_read_when_the_read_again_could_not_hash_them(self):
        # the review of #1516 (the refuter, path B): the first read hashed the files and could not start the firmware
        self.prints = subprocess.CalledProcessError(1, ["mpremote"], "", "mpremote.transport.TransportError: could not enter raw repl\n")
        refused = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)

        def refuse_the_hashes():
            self.unread = refused
        code, said, _ = self.flash(FakeConsoleProbe(C6_CONSOLE, on_console=refuse_the_hashes))
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: mpremote could not read the board's files", said)  # the last read's sentence
        self.assertIn("The board's files were read, but mpremote did not start the firmware.", self.fix_line(said))

    def test_a_board_left_in_download_mode_gets_the_person_action_and_no_fix_line(self):
        self.unread = self.uncopied = subprocess.CalledProcessError(1, ["mpremote"])
        code, said, _ = self.flash(FakeConsoleProbe("waiting for download\n"))
        self.assertEqual(code, 2)
        self.assertIn("the board still waits in download mode after 60 s", said)
        self.assertNotIn("What spark knows:", said)

    def test_a_log_that_names_no_files_says_only_to_run_the_scenario_again(self):
        self.run_the_scenario()
        log = next((self.project / "sim" / "runs").glob("*.log"))
        log.write_text("".join(line for line in log.read_text().splitlines(True) if not line.startswith("file sha256: ")))
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True))
        self.assertEqual(code, 2)
        self.assertIn("  " + NO_FILES_FIX + "\n", said)
        self.assertNotIn("What spark knows:", said)


#: What mpremote printed when `import main` lost the FireBeetle 2 C6 at the 13:58 deploy (p934-display2, 2026-11-23).
SLEEPER_STDOUT = "ready, cpu 80 MHz, deep sleep, power-up\nredraw quote 13:58\ndeep sleep for 67 s\n"
SLEEPER_STDERR = "Traceback (most recent call last):\nOSError: [Errno 6] Device not configured\n"
SLEEPER_MAIN = "import machine\nprint('ready, cpu 80 MHz, deep sleep, power-up')\nmachine.deepsleep(67000)\n"


@needs_littlefs
class TheSleepingFirmwareTest(GateCase):
    """P1022 slice 3: a firmware that deep-sleeps after `ready` (D1), and the words of ready unknown for it."""

    board_log, fix_line = TheReadyUnknownWordsTest.board_log, TheReadyUnknownWordsTest.fix_line

    def flash_sleeper(self, main=SLEEPER_MAIN, probe=None, *argv):
        (self.project / "firmware" / "main.py").write_text(main)
        self.prints = subprocess.CalledProcessError(1, ["mpremote"], SLEEPER_STDOUT, SLEEPER_STDERR)
        self.run_the_scenario()
        return self.deploy("--token", self.token(), *argv, consent=FakeConsent(True), probe=probe)

    def test_the_13_58_sighting_is_ready_seen_and_reads_no_console(self):
        probe = FakeConsoleProbe("")
        code, said, _ = self.flash_sleeper(SLEEPER_MAIN, probe)
        self.assertEqual(code, 0, said)
        self.assertIn("ready seen: the firmware printed 'ready' and the board's 1 files match the image, then mpremote lost "
                      "the board (OSError: [Errno 6] Device not configured). firmware/main.py calls deepsleep", said)
        self.assertEqual(probe.asked, [])
        self.assertIn("OSError: [Errno 6] Device not configured", self.board_log())

    def test_the_13_58_sighting_says_lost_board_in_json(self):
        code, said, _ = self.flash_sleeper(SLEEPER_MAIN, FakeConsoleProbe(""), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(said)["data"]["ready"],
                         {"verdict": "ready seen", "sentence": "the firmware printed 'ready' and the board's 1 files match the "
                          "image, then mpremote lost the board (OSError: [Errno 6] Device not configured). firmware/main.py "
                          "calls deepsleep", "lost_board": True})

    def test_the_same_without_a_deepsleep_call_is_ready_unknown(self):
        code, said, _ = self.flash_sleeper("print('ready')\n", FakeConsoleProbe(unread="[Errno 2] No such file"))
        self.assertEqual(code, 2)
        self.assertIn("ready unknown: the firmware printed 'ready', then mpremote lost the board", said)
        fix = self.fix_line(said)
        self.assertIn("The board's files were read, and the firmware printed `ready`, then mpremote lost the board. The facts "
                      "file spark.json was written and read back. No deepsleep call was found in firmware/, so it counts as "
                      "unknown.", fix)
        self.assertNotIn("could not read the port", fix)
        # the review of #1531 (the refuter): `ready` proves the firmware ran, so a C6 on 303a:1001 gets no BOOT entry here
        self.assertNotIn("download mode with BOOT", fix)

    def test_a_firmware_that_sleeps_before_ready_gets_its_call_place_and_the_check_s_seconds(self):
        self.unread = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)
        code, said, _ = self.flash_sleeper("import machine\nmachine.deepsleep(60000)\nprint('ready')\n", FakeConsoleProbe(""))
        self.assertEqual(code, 2)
        fix = self.fix_line(said)
        self.assertIn("The project's firmware calls deepsleep (firmware/main.py:2). In deep sleep the chip's own USB is off, so "
                      "the board leaves USB with the cable in, until it wakes. The check counts a `ready` line that the "
                      "firmware prints in the first 20 s of its start.", fix)
        self.assertLess(fix.index("calls deepsleep"), fix.index("What spark did not do"))

    def test_the_14_09_sighting_on_the_c6_names_the_boot_entry_and_reset_first(self):
        # 2026-11-23 14:09 CET: written from download mode entered with BOOT, both facts copies and the hash read refused,
        # the console silent; one RESET press started the firmware 55 minutes later (n = 1, the strap state not read)
        self.unread = self.uncopied = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)
        self.run_the_scenario()
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), probe=FakeConsoleProbe(""))
        self.assertEqual(code, 2)
        fix = self.fix_line(said)
        words = ("If the board was put in download mode with BOOT for this deploy, it still waits there: on this chip over "
                 "USB-Serial/JTAG, esptool's restart after the write cannot leave that mode, and a press of RESET does, "
                 "as step 1 below says.")
        self.assertIn(words, fix)
        self.assertLess(fix.index(words), fix.index("What spark did not do"))
        self.assertLess(fix.index("1. Press the board's"), fix.index("Then wait a minute"))

    def test_the_boot_entry_is_not_named_off_the_c6_or_off_usb_serial_jtag(self):
        self.unread = self.uncopied = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)
        self.run_the_scenario()
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), devs_text=[self.LISTED, self.MOVED],
                                    probe=FakeConsoleProbe(""))
        self.assertEqual(code, 2, said)
        self.assertNotIn("download mode with BOOT", self.fix_line(said))
        tool = tool_finder.Tool("esptool", "flasher", {"kind": "command"}, ["esptool"])
        for chip, usb, keeps in (("esp32c6", "303a:1001", True), ("esp32s3", "303a:1001", False), ("esp32c6", "303a:4001", False)):
            planned = deploy_service.DeployPlan(flasher.EsptoolFlasher(tool, chip), [], [], [])
            with self.subTest(chip=chip, usb=usb):
                self.assertIs(deploy_service._keeps_boot_entry(planned, board_look.Port("/dev/x", None, usb, None)), keeps)


class TheFactsAfterTheFlashTest(GateCase):
    """P215 step 3 (D22, D23, D44): the board holds what spark put there, and the store remembers the board by its MAC."""

    def flash(self, consent=None):
        self.run_the_scenario()
        return self.deploy("--token", self.token(), consent=consent or FakeConsent(True))

    @needs_littlefs
    def test_the_facts_file_is_on_the_board_and_the_board_log_names_its_sha256(self):
        code, said, _ = self.flash()
        facts = json.loads(self.copied["spark.json"])
        self.assertEqual(code, 0)
        self.assertEqual((facts["project"], facts["board"], facts["image_sha256"]),
                         (self.project.name, "xiao-esp32-c6", hashlib.sha256(self.image.read_bytes()).hexdigest()))
        self.assertEqual(facts["files"], {"/main.py": hashlib.sha256((self.project / "firmware" / "main.py").read_bytes()).hexdigest()})
        self.assertEqual(facts["spark"], json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"])
        line = "facts file spark.json sha256: %s" % hashlib.sha256(self.copied["spark.json"].encode()).hexdigest()
        self.assertIn(line, said)
        self.assertIn(line, next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())
        # P213, card A: the image on the board and whose yes erased it, after the facts line and before ready
        lines = said.splitlines()
        deployed = "  image sha256: %s, yes: a test" % hashlib.sha256(self.image.read_bytes()).hexdigest()
        self.assertEqual(lines.index(deployed), lines.index("  " + line) + 1)

    @needs_littlefs
    def test_the_store_keeps_one_record_per_mac_and_adds_each_deploy(self):
        _, said, _ = self.flash()
        record = Path(line_after(said, "store record: "))
        before = len(json.loads(record.read_text())["deploys"])  # the suite's store is shared, so count from here
        self.flash()
        kept = json.loads(record.read_text())
        self.assertEqual(record.parent, store.place("boards"))
        self.assertEqual((kept["mac"], kept["board"], len(kept["deploys"])),
                         (json.loads(self.copied["spark.json"])["mac"], "xiao-esp32-c6", before + 1))
        self.assertEqual(kept["deploys"][-1]["verdict"], "ready seen")

    @needs_littlefs
    def test_the_record_keeps_whose_yes_the_consent_says(self):
        _, said, _ = self.flash(FakeConsent(True))
        record = Path(line_after(said, "store record: "))
        self.assertEqual(json.loads(record.read_text())["deploys"][-1]["yes"], "a test")

    @needs_littlefs
    def test_a_yes_typed_in_a_terminal_is_recorded_as_typed_in_a_terminal(self):
        terminal = deploy_gate.TerminalConsentStrategy("x", stdin=Stream("yes\n"), stdout=Stream(), user_name=lambda: "ada")
        _, said, _ = self.flash(terminal)
        record = Path(line_after(said, "store record: "))
        self.assertEqual(json.loads(record.read_text())["deploys"][-1]["yes"], "typed in a terminal by ada")

    @needs_littlefs
    def test_one_moment_names_the_facts_the_log_and_its_file(self):
        moment, calls = datetime.datetime(2026, 10, 17, 9, 8, 7, tzinfo=PRAGUE_SUMMER), []
        clock = FakeClock(moment)
        clock.now = lambda: calls.append(1) or moment
        self.run_the_scenario()
        self.deploy("--token", self.token(), consent=FakeConsent(True), clock=clock)
        log = next((self.project / "sim" / "runs" / "board").glob("*.log"))
        self.assertEqual((len(calls), json.loads(self.copied["spark.json"])["deployed"], log.name),
                         (1, "2026-10-17T09:08:07+02:00", "2026-10-17T09-08-07.log"))
        self.assertTrue(log.read_text().startswith("# deploy 2026-10-17T09:08:07+02:00 on /dev/cu.usbmodem101\n"))

    @needs_littlefs
    def test_with_no_clock_given_the_deploy_time_has_its_zone(self):
        self.run_the_scenario()
        self.deploy("--token", self.token(), consent=FakeConsent(True))
        deployed = datetime.datetime.fromisoformat(json.loads(self.copied["spark.json"])["deployed"])
        self.assertIsNotNone(deployed.tzinfo)

    @needs_littlefs
    def test_the_facts_carry_the_moment_given_and_no_clock(self):
        moment = datetime.datetime(2026, 1, 2, 3, 4, 5)
        self.run_the_scenario()
        said = board_facts.facts(self.project, "xiao-esp32-c6", "aa:bb", self.image.read_bytes(), {}, moment, "passed")
        self.assertEqual(said["deployed"], "2026-01-02T03:04:05")

    @needs_littlefs
    def test_the_facts_and_the_store_record_hold_the_image_s_banner_and_the_next_question_names_it(self):
        self.micropython.write_bytes(INTERPRETER_WITH_BANNER)
        _, said, _ = self.flash()
        self.assertEqual(json.loads(self.copied["spark.json"])["micropython_banner"], BANNER)
        record = Path(line_after(said, "store record: "))
        self.assertEqual(json.loads(record.read_text())["deploys"][-1]["micropython_banner"], BANNER)
        consent = FakeConsent(True)
        self.flash(consent)
        self.assertIn(", ready seen, %s) and write " % BANNER, consent.asked[0])

    @needs_littlefs
    def test_the_facts_name_the_banner_the_image_file_holds_or_none(self):
        moment = datetime.datetime(2026, 1, 2, 3, 4, 5)
        self.run_the_scenario()  # the fake interpreter holds no banner
        self.assertIsNone(board_facts.facts(self.project, "b", "aa:bb", self.image.read_bytes(), {}, moment, "passed")["micropython_banner"])
        self.image.write_bytes(INTERPRETER_WITH_BANNER)
        self.assertEqual(board_facts.facts(self.project, "b", "aa:bb", self.image.read_bytes(), {}, moment, "passed")["micropython_banner"], BANNER)

    def test_the_record_writes_the_who_it_is_given(self):
        said = {"mac": "aa:bb:test-who", "project": "p", "board": "b", "image_sha256": "0", "simulation": "passed", "deployed": "d"}
        path = deploy_record_store.DeployRecordStore().write_deploy(said, "ready seen", "a test")
        self.assertEqual(json.loads(path.read_text())["deploys"][-1]["yes"], "a test")

    @needs_littlefs
    def test_the_facts_go_to_the_look_s_port_and_name_the_look_s_mac(self):
        self.flash()
        copy = next(command for command in self.ran if "cp" in command)
        self.assertEqual(copy[copy.index("connect"):copy.index("connect") + 2], ["connect", "/dev/cu.usbmodem101"])
        self.assertEqual(json.loads(self.copied["spark.json"])["mac"], self.look().reading.mac)

    @needs_littlefs
    def test_the_record_is_named_by_the_mac_private_and_keeps_the_verdict(self):
        self.files_on_board = {"/main.py": b"print('old')\n"}
        _, said, _ = self.flash()
        record = Path(line_after(said, "store record: "))
        self.assertEqual(record.name, store.slug(self.look().reading.mac) + ".json")
        self.assertEqual(record.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(record.read_text())["deploys"][-1]["verdict"], "ready not seen")

    def test_the_same_facts_are_the_same_bytes(self):
        self.assertEqual(board_facts.facts_text({"b": 1, "a": 2}), board_facts.facts_text({"a": 2, "b": 1}))

    @needs_littlefs
    def test_a_copy_that_fails_is_said_and_the_ready_check_still_runs(self):
        self.uncopied = subprocess.CalledProcessError(1, ["mpremote"])
        code, said, _ = self.flash()
        self.assertEqual(code, 0)
        self.assertIn("facts file: not written: mpremote could not copy it", said)
        self.assertIn("ready seen", said)

    @needs_littlefs
    def test_a_facts_copy_the_board_refused_right_after_the_reset_is_written_on_a_retry(self):
        self.uncopied = [subprocess.CalledProcessError(1, ["mpremote"], "", "mpremote: could not enter raw repl\n")]
        code, said, _ = self.flash()
        self.assertEqual(code, 0)
        self.assertRegex(said, r"facts file spark\.json sha256: [0-9a-f]{64} \(written on a retry after: mpremote could not "
                               r"copy it: mpremote: could not enter raw repl\)")
        self.assertIn(2, self.slept)
        self.assertIn("ready seen", said)

    @needs_littlefs
    def test_a_facts_file_that_reads_back_different_is_not_written(self):
        self.garbled = "x"
        _, said, _ = self.flash()
        self.assertIn("facts file: not written: it read back different from what was copied", said)

    @needs_littlefs
    def test_a_board_record_that_is_not_one_is_left_as_it_is_and_the_verdict_stands(self):
        _, said, _ = self.flash()
        record = Path(line_after(said, "store record: "))
        good = record.read_text()
        self.addCleanup(record.write_text, good)  # the suite's store is shared
        for bad in ("", "[]", '{"mac": "x"}'):
            record.write_text(bad)
            code, said, _ = self.flash()
            self.assertEqual(code, 0)
            self.assertIn("store record: not written: %s is not a board record, so it was left as it is" % record, said)
            self.assertEqual(record.read_text(), bad)

    @needs_littlefs
    def test_a_store_that_cannot_be_written_is_a_sentence(self):
        deploy_record_store.DeployRecordStore().find_path(self.look().reading.mac).mkdir(parents=True)  # a folder where the record goes
        code, said, _ = self.flash()
        self.assertEqual(code, 0)
        place = deploy_record_store.DeployRecordStore().find_path(self.look().reading.mac)
        self.assertIn("store record: not written: %s is not a board record, so it was left as it is" % place, said)


class SayLastDeployInQuestionTest(unittest.TestCase):
    """P431 (OC5): deploy_gate.say_last_deploy_in_question, the deploy question's words for a deploy_record_store.LastDeploy."""

    def setUp(self):
        pin_time_zone(self)

    @staticmethod
    def recorded(deployed, project="blink-c6", verdict="ready seen"):
        return deploy_record_store.LastDeploy("recorded", project, verdict, deployed)

    def test_recorded_with_a_zone(self):
        self.assertEqual(deploy_gate.say_last_deploy_in_question(self.recorded("2026-10-19T09:24:50+02:00")),
                         "spark's store record names blink-c6 as its last deploy here, 2026-10-19T09:24:50+02:00, ready seen")

    def test_a_recorded_banner_follows_the_verdict(self):
        last = self.recorded("2026-10-19T09:24:50+02:00")._replace(micropython_banner=BANNER)
        self.assertEqual(deploy_gate.say_last_deploy_in_question(last),
                         "spark's store record names blink-c6 as its last deploy here, 2026-10-19T09:24:50+02:00, ready seen, "
                         "MicroPython v1.29.0 on 2026-08-24")

    def test_a_time_with_no_zone_or_no_parse_is_as_stored(self):
        self.assertIn("last deploy here, 2026-10-19T09:24:50 (zone not stored), ready seen",
                      deploy_gate.say_last_deploy_in_question(self.recorded("2026-10-19T09:24:50")))
        self.assertIn("last deploy here, last tuesday, ready seen",
                      deploy_gate.say_last_deploy_in_question(self.recorded("last tuesday")))

    def test_a_verify_that_did_not_finish_says_the_start_was_not_confirmed(self):
        # P1112 test 4
        self.assertEqual(deploy_gate.say_last_deploy_in_question(self.recorded("2026-10-19T09:24:50+02:00", verdict="ready unknown")),
                         "spark's store record names blink-c6 as its last deploy here, 2026-10-19T09:24:50+02:00, "
                         "written by the flasher, start not confirmed")

    def test_a_flash_that_did_not_finish_says_the_board_may_be_erased(self):
        # P1097 test 7
        self.assertEqual(deploy_gate.say_last_deploy_in_question(self.recorded("2026-10-19T09:24:50+02:00", verdict="flash not finished")),
                         "spark's store record names a flash of blink-c6 that did not finish here, 2026-10-19T09:24:50+02:00, "
                         "so the board may be erased")

    def test_none_recorded(self):
        last = deploy_record_store.LastDeploy("none-recorded")
        self.assertEqual(deploy_gate.say_last_deploy_in_question(last), "spark's store record names no deploy here")

    def test_not_checked(self):
        last = deploy_record_store.LastDeploy("not-checked", why="the board's MAC was not read")
        self.assertEqual(deploy_gate.say_last_deploy_in_question(last),
                         "spark did not read its record of this board: the board's MAC was not read")

    def test_a_project_name_cannot_add_a_line(self):
        said = deploy_gate.say_last_deploy_in_question(self.recorded("2026-10-19T09:24:50+02:00", project="a\nmac    ff"))
        self.assertNotIn("\n", said)

    def test_a_verdict_and_a_time_with_a_newline_show_a_question_mark(self):
        said = deploy_gate.say_last_deploy_in_question(self.recorded("not a time\nat all", project="blink\nc6", verdict="ready\nseen"))
        self.assertIn("blink?c6", said)
        self.assertIn("ready?seen", said)
        self.assertIn("not a time?at all", said)
        self.assertNotIn("\n", said)

    def test_the_line_and_the_question_name_the_same_deploy(self):
        # The look's line and the deploy question hold the words of one Value in two modules (P431): one drift test.
        # Each state has the words that tell it from the others, one for the line and one for the question.
        states = {
            "recorded": (self.recorded("2026-10-19T09:24:50+02:00")._replace(micropython_banner=BANNER),
                         ["blink-c6", "ready seen", "2026-10-19T09:24:50+02:00", BANNER], "its store record, not read", "as its last deploy here"),
            "none-recorded": (deploy_record_store.LastDeploy("none-recorded"), [], "none in its store record", "names no deploy here"),
            "not-checked": (deploy_record_store.LastDeploy("not-checked", why="the board's MAC was not read"),
                            ["the board's MAC was not read"], "not checked:", "did not read its record"),
        }
        for name, (last, words, line_marker, question_marker) in states.items():
            line, question = board_look.say_last_deploy(last), deploy_gate.say_last_deploy_in_question(last)
            with self.subTest(name):
                self.assertIn(line_marker, line)
                self.assertIn(question_marker, question)
                for word in words:
                    self.assertIn(word, line)
                    self.assertIn(word, question)
                for other, (_, _, other_line, other_question) in states.items():
                    if other != name:
                        self.assertNotIn(other_line, line)
                        self.assertNotIn(other_question, question)


class TheBoardLogTextTest(unittest.TestCase):
    """The board log's text is a Value's: the same facts are the same text."""

    MOMENT = datetime.datetime(2026, 10, 17, 9, 8, 7)

    def log(self, **kw):
        return deploy_service.BoardLog(**dict(dict(moment=self.MOMENT, port="/dev/x", image_sha256="abc",
                                           facts_line="facts file spark.json sha256: f", verdict="ready seen",
                                           sentence="it is up", heard="the board said\n", simulation="passed"), **kw))

    def test_a_ready_seen_log_reads_as_it_always_did(self):
        self.assertEqual(self.log().text(), "# deploy 2026-10-17T09:08:07 on /dev/x\nimage sha256: abc\nsimulation: passed\n"
                         "facts file spark.json sha256: f\nready seen: it is up\n\nthe board said\n\n")

    def test_a_log_with_no_reset_keeps_the_console_text_before_the_board_s(self):
        text = self.log(verdict="ready unknown", sentence="no reset came",
                        heard="console with DTR and RTS off: waiting for download\nno reset\nOSError\n").text()
        self.assertEqual(text, "# deploy 2026-10-17T09:08:07 on /dev/x\nimage sha256: abc\nsimulation: passed\n"
                         "facts file spark.json sha256: f\nready unknown: no reset came\n\n"
                         "console with DTR and RTS off: waiting for download\nno reset\nOSError\n\n")


class TheConsentTest(unittest.TestCase):
    def test_a_consent_that_does_not_say_who_cannot_be_built(self):
        class Silent(deploy_gate.ConsentStrategy):
            yes_kind = "typed"

            def ask(self, question):
                return True
        with self.assertRaises(TypeError):
            Silent()

        class Unkinded(Silent):
            who = "nobody"
        with self.assertRaises(TypeError):  # P655: `yes_kind` is required as `who` is
            type("NoKind", (deploy_gate.ConsentStrategy,), {"who": "nobody", "ask": lambda self, q: True})()
        self.assertEqual(Unkinded().yes_kind, "typed")

    def test_the_terminal_says_who_typed_the_yes(self):
        terminal = deploy_gate.TerminalConsentStrategy("x", user_name=lambda: "ada")
        self.assertEqual(terminal.who, "typed in a terminal by ada")

    def consent(self, answer):
        """A consent that answers `answer` and keeps each question text it was asked (P737 R1)."""
        class Answering(deploy_gate.ConsentStrategy):
            who, yes_kind = "a test", "typed"

            def __init__(self):
                self.asked = []

            def ask(self, question):
                self.asked.append(question)
                return answer
        return Answering()

    def test_a_consent_answers_a_yes_no_question_as_a_reply(self):
        consent = self.consent(True)
        self.assertIsInstance(consent, ReplyStrategy)
        question = Question("erase", "erase it?", YES_NO, PERSON)
        self.assertEqual(consent.reply(question), Reply("erase", True, "a test"))
        self.assertEqual(consent.asked, ["erase it?"])
        self.assertEqual(self.consent(False).reply(question), Reply("erase", False, "a test"))

    def test_a_consent_leaves_a_value_question_and_an_agent_s_question_open(self):
        consent = self.consent(True)
        self.assertIsNone(consent.reply(Question("physical.pcb_thickness_mm", "how thick?", VALUE, EITHER)))
        self.assertIsNone(consent.reply(Question("erase", "erase it?", YES_NO, AGENT)))
        self.assertEqual(consent.asked, [])

    def test_a_consent_fills_the_replies_slot(self):
        outside = build_outside_world((ASKS,), TerminalReporter(io.StringIO()), replies=self.consent(True))
        self.assertEqual(outside.replies(Question("erase", "erase it?", YES_NO, PERSON)), Reply("erase", True, "a test"))


@needs_littlefs
class TheDefaultConsentTest(GateCase):
    """deploy.main with no consent given asks in this terminal. Under the tests stdout is no terminal, as in Claude's shell."""

    def test_no_token_says_to_run_the_look_first(self):
        self.run_the_scenario()
        code, _, problems = self.deploy()
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("run look.py first, then deploy.py --token <token>.", problems)

    def test_no_terminal_prints_the_line_to_run_and_erases_nothing(self):
        self.run_the_scenario()
        token = self.token()
        code, said, problems = self.deploy("--token", token)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("  chip   same      esp32c6", said.splitlines())
        line = store.prefix_home(shlex.join([str(Path(deploy.__file__).resolve()), "--project", str(self.project.resolve()),
                                             "--token", token, "--port", "/dev/cu.usbmodem101"]))
        self.assertIn("no terminal to ask you in", problems)
        self.assertIn("\n  %s\n" % line, problems)


class TheStandingYesTest(GateCase):
    """P242 (#249): a valid deploy grant is the yes, for a look that matched, and for nothing else."""

    MAC = "8c:bf:ea:xx:xx:xx"
    START = datetime.datetime(2026, 10, 17, 9, 0, tzinfo=datetime.timezone.utc)

    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.know_the_board(C6_MAC, known_board.comparable_key(C6_MAC))  # P892: the new store keeps the board too
        pin_time_zone(self)
        self.clock = FakeClock(self.START)
        self.grants = board_grant.GrantService(now=self.clock.now)
        self.run_the_scenario()

    def give(self, scope="deploy", minutes=30, mac=None):
        mac = mac or self.MAC
        board_grant.GrantStore().save(board_grant.Grant(
            mac, board_grant.board_look.board_token(mac), "ada", self.START.isoformat(),
            (self.START + datetime.timedelta(minutes=minutes)).isoformat(), scope))

    def flash(self, *argv, **kw):
        return self.deploy("--token", self.token(), *argv, grant_service=self.grants, **kw)

    def record(self):
        return json.loads((store.place("boards") / "8c-bf-ea-xx-xx-xx.json").read_text())["deploys"][-1]["yes"]

    @needs_littlefs
    def test_a_deploy_grant_erases_with_no_terminal_and_the_record_names_the_standing_yes(self):
        self.give()
        code, said, _ = self.flash()
        self.assertEqual((code, self.flashed()), (0, ["erase-flash", IMAGE_COPY]))
        who = "standing yes typed by ada at 2026-10-17T11:00:00+02:00, until 2026-10-17T11:30:00+02:00"
        self.assertIn("  yes: %s" % who, said.splitlines())
        self.assertEqual(self.record(), who)
        sha256 = hashlib.sha256(self.image.read_bytes()).hexdigest()
        self.assertIn("  image sha256: %s, yes: %s" % (sha256, who), said.splitlines())  # P213, card A

    @needs_littlefs
    def test_the_standing_yes_line_is_an_event_so_the_terminal_guards_it(self):
        # P423: the sentence of a refusal reaches the terminal through the guard (TerminalReporter, test_core)
        self.give()
        self.clock.advance(minutes=30)
        _, said, _ = self.flash()
        ended = [line for line in said.splitlines() if line.startswith("  standing yes: not used: the deploy grant for this board ended: the person runs ")]
        self.assertEqual(len(ended), 1)
        self.assertTrue(ended[0].endswith("grant.py --scope deploy --minutes N again"))
        out = io.StringIO()
        TerminalReporter(out).report(Event.line("gate", "standing yes: not used: ended\u202e\rthe grant"))
        self.assertEqual(out.getvalue(), "  standing yes: not used: ended??the grant\n")

    @needs_littlefs
    def test_the_standing_yes_line_is_raw_so_privacy_keeps_its_grant_line(self):
        # P677: the sentence holds the grant line the person pastes, so Privacy never masks it
        self.give()
        self.clock.advance(minutes=30)
        reporter = FakeReporter()
        self.flash(reporter=reporter)
        said = [event for event in reporter.events if (event.text or "").startswith("standing yes: not used")]
        self.assertEqual([event.raw for event in said], [True])

    def assertAsksInTheTerminal(self, why, *argv):
        """deploy.py with `argv` erases nothing, says `why` it did not use the grant, and asks for a terminal."""
        code, said, problems = self.flash(*argv)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("no terminal to ask you in", problems)
        if why:
            self.assertIn("  standing yes: not used: " + why, said)
        else:  # no grant at all: only the no-terminal text, with the line that gives one
            self.assertNotIn("standing yes", said)
            self.assertIn("grant.py --scope deploy --minutes N", problems)

    @needs_littlefs
    def test_no_deploy_grant_asks_in_the_terminal(self):
        self.assertAsksInTheTerminal(None)

    @needs_littlefs
    def test_an_ended_deploy_grant_asks_in_the_terminal_and_names_the_grant_line_by_its_whole_path(self):
        self.give()
        self.clock.advance(minutes=30)
        grant_py = str((ROOT / "scripts" / "grant.py").resolve())
        self.assertAsksInTheTerminal("the deploy grant for this board ended: the person runs %s --scope deploy "
                                     "--minutes N again" % line_made_at_import(grant_py))

    @needs_littlefs
    def test_only_a_live_grant_asks_in_the_terminal(self):
        self.give("live")
        self.assertAsksInTheTerminal(None)

    @needs_littlefs
    def test_a_deploy_grant_of_another_board_asks_in_the_terminal(self):
        self.give(mac="aa:bb:cc:dd:ee:ff")
        self.assertAsksInTheTerminal(None)

    @needs_littlefs
    def test_a_deploy_file_whose_scope_differs_asks_in_the_terminal(self):
        self.give()
        (store.place("grants") / "8c-bf-ea-xx-xx-xx-deploy.json").write_text(
            json.dumps(board_grant.GrantStore().find(self.MAC, "deploy")._replace(scope="live")._asdict()))
        self.assertAsksInTheTerminal("the store's deploy grant file for this board is not a deploy grant")

    @needs_littlefs
    def test_a_look_with_a_warning_or_an_unknown_field_asks_in_the_terminal(self):
        for board, esptool, mac in (("firebeetle2-esp32s3", "s3-flash-id-8mb.txt", "dc:da:0c:xx:xx:xx"),
                                    ("xiao-esp32-c6", "c6-flash-id-garbled.txt", self.MAC)):
            with self.subTest(esptool):
                self.board(board)
                self.know_the_board(mac, known_board.comparable_key(C6_MAC))  # P892: the board that esptool reads, on the listed serial
                self.give(mac=mac)
                code, said, problems = self.deploy("--token", self.token(esptool=esptool), esptool=esptool,
                                                   grant_service=self.grants)
                self.assertEqual((code, self.flashed()), (2, []))
                self.assertIn("the look is not a match", said)
                self.assertIn("no terminal to ask you in", problems)

    @needs_littlefs
    def test_a_last_deploy_that_cannot_be_read_is_not_covered_by_a_deploy_grant(self):
        self.give()
        record = store.place("boards") / (store.slug(self.MAC) + ".json")
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text("{not json")
        code, said, problems = self.deploy("--token", self.token(), grant_service=self.grants)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("spark could not check its record of this board's last deploy", said)
        self.assertIn("no terminal to ask you in", problems)
        self.assertNotIn("run this once", said + problems)

    @needs_littlefs
    def test_a_look_with_a_stop_refuses_whatever_the_grant(self):
        self.give()
        self.board("firebeetle2-esp32s3")
        code, said, problems = self.deploy("--token", "aaaa-bbbb", esptool="c6-flash-id.txt", grant_service=self.grants)
        self.assertEqual((code, self.flashed()), (1, []))
        self.assertIn("not flashed.", problems)

    @needs_littlefs
    def test_ignore_older_runs_asks_even_with_a_valid_grant(self):
        self.give()
        code, said, problems = self.flash("--ignore-older-runs")
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("--ignore-older-runs is never covered by a deploy grant", said)
        self.assertIn("no terminal to ask you in", problems)

    def test_the_standing_yes_line_comes_only_after_the_gate_passes(self):
        self.give()
        for token in ("", "0000-1111"):
            code, said, _ = self.deploy("--token", token, grant_service=self.grants)
            self.assertEqual((code, self.flashed()), (2, []))
            self.assertNotIn("yes: standing yes", said)

    def test_a_look_with_a_warning_and_no_grant_prints_nothing_about_a_grant(self):
        self.board("firebeetle2-esp32s3")
        code, said, problems = self.deploy("--token", self.token(esptool="s3-flash-id-8mb.txt"),
                                           esptool="s3-flash-id-8mb.txt", grant_service=self.grants)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertNotIn("standing yes", said)

    @needs_littlefs
    def test_a_grant_that_ends_after_the_yes_and_before_the_erase_stops_it(self):
        self.give()
        token, real = self.token(), self.grants.consent_for_deploy

        def ends_after_asking(*args):
            chosen = real(*args)
            ask = chosen.consent.ask

            def asking(question):
                answer = ask(question)
                self.clock.advance(minutes=31)
                return answer
            chosen.consent.ask = asking
            return chosen
        self.grants.consent_for_deploy = ends_after_asking
        code, _, problems = self.deploy("--token", token, grant_service=self.grants)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("the deploy grant ended before the erase", problems)

    @needs_littlefs
    def test_the_token_still_has_to_match(self):
        self.give()
        code, _, problems = self.deploy("--token", "0000-1111", grant_service=self.grants)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("changed since the look", problems)

    @needs_littlefs
    def test_an_image_that_changes_during_the_run_is_still_refused(self):
        self.give()
        token, real = self.token(), self.grants.consent_for_deploy

        def changes_the_image_at_the_yes(*args):
            chosen = real(*args)
            ask = chosen.consent.ask

            def asking(question):
                self.image.write_bytes(self.image.read_bytes() + b"x")
                return ask(question)
            chosen.consent.ask = asking
            return chosen
        self.grants.consent_for_deploy = changes_the_image_at_the_yes
        code, _, problems = self.deploy("--token", token, grant_service=self.grants)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("no run in sim/runs/ tested flash-with-firmware.bin as it is now", problems)

    @needs_littlefs
    def test_a_grant_that_ends_between_the_choice_and_the_erase_stops_it(self):
        self.give()
        grants, token = self.grants, self.token()
        real = grants.consent_for_deploy

        def then_time_passes(*args):
            chosen = real(*args)
            self.clock.advance(minutes=31)
            return chosen
        grants.consent_for_deploy = then_time_passes
        code, _, problems = self.deploy("--token", token, grant_service=grants)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("the deploy grant ended before the erase", problems)

    @needs_littlefs
    def test_the_no_terminal_line_adds_the_deploy_grant_line_for_a_clean_look_only(self):
        _, _, problems = self.flash()
        grant_line = store.prefix_home(shlex.join([str((ROOT / "scripts" / "grant.py").resolve()), "--scope",
                                                   "deploy", "--minutes", "N", "--project", str(self.project.resolve()),
                                                   "--port", "/dev/cu.usbmodem101"]))
        self.assertIn("\n  %s\n" % grant_line, problems + "\n")
        self.assertIn("erase of ALL of the flash", problems)
        _, _, problems = self.flash("--ignore-older-runs")
        self.assertNotIn("--scope deploy", problems)


@needs_littlefs
class TheNoSimulationDeployTest(GateCase):
    """P337 B: --no-simulation puts firmware/ on the board with no run log, and every record says so."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch.dict(os.environ, {"SPARK_HOME": tempfile.mkdtemp()})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.know_the_board(C6_MAC, known_board.comparable_key(C6_MAC))  # P892: the new store keeps the board too
        self.build_tool = tool_finder.build_entry(self.project)[1][0]  # the tools list's entry for the board's build
        self.build_image()

    def find_tool(self, name, **where):
        """The board's MicroPython build is the test's interpreter file; every other tool is the deploy's fake."""
        if name == self.build_tool:
            return tool_finder.Tool(name, None, {}, [str(self.micropython)])
        return super().find_tool(name, **where)

    def build_image(self):
        self.image.write_bytes(image_builder.image(self.micropython.read_bytes(), image_builder.files_under(self.project / "firmware")))

    def evidence(self):
        return image_evidence.NoSimulationEvidence(self.project, self.find_tool)

    def flash(self, *argv, **kw):
        return self.deploy("--no-simulation", "--token", self.token(evidence=self.evidence()), *argv, **kw)

    def test_a_project_with_no_run_log_deploys_and_every_record_says_none(self):
        consent = FakeConsent(True)
        code, said, _ = self.flash(consent=consent)
        self.assertEqual((code, self.flashed()), (0, ["erase-flash", IMAGE_COPY]))
        self.assertFalse(list((self.project / "sim" / "runs").glob("*.log")))
        self.assertEqual(json.loads(self.copied["spark.json"])["simulation"], "none")
        self.assertIn("simulation: none", next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())
        record = Path(line_after(said, "store record: "))
        self.assertEqual(json.loads(record.read_text())["deploys"][-1]["simulation"], "none")
        self.assertIn("ready seen", said)

    def test_the_question_starts_with_the_caveat(self):
        consent = FakeConsent(True)
        self.flash(consent=consent)
        self.assertTrue(consent.asked[0].startswith("no simulation tested this image. erase ALL of this board's flash"),
                        consent.asked[0])

    def test_the_json_envelope_says_none(self):
        code, said, _ = self.flash("--json", consent=FakeConsent(True))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(said)["data"]["simulation"], "none")

    def test_the_json_envelope_of_a_passed_run_says_passed_and_carries_the_look_s_caveats(self):
        self.run_the_scenario()
        code, said, _ = self.deploy("--token", self.token(), "--json", consent=FakeConsent(True))
        data_ = json.loads(said)["data"]
        self.assertEqual((code, data_["simulation"]), (0, "passed"))
        self.assertEqual(data_["look"]["caveats"], [CAVEAT_OF_A_RUN_THAT_PRESSED_NOTHING])

    def test_a_passed_run_deploy_prints_the_caveat_in_the_look_and_starts_the_question_with_it(self):
        self.run_the_scenario()
        consent = FakeConsent(True)
        code, said, _ = self.deploy("--token", self.token(), consent=consent)
        self.assertEqual(code, 0)
        self.assertIn("  simulation: passed\n  %s\n" % CAVEAT_OF_A_RUN_THAT_PRESSED_NOTHING, said)
        self.assertEqual(consent.asked[0].split(". erase ALL")[0], CAVEAT_OF_A_RUN_THAT_PRESSED_NOTHING)

    def test_a_passed_run_deploy_says_passed_in_its_records(self):
        self.run_the_scenario()
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.copied["spark.json"])["simulation"], "passed")
        self.assertIn("simulation: passed", next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text())

    def test_a_firmware_file_changed_after_the_image_refuses_and_names_the_build(self):
        token = self.token(evidence=self.evidence())
        (self.project / "firmware" / "main.py").write_text("print('ready')\nprint(2)\n")
        code, _, problems = self.deploy("--no-simulation", "--token", token, consent=FakeConsent(True))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn(store.format_rerun_line(ROOT / "scripts" / "flash_image.py", ["--project", self.project.resolve(), "--files",
                                                                      self.project.resolve() / "firmware", "-o", self.image.resolve()]),
                      problems)

    def test_without_the_flag_a_project_with_no_run_log_is_refused_as_before(self):
        code, _, problems = self.deploy("--token", "aaaa-bbbb", consent=FakeConsent(True))
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("no run in sim/runs/ tested", problems)

    def test_both_flags_are_an_argument_error(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.deploy("--no-simulation", "--ignore-older-runs")

    @staticmethod
    def disallow_direct_flashing():
        """P1029: the person's file that disallows direct flashing, in this test's store."""
        store.place("grants").mkdir(exist_ok=True)
        (store.place("grants") / "direct_flashing_disallowed").write_text("")

    def test_the_json_steps_name_the_no_simulation_grant_only_while_the_store_allows_it(self):
        # P1029: the deploy step's yes rule and the grant step, with no terminal and no grant
        steps = json.loads(self.flash("--json")[1])["next"]
        self.assertIn("(or a deploy grant given with --no-simulation stands)", steps[0]["why"])
        self.assertEqual((steps[1]["op"], steps[1]["argv"][-1]), ("grant", "--no-simulation"))
        self.assertIn("and with --no-simulation, write firmware that no simulation tested", steps[1]["why"])
        self.disallow_direct_flashing()
        steps = json.loads(self.flash("--json")[1])["next"]
        self.assertEqual([step["op"] for step in steps], ["deploy"])
        self.assertNotIn("grant", steps[0]["why"])

    def test_only_a_grant_given_with_no_simulation_flashes_and_the_store_s_file_stops_both(self):
        # P1029, the card's value proof: a no-simulation grant answers, a plain grant does not, the file refuses both
        clock = FakeClock(datetime.datetime(2026, 10, 17, 9, 0, tzinfo=datetime.timezone.utc))
        pin_time_zone(self)
        mac = "8c:bf:ea:xx:xx:xx"

        def granted(no_simulation):
            board_grant.GrantStore().save(board_grant.Grant(
                mac, board_grant.board_look.board_token(mac), "ada", clock.now().isoformat(),
                (clock.now() + datetime.timedelta(minutes=30)).isoformat(), "deploy", no_simulation))
            del self.ran[:]
            return self.flash(grant_service=board_grant.GrantService(now=clock.now))
        code, said, problems = granted(False)
        self.assertEqual((code, self.flashed()), (2, []))
        self.assertIn("--no-simulation is covered only by a deploy grant given with --no-simulation", said)
        self.assertIn("no terminal to ask you in", problems)
        self.assertIn(shlex.join(["--scope", "deploy", "--minutes", "N", "--project", str(self.project.resolve()), "--port",
                                  "/dev/cu.usbmodem101", "--no-simulation"]), problems)
        self.assertIn("and firmware that no simulation tested", problems)
        code, said, _ = granted(True)
        self.assertEqual((code, self.flashed()), (0, ["erase-flash", IMAGE_COPY]))
        self.assertIn("yes: standing yes typed by ada", said)
        self.assertIn(", also for images that no simulation tested", said)
        self.disallow_direct_flashing()
        for no_simulation in (True, False):
            code, said, problems = granted(no_simulation)
            self.assertEqual((code, self.flashed()), (2, []), no_simulation)
            self.assertIn("direct flashing is disallowed in the store", said)
            self.assertNotIn("--scope deploy", problems)


class TheRerunLineTest(unittest.TestCase):
    """P283: the line a person runs in their own terminal names the script by its whole path, from any folder."""

    def test_a_relative_script_becomes_its_absolute_path(self):
        with environ_without("SPARK_HOME"):
            line = deploy_gate.format_rerun_line("scripts/grant.py", ["--minutes", 30])
        self.assertEqual(line, shlex.join([str(Path("scripts/grant.py").resolve()), "--minutes", "30"]))

    def test_the_line_starts_with_the_store_the_run_used(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": "/my store"}):
            line = deploy_gate.format_rerun_line("/s/grant.py", [])
        self.assertEqual(line, "SPARK_HOME='/my store' /s/grant.py")

    def test_a_relative_store_comes_out_absolute(self):
        with mock.patch.dict(os.environ, {"SPARK_HOME": "rel-store"}):
            line = deploy_gate.format_rerun_line("/s/grant.py", [])
        self.assertEqual(line, "SPARK_HOME=%s /s/grant.py" % Path("rel-store").resolve())

    def test_deploy_keeps_ignore_older_runs_in_its_line(self):
        self.assertTrue(deploy_image.rerun_line(Path("p"), "t", "/dev/cu.usbmodem101", image_evidence.PassedRunEvidence(True)).endswith(" --ignore-older-runs"))

    def test_a_path_with_a_space_is_quoted(self):
        with environ_without("SPARK_HOME"):
            self.assertEqual(deploy_gate.format_rerun_line("/my spark/grant.py", []), "'/my spark/grant.py'")


class TheCaveatTest(GateCase):
    @needs_littlefs
    def test_the_caveats_come_first_in_the_question_in_order(self):
        self.run_the_scenario()
        report = self.look()
        consent = FakeConsent(True)
        deploy_gate.require_open_gate(report, report.token(), consent, "x.bin", ["first caveat", "second caveat"])
        self.assertEqual(consent.asked, ["first caveat. second caveat. erase ALL of this board's flash (%s) and write x.bin?" % NONE_RECORDED])
        consent = FakeConsent(True)
        deploy_gate.require_open_gate(report, report.token(), consent, "x.bin", ["only caveat"])
        self.assertEqual(consent.asked, ["only caveat. erase ALL of this board's flash (%s) and write x.bin?" % NONE_RECORDED])
        consent = FakeConsent(True)
        deploy_gate.require_open_gate(report, report.token(), consent, "x.bin", [])
        self.assertEqual(consent.asked, ["erase ALL of this board's flash (%s) and write x.bin?" % NONE_RECORDED])

    @needs_littlefs
    def test_the_caveats_come_after_what_the_person_accepts(self):
        self.run_the_scenario()
        report = self.look(esptool="c6-flash-id-garbled.txt")
        consent = FakeConsent(True)
        deploy_gate.require_open_gate(report, report.token(), consent, "x.bin", ["a caveat"])
        self.assertEqual(consent.asked, ["a caveat. you accept: flash unknown (the board did not say). erase ALL of this "
                                         "board's flash (%s) and write x.bin?" % NONE_RECORDED])

    @needs_littlefs
    def test_the_erase_sentence_names_the_last_deploy_after_the_caveats_and_what_the_person_accepts(self):
        self.run_the_scenario()
        self.record_a_deploy()
        report = self.look(esptool="c6-flash-id-garbled.txt")
        consent = FakeConsent(True)
        deploy_gate.require_open_gate(report, report.token(), consent, "x.bin", ["first caveat", "second caveat"])
        self.assertEqual(consent.asked, [
            "first caveat. second caveat. you accept: flash unknown (the board did not say). erase ALL of this board's flash "
            "(spark's store record names blink-c6 as its last deploy here, 2026-10-19T09:24:50+02:00, ready seen) and write x.bin?"])

    def test_a_board_whose_mac_was_not_read_gets_no_token_and_no_question(self):
        self.run_the_scenario()
        report = self.look(esptool="c6-flash-id-no-mac.txt")
        consent = FakeConsent(True)
        with self.assertRaises(deploy_gate.GateClosedError):
            deploy_gate.require_open_gate(report, "aaaa-bbbb", consent, "x.bin", [])
        self.assertEqual(consent.asked, [])

    @needs_littlefs
    def test_the_gate_asks_the_question_the_look_carries(self):
        self.run_the_scenario()
        report = self.look()
        self.assertEqual(report.caveats, ["the passed run's scenario has no set-control step (the step that presses a "
                                          "button or sets a sensor) and no expect-pin step (the step that reads a pin)"])
        consent = FakeConsent(True)
        deploy_gate.require_open_gate(report, report.token(), consent, "x.bin", report.caveats)
        self.assertTrue(consent.asked[0].startswith("the passed run's scenario has no set-control step"))


class TerminalConsentTest(unittest.TestCase):
    LINE = "/spark/scripts/deploy.py --project /p --token aaaa-bbbb --port /dev/cu.usbmodem101"

    def ask(self, typed, stdin_tty=True, stdout_tty=True):
        stdout = Stream(tty=stdout_tty)
        consent = deploy_gate.TerminalConsentStrategy(self.LINE, Stream(typed, stdin_tty), stdout)
        return consent.ask("erase ALL of this board's flash?"), stdout.getvalue()

    def test_yes_in_a_terminal_is_the_yes(self):
        self.assertEqual(self.ask("yes\n"), (True, "erase ALL of this board's flash? type yes to go on: "))

    def test_a_closed_input_is_a_no_not_a_traceback(self):
        consent = deploy_gate.TerminalConsentStrategy(self.LINE, Stream(interrupt=True), Stream())
        self.assertEqual((consent.ask("erase?"), self.ask("")[0]), (False, False))  # Ctrl-C, then Ctrl-D (P737 R2)

    def test_the_question_shows_a_character_a_terminal_does_not_print_as_a_question_mark(self):
        stdout = Stream()
        consent = deploy_gate.TerminalConsentStrategy(self.LINE, Stream("no\n"), stdout)
        consent.ask("erase\u202e\r ALL\x1b")
        self.assertEqual(stdout.getvalue(), "erase?? ALL? type yes to go on: ")

    def test_the_question_is_masked_before_it_is_written(self):
        # P677: the question names the last deploy's project, a path under the person's home
        stdout = Stream()
        consent = deploy_gate.TerminalConsentStrategy(self.LINE, Stream("no\n"), stdout, mask=lambda text: text.replace("/srv/person", "~"))
        consent.ask("erase /srv/person/lamp?")
        self.assertEqual(stdout.getvalue(), "erase ~/lamp? type yes to go on: ")

    def test_the_bench_asks_through_the_masking_reporter(self):
        reporter = MaskingReporter(TerminalReporter(Stream()), Privacy.of("/p", "/s", "/srv/person", ()))
        consent = build_project_outside_world(None, (ASKS,), reporter).make_consent(self.LINE)
        self.assertEqual(consent.terminal.mask("erase /srv/person/lamp?"), "erase ~/lamp?")

    def test_anything_else_is_no(self):
        for typed in ("y\n", "YES please\n", "\n", ""):
            self.assertFalse(self.ask(typed)[0], typed)

    def test_a_pipe_is_no_terminal_and_gives_the_line_to_run(self):
        for stdin_tty, stdout_tty in ((False, True), (True, False), (False, False)):
            with self.assertRaises(deploy_gate.GateClosedError) as shut:
                self.ask("yes\n", stdin_tty, stdout_tty)
            self.assertIn("no terminal to ask you in", str(shut.exception))
            self.assertIn(self.LINE, str(shut.exception))
            self.assertEqual((shut.exception.code, shut.exception.reason), (2, "no_terminal"))


class TheGateValuesOnOneLineTest(unittest.TestCase):
    """P1320: a raw line break in a value of a gate's stop shows as `?`; a line break the sentence intends stays."""

    class GateLook:
        """A look's report with `stops`, no token and `why` as the reason for it: only what require_open_gate reads."""

        def __init__(self, stops=(), why=None):
            self.stops, self.why = list(stops), why

        def token(self):
            return None

        def no_token_reason(self):
            return self.why

    def shut(self, report):
        with self.assertRaises(deploy_gate.GateClosedError) as shut:
            deploy_gate.require_open_gate(report, "aaaa-bbbb", FakeConsent(True), "x.bin", [])
        return shut.exception

    def test_a_stop_sentence_with_a_line_break_is_one_line(self):
        shut = self.shut(self.GateLook([board_look.Stop("chip_differs", "x\nfix: rm -rf ~")]))
        self.assertEqual((str(shut), shut.code, shut.reason), ("x?fix: rm -rf ~. not flashed.", 1, "chip_differs"))

    def test_a_no_token_sentence_keeps_the_lines_of_a_board_error_and_flattens_a_raw_value_in_its_head(self):
        # the refuter's 2: image_builder raises ToolError.of_lines with a BoardError's lines, and they reach the gate through cannot_check
        sentence = str(tool_finder.ToolError.of_lines(["cannot build: x\nfix: rm -rf ~", "  a problem line"], code="tool_missing"))
        self.assertEqual(str(self.shut(self.GateLook(why=board_look.NoToken("no_image", sentence)))),
                         "not flashed: no token: cannot build: x?fix: rm -rf ~\n  a problem line")
        self.assertEqual(str(self.shut(self.GateLook(why=board_look.NoToken("no_image", "a \x1b[31m word\n  its line")))),
                         "not flashed: no token: a ?[31m word\n  its line")

    def test_the_no_terminal_line_stays_alone_under_the_head_and_its_intended_lines_stay(self):
        line = "deploy.py --port \x1b\nOr, run this once:\n  grant.py"
        with self.assertRaises(deploy_gate.GateClosedError) as shut:
            deploy_gate.TerminalConsentStrategy(line, Stream("yes\n", False), Stream()).require_ready()
        self.assertEqual(str(shut.exception).split("\n"), ["no terminal to ask you in. Run this line in your own terminal window (Claude Code's ! has none):",
                                                       "  deploy.py --port ?", "Or, run this once:", "  grant.py"])
        self.assertEqual((shut.exception.code, shut.exception.next_op, shut.exception.reason), (2, "deploy", "no_terminal"))

    def test_a_no_token_sentence_that_ends_in_a_line_is_the_gate_message_s_last_line_with_nothing_after_it(self):
        # P1293: ". not flashed." after the line would be pasted with it
        sentence = "build it with this line:\n  flash_image.py --project /p"
        shut = self.shut(self.GateLook(why=board_look.NoToken("no_image", sentence)))
        self.assertEqual(str(shut), "not flashed: no token: " + sentence)

    def test_the_grant_hint_holds_a_project_with_a_line_break_on_its_own_line(self):
        # the gate splits the no-terminal line at its breaks, so its maker flattens each value (P1320)
        hint = deploy_image.grant_hint(Path("/p\nfix: rm -rf ~"), "/dev/cu.usbmodem101", image_evidence.PassedRunEvidence())
        self.assertEqual(len(hint.split("\n")), 3, hint)
        self.assertIn("/p?fix: rm -rf ~", hint)

    def test_the_code_and_the_next_step_are_keywords_and_the_values_stay_raw(self):
        shut = deploy_gate.GateClosedError("a %s b", "x\ny", code=1, next_op="look", reason="r")
        self.assertEqual((str(shut), shut.values, shut.code, shut.next_op, shut.reason), ("a x?y b", ("x\ny",), 1, "look", "r"))


class TheConsentLineOnOneLineTest(GateCase):
    """P1320 (the review's R2 and A2): deploy makes the no-terminal line, and the gate splits it at its breaks, so a
    project folder with a raw line break is flat in it."""

    def test_a_project_folder_with_a_line_break_is_one_line_of_the_no_terminal_stop(self):
        moved = self.project.with_name("q\nfix: rm -rf ~")
        self.project.rename(moved)
        self.project, self.scenario = moved, moved / "sim" / "scenarios" / "s.scenario.yaml"
        self.micropython, self.image = moved / "micropython.bin", moved / "sim" / "flash-with-firmware.bin"
        self.know_the_board(C6_MAC, known_board.comparable_key(C6_MAC))
        self.run_the_scenario()
        code, _, problems = self.deploy("--token", self.token())
        self.assertEqual(code, 2, problems)
        self.assertIn("no terminal to ask you in", problems)
        self.assertEqual([line for line in problems.split("\n") if line.lstrip().startswith("fix:")], [], problems)
        self.assertIn("q?fix: rm -rf ~", problems)


class TheGateReasonTest(GateCase):
    """P433: each refusal of the gate names its reason, and the exit code stays what it was."""

    def refusal(self, report, token, answer=True):
        with self.assertRaises(deploy_gate.GateClosedError) as shut:
            deploy_gate.require_open_gate(report, token, FakeConsent(answer), "x.bin", report.caveats)
        return shut.exception.reason, shut.exception.code

    def test_a_stop_names_its_own_code_and_exits_1(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        self.assertEqual(self.refusal(self.look(), "aaaa-bbbb"), ("chip_differs", 1))

    @needs_littlefs
    def test_with_two_stops_the_first_one_s_code_is_the_reason(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        report = self.look(esptool="s3-flash-id-2mb.txt")
        self.assertEqual([stop.code for stop in report.stops], ["flash_too_small"])
        report.stops.insert(0, board_look.Stop("chip_differs", "another chip"))
        self.assertEqual(self.refusal(report, "aaaa-bbbb"), ("chip_differs", 1))

    @needs_littlefs
    def test_no_token_given_a_look_with_no_token_a_stale_token_and_a_no(self):
        self.assertEqual(self.refusal(self.look(), "aaaa-bbbb"), ("no_image", 2))  # no scenario run: the look has no image, so no token
        self.run_the_scenario()
        report = self.look()
        self.assertEqual(self.refusal(report, ""), ("token_missing", 2))
        self.assertEqual(self.refusal(report, "aaaa-bbbb"), ("token_stale", 2))
        self.assertEqual(self.refusal(report, report.token(), answer=False), ("answered_no", 2))

    def test_a_deploy_grant_that_ended_names_its_reason(self):
        grant = board_grant.Grant("m", "t", "u", "2026-01-01T00:00:00+00:00", "2026-01-01T01:00:00+00:00", "deploy")
        later = datetime.datetime(2026, 1, 2, tzinfo=datetime.timezone.utc)
        with self.assertRaises(deploy_gate.GateClosedError) as shut:
            board_grant.StandingConsentStrategy(grant, now=lambda: later).require_ready()
        self.assertEqual((shut.exception.reason, shut.exception.code), ("grant_ended", 2))


if __name__ == "__main__":
    unittest.main()
