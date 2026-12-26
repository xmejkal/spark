"""P239 PR 8: DeployService runs a deploy without a terminal, over a FirmwarePlatform, and prints nothing."""

import ast
import contextlib
import errno
import hashlib
import json
import os
import shlex
import stat
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_littlefs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.bench import board_connection  # noqa: E402
from spark.bench import board_log  # noqa: E402
from spark.bench import deploy_gate  # noqa: E402
from spark.bench import deploy_service  # noqa: E402
from spark.bench import firmware_platform  # noqa: E402
from spark.firmware import image_builder  # noqa: E402
from spark.bench import flasher  # noqa: E402
from spark.firmware import project_image  # noqa: E402
from spark.bench import ready_probe  # noqa: E402
from spark.records import deploy_record_store  # noqa: E402
from spark.records import store  # noqa: E402
from spark.bench import image_evidence  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from fakes import FakeBoardReader, FakeClock, FakeConsent, FakeConsoleProbe, FakeDeployRecordStore, FakeFirmwarePlatform, FakeOutsideWorld, FakeToolFinder  # noqa: E402
from platform_base.core.events import BEGIN, LINE, Event  # noqa: E402
from spark.bench.deploy_image import StageTrackingReporter, WhyLineReporter  # noqa: E402
from spark.bench.deploy_stages import DEPLOY_STAGES, PHASE_WHY, DeployPhase  # noqa: E402
from spark.bench import board_envelope  # noqa: E402
from spark.bench.deploy_image import DeployImage  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from platform_base.core.result import MARK_OK, MARK_STOP, MARK_UNCHECKED, Finding  # noqa: E402
from platform_base.core.renderers import StatusLine  # noqa: E402
from spark.build.stage_help_table import StageMarkdownTable  # noqa: E402
from test_board_look import FOUND, INTERPRETER_WITH_BANNER  # noqa: E402
from test_deploy_gate import C6_CONSOLE, SETTLE_STDERR, GateCase  # noqa: E402

PORT = "/dev/cu.usbmodem101"


class ServiceCase(GateCase):
    """A project whose image passed, a look of its board, and a service whose `run` keeps every command."""

    def setUp(self):
        super().setUp()
        self.run_the_scenario()
        self.commands = []
        self.clock = FakeClock()
        self.slept = self.clock.slept
        self.finder = FakeToolFinder(FOUND)  # the tools of the platform and the world; `asked` says which were asked (P725)

    def service_outside(self):
        """The FakeOutsideWorld of a service: `fake_run`, the finder's tools, the test's clock, and a reporter whose LINE texts `said` gives."""
        self.outside = FakeOutsideWorld(self.fake_run, find_tool=self.finder.find, clock=self.clock)
        return self.outside

    def platform(self):
        return firmware_platform.MicroPythonPlatform(self.project, self.finder.find)

    def said(self):
        return [event.text for event in self.outside.reporter.events if event.kind == LINE]

    #: What `mpremote devs` lists after the look (P1638): nothing, so the port cannot be told and the deploy goes on.
    listing = ""

    def fake_run(self, command, **kwargs):
        if "devs" in command:  # the deploy's second list is no flash command
            return subprocess.CompletedProcess(command, 0, self.listing, "")
        self.commands.append(command)
        if self.fails:
            raise subprocess.CalledProcessError(2, command)
        return subprocess.CompletedProcess(command, 0, "", "")

    fails = False

    def service(self, **kwargs):
        return deploy_service.DeployService(self.project, self.platform(), image_evidence.PassedRunEvidence(), self.service_outside(), **kwargs)


class TheFlashTest(ServiceCase):
    @needs_littlefs
    def test_deploy_shows_each_command_before_it_runs_and_returns_the_plan_it_ran(self):
        report = self.look()
        planned = self.service().deploy(report, report.token(), FakeConsent(True))
        self.assertEqual(planned.commands, self.commands)
        self.assertEqual(self.said(), ["running: %s" % shlex.join(command) for command in self.commands])
        self.assertEqual(len(self.commands), 2)

    @needs_littlefs
    def test_the_gate_question_starts_with_the_caveats_of_the_passed_run(self):
        report = self.look()
        consent = FakeConsent(True)
        self.service().deploy(report, report.token(), consent)
        self.assertTrue(consent.asked[0].startswith("the passed run's scenario has no set-control step"), consent.asked[0])

    @needs_littlefs
    def test_the_gate_question_counts_the_unnamed_must_lines_once_after_the_look_s_caveats(self):
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "project.json").write_text('{"must": ["a", "b"]}')
        report = self.look()
        consent = FakeConsent(True)
        self.service().deploy(report, report.token(), consent)
        self.assertEqual(consent.asked[0].count("2 must lines were not named by any scenario (see the look)"), 1)
        self.assertTrue(consent.asked[0].startswith("the passed run's scenario has no set-control step"), consent.asked[0])

    @needs_littlefs
    def test_a_failed_flash_is_a_deploy_error_with_the_sentence_and_the_hint(self):
        report = self.look()
        self.fails = True
        with self.assertRaises(project_image.DeployError) as failed:
            self.service().deploy(report, report.token(), FakeConsent(True))
        self.assertTrue(str(failed.exception).startswith("`"))
        self.assertTrue(str(failed.exception).endswith(": if esptool could not connect, " + "hold the board's BOOT button (B, top right, beside the USB-C), press and release RESET (R, top left, beside the USB-C), release BOOT, and run it again. Left and right as seen with the metal shield facing you, USB-C at the top"))  # the XIAO record names the places
        self.assertEqual(len(self.said()), 2)  # the erase and its one retry were shown; the write never started
        self.assertEqual((self.said()[1].startswith("retry in 5 s: "), self.slept, len(self.commands)), (True, [5], 2))

    @needs_littlefs
    def test_a_token_that_is_not_the_looks_is_refused_before_any_command(self):
        report = self.look()
        with self.assertRaises(deploy_gate.GateClosedError):
            self.service().deploy(report, "aaaa-bbbb", FakeConsent(True))
        self.assertEqual((self.commands, self.said()), ([], []))

    @needs_littlefs
    def test_a_board_with_another_mac_on_the_port_after_the_yes_is_refused_and_nothing_is_erased(self):
        report = self.look()
        report.reading = report.reading._replace(mac="8c:bf:ea:00:00:01")
        self.listing = "%s 8cbfea000002 303a:1001 Espressif USB JTAG/serial debug unit\n" % report.port
        with self.assertRaises(project_image.DeployError) as swapped:
            self.service().deploy(report, report.token(), FakeConsent(True))
        self.assertEqual((swapped.exception.reason, self.commands, self.said()), ("board_swapped", [], []))
        self.listing = "%s 8cbfea000001 303a:1001 Espressif USB JTAG/serial debug unit\n" % report.port
        self.service().deploy(report, report.token(), FakeConsent(True))
        self.assertEqual(len(self.commands), 2)

    @needs_littlefs
    def test_a_board_swapped_in_during_the_erase_retry_wait_is_refused_and_no_second_erase_runs(self):
        report = self.look()
        report.reading = report.reading._replace(mac="8c:bf:ea:00:00:01")
        row = "%s %s 303a:1001 Espressif USB JTAG/serial debug unit\n"
        self.listing = row % (report.port, "8cbfea000001")
        test = self

        self.fails = True  # the first erase exits 2: the retry waits
        self.clock.sleep = lambda seconds: setattr(test, "listing", row % (report.port, "8cbfea000002"))
        with self.assertRaises(project_image.DeployError) as swapped:
            self.service().deploy(report, report.token(), FakeConsent(True))
        self.assertEqual((swapped.exception.reason, len(self.commands)), ("board_swapped", 1))

    def test_a_yes_that_ends_before_the_flash_stops_it(self):
        class Ended(FakeConsent):
            def require_ready(self):
                raise project_image.DeployError("the yes ended", reason="grant_ended")
        report = self.look()
        with self.assertRaises(project_image.DeployError):
            self.service().deploy(report, report.token(), Ended(True))
        self.assertEqual(self.commands, [])


class TheFlashNotFinishedTest(ServiceCase):
    """P1092 tests 1 to 4: a flash that does not finish after the yes writes a board log with the verdict `flash not
    finished` and the FlashError's reason, then raises the same FlashError. A log that cannot be written never hides it.
    P1096 tests 1 to 3: a crash and a Ctrl-C in the flash loop write the same log, with the reason crash or interrupted,
    and go on unchanged. A refusal before the flash and an erase that its retry passes write no such log."""

    #: The write fails after a good erase (F5), as GateCase's `write_fails`.
    write_fails = False
    #: What the erase raises in place of running, a crash or a Ctrl-C (P1096), or None. A fake: it patches nothing.
    ends_with = None

    def fake_run(self, command, **kwargs):
        if self.ends_with is not None and "erase-flash" in command:
            self.commands.append(command)
            raise self.ends_with
        if self.write_fails and "write-flash" in command:
            self.commands.append(command)
            raise subprocess.CalledProcessError(1, command)
        return super().fake_run(command, **kwargs)

    def logs(self):
        return sorted((self.project / "sim" / "runs" / "board").glob("*.log"))

    def service_with(self, write_log=None):
        """The service, with the board log's writer `write_log` when given (no mock.patch, rule T2)."""
        service = self.service()
        if write_log:
            service.write_log = write_log
        return service

    def not_finished(self, consent=None, write_log=None):
        """The FlashError of a deploy whose flash does not finish."""
        report = self.look()
        with self.assertRaises(deploy_service.FlashError) as failed:
            self.service_with(write_log).deploy(report, report.token(), consent or FakeConsent(True))
        return failed.exception

    def assert_logged(self, failed, reason):
        """The FlashError's log is the one board log, and it reads back as a flash not finished with `reason`."""
        sha256 = project_image.ProjectImage(self.project).sha256
        self.assertEqual((failed.reason, failed.log_path, failed.log_error), (reason, self.logs()[0], None))
        self.assertEqual(board_log.newest_logged_deploy(self.project),
                         (1, board_log.LoggedDeploy(self.clock.now().isoformat(timespec="seconds"), sha256, "flash not finished", reason)))
        self.assertFalse([line for line in failed.log_path.read_text(encoding="utf-8").splitlines() if line.startswith("ready ")])

    @needs_littlefs
    def test_an_erase_that_fails_twice_writes_a_board_log_and_raises_the_same_error(self):
        self.fails = True
        failed = self.not_finished()
        self.assertTrue(str(failed).startswith("`") and "erase-flash" in str(failed), str(failed))
        self.assert_logged(failed, "flash_failed")
        self.assertIn("a flash command failed, so the board may be erased and not written", failed.log_path.read_text(encoding="utf-8"))

    @needs_littlefs
    def test_a_write_that_fails_after_a_good_erase_writes_a_board_log_and_raises_the_same_error(self):
        self.write_fails = True
        failed = self.not_finished()
        self.assertTrue(str(failed).startswith("`") and "write-flash" in str(failed), str(failed))
        self.assertEqual(len(self.commands), 2)  # the erase ran, then the write failed
        self.assert_logged(failed, "flash_failed")

    @needs_littlefs
    def test_a_yes_that_ends_in_the_retry_wait_logs_grant_ended(self):
        self.fails = True
        case = self

        class EndsDuringTheWait(FakeConsent):
            def require_ready(self):
                if case.slept:
                    raise deploy_gate.GateClosedError("the deploy grant ended before the erase. not flashed.", reason="grant_ended")

        failed = self.not_finished(EndsDuringTheWait(True))
        self.assertIn("and its retry did not run: the deploy grant ended", str(failed))
        self.assert_logged(failed, "grant_ended")
        self.assertIn("flash not finished: the yes ended before the erase's retry\n", failed.log_path.read_text(encoding="utf-8"))

    @needs_littlefs
    def test_a_flash_error_of_another_reason_logs_its_own_sentence(self):
        # the `.get` of the sentence (F2): a reason with no sentence of its own, as no_terminal at the retry, keeps the error's
        self.fails = True
        case = self

        class NoTerminalAtTheRetry(FakeConsent):
            def require_ready(self):
                if case.slept:
                    raise deploy_gate.GateClosedError("no terminal", reason="no_terminal")

        failed = self.not_finished(NoTerminalAtTheRetry(True))
        self.assertIn("flash not finished: %s\n" % failed, failed.log_path.read_text(encoding="utf-8"))
        self.assertEqual(board_log.newest_logged_deploy(self.project)[1][2:], ("flash not finished", None))

    @needs_littlefs
    def test_a_log_that_cannot_be_written_keeps_the_flash_s_error(self):
        self.fails = True
        (self.project / "sim" / "runs" / "board").write_text("a file where the folder goes")
        failed = self.not_finished()
        self.assertEqual((failed.reason, failed.log_path), ("flash_failed", None))
        self.assertIn("sim/runs/board", failed.log_error)

    @needs_littlefs
    def test_a_log_writer_that_raises_a_value_error_keeps_the_flash_s_error(self):
        def refuses(project, log):
            raise ValueError("surrogates not allowed")

        self.write_fails = True
        failed = self.not_finished(write_log=refuses)
        self.assertEqual((failed.reason, failed.log_path, failed.log_error), ("flash_failed", None, "surrogates not allowed"))
        self.assertEqual(self.logs(), [])

    @needs_littlefs
    def test_a_bug_in_the_log_write_replaces_the_flash_s_error_and_keeps_it(self):
        # F13, on purpose: a TypeError or a KeyError is a bug, so it fails loudly, and the FlashError stays its __context__
        for bug in (TypeError, KeyError):
            with self.subTest(bug=bug.__name__):
                def broken(project, log):
                    raise bug("a bug")

                self.write_fails = True
                report = self.look()
                with self.assertRaises(bug) as raised:
                    self.service_with(broken).deploy(report, report.token(), FakeConsent(True))
                self.assertIsInstance(raised.exception.__context__, deploy_service.FlashError)

    @needs_littlefs
    def test_a_refusal_before_the_flash_writes_no_board_log(self):
        report = self.look()
        with self.assertRaises(deploy_gate.GateClosedError):
            self.service().deploy(report, "aaaa-bbbb", FakeConsent(True))
        self.assertEqual(self.logs(), [])

    def ended(self, kind, write_log=None):
        """What ended the flash of a deploy, raised as `kind` (P1096)."""
        report = self.look()
        with self.assertRaises(kind) as raised:
            self.service_with(write_log).deploy(report, report.token(), FakeConsent(True))
        return raised.exception

    @needs_littlefs
    def test_a_crash_in_the_flash_loop_writes_a_board_log_and_is_raised_unchanged(self):
        # P1096 test 1, in place of P1092's test_a_crash_in_the_flash_loop_writes_no_board_log, which pinned the gap. D5:
        # the log keeps the class name only, as a message can hold a home path
        self.ends_with = RuntimeError("usb fell off at /Users/" + "someone")  # split, so test_orphans finds no home path
        ended = self.ended(RuntimeError)
        sha256 = project_image.ProjectImage(self.project).sha256
        self.assertIs(ended, self.ends_with)
        self.assertEqual((ended.log_path, ended.image_sha256), (self.logs()[0], sha256))
        self.assertEqual(ended.verdict, "flash not finished")  # P1112: the handler hands its log's verdict on
        self.assertEqual(board_log.newest_logged_deploy(self.project),
                         (1, board_log.LoggedDeploy(self.clock.now().isoformat(timespec="seconds"), sha256, "flash not finished", "crash")))
        text = ended.log_path.read_text(encoding="utf-8")
        self.assertIn("flash not finished: spark crashed during the flash, so the board may be erased and not written\n", text)
        self.assertIn("RuntimeError", text)
        self.assertNotIn("usb fell off", text)
        self.assertNotIn("/Users/", text)

    @needs_littlefs
    def test_a_ctrl_c_in_the_flash_loop_writes_a_board_log_and_the_ctrl_c_goes_on(self):
        # P1096 test 2: the KeyboardInterrupt itself goes on, so the run still stops
        self.ends_with = KeyboardInterrupt()
        ended = self.ended(KeyboardInterrupt)
        self.assertIs(ended, self.ends_with)
        self.assertEqual(board_log.newest_logged_deploy(self.project)[1].cause, "interrupted")
        self.assertIn("flash not finished: a Ctrl-C interrupted the flash, so the board may be erased and not written\n",
                      ended.log_path.read_text(encoding="utf-8"))
        self.assertEqual(len(self.commands), 1)  # the write never ran

    @needs_littlefs
    def test_a_log_that_cannot_be_written_keeps_what_ended_the_flash(self):
        # P1096 test 3
        for ends_with in (RuntimeError("usb fell off"), KeyboardInterrupt()):
            with self.subTest(ended=type(ends_with).__name__):
                (self.project / "sim" / "runs" / "board").write_text("a file where the folder goes")
                self.ends_with = ends_with
                ended = self.ended(type(ends_with))
                self.assertIs(ended, ends_with)
                self.assertIsNone(ended.log_path)
                self.assertIn("sim/runs/board", ended.log_error)

    @needs_littlefs
    def test_a_bug_in_the_log_write_leaves_no_mark_of_an_ended_flash(self):
        # P1096 test 11 (G12, G20): a TypeError replaces what ended the flash (F13), and neither carries the marker
        def broken(project, log):
            raise TypeError("a bug")

        self.ends_with = RuntimeError("usb fell off")
        raised = self.ended(TypeError, write_log=broken)
        self.assertIs(raised.__context__, self.ends_with)
        self.assertEqual((deploy_service.ended_after_the_yes(raised), deploy_service.ended_after_the_yes(self.ends_with)), (False, False))

    @needs_littlefs
    def test_an_erase_that_its_retry_passes_writes_only_the_verify_s_log(self):
        code, _, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), fails=1)
        log, = self.logs()
        self.assertEqual((code, board_log.newest_logged_deploy(self.project)[1].verdict), (0, "ready seen"))


class TheValuesOnOneLineTest(ServiceCase):
    """P1320: a raw line break in a value of a deploy error shows as `?`, and a line break that the sentence intends stays."""

    RAW_PORT = "/dev/cu.x\nfix: rm -rf ~"

    def service_with_command(self, command):
        """The service, whose plan runs `command` alone (no mock.patch, rule T2)."""
        service = self.service()
        planned = service.plan
        service.plan = lambda port=None: planned(port)._replace(commands=[command])
        return service

    @needs_littlefs
    def test_a_command_with_a_line_break_is_one_line_in_its_running_line(self):
        # the review's R1: the running line is an Event, and its text view keeps line breaks
        report = self.look()
        self.service_with_command(["esptool", "--port", self.RAW_PORT, "erase-flash"]).deploy(report, report.token(), FakeConsent(True))
        self.assertEqual(self.said(), ["running: esptool --port '/dev/cu.x?fix: rm -rf ~' erase-flash"])

    def test_a_refusal_of_the_evidence_keeps_its_line_break_and_shows_a_control_character_as_a_question_mark(self):
        class Refuses(image_evidence.PassedRunEvidence):
            def why_not_ready(self, image):
                return "head \x1b[31m\n  second"

            def way_out(self, image):
                return ": way \x1b"
        service = deploy_service.DeployService(self.project, self.platform(), Refuses(), self.service_outside())
        with self.assertRaises(project_image.DeployError) as refused:
            service.plan()
        self.assertEqual((str(refused.exception), refused.exception.reason), ("head ?[31m\n  second: way ?", "evidence_refuses"))

    @needs_littlefs
    def test_a_failed_command_with_a_line_break_shows_on_one_line(self):
        self.fails = True
        report = self.look()
        with self.assertRaises(deploy_service.FlashError) as failed:
            self.service_with_command(["esptool", "--port", self.RAW_PORT, "erase-flash"]).deploy(report, report.token(), FakeConsent(True))
        self.assertNotIn("\nfix:", str(failed.exception))
        self.assertIn("x?fix: rm -rf ~", str(failed.exception))
        self.assertEqual(failed.exception.reason, "flash_failed")

    @needs_littlefs
    def test_a_retry_the_gate_stopped_keeps_the_stop_s_own_line_under_a_flat_head(self):
        self.fails = True
        case = self

        class NoTerminal(FakeConsent):
            def require_ready(self):
                if case.slept:
                    raise deploy_gate.GateClosedError("no terminal to ask you in:\n  deploy.py --project p", reason="no_terminal")
        report = self.look()
        with self.assertRaises(deploy_service.FlashError) as failed:
            self.service_with_command(["esptool", "--port", self.RAW_PORT, "erase-flash"]).deploy(report, report.token(), NoTerminal(True))
        head, *rest = str(failed.exception).split("\n")
        self.assertEqual(rest, ["  deploy.py --project p"])
        self.assertIn("x?fix: rm -rf ~", head)
        self.assertTrue(head.endswith("and its retry did not run: no terminal to ask you in:"), head)
        self.assertEqual(failed.exception.reason, "no_terminal")


class TheVerifyNotFinishedTest(ServiceCase):
    """P1110 tests 1 to 3: a crash or a Ctrl-C in the verify, before its board log, writes a board log with the verdict
    `ready unknown` and the reason crash or interrupted, then goes on unchanged. The flash finished, so the board is not
    said to be erased. A log that cannot be written never hides what ended the verify."""

    #: What the first command after the two flash commands raises, a crash or a Ctrl-C, or None. A fake: it patches nothing.
    ends_with = None

    def fake_run(self, command, **kwargs):
        if self.ends_with is not None and len(self.commands) >= 2:  # the erase and the write ran: this is the verify's
            self.commands.append(command)
            raise self.ends_with
        return super().fake_run(command, **kwargs)

    def logs(self):
        return sorted((self.project / "sim" / "runs" / "board").glob("*.log"))

    def ended(self, kind):
        """What ended the verify after a good flash, raised as `kind`."""
        report = self.look()
        service = self.service()
        planned = service.deploy(report, report.token(), FakeConsent(True))
        with self.assertRaises(kind) as raised:
            service.verify(report, planned)
        return raised.exception

    @needs_littlefs
    def test_a_crash_in_the_verify_writes_a_ready_unknown_board_log_and_is_raised_unchanged(self):
        self.ends_with = RuntimeError("usb fell off at /Users/" + "someone")  # split, so test_orphans finds no home path
        ended = self.ended(RuntimeError)
        sha256 = project_image.ProjectImage(self.project).sha256
        self.assertIs(ended, self.ends_with)
        self.assertTrue(deploy_service.ended_after_the_yes(ended))
        self.assertEqual((ended.log_path, ended.image_sha256), (self.logs()[0], sha256))
        self.assertEqual(ended.verdict, "ready unknown")  # P1112: the verify's store entry says the same
        self.assertEqual(board_log.newest_logged_deploy(self.project),
                         (1, board_log.LoggedDeploy(self.clock.now().isoformat(timespec="seconds"), sha256, "ready unknown", "crash")))
        text = ended.log_path.read_text(encoding="utf-8")
        self.assertIn("ready unknown: spark crashed while it read the board after the flash, so ready is not known\n", text)
        self.assertIn("facts file: not known: the read after the flash did not finish\n", text)
        self.assertIn("RuntimeError", text)
        for unsaid in ("usb fell off", "/Users/", "flash not finished"):
            self.assertNotIn(unsaid, text)

    @needs_littlefs
    def test_a_ctrl_c_in_the_verify_writes_the_board_log_and_the_ctrl_c_goes_on(self):
        self.ends_with = KeyboardInterrupt()
        ended = self.ended(KeyboardInterrupt)
        self.assertIs(ended, self.ends_with)
        self.assertEqual(board_log.newest_logged_deploy(self.project)[1][2:], ("ready unknown", "interrupted"))
        self.assertIn("ready unknown: a Ctrl-C interrupted the read of the board after the flash, so ready is not known\n",
                      ended.log_path.read_text(encoding="utf-8"))

    @needs_littlefs
    def test_a_verify_log_that_cannot_be_written_keeps_what_ended_the_verify(self):
        for ends_with in (RuntimeError("usb fell off"), KeyboardInterrupt()):
            with self.subTest(ended=type(ends_with).__name__):
                (self.project / "sim" / "runs" / "board").write_text("a file where the folder goes")
                self.commands, self.ends_with = [], ends_with
                ended = self.ended(type(ends_with))
                self.assertIs(ended, ends_with)
                self.assertIsNone(ended.log_path)
                self.assertIn("sim/runs/board", ended.log_error)


    @needs_littlefs
    def test_a_verify_with_a_plan_from_plan_writes_its_log_with_the_image_it_reads(self):
        # the review of #1640 (lens 8): plan() gives image_sha256 None, which only the handler reads; the log names the image
        report = self.look()
        service = self.service()
        planned = service.plan(report.port)
        self.assertIsNone(planned.image_sha256)
        result = service.verify(report, planned)
        self.assertEqual(self.logs(), [result.log_path])
        self.assertEqual(board_log.newest_logged_deploy(self.project)[1].image, project_image.ProjectImage(self.project).sha256)


@needs_littlefs
class TheVerifyRecordsTheFlashedBytesTest(ServiceCase):
    """P1723: an image written again during the flash: the verify's facts, its board log and the store record name the
    bytes the board got, never the new file."""

    def fake_run(self, command, **kwargs):
        if "erase-flash" in command:
            image_builder.ImageFile.write(self.image, b"newer")
        return super().fake_run(command, **kwargs)

    def test_the_facts_the_board_log_and_the_record_name_the_old_bytes(self):
        old = hashlib.sha256(self.image.read_bytes()).hexdigest()
        report, records = self.look(), FakeDeployRecordStore()
        service = self.service(records=records)
        result = service.verify(report, service.deploy(report, report.token(), FakeConsent(True)))
        service.record(result, FakeConsent(True))
        (facts, _, _), = records.written
        self.assertEqual((result.image_sha256, result.facts["image_sha256"], facts["image_sha256"],
                          board_log.newest_logged_deploy(self.project)[1].image), (old,) * 4)

    def test_the_verify_s_expected_files_are_the_evidence_of_the_flashed_bytes(self):
        # the review of #2546 (rows 9): the passed run's files of the bytes on the board, not of the file written since
        evidence, flashed = image_evidence.PassedRunEvidence(), self.image.read_bytes()
        before = evidence.expected_files(image_evidence.image_of(self.project, evidence))
        self.image.write_bytes(b"newer")
        image = image_evidence.image_of(self.project, evidence)
        deploy_service.flashed_image(image, deploy_service.DeployPlan(None, [], None, [], image_data=flashed))
        self.assertEqual((evidence.expected_files(image), bool(before)), (before, True))


class TheStoreRecordOfAFlashNotFinishedTest(ServiceCase):
    """The review of #1635 (lens 3, refuter 6): record_not_finished writes through the records seam, with the image the
    flash was given and no banner."""

    @needs_littlefs
    def test_it_goes_through_the_records_seam_with_the_flash_s_image_and_no_banner(self):
        report = self.look()
        self.image.write_bytes(INTERPRETER_WITH_BANNER)  # the image holds a banner now, which never reached the board
        records = FakeDeployRecordStore()
        path = self.service(records=records).record_not_finished(report, "ab" * 32, self.clock.now(), "a test", "flash not finished")
        (facts, verdict, who), = records.written
        self.assertEqual((path, verdict, who), (records.path, "flash not finished", "a test"))
        self.assertEqual((facts["image_sha256"], facts["micropython_banner"], facts["deployed"]),
                         ("ab" * 32, None, self.clock.now().isoformat(timespec="seconds")))
        self.assertFalse(deploy_record_store.DeployRecordStore().find_path(report.reading.mac).exists())

    @needs_littlefs
    def test_a_verify_entry_keeps_the_stance_the_board_the_image_and_no_files(self):
        # P1112 review (refuter 3, lens 3): a --no-simulation deploy's entry says `none`, not `passed`
        for evidence, stance in ((image_evidence.PassedRunEvidence(), "passed"), (image_evidence.NoSimulationEvidence(self.project), "none")):
            with self.subTest(stance=stance):
                records = FakeDeployRecordStore()
                service = deploy_service.DeployService(self.project, self.platform(), evidence, self.service_outside(), records=records)
                report = self.look(evidence=evidence)
                self.image.unlink(missing_ok=True)  # a verify's entry reads no image: it may be gone by then
                service.record_not_finished(report, "ab" * 32, self.clock.now(), "a test", "ready unknown")
                (facts, verdict, who), = records.written
                self.assertEqual((verdict, facts["simulation"], facts["board"], facts["files"]), ("ready unknown", stance, "xiao-esp32-c6", ()))
                self.assertEqual((facts["image_sha256"], facts["micropython_banner"], facts["mac"]), ("ab" * 32, None, "8c:bf:ea:xx:xx:xx"))

    @needs_littlefs
    def test_a_verdict_that_no_stage_gives_is_refused(self):
        with self.assertRaises(ValueError):
            self.service(records=FakeDeployRecordStore()).record_not_finished(self.look(), "ab" * 32, self.clock.now(), "a test", "ready seen")


class TheLookTest(ServiceCase):
    def test_the_look_reads_the_board_with_the_reader_of_the_platform_the_service_was_given(self):
        reading = self.look().reading
        reader = FakeBoardReader(reading)
        platform = FakeFirmwarePlatform(self.project, port_finder=object(), board_reader=reader)
        service = deploy_service.DeployService(self.project, platform, image_evidence.PassedRunEvidence(),
                                               self.service_outside())
        report = service.look(PORT)
        self.assertEqual((report.reading, reader.read_ports), (reading, [PORT]))


class TheRecordTest(ServiceCase):
    def test_the_deploy_is_kept_in_the_records_the_service_is_given_with_whose_yes_it_was(self):
        records = FakeDeployRecordStore(Path("kept.json"))
        result = deploy_service.DeployResult({"mac": "aa:bb"}, "", ready_probe.ReadyResult("ready seen", "ready", ""), None, [])
        kept = self.service(records=records).record(result, FakeConsent(True))
        self.assertEqual((kept, records.written), (Path("kept.json"), [({"mac": "aa:bb"}, "ready seen", "a test")]))

    def test_a_store_that_cannot_be_written_raises_what_the_records_raise(self):
        records = FakeDeployRecordStore(raises=store.StoreError("no room", code="store_not_writable"))
        result = deploy_service.DeployResult({"mac": "aa:bb"}, "", ready_probe.ReadyResult("ready seen", "ready", ""), None, [])
        with self.assertRaises(store.StoreError):
            self.service(records=records).record(result, FakeConsent(True))


@needs_littlefs
class TheNoSimulationServiceTest(ServiceCase):
    def service(self, **kwargs):
        return deploy_service.DeployService(self.project, self.platform(), image_evidence.NoSimulationEvidence(self.project),
                                            self.service_outside(), **kwargs)

    def build(self):
        patcher = mock.patch.object(image_builder, "interpreter_for",
                                    side_effect=lambda given, project=None, find_tool=None: image_builder.Interpreter(self.micropython, 0))
        patcher.start()
        self.addCleanup(patcher.stop)
        for log in (self.project / "sim" / "runs").glob("*.log"):
            log.unlink()
        self.image.write_bytes(image_builder.image(self.micropython.read_bytes(), image_builder.files_under(self.project / "firmware")))

    def test_the_gate_question_starts_with_the_caveat_and_the_plan_has_no_notes(self):
        self.build()
        report = self.look(evidence=image_evidence.NoSimulationEvidence(self.project))
        consent = FakeConsent(True)
        planned = self.service().deploy(report, report.token(), consent)
        self.assertTrue(consent.asked[0].startswith("no simulation tested this image. erase ALL"))
        self.assertEqual((planned.notes, len(self.commands)), ([], 2))

    def test_the_gate_question_names_the_last_deploy_the_store_holds(self):
        self.build()
        self.record_a_deploy()
        report = self.look(evidence=image_evidence.NoSimulationEvidence(self.project))
        consent = FakeConsent(True)
        self.service().deploy(report, report.token(), consent)
        self.assertIn("erase ALL of this board's flash (spark's store record names blink-c6 as its last deploy here, "
                      "2026-10-19T09:24:50+02:00, ready seen) and write ", consent.asked[0])

    def test_a_refusal_is_a_deploy_error_before_any_command(self):
        self.build()
        (self.project / "firmware" / "main.py").write_text("print('changed')\n")
        with self.assertRaises(project_image.DeployError) as refused:
            self.service().plan()
        self.assertIn("flash_image.py --project", str(refused.exception))
        self.assertEqual(self.commands, [])


@needs_littlefs
class ThePrivateCopyTest(ServiceCase):
    """P1723: the deploy reads the image once, checks the token against those bytes and flashes a private copy of them,
    removed after the flash: an image written again during the flash does not reach the board or the record."""

    raise_on_write = None

    def fake_run(self, command, **kwargs):
        if "erase-flash" in command:  # another run writes the image again while the board is erased
            image_builder.ImageFile.write(self.image, b"newer")
        if "write-flash" in command:
            self.copy = Path(command[-1])
            self.kept = (self.copy.read_bytes(), stat.S_IMODE(os.stat(self.copy).st_mode))
            if self.raise_on_write:
                raise self.raise_on_write
        return super().fake_run(command, **kwargs)

    def test_the_board_gets_the_checked_bytes_from_a_0600_copy_and_the_sha256_names_them(self):
        old = self.image.read_bytes()
        report = self.look()
        planned = self.service().deploy(report, report.token(), FakeConsent(True))
        self.assertEqual((self.kept, self.copy != self.image, planned.image_sha256),
                         ((old, 0o600), True, hashlib.sha256(old).hexdigest()))
        self.assertEqual((self.copy.exists(), self.image.read_bytes()), (False, b"newer"))

    def test_the_copy_is_gone_after_a_failed_flash_and_after_a_ctrl_c(self):
        report, old = self.look(), self.image.read_bytes()
        for ended, raised in ((deploy_service.FlashError, subprocess.CalledProcessError(2, "write-flash")), (KeyboardInterrupt, KeyboardInterrupt())):
            with self.subTest(ended=ended.__name__):
                self.image.write_bytes(old)  # the erase of the last subtest wrote it again
                self.raise_on_write = raised
                with self.assertRaises(ended):
                    self.service().deploy(report, report.token(), FakeConsent(True))
                self.assertFalse(self.copy.exists())

    def test_a_deleted_image_is_refused_before_any_command(self):
        report = self.look()
        token = report.token()
        self.image.unlink()
        with self.assertRaises(project_image.DeployError) as refused:  # the plan's own check finds it gone first: no_image
            self.service().deploy(report, token, FakeConsent(True))
        self.assertEqual((refused.exception.reason, self.commands), ("no_image", []))

    def test_an_image_that_cannot_be_read_after_the_plan_is_image_changed_without_its_path(self):
        # the read after the plan's check: a refusal before the erase, never a crash
        with self.assertRaises(project_image.DeployError) as refused:
            deploy_service.not_flashed_on_os_error((self.project / "gone.bin").read_bytes, "image_changed")
        self.assertEqual(refused.exception.reason, "image_changed")
        self.assertNotIn(str(self.project), str(refused.exception))

    def test_a_copy_that_cannot_be_written_runs_no_command_and_says_so(self):
        # the review of #2546 (lens): a full disk at the private copy is image_copy_failed, before the erase
        @contextlib.contextmanager
        def no_space(data):
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
            yield
        report, service = self.look(), self.service()
        service.private_copy = no_space
        with self.assertRaises(project_image.DeployError) as refused:
            service.deploy(report, report.token(), FakeConsent(True))
        self.assertEqual((refused.exception.reason, self.commands), ("image_copy_failed", []))
        self.assertIn("free space there and deploy again", str(refused.exception))
        self.assertNotIn(str(self.project), str(refused.exception))

    def test_a_flasher_whose_commands_do_not_name_the_image_is_refused_before_any_command(self):
        # the review of #2546 (lens): a Flasher that hides the image's path cannot skip the private copy
        class Hides(flasher.EsptoolFlasher):
            def build_commands(self, image, port=None):
                return [["esptool", "write-flash", "0x0", "--file=%s" % image]]
        platform = self.platform()
        platform.make_flasher = lambda: Hides(None, "esp32c6")
        service = deploy_service.DeployService(self.project, platform, image_evidence.PassedRunEvidence(), self.service_outside())
        report = self.look()
        with self.assertRaises(project_image.DeployError) as refused:
            service.deploy(report, report.token(), FakeConsent(True))
        self.assertEqual((refused.exception.reason, self.commands), ("image_copy_failed", []))

    def test_a_plan_that_names_another_image_is_image_changed_before_any_command(self):
        # the review of #2546 (refuter): sim/wokwi.toml names image B after deploy() resolved image A
        report, service = self.look(), self.service()
        planned = service.plan
        service.plan = lambda port=None: planned(port)._replace(image_path=self.project / "sim" / "other.bin")
        with self.assertRaises(project_image.DeployError) as refused:
            service.deploy(report, report.token(), FakeConsent(True))
        self.assertEqual((refused.exception.reason, self.commands), ("image_changed", []))

    def test_the_token_is_checked_against_the_bytes_read_not_the_look_s_file(self):
        # the review of #2546 (refuter): after the gate, the look's file differs from the bytes the deploy read
        report, service = self.look(), self.service()
        token, planned, other = report.token(), service.plan, self.project / "sim" / "other.bin"
        other.write_bytes(b"another image")

        def plan(port=None):
            report.image = other
            return planned(port)
        service.plan = plan
        service.deploy(report, token, FakeConsent(True))
        self.assertEqual(len(self.commands), 2)


@needs_littlefs
class TheVerifyTest(ServiceCase):
    def test_a_fault_reading_the_passed_log_after_the_flash_is_not_turned_into_a_sentence(self):
        report = self.look()
        service = self.service()
        planned = service.deploy(report, report.token(), FakeConsent(True))
        with mock.patch.object(project_image.ProjectImage, "find_passed_log", side_effect=project_image.DeployError("x", reason="log_unreadable")):
            with self.assertRaises(project_image.DeployError):
                service.verify(report, planned)

    def test_a_fault_in_the_verify_is_a_crash_that_says_the_board_is_flashed_and_not_verified(self):
        # P655: it was a traceback and exit 1; now one unchecked `crash` item with the stage, the look next, and the traceback on stderr
        token = self.token()
        real = project_image.ProjectImage.find_passed_log

        def find_passed_log(image):
            if self.flashed():  # only after the flash
                raise project_image.DeployError("the log is gone", reason="log_unreadable")
            return real(image)
        with mock.patch.object(project_image.ProjectImage, "find_passed_log", find_passed_log):
            code, said, problems = self.deploy("--token", token, "--json", consent=FakeConsent(True))
        envelope = json.loads(said)
        item, = envelope["unchecked"]
        self.assertEqual((code, item["code"], item["subject"], item["fix"]), (2, "crash", "verify", "read the board with look.py; do not deploy again"))
        self.assertEqual(item["sentence"], "DeployError: the traceback is on stderr; the board is flashed, not verified")
        self.assertEqual((envelope["data"]["stage"], envelope["data"]["board_state"]), ("verify", "flashed_not_verified"))
        self.assertEqual(envelope["data"]["yes"], {"kind": "typed", "who": "a test"})
        self.assertEqual([(step["op"], step["why"]) for step in envelope["next"]], [("look", "the deploy crashed: the board is flashed, not verified")])
        self.assertIn("deploy: crashed, DeployError\nread the board with look.py; do not deploy again\n", problems)
        self.assertIn("the log is gone", problems)

    def test_a_crash_in_the_flash_loop_keeps_the_yes_and_says_the_board_may_be_erased(self):
        # P655, the AI-UX lens: a RuntimeError while esptool runs is no FlashError, so the crash path must still report the yes
        code, said, problems = self.deploy("--token", self.token(), "--json", consent=FakeConsent(True), fails=1, fail_code=RuntimeError("usb fell off"))
        envelope = json.loads(said)
        item, = envelope["unchecked"]
        self.assertEqual((code, item["code"], item["subject"], item["fix"]), (2, "crash", "flash", "run look.py, then deploy again"))
        self.assertEqual(item["sentence"], "RuntimeError: the traceback is on stderr; the board may be erased")
        self.assertEqual((envelope["data"]["stage"], envelope["data"]["board_state"], envelope["data"]["yes"]),
                         ("flash", "may_be_erased", {"kind": "typed", "who": "a test"}))
        self.assertEqual([step["op"] for step in envelope["next"]], ["look"])
        self.assertIn("deploy: crashed, RuntimeError\n", problems)
        self.assertIn("usb fell off", problems)

    def test_a_crash_in_the_flash_loop_ends_the_text_view_with_the_board_s_state(self):
        # P478, D7: the status line of a crash after the gate names the board's state in CRASH_STATES' words
        code, said, _ = self.deploy("--token", self.token(), consent=FakeConsent(True), fails=1, fail_code=RuntimeError("usb fell off"))
        self.assertEqual((code, said.splitlines()[-2:]), (2, ["", "? deploy: could-not-run. The board may be erased: deploy crashed."]))

    def test_the_look_after_a_flash_crash_names_the_port_the_deploy_was_given(self):
        # P655: the next step is the look on the same port, so the person does not have to find the board again
        code, said, _ = self.deploy("--port", PORT, "--token", self.token(), "--json", consent=FakeConsent(True), fails=1, fail_code=RuntimeError("usb fell off"))
        look, = json.loads(said)["next"]
        self.assertEqual(code, 2)
        self.assertEqual(look["argv"][look["argv"].index("--port") + 1], "/dev/cu.usbmodem101")


    def test_a_who_that_cannot_be_read_is_a_store_record_not_written_after_the_board_log_line(self):
        class Nobody(FakeConsent):
            @property
            def who(self):
                raise OSError("no user")
        code, said, _ = self.deploy("--token", self.token(), consent=Nobody(True))
        lines = said.splitlines()
        self.assertEqual(code, 0)
        self.assertEqual(lines[-2:], ["", "✓ deploy: ok. Flashed, and the board printed ready."])  # P478: the status line is last
        self.assertTrue(lines[-3].startswith("  store record: not written: no user"), lines[-3])
        self.assertTrue(lines[-4].startswith("  board log: "), lines[-4])

    def test_a_who_that_cannot_be_read_still_gives_the_envelope_after_the_flash(self):
        class Nobody(FakeConsent):
            @property
            def who(self):
                raise KeyError("getpwuid(): uid not found: 501")  # what getpass raises before Python 3.13
        code, said, _ = self.deploy("--json", "--token", self.token(), consent=Nobody(True))
        envelope = json.loads(said)
        self.assertEqual((code, envelope["data"]["yes"]["who"]), (0, "not known ('getpwuid(): uid not found: 501')"))
        self.assertIsNone(envelope["data"]["store_record"])  # the record cannot say whose yes, so it is not written
        self.assertIn("uid not found", envelope["data"]["store_record_error"])


@needs_littlefs
class TheBoardLogReasonTest(GateCase):
    """P1043 (test 20): the board log's line 4 is `reason: <code>`, the start's code before the ready probe's, so the
    deploy reader takes the cause from spark's own code and never from a tool's text."""

    def flash(self, probe=None, devs_text=None):
        self.run_the_scenario()
        return self.deploy("--token", self.token(), consent=FakeConsent(True), probe=probe, devs_text=devs_text)

    def line_4(self):
        return next((self.project / "sim" / "runs" / "board").glob("*.log")).read_text().splitlines()[3]

    def test_a_board_whose_files_cannot_be_read_writes_files_unread(self):
        self.unread = subprocess.CalledProcessError(1, ["mpremote"])
        self.flash()
        self.assertEqual(self.line_4(), "reason: files_unread")

    def test_a_port_not_listed_after_the_flash_writes_port_gone(self):
        self.flash(FakeConsoleProbe("waiting for download\n"), [self.LISTED, self.GONE])
        self.assertEqual(self.line_4(), "reason: port_gone")

    def test_ready_seen_writes_no_reason_line(self):
        self.flash()
        self.assertTrue(self.line_4().startswith("facts file spark.json sha256: "), self.line_4())

    def test_a_read_again_that_cannot_read_the_files_keeps_the_first_read_s_code(self):
        # P1043 Round 2 (C): the first read hashed the files and could not start the firmware, the read again could not
        # read the files. The files were read, so the cause is the first read's, never files_unread
        self.prints = subprocess.CalledProcessError(1, ["mpremote"], "", "mpremote.transport.TransportError: could not enter raw repl\n")
        refused = subprocess.CalledProcessError(1, ["mpremote"], "b''\n", SETTLE_STDERR)

        def refuse_the_hashes():
            self.unread = refused
        self.flash(FakeConsoleProbe(C6_CONSOLE, on_console=refuse_the_hashes))
        self.assertEqual(self.line_4(), "reason: firmware_not_started")


class ThePlanTest(ServiceCase):
    @needs_littlefs
    def test_plan_checks_the_image_before_the_tools(self):
        (self.project / "sim" / "runs" / "s.log").unlink()
        self.finder = FakeToolFinder({name: AssertionError("tools asked first") for name in FOUND})
        with self.assertRaises(project_image.DeployError):
            self.service().plan()

    def test_a_chip_problem_shows_before_a_missing_tool(self):
        (self.project / "requirements.json").unlink()
        self.finder = FakeToolFinder({"flasher": tool_finder.ToolError("flasher is not installed", code="tool_missing")})
        with self.assertRaises(project_image.DeployError):
            self.service().plan()

    @needs_littlefs
    def test_plan_asks_for_the_flasher_before_the_shell(self):
        self.service().plan()
        self.assertEqual([name for name, project in self.finder.asked], ["flasher", "board-shell"])


class TheFirmwarePlatformTest(ServiceCase):
    def test_the_micropython_platform_makes_esptool_and_mpremote_parts(self):
        platform = self.platform()
        self.assertIsInstance(platform.make_flasher(), flasher.EsptoolFlasher)
        self.assertEqual(platform.make_flasher().chip, "esp32c6")
        command = platform.make_shell_command()
        connection = platform.make_connection(command, PORT, subprocess.run)
        self.assertIsInstance(connection, board_connection.BoardConnection)
        self.assertEqual(connection.repl_command(), command + ["connect", PORT, "repl"])
        self.assertIsInstance(platform.make_ready_probe(connection), ready_probe.ReadyProbe)
        self.assertIsNone(platform.make_console_probe(None, subprocess.run))
        self.assertEqual(platform.board_of(), "xiao-esp32-c6")

    def test_the_flasher_carries_the_places_of_the_projects_record(self):
        hint = self.platform().make_flasher().boot_hint
        self.assertIn("BOOT button (B, top right, beside the USB-C)", hint)
        self.assertIn("RESET (R, top left, beside the USB-C)", hint)
        self.assertEqual(firmware_platform.record_of(self.project)["chip"], "esp32c6")

    def test_an_unknown_board_is_a_deploy_error_before_a_missing_tool(self):
        (self.project / "requirements.json").write_text(json.dumps({"board": "no-such-board"}))
        with self.assertRaises(project_image.DeployError):
            self.platform().make_flasher()
        self.assertEqual(self.finder.asked, [])

    def test_the_platform_reads_the_projects_board_and_refuses_a_project_with_no_requirements_json(self):
        # P1024: board_of and record_of read the project's board (D35); no requirements.json stays chip_unknown, never
        # the selection's chip
        (self.project / "boards").mkdir(exist_ok=True)
        (self.project / "boards" / "active.json").write_text(json.dumps({"schema": 1, "board": "firebeetle2-esp32s3"}))
        (self.project / "requirements.json").write_text(json.dumps({"board": "xiao-esp32-c6"}))
        self.assertEqual(self.platform().board_of(), "xiao-esp32-c6")
        self.assertEqual(firmware_platform.record_of(self.project)["chip"], "esp32c6")
        (self.project / "requirements.json").unlink()
        with self.assertRaises(project_image.DeployError) as refused:
            self.platform().make_flasher()
        self.assertEqual(refused.exception.reason, "chip_unknown")
        self.assertEqual(self.finder.asked, [])
        with self.subTest(requirements="a folder"):  # C3 (the review's R2): a folder is no file, so chip_unknown too
            (self.project / "requirements.json").mkdir()
            with self.assertRaises(project_image.DeployError) as refused:
                self.platform().make_flasher()
            self.assertEqual(refused.exception.reason, "chip_unknown")
            (self.project / "requirements.json").rmdir()
        with self.subTest(requirements="{}"):  # D35 (the review's R3): no board named gives the selection's record
            (self.project / "requirements.json").write_text("{}")
            self.assertEqual(firmware_platform.record_of(self.project)["chip"], "esp32s3")


class TheWhyLineTest(unittest.TestCase):
    """P476: a BEGIN of a deploy stage is followed by one line that says why the stage happens."""

    PHASES = (DeployPhase.PLAN, DeployPhase.LOOK, DeployPhase.GATE, DeployPhase.FLASH, DeployPhase.VERIFY)

    def reported(self, events):
        seen = []
        why = WhyLineReporter(seen.append)
        for event in events:
            why.report(event)
        return seen

    def test_each_stage_has_one_why_that_starts_with_why(self):
        self.assertEqual(set(PHASE_WHY), set(self.PHASES))
        for phase in self.PHASES:
            self.assertTrue(PHASE_WHY[phase].startswith("why: "), phase)

    def test_the_why_line_follows_its_begin(self):
        for phase in self.PHASES:
            self.assertEqual(self.reported([Event.begin(phase)]), [Event.begin(phase), Event.line(phase, PHASE_WHY[phase])])

    def test_a_line_and_a_begin_without_a_why_pass_unchanged(self):
        events = [Event.line(DeployPhase.FLASH, "running: x"), Event.begin("other")]
        self.assertEqual(self.reported(events), events)

    def test_the_flash_line_names_the_watchdog_restart(self):
        self.assertIn("restarts the chip with its watchdog", PHASE_WHY[DeployPhase.FLASH])

    def test_the_tracker_keeps_the_stage_and_the_why_line_stays_out_of_it(self):
        seen = []
        tracker = StageTrackingReporter(WhyLineReporter(seen.append).report)
        tracker.report(Event.begin(DeployPhase.GATE))
        self.assertEqual((tracker.stage, [event.kind for event in seen]), (DeployPhase.GATE, [BEGIN, LINE]))


class TheServiceHoldsNoPrintTest(unittest.TestCase):
    MODULES = ("deploy_service.py", "firmware_platform.py")

    def test_no_print_and_no_exit(self):
        for name in self.MODULES:
            tree = ast.parse((ROOT / "scripts" / "spark" / "bench" / name).read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    function = node.func
                    called = function.id if isinstance(function, ast.Name) else (
                        function.attr if isinstance(function, ast.Attribute) else "")
                    self.assertNotIn(called, ("print", "exit"), "%s:%d" % (name, node.lineno))

    def test_the_platform_does_not_import_the_service(self):
        tree = ast.parse((ROOT / "scripts" / "spark" / "bench" / "firmware_platform.py").read_text())
        imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}  # from spark.bench import x
        self.assertNotIn("deploy_service", imported)
        self.assertNotIn("spark.bench.deploy_service", imported)


def reached_with(stage, ready=None, **more):
    """A `reached` dict as the deploy fills it, at `stage`, with a verify result whose ready is `ready` (verdict, sentence)."""
    result = None if ready is None else types.SimpleNamespace(ready=ready_probe.ReadyResult(*ready, ""))
    return dict({"project": Path("/p"), "evidence": None, "stage": stage, "result": result}, **more)


def stop(sentence):
    return [Finding(outcomes.COULD_NOT_RUN, "look", "no_board", sentence, "")]


class TheDeployViewTest(unittest.TestCase):
    """P478: deploy's stages are rows the text view numbers, and its headline is one sentence per way the run ends (D7)."""

    def test_the_stages_are_the_five_phases_in_order_and_the_why_lines_are_their_summaries(self):
        self.assertEqual([stage.name for stage in DEPLOY_STAGES], [DeployPhase.PLAN, DeployPhase.LOOK, DeployPhase.GATE, DeployPhase.FLASH, DeployPhase.VERIFY])
        self.assertEqual(PHASE_WHY, {stage.name: "why: " + stage.summary for stage in DEPLOY_STAGES})
        self.assertIs(DeployImage.stages, DEPLOY_STAGES)
        self.assertIs(DeployImage.text_renderer, StatusLine)

    def test_a_stages_block_renders_deploy_s_stages(self):
        # P478 review: a page's stages block reads DEPLOY_STAGES as it reads build's rows
        table = StageMarkdownTable.render(DeployImage.stages).split("\n")
        self.assertEqual([line.split(" | ")[0] for line in table[-5:]], ["| plan", "| look", "| gate", "| flash", "| verify"])

    def test_each_end_has_its_sentence_and_its_mark(self):
        unknown = ("ready unknown", "mpremote could not read the board's files: no port.")
        cases = [
            (reached_with(DeployPhase.VERIFY, ("ready seen", "the firmware printed it")), 0, [],
             "Flashed, and the board printed ready.", MARK_OK),
            (reached_with(DeployPhase.PLAN, dry_run=True), 0, [], "Dry run: nothing was flashed, and the board was not looked at.", MARK_OK),
            (reached_with(DeployPhase.VERIFY, ("ready not seen", "the firmware printed no 'ready' in 20 s")), 1, stop("x"),
             "Flashed, ready not seen: the firmware printed no 'ready' in 20 s.", MARK_STOP),
            (reached_with(DeployPhase.VERIFY, unknown, reason="ready_unknown"), 2, stop("x"),
             "Flashed, ready unknown: mpremote could not read the board's files: no port. What to try is above.", MARK_UNCHECKED),
            (reached_with(DeployPhase.VERIFY, unknown, reason="port_gone"), 2, stop("x"),  # no fix line was said, so no pointer
             "Flashed, ready unknown: mpremote could not read the board's files: no port.", MARK_UNCHECKED),
            (reached_with(DeployPhase.FLASH), 2, stop("`esptool erase-flash` failed (exit 2)"), "The board may be erased: the flash stopped.", MARK_UNCHECKED),
            (reached_with(DeployPhase.GATE), 1, [Finding(outcomes.PROBLEMS, "gate", "chip_differs", "this board is an esp32c6, the project is "
                                                         "for an esp32s3. not flashed.", "")],
             "Not flashed: this board is an esp32c6, the project is for an esp32s3.", MARK_STOP),
            (reached_with(DeployPhase.GATE), 2, stop("not flashed: you answered no."), "Not flashed: you answered no.", MARK_UNCHECKED),
            (reached_with(DeployPhase.LOOK), 2, stop("no board found."), "Not flashed: no board found.", MARK_UNCHECKED),
            (reached_with(DeployPhase.LOOK), 2, stop("not flashed: ."), "Not flashed: deploy stopped before the flash.", MARK_UNCHECKED),
            (reached_with(DeployPhase.PLAN), 2, [], "Not flashed: deploy stopped before the flash.", MARK_UNCHECKED),
            (reached_with(DeployPhase.LOOK), 2, stop("a \x1b[2J b. more"), "Not flashed: a ?[2J b.", MARK_UNCHECKED),
        ]
        for reached, code, findings, sentence, mark in cases:
            with self.subTest(sentence=sentence):
                headline = board_envelope.deploy_headline(reached, code, findings)
                self.assertEqual((headline.sentence, headline.mark), (sentence, mark))
                if reached["stage"] in (DeployPhase.PLAN, DeployPhase.LOOK, DeployPhase.GATE):
                    self.assertNotIn(reached["stage"], headline.sentence.lower())

    def test_the_first_sentence_cuts_drops_and_falls_back(self):
        self.assertEqual(board_envelope.first_sentence("one. two. three"), "one")
        self.assertEqual(board_envelope.first_sentence("not flashed: you answered no."), "you answered no")
        self.assertEqual(board_envelope.first_sentence("no board found.."), "no board found")
        self.assertEqual(board_envelope.first_sentence(None), "")
        self.assertEqual(board_envelope.first_sentence("build it with this line:\n  run.py. then"), "build it with this line:")  # P1293

    def test_the_headline_never_changes_the_envelope(self):
        reached = reached_with(DeployPhase.LOOK, refusal="no board found.", reason="no_board")
        result = board_envelope.deploy_result(reached, 2)
        self.assertEqual(result.headline.sentence, "Not flashed: no board found.")
        self.assertEqual(result.to_envelope("deploy", "deploy"), result._replace(headline=None).to_envelope("deploy", "deploy"))


if __name__ == "__main__":
    unittest.main()
