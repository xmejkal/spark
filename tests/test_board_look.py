"""P219 step 2 (#201): board_look.py reads a board on USB and compares it with its record, and changes nothing on it."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from suite_runs import needs_littlefs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.records import deploy_record_store  # noqa: E402
from fakes import FakeFirmwarePlatform, know_the_board, pin_time_zone  # noqa: E402
from spark.bench.firmware_platform import MicroPythonPlatform  # noqa: E402
from spark.bench import board_look  # noqa: E402
from spark.bench import known_board  # noqa: E402
from spark.firmware import project_image  # noqa: E402
from spark.firmware import sim_project  # noqa: E402
from platform_base.core import outcomes  # noqa: E402
from spark.bench import image_evidence  # noqa: E402
from spark.records import tool_finder  # noqa: E402
from test_deploy import FOUND, ProjectCase, found  # noqa: E402,F401  (test_deploy_gate, test_look and test_reach take `found` from here)
from fakes import FakeToolFinder  # noqa: E402
from micropython_fakes import fake_interpreter  # noqa: E402

#: The C6 and the mpremote lines are P228's bench outputs, trimmed. The S3, classic ESP32, KB and CH340 files are
#: written by hand, as tests/data/board_look/README.md says: no such board was on the bench.
DATA = Path(__file__).resolve().parent / "data" / "board_look"
C6_PORT = "/dev/cu.usbmodem101"
C6_MAC = "8c:bf:ea:xx:xx:xx"
#: What the look says when the store holds no deploy of the board (P401).
NONE_RECORDED_LINE = "spark's last deploy here: none in its store record (it keeps its own deploys and those that a registered project recorded)"
#: What the passed run of test_deploy's scenario (one wait-serial step, no input, no pin) says before the gate question (P345).
NO_CONTROL_NO_PIN = ("the passed run's scenario has no set-control step (the step that presses a button or sets a sensor) "
                     "and no expect-pin step (the step that reads a pin)")
#: A scenario that presses a button and reads a pin: its passed run has no caveat.
CONTROLLED_SCENARIO = ("name: s\nversion: 1\nsteps:\n  - set-control: { part-id: b, name: pressed, value: 1 }\n"
                       "  - expect-pin: { part-id: led, pin: A, value: 1 }\n")


#: P779: a MicroPython banner as an interpreter holds it, and as spark reads it.
BANNER = "MicroPython v1.29.0 on 2026-08-24"
INTERPRETER_WITH_BANNER = fake_interpreter(head=b"\xe9\x00" + BANNER.encode() + b"\x00; Generic ESP32C6 module with ESP32C6\x00")


def data(name):
    return (DATA / name).read_text()


def done(text, code=0):
    return subprocess.CompletedProcess([], code, text, "")


class LookCase(ProjectCase):
    """A project on the C6 whose image passed, and a fake `run` that answers mpremote devs and esptool from fixtures."""

    #: P865: the store keeps the C6 as the project's board, so a look reads it with no question. A Case of the question sets False.
    KNOWS_THE_BOARD = True

    def setUp(self):
        super().setUp()
        home = Path(tempfile.mkdtemp())  # a store of its own: the suite's one scratch store holds what other tests recorded (P401)
        env = mock.patch.dict(os.environ, {"SPARK_HOME": str(home)})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(shutil.rmtree, home, True)
        pin_time_zone(self)  # a stored time is said in the machine's zone: one zone on every machine
        self.board("xiao-esp32-c6")
        self.ran = []
        if self.KNOWS_THE_BOARD:
            self.know_the_board(C6_MAC, known_board.comparable_key(C6_MAC))

    def know_the_board(self, mac, usb_key):
        """P865: the store keeps the board `mac` for this project, as a yes on an earlier look keeps it."""
        know_the_board(self.project, mac, usb_key)

    def record_a_deploy(self, project="blink-c6", verdict="ready seen", **banner):
        """A deploy of this look's board in the store, as write_deploy writes it; `micropython_banner=` adds the image's (P779)."""
        deploy_record_store.DeployRecordStore().write_deploy({"mac": C6_MAC, "project": project, "board": "xiao-esp32-c6", "image_sha256": "0",
                                   "simulation": "passed", "deployed": "2026-10-19T09:24:50+02:00", **banner}, verdict, "a test")

    def board(self, name):
        (self.project / "requirements.json").write_text(json.dumps({"board": name, "parts": []}))

    def look(self, devs="mpremote-devs-one.txt", esptool="c6-flash-id.txt", port=None, flasher=None, esptool_code=0,
             text=None, ignore_older_runs=False, evidence=None):
        """The LookReport of LookService.run with fake tools. `text` is what esptool prints, in place of the file. LookStopError propagates."""
        def run(argv, **kw):
            self.ran.append(argv)
            if "devs" in argv:
                return done(data(devs))
            return done(text or data(esptool), esptool_code)

        find_tool = FakeToolFinder({**FOUND, "flasher": flasher or FOUND["flasher"]}).find
        return board_look.looker(MicroPythonPlatform(self.project, find_tool), run).run(self.project, port, evidence or image_evidence.PassedRunEvidence(ignore_older_runs))


class PortFinderTest(LookCase):
    def test_one_board(self):
        report = self.look()
        self.assertEqual(report.port, C6_PORT)

    def test_bluetooth_and_debug_console_rows_are_dropped(self):
        shell = FOUND["board-shell"]
        ports = board_look.PortFinder(shell, lambda argv, **kw: done(data("mpremote-devs-with-bluetooth.txt"))).nodes()
        self.assertEqual([p.device for p in ports], [C6_PORT])
        self.assertEqual(ports[0].usb, "303a:1001")

    def test_a_linux_by_id_link_is_the_port_it_points_to(self):
        """P1087: mpremote lists /dev/ttyACM0; the person names /dev/serial/by-id/<name>, a link to it."""
        listing = "/dev/ttyACM0 8c:bf:ea:xx:xx:xx 303a:1001 Espressif USB JTAG/serial debug unit\n"
        finder = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(listing))
        with tempfile.TemporaryDirectory() as folder:
            link = os.path.join(folder, "usb-Espressif_USB_JTAG_serial_debug_unit_8C:BF:EA-if00")
            os.symlink("/dev/ttyACM0", link)  # an absolute target: udev's ../../ttyACM0 would resolve inside this folder
            self.assertEqual(finder.require_one_board("reach.py", link).device, "/dev/ttyACM0")
            self.assertEqual(finder.find_listed("look.py", link).device, "/dev/ttyACM0")

    def test_a_port_the_list_does_not_hold_stops_naming_the_ports_it_lists(self):
        finder = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(data("mpremote-devs-two.txt")))
        with self.assertRaises(board_look.LookStopError) as stop:
            finder.require_one_board("look.py", "/dev/cu.not-listed")
        self.assertTrue(str(stop.exception).endswith("(it lists: /dev/cu.usbmodem101, /dev/cu.usbserial-1410)."), str(stop.exception))

    def test_a_ch340_board_is_kept_and_its_product_has_spaces(self):
        ports = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(data("mpremote-devs-two.txt"))).nodes()
        self.assertEqual([(p.device, p.serial, p.product) for p in ports],
                         [(C6_PORT, "8c:bf:ea:xx:xx:xx", "Espressif USB JTAG/serial debug unit"),
                          ("/dev/cu.usbserial-1410", "None", "USB Serial")])

    def test_a_failed_mpremote_stops_with_the_last_line_of_its_stderr(self):
        failed = subprocess.CompletedProcess([], 1, "", "Traceback\nmpremote: no such command\n")
        with self.assertRaises(board_look.LookStopError) as stop:
            board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: failed).nodes()
        self.assertEqual(str(stop.exception), "could not list the boards on USB: mpremote: no such command")
        self.assertEqual(stop.exception.reason, "list_failed")

    def test_an_mpremote_that_cannot_start_stops_the_listing_and_an_unlisted_port_stops_the_look(self):
        def cannot_start(argv, **kw):
            raise OSError("no such file")
        with self.assertRaises(board_look.LookStopError) as stop:
            board_look.PortFinder(FOUND["board-shell"], cannot_start).nodes()
        self.assertEqual(stop.exception.reason, "list_failed")
        listing = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(data("mpremote-devs-one.txt")))
        with self.assertRaises(board_look.LookStopError) as stop:
            listing.require_one_board("look.py", "/dev/cu.not-listed")
        self.assertEqual((str(stop.exception), stop.exception.reason),
                         ("no board on /dev/cu.not-listed: mpremote devs does not list it (it lists: /dev/cu.usbmodem101).", "port_not_listed"))

    def test_one_port_is_required_and_the_stop_names_the_script_that_asked(self):
        none = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(""))
        with self.assertRaises(board_look.LookStopError) as stop:
            none.require_one_port("reach.py")
        self.assertTrue(str(stop.exception).startswith("no board found."))
        self.assertEqual(stop.exception.reason, "no_port")
        two = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(data("mpremote-devs-two.txt")))
        with self.assertRaises(board_look.LookStopError) as stop:
            two.require_one_port("reach.py")
        self.assertIn("2 boards on USB:", str(stop.exception))
        self.assertEqual(stop.exception.reason, "two_boards")
        self.assertIn("reach.py --port %s  (unplug one" % C6_PORT, str(stop.exception))
        one = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(data("mpremote-devs-with-bluetooth.txt")))
        self.assertEqual(one.require_one_port("reach.py"), C6_PORT)

    def test_both_commands_have_a_timeout_and_a_timeout_stops_with_the_boot_hint(self):
        seen = []
        self.look()
        board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: seen.append(kw["timeout"]) or done("")).nodes()
        board_look.EsptoolReader(FOUND["flasher"], lambda argv, **kw: seen.append(kw["timeout"]) or done(data("c6-flash-id.txt"))).read(C6_PORT)
        self.assertEqual(seen, [15, 60])

        def stalled(argv, **kw):
            raise subprocess.TimeoutExpired(argv, kw["timeout"])
        for call, reason in ((lambda: board_look.PortFinder(FOUND["board-shell"], stalled).nodes(), "list_timeout"),
                             (lambda: board_look.EsptoolReader(FOUND["flasher"], stalled).read(C6_PORT), "read_timeout")):
            with self.assertRaises(board_look.LookStopError) as stop:
                call()
            self.assertEqual(stop.exception.reason, reason)
            self.assertIn("took more than", str(stop.exception))
            self.assertIn("BOOT", str(stop.exception))

    def test_two_boards_and_no_port_stops_listing_both_and_reads_neither(self):
        with self.assertRaises(board_look.LookStopError) as stop:
            self.look(devs="mpremote-devs-two.txt")
        said = str(stop.exception)
        for part in (C6_PORT, "8c:bf:ea:xx:xx:xx", "/dev/cu.usbserial-1410", "look.py --port", "unplug one",
                     "Espressif USB JTAG/serial debug unit", "USB Serial"):
            self.assertIn(part, said)
        self.assertFalse([a for a in self.ran if "flash-id" in a])

    def test_two_boards_with_a_port_reads_that_one_without_listing(self):
        report = self.look(devs="mpremote-devs-two.txt", port="/dev/cu.usbserial-1410")
        self.assertEqual(report.port, "/dev/cu.usbserial-1410")
        self.assertFalse([a for a in self.ran if "devs" in a])

    def test_no_board(self):
        with self.assertRaises(board_look.LookStopError) as stop:
            self.look(devs="mpremote-devs-none.txt")
        self.assertIn("no board found", str(stop.exception))
        self.assertIn("No USB port is listed (mpremote devs).", str(stop.exception))
        self.assertIn("If the plug is USB-C, turn it around, or use a USB-A to USB-C cable.", str(stop.exception))

    def test_one_board_on_two_ports_is_one_board_on_the_port_that_holds_its_serial(self):
        report = self.look(devs="mpremote-devs-one-board-two-ports.txt")
        self.assertEqual((report.port, report.also_on), ("/dev/cu.usbserial-01A2B3C4", ("/dev/cu.SLAB_USBtoUART",)))

    def test_a_grouped_board_listed_second_by_its_serial_is_used_on_that_node_and_the_stop_lists_the_other(self):
        finder = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(data("mpremote-devs-grouped-and-two-without-serial.txt")))
        with self.assertRaises(board_look.LookStopError) as stop:
            finder.require_one_port("look.py")
        said = str(stop.exception)
        self.assertIn("3 boards on USB:", said)
        self.assertIn("  /dev/cu.usbserial-01A2B3C4  01A2B3C4  Silicon Labs CP2104 USB to UART Bridge Controller  (also /dev/cu.SLAB_USBtoUART)", said)
        self.assertIn("  /dev/cu.usbserial-1410  None  USB Serial\n  /dev/cu.usbserial-1420  None  USB Serial", said)
        self.assertIn("look.py --port /dev/cu.usbserial-01A2B3C4  (unplug one", said)

    def test_two_ports_with_no_serial_stay_two_boards(self):
        for serial in ("None", ""):
            with self.subTest(serial=serial):
                ports = [board_look.Port(device, serial, "1a86:7523", "USB Serial") for device in ("/dev/cu.a", "/dev/cu.usbserial-None")]
                self.assertEqual([[port.device for port in board] for board in board_look.boards_of(ports)],
                                 [["/dev/cu.a"], ["/dev/cu.usbserial-None"]])

    def test_a_port_named_by_the_person_is_found_on_either_node_of_a_grouped_board(self):
        finder = board_look.PortFinder(FOUND["board-shell"], lambda argv, **kw: done(data("mpremote-devs-one-board-two-ports.txt")))
        named = finder.require_one_board("look.py", "/dev/cu.SLAB_USBtoUART")
        self.assertEqual((named.device, named.also_on), ("/dev/cu.SLAB_USBtoUART", ()))
        report = self.look(devs="mpremote-devs-one-board-two-ports.txt", port="/dev/cu.SLAB_USBtoUART")
        self.assertIsNone(report.to_dict()["also_on"])

    def test_two_clones_with_one_serial_and_no_node_named_by_it_stay_two_boards(self):
        clones = [board_look.Port(device, "0001", "10c4:ea60", "Silicon Labs CP2102 USB to UART Bridge Controller")
                  for device in ("/dev/ttyUSB0", "/dev/ttyUSB1")]
        self.assertEqual([[port.device for port in board] for board in board_look.boards_of(clones)],
                         [["/dev/ttyUSB0"], ["/dev/ttyUSB1"]])

    def test_one_serial_with_another_usb_id_or_product_or_a_name_that_only_holds_it_stays_two_boards(self):
        slab = board_look.Port("/dev/cu.SLAB_USBtoUART", "01A2B3C4", "10c4:ea60", "Silicon Labs CP2104 USB to UART Bridge Controller")
        for other in (slab._replace(device="/dev/cu.usbserial-01A2B3C4", usb="1a86:7523"),
                      slab._replace(device="/dev/cu.usbserial-01A2B3C4", product="Silicon Labs CP2102 USB to UART Bridge Controller"),
                      slab._replace(device="/dev/cu.usbserial-01A2B3C40")):
            with self.subTest(other=other):
                self.assertEqual(len(board_look.boards_of([slab, other])), 2)

    def test_the_look_says_the_other_node_and_to_unplug_one_if_they_are_two_boards(self):
        lines = board_look.report_lines(self.look(devs="mpremote-devs-one-board-two-ports.txt"))
        self.assertIn("  port   /dev/cu.usbserial-01A2B3C4  (one board on more nodes, also /dev/cu.SLAB_USBtoUART: the same USB "
                      "serial. If these are two boards, unplug one)", lines)

    def test_nothing_ever_runs_code_on_the_board(self):
        self.look()
        self.assertTrue(self.ran)
        self.assertFalse([a for a in self.ran if "exec" in a or "run" in a or "repl" in a])


class EsptoolReaderTest(unittest.TestCase):
    def read(self, name, code=0):
        return board_look.EsptoolReader(FOUND["flasher"], lambda argv, **kw: done(data(name), code)).read(C6_PORT)

    def test_the_c6_reading_with_its_six_byte_base_mac(self):
        self.assertEqual(self.read("c6-flash-id.txt"), board_look.BoardReading("esp32c6", 4, "8c:bf:ea:xx:xx:xx"))

    def test_a_classic_esp32_has_two_detecting_lines_and_the_last_one_counts(self):
        reading = self.read("esp32-classic-flash-id.txt")
        self.assertEqual((reading.chip, reading.mac), ("esp32", "24:6f:28:xx:xx:xx"))

    def test_the_s3(self):
        self.assertEqual(self.read("s3-flash-id-16mb.txt"), board_look.BoardReading("esp32s3", 16, "dc:da:0c:xx:xx:xx"))

    def test_a_flash_size_in_kb(self):
        self.assertEqual(self.read("c6-flash-id-kb.txt").flash_mb, 4)

    def test_a_field_it_cannot_parse_is_none(self):
        self.assertEqual(self.read("c6-flash-id-garbled.txt"), board_look.BoardReading("esp32c6", None, "8c:bf:ea:xx:xx:xx"))
        self.assertIsNone(self.read("c6-flash-id-no-mac.txt").mac)

    def test_any_non_zero_exit_raises(self):
        with self.assertRaises(board_look.LookStopError) as stop:
            self.read("wrong-chip.txt", code=2)
        self.assertIn("could not read the board on %s" % C6_PORT, str(stop.exception))
        self.assertIn("BOOT", str(stop.exception))
        self.assertEqual(stop.exception.reason, "board_not_read")

    def test_an_esptool_that_cannot_start_stops_the_read(self):
        def cannot_start(argv, **kw):
            raise OSError("no such file")
        with self.assertRaises(board_look.LookStopError) as stop:
            board_look.EsptoolReader(FOUND["flasher"], cannot_start).read(C6_PORT)
        self.assertEqual((stop.exception.port, stop.exception.reason), (C6_PORT, "board_not_read"))

    def test_a_failed_read_keeps_the_port_and_esptool_s_own_line_not_its_url(self):
        stderr = ("ERROR: A fatal error occurred: Failed to connect to Espressif device: No serial data received.\n"
                  "For troubleshooting steps visit: https://docs.espressif.com/projects/esptool/en/latest/troubleshooting.html\n")
        def failed(argv, **kw):
            return subprocess.CompletedProcess([], 2, "Connecting......\n", stderr)

        with self.assertRaises(board_look.LookStopError) as stop:
            board_look.EsptoolReader(FOUND["flasher"], failed).read(C6_PORT)
        self.assertEqual((stop.exception.port, stop.exception.tool_said), (C6_PORT, (
            "ERROR: A fatal error occurred: Failed to connect to Espressif device: No serial data received.")))

    def test_esptool_s_line_is_the_first_error_line_stripped_and_none_without_one(self):
        stderr = "ERROR: the first\nERROR: the second\nFor troubleshooting steps visit: https://docs.espressif.com\n"
        self.assertEqual(board_look.esptool_said(stderr), "ERROR: the first")
        self.assertIsNone(board_look.esptool_said(None))
        self.assertIsNone(board_look.esptool_said("Connecting......\nHint: check the port\n"))

    def test_a_failed_read_with_no_error_line_says_nothing_for_esptool(self):
        with self.assertRaises(board_look.LookStopError) as stop:
            self.read("wrong-chip.txt", code=2)
        self.assertIsNone(stop.exception.tool_said)

    def test_two_different_detecting_lines_and_the_last_wins(self):
        for first in ("Autodetection failed, trying again...", "ESP32"):
            text = "Detecting chip type... %s\nDetecting chip type... ESP32-S3\nBASE MAC: aa:bb:cc:dd:ee:ff\n" % first
            reading = board_look.EsptoolReader(FOUND["flasher"], lambda argv, **kw: done(text)).read(C6_PORT)
            self.assertEqual(reading.chip, "esp32s3", first)

    def test_it_runs_flash_id_with_the_resets_after_the_port(self):
        ran = []
        board_look.EsptoolReader(FOUND["flasher"], lambda argv, **kw: ran.append(argv) or done(data("c6-flash-id.txt"))).read(C6_PORT)
        self.assertEqual(ran, [["/opt/python3", "-m", "esptool", "--port", C6_PORT, "--before", "default-reset", "--after", "hard-reset", "flash-id"]])

    def test_it_asks_esptool_for_its_two_resets_so_no_esptool_variable_leaves_the_board_in_download_mode(self):
        ran = []
        board_look.EsptoolReader(FOUND["flasher"], lambda argv, **kw: ran.append(argv) or done(data("c6-flash-id.txt"))).read(C6_PORT)
        self.assertEqual(ran[0][ran[0].index("--before") + 1], "default-reset")
        self.assertEqual(ran[0][ran[0].index("--after") + 1], "hard-reset")

    def test_another_flasher_than_esptool_is_not_read(self):
        other = tool_finder.Tool("probe-rs", "flasher", {"kind": "binary"}, ["/opt/probe-rs"])
        with self.assertRaises(board_look.LookStopError) as stop:
            board_look.EsptoolReader(other, lambda argv, **kw: done("")).read(C6_PORT)
        self.assertIn("the look reads only esptool", str(stop.exception))
        self.assertEqual(stop.exception.reason, "flasher_not_esptool")


class CompareTest(unittest.TestCase):
    RECORD = {"chip": "esp32s3", "flash_mb": [16, 4]}

    def test_each_field_is_same_differs_or_unknown(self):
        compare = board_look.compare
        self.assertEqual(compare(board_look.BoardReading("esp32s3", 4, "m"), self.RECORD), {"chip": "same", "flash": "same"})
        self.assertEqual(compare(board_look.BoardReading("esp32c6", 8, "m"), self.RECORD), {"chip": "differs", "flash": "differs"})
        self.assertEqual(compare(board_look.BoardReading(None, None, None), self.RECORD), {"chip": "unknown", "flash": "unknown"})

    def test_a_record_without_flash_is_unknown_and_a_single_number_works(self):
        self.assertEqual(board_look.compare(board_look.BoardReading("esp32c6", 4, "m"), {"chip": "esp32c6"})["flash"], "unknown")
        self.assertEqual(board_look.compare(board_look.BoardReading("esp32c6", 4, "m"), {"chip": "esp32c6", "flash_mb": 4})["flash"], "same")


class LookNamesTheButtonsTest(LookCase):
    PLACES = "hold the board's BOOT button (B, top right, beside the USB-C), press and release RESET (R, top left, beside the USB-C)"

    def test_a_failed_read_on_the_xiao_names_where_the_buttons_are(self):
        with self.assertRaises(board_look.LookStopError) as stop:
            self.look(esptool_code=2)
        self.assertIn(self.PLACES, str(stop.exception))
        self.assertTrue(str(stop.exception).endswith("Left and right as seen with the metal shield facing you, USB-C at the top"))

    def test_a_failed_read_on_a_record_without_buttons_says_the_plain_words(self):
        self.board("firebeetle2-esp32s3")
        with self.assertRaises(board_look.LookStopError) as stop:
            self.look(esptool_code=2)
        self.assertIn("hold the board's BOOT button, press and release RESET, release BOOT", str(stop.exception))
        self.assertNotIn("Left and right", str(stop.exception))


class TheGoneImageTest(unittest.TestCase):
    """P1111 with no littlefs (the review of #1640): a LookReport built by hand, so the fix is pinned where LookTest's
    tests skip. An image file gone since the look gives no token and the reason no_image."""

    def test_an_image_gone_since_the_look_gives_no_token_and_the_reason_no_image(self):
        image = Path(tempfile.mkdtemp()) / "image.bin"
        image.write_bytes(b"an image")
        report = board_look.LookReport("/dev/cu.usbmodem101", board_look.BoardReading("esp32c6", 4, "8c:bf:ea:xx:xx:xx"),
                                       {"id": "xiao-esp32-c6", "chip": "esp32c6"}, image, None, None, None)
        self.assertIsNotNone(report.token())
        image.unlink()
        self.assertIsNone(report.token())
        self.assertEqual(report.no_token_reason(),
                         board_look.NoToken("no_image", "the image file is gone or unreadable since the look found it"))


class LookTest(LookCase):
    @needs_littlefs
    def test_a_matching_board_passes_with_a_token(self):
        self.run_the_scenario()
        report = self.look()
        self.assertEqual((report.verdict, report.status), ("match", outcomes.OK))
        self.assertEqual(report.fields, {"chip": "same", "flash": "same"})
        self.assertRegex(report.token(), r"^[0-9a-f]{4}-[0-9a-f]{4}$")

    @needs_littlefs
    def test_the_token_is_the_mac_half_and_the_image_half_not_the_port(self):
        import hashlib
        self.run_the_scenario()
        token = self.look().token()
        self.assertEqual(token, "%s-%s" % (hashlib.sha256(b"8c:bf:ea:xx:xx:xx").hexdigest()[:4],
                                           hashlib.sha256(self.image.read_bytes()).hexdigest()[:4]))
        self.assertEqual(self.look(port="/dev/cu.usbmodem999").token(), token)

    @needs_littlefs
    def test_the_token_of_given_bytes_hashes_those_bytes_not_the_file(self):
        import hashlib
        self.run_the_scenario()
        token = self.look().token(b"x")  # P1723: the deploy's one read
        self.assertEqual(token, "%s-%s" % (hashlib.sha256(b"8c:bf:ea:xx:xx:xx").hexdigest()[:4], hashlib.sha256(b"x").hexdigest()[:4]))

    @needs_littlefs
    def test_another_image_changes_only_the_second_half(self):
        self.run_the_scenario()
        first = self.look().token()
        (self.project / "firmware" / "main.py").write_text("print('ready')\nprint(2)\n")
        self.run_the_scenario()
        second = self.look().token()
        self.assertEqual(first.split("-")[0], second.split("-")[0])
        self.assertNotEqual(first.split("-")[1], second.split("-")[1])

    @needs_littlefs
    def test_an_image_gone_since_the_look_gives_no_token_and_its_reason(self):
        # P1111 test 7: token() read the gone file and raised FileNotFoundError, and so did to_dict()
        self.run_the_scenario()
        report = self.look()
        self.image.unlink()
        self.assertIsNone(report.token())
        self.assertEqual(report.no_token_reason(), board_look.NoToken("no_image", "the image file is gone or unreadable since the look found it"))
        said = report.to_dict()
        self.assertEqual((said["token"], said["no_token_reason"], said["status"]),
                         (None, "the image file is gone or unreadable since the look found it", outcomes.COULD_NOT_RUN))

    def test_another_chip_is_a_stop_with_no_token(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        report = self.look()
        self.assertEqual((report.verdict, report.status), ("stop", outcomes.PROBLEMS))
        self.assertEqual(report.stops, [board_look.Stop("chip_differs", "this board is an esp32c6, the project is for an esp32s3")])
        self.assertIsNone(report.token())

    @needs_littlefs
    def test_a_flash_that_differs_but_holds_the_image_is_a_warning_and_keeps_its_token(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        report = self.look(esptool="s3-flash-id-8mb.txt")
        self.assertEqual((report.verdict, report.status, report.fields["flash"]), ("warning", outcomes.PROBLEMS, "differs"))
        self.assertIn("the flash differs: 8 MB, the record says 16 or 4", report.warnings[0])
        self.assertIsNotNone(report.token())

    @needs_littlefs
    def test_a_flash_smaller_than_the_image_is_a_stop(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        report = self.look(esptool="s3-flash-id-2mb.txt")
        self.assertEqual(report.verdict, "stop")
        self.assertEqual(report.stops, [board_look.Stop("flash_too_small", "the flash is 2 MB, the image needs 4 MB")])
        self.assertIsNone(report.token())

    def fit(self, record, megabytes, extra):
        """The LookReport for a 4 MB image plus `extra` bytes on a board that says `megabytes` MB."""
        self.run_the_scenario()
        self.board(record)
        self.image.write_bytes(self.image.read_bytes() + b"x" * extra)
        text = data("s3-flash-id-16mb.txt").replace("16MB", "%dMB" % megabytes)
        return self.look(text=text)

    @needs_littlefs
    def test_the_fit_check_runs_when_the_flash_is_in_the_records_list(self):
        report = self.fit("firebeetle2-esp32s3", 4, 1)  # the record says [16, 4], the board 4: same, yet too small
        self.assertEqual((report.fields["flash"], report.stops), ("same", [board_look.Stop("flash_too_small", "the flash is 4 MB, the image needs 5 MB")]))
        self.assertIsNone(report.token())
        self.assertEqual((report.status, report.exit_code()), (outcomes.PROBLEMS, outcomes.EXIT_PROBLEMS))

    def test_a_match_with_no_token_went_unchecked(self):
        report = self.look()  # no scenario run, so no passed run names the image
        self.assertEqual((report.verdict, report.token()), ("match", None))
        self.assertEqual((report.status, report.exit_code()), (outcomes.COULD_NOT_RUN, outcomes.EXIT_COULD_NOT_RUN))

    @needs_littlefs
    def test_an_image_of_exactly_the_flash_read_fits(self):
        report = self.fit("firebeetle2-esp32s3", 4, 0)
        self.assertEqual((report.verdict, report.stops), ("match", []))

    def test_one_byte_over_one_megabyte_does_not_fit_a_one_megabyte_flash(self):
        self.run_the_scenario()
        self.image.write_bytes(b"x" * (1024 * 1024 + 1))
        report = self.look(text=data("c6-flash-id.txt").replace("4MB", "1MB"))
        self.assertEqual(report.stops, [board_look.Stop("flash_too_small", "the flash is 1 MB, the image needs 2 MB")])

    def test_a_field_it_cannot_read_is_a_warning_and_unchecked(self):
        self.run_the_scenario()
        report = self.look(esptool="c6-flash-id-garbled.txt")
        self.assertEqual((report.verdict, report.status, report.fields["flash"]), ("warning", outcomes.COULD_NOT_RUN, "unknown"))
        self.assertEqual((report.unknown, report.warnings), ({"flash": "the board did not say"}, []))

    def test_no_mac_means_no_token_and_says_why(self):
        self.run_the_scenario()
        report = self.look(esptool="c6-flash-id-no-mac.txt")
        self.assertIsNone(report.token())
        self.assertEqual((report.no_token_reason().code, "MAC" in report.no_token_reason().sentence), ("no_mac", True))

    def test_no_image_means_no_token_and_says_why(self):
        report = self.look()
        self.assertIsNone(report.token())
        self.assertEqual(report.no_token_reason().code, "no_image")
        self.assertIn("run a scenario first", report.no_token_reason().sentence)
        self.assertEqual(report.fields, {"chip": "same", "flash": "same"})

    @needs_littlefs
    def test_an_image_no_passed_run_names_means_no_token(self):
        self.run_the_scenario()
        self.image.write_bytes(b"x" + self.image.read_bytes()[1:])  # the same size: the fit check is not in play
        report = self.look()
        self.assertIsNone(report.token())
        self.assertEqual(report.no_token_reason().code, "evidence_refuses")
        self.assertIn("no run in sim/runs/ tested", report.no_token_reason().sentence)

    @needs_littlefs
    def test_a_log_that_tested_another_image_means_no_token_unless_told_to_ignore_it(self):
        self.run_the_scenario()
        runs = self.project / "sim" / "runs"
        (runs / "old.log").write_text("# old.scenario.yaml, run 2026-10-01\nverdict: passed\nimage sha256: 0\n\nbody\n")
        report = self.look()
        self.assertIsNone(report.token())
        self.assertIn("old.log tested another image", report.no_token_reason().sentence)
        self.assertIsNotNone(self.look(ignore_older_runs=True).token())

    @needs_littlefs
    def test_a_log_that_cannot_be_read_still_lets_the_fit_check_run(self):
        self.run_the_scenario()
        self.image.write_bytes(self.image.read_bytes() + b"x")  # 4 MB + 1 byte on a 4 MB flash
        with mock.patch.object(project_image.scenario_steps, "run_record", side_effect=OSError("denied")):
            report = self.look()
        self.assertEqual(report.stops, [board_look.Stop("flash_too_small", "the flash is 4 MB, the image needs 5 MB")])
        self.assertIn("cannot read", report.image_why)
        self.assertEqual((report.no_token_reason().code, report.image_code), ("stop_found", "log_unreadable"))

    def test_a_record_without_flash_says_the_record_does_not_hold_it_and_a_silent_board_says_so(self):
        self.run_the_scenario()
        with mock.patch.object(board_look.board_records, "load", return_value={"chip": "esp32c6"}):
            self.assertEqual(self.look().unknown, {"flash": "the record does not hold it"})
        self.assertEqual(self.look(esptool="c6-flash-id-garbled.txt").unknown, {"flash": "the board did not say"})

    def test_requirements_missing_or_naming_no_board_stops_without_a_name_of_none(self):
        (self.project / "requirements.json").write_text(json.dumps({"parts": []}))
        for _ in range(2):
            with self.assertRaises(board_look.LookStopError) as stop:
                self.look()
            self.assertEqual((str(stop.exception), stop.exception.reason), ("requirements.json names no board", "no_board_named"))
            (self.project / "requirements.json").unlink(missing_ok=True)

    def test_a_board_with_no_record_stops_and_points_to_p230(self):
        self.board("no-such-board")
        with self.assertRaises(board_look.LookStopError) as stop:
            self.look()
        self.assertIn("no board record for no-such-board: P230 will research one.", str(stop.exception))
        self.assertEqual(stop.exception.reason, "no_board_record")

    def test_a_tool_that_cannot_be_used_stops_the_look_with_its_sentence(self):
        platform = FakeFirmwarePlatform(
            self.project, port_finder=tool_finder.ToolError("mpremote is not installed", code="tool_missing"))
        with self.assertRaises(board_look.LookStopError) as stop:
            board_look.looker(platform)
        self.assertEqual((str(stop.exception), stop.exception.reason), ("mpremote is not installed", "tool_missing"))

    def test_another_flasher_stops_the_look(self):
        other = tool_finder.Tool("probe-rs", "flasher", {"kind": "binary"}, ["/opt/probe-rs"])
        with self.assertRaises(board_look.LookStopError) as stop:
            self.look(flasher=other)
        self.assertIn("the look reads only esptool", str(stop.exception))


class LookReportToDictTest(LookCase):
    """P239 PR 6: the facts of a look as plain values, for the --json of P213. Nothing prints them yet."""

    @needs_littlefs
    def test_a_match_with_a_token(self):
        self.run_the_scenario()
        report = self.look()
        as_dict = report.to_dict()
        self.assertEqual(as_dict, {
            "port": C6_PORT, "also_on": [], "chip": "esp32c6", "flash_mb": 4, "mac": C6_MAC, "micropython_banner": None,
            "board": "xiao-esp32-c6",
            "fields": {"chip": "same", "flash": "same"}, "stops": [], "warnings": [], "unknown": {},
            "verdict": "match", "status": outcomes.OK, "token": report.token(), "no_token_reason": None,
            # LookCase's scenario only waits for text (the P345 caveat), so the passed run did not press anything
            "simulation": "passed", "caveats": [NO_CONTROL_NO_PIN], "limits": [], "unnamed_must": [],
            "last_deploy": {"state": "none-recorded", "why": None, "project": None, "verdict": None, "deployed": None,
                            "micropython_banner": None, "made_by": None}})
        self.assertIsNotNone(as_dict["token"])
        json.dumps(as_dict)

    def test_a_stop_has_no_token_and_says_why(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        as_dict = self.look().to_dict()
        self.assertEqual((as_dict["verdict"], as_dict["status"], as_dict["token"], as_dict["no_token_reason"]),
                         ("stop", outcomes.PROBLEMS, None, "the look found a stop"))
        self.assertEqual(as_dict["stops"], ["this board is an esp32c6, the project is for an esp32s3"])  # sentences only
        json.dumps(as_dict)

    def test_changing_the_dict_leaves_the_report_alone(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        report = self.look()
        as_dict = report.to_dict()
        as_dict["fields"].clear()  # the stops are a new list of sentences, so there is nothing of them to share
        self.assertEqual((len(report.stops), len(report.fields)), (1, 2))

    def test_an_unknown_field_with_no_scenario_run(self):
        report = self.look(esptool="c6-flash-id-garbled.txt")
        as_dict = report.to_dict()
        self.assertEqual((as_dict["flash_mb"], as_dict["fields"]["flash"], as_dict["unknown"], as_dict["status"]),
                         (None, "unknown", {"flash": "the board did not say"}, outcomes.COULD_NOT_RUN))
        self.assertIn("run a scenario first", as_dict["no_token_reason"])  # the sentence only
        json.dumps(as_dict)


class TheLookStatesTheSimulationTest(LookCase):
    """P345: the look says what tested the image and what that test did not do, only when the evidence passes the image."""

    @needs_littlefs
    def test_a_passed_run_that_pressed_and_read_nothing_is_simulation_passed_with_its_caveat(self):
        self.run_the_scenario()
        report = self.look()
        self.assertEqual((report.simulation, report.caveats), ("passed", [NO_CONTROL_NO_PIN]))

    @needs_littlefs
    def test_a_passed_run_with_a_control_and_a_pin_has_no_caveat(self):
        self.scenario.write_text(CONTROLLED_SCENARIO)
        self.run_the_scenario()
        report = self.look()
        self.assertEqual((report.simulation, report.caveats), ("passed", []))
        lines = board_look.report_lines(report)
        self.assertIn("  simulation: passed", lines)
        self.assertEqual(lines.index("  simulation: passed") + 1, lines.index("  all fields match the board record xiao-esp32-c6."))

    @needs_littlefs
    def test_the_caveats_are_printed_in_order_after_the_fields_stops_and_warnings_and_before_the_match_and_the_token(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        lines = board_look.report_lines(self.look(esptool="s3-flash-id-8mb.txt"))
        warning = "  the flash differs: 8 MB, the record says 16 or 4. deploy.py will ask you to accept it."
        self.assertEqual(lines[lines.index(warning):lines.index(warning) + 3],
                         [warning, "  simulation: passed", "  " + NO_CONTROL_NO_PIN])
        self.assertTrue(lines[-1].startswith("  token  "))

    @needs_littlefs
    def test_two_caveats_are_two_lines_in_the_evidence_s_order(self):
        self.run_the_scenario()
        evidence = self.passing(caveats=["first", "second"])
        lines = board_look.report_lines(self.look(evidence=evidence), token=False)
        self.assertEqual(lines[-4:-1], ["  simulation: passed", "  first", "  second"])

    @staticmethod
    def passing(caveats=(), limits=(), unnamed=()):
        """Evidence that passes the image and gives these caveats, sim_project.Limit limits and unnamed must lines (the only Mock a look needs)."""
        evidence = mock.Mock(simulation="passed", why_not_ready=mock.Mock(return_value=None))
        evidence.caveats.return_value = list(caveats)
        evidence.find_limits.return_value = list(limits)
        evidence.find_unnamed_must.return_value = image_evidence.UnnamedMust(list(unnamed))
        return evidence

    def limited(self, *limits, caveats=("first",), unnamed=()):
        """A LookReport whose evidence passes the image and gives these caveats, (component, sentence) limits and unnamed must lines."""
        self.run_the_scenario()
        self.found = [sim_project.Limit(*each) for each in limits]
        return self.look(evidence=self.passing(caveats, self.found, unnamed))

    @needs_littlefs
    def test_the_limits_follow_the_caveats_under_a_heading_and_come_before_the_match_and_the_token(self):
        report = self.limited(("ONBOARD_DISPLAY", "no part for the display. Test it on the board."),
                              ("", "a line with no component"))
        lines = board_look.report_lines(report)
        self.assertEqual(lines[lines.index("  first"):-1], [
            "  first", "  what this simulation cannot show, so test it on the board:",
            "  - ONBOARD_DISPLAY — no part for the display. Test it on the board.", "  - a line with no component",
            "  all fields match the board record xiao-esp32-c6."])
        self.assertTrue(lines[-1].startswith("  token  "))

    @needs_littlefs
    def test_a_control_character_in_a_limit_shows_as_a_question_mark(self):
        lines = board_look.report_lines(self.limited(("A\nB", "two\x1b[31mlines")), token=False)
        self.assertIn("  - A?B — two?[31mlines", lines)

    @needs_littlefs
    def test_to_dict_gives_each_limit_as_a_component_and_a_sentence_and_copies_the_list(self):
        report = self.limited(("ONBOARD_DISPLAY", "no part"), ("", "bare"))
        as_dict = report.to_dict()
        self.assertEqual(as_dict["limits"], [{"component": "ONBOARD_DISPLAY", "sentence": "no part"},
                                             {"component": "", "sentence": "bare"}])
        json.dumps(as_dict)
        as_dict["limits"].clear()
        self.assertEqual(len(report.to_dict()["limits"]), 2)

    @needs_littlefs
    def test_the_report_keeps_its_own_copy_of_the_limits(self):
        report = self.limited(("A", "first"))
        self.found.clear()  # the evidence's list, which the report must not share
        self.assertEqual(report.limits, [("A", "first")])

    @needs_littlefs
    def test_the_unnamed_must_lines_follow_the_limits_under_a_heading_and_come_before_the_match_and_the_token(self):
        report = self.limited(("ONBOARD_DISPLAY", "no part"), unnamed=("the LED blinks", "the button stops it"))
        lines = board_look.report_lines(report)
        self.assertEqual(lines[lines.index("  - ONBOARD_DISPLAY \u2014 no part"):-1], [
            "  - ONBOARD_DISPLAY \u2014 no part", "  no scenario named these must lines, so test them on the board:", "  - the LED blinks",
            "  - the button stops it", "  all fields match the board record xiao-esp32-c6."])
        self.assertTrue(lines[-1].startswith("  token  "))

    def test_no_unnamed_must_lines_print_no_heading(self):
        lines = board_look.report_lines(self.limited(), token=False)
        self.assertNotIn("  no scenario named these must lines, so test them on the board:", lines)

    @needs_littlefs
    def test_a_newline_in_an_unnamed_must_line_shows_as_a_question_mark_and_the_json_keeps_it_raw(self):
        report = self.limited(unnamed=("a\nb\x1b[31m",))
        self.assertIn("  - a?b?[31m", board_look.report_lines(report, token=False))
        as_dict = report.to_dict()
        self.assertEqual(as_dict["unnamed_must"], ["a\nb\x1b[31m"])
        json.dumps(as_dict)
        as_dict["unnamed_must"].clear()
        self.assertEqual(len(report.to_dict()["unnamed_must"]), 1)

    def test_the_gaps_replace_four_parameters_and_the_report_reads_them_as_before(self):
        gaps = board_look.RunGaps("passed", ("c",), (sim_project.Limit("X", "y"),), ("m",))
        self.assertEqual(gaps, board_look.RunGaps("passed", ("c",), (sim_project.Limit("X", "y"),), ("m",)))
        self.assertEqual(board_look.RunGaps(), board_look.RunGaps(None, (), (), ()))

    @needs_littlefs
    def test_a_passed_run_that_names_a_must_line_leaves_the_other_unnamed(self):
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "project.json").write_text(json.dumps({"must": ["the LED lights", "the LED goes off"]}))
        self.scenario.write_text("name: s\nversion: 1\nsteps:\n  - name: The  LED lights\n    set-control: { part-id: b, name: pressed, value: 1 }\n"
                                 "  - expect-pin: { part-id: led, pin: A, value: 1 }\n")
        self.run_the_scenario()
        report = self.look()
        self.assertEqual(report.unnamed_must, ["the LED goes off"])
        self.assertEqual(report.caveats, [])  # the count is the deploy question's, not a caveat of the look
        self.assertEqual(report.question_caveats(), ["1 must line was not named by any scenario (see the look)"])
        self.assertEqual(report.to_dict()["unnamed_must"], ["the LED goes off"])

    @needs_littlefs
    def test_two_unnamed_must_lines_are_counted_in_the_plural(self):
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "project.json").write_text(json.dumps({"must": ["a", "b"]}))
        self.scenario.write_text(CONTROLLED_SCENARIO)
        self.run_the_scenario()
        self.assertEqual(self.look().question_caveats(), ["2 must lines were not named by any scenario (see the look)"])

    def test_a_brief_with_no_must_line_adds_neither_a_line_nor_a_caveat(self):
        self.scenario.write_text(CONTROLLED_SCENARIO)
        self.run_the_scenario()
        report = self.look()
        self.assertEqual((report.unnamed_must, report.caveats), ([], []))

    @needs_littlefs
    def test_a_brief_that_exists_and_gives_no_must_list_is_a_not_checked_caveat_and_a_missing_one_is_not(self):
        brief = self.project / ".spark" / "project.json"
        brief.parent.mkdir()
        self.scenario.write_text(CONTROLLED_SCENARIO)
        self.run_the_scenario()
        for text, why in (("{bad", "the project's brief is not valid JSON"), ("[1]", "the project's brief is not a JSON object"),
                          ('{"must": "a"}', "the brief's must is not a list")):
            brief.write_text(text)
            with self.subTest(text=text):
                self.assertEqual(self.look().caveats, ["not checked: %s; fix .spark/project.json, then look again" % why])
        brief.unlink()
        self.assertEqual(self.look().caveats, [])
        brief.mkdir()  # a directory is no brief
        self.assertEqual(self.look().caveats, [])

    @needs_littlefs
    def test_a_brief_nested_too_deep_is_not_checked_and_the_look_goes_on(self):
        brief = self.project / ".spark" / "project.json"
        brief.parent.mkdir()
        brief.write_text("[" * 200000)
        self.scenario.write_text(CONTROLLED_SCENARIO)
        self.run_the_scenario()
        self.assertEqual(self.look().caveats, ["not checked: the project's brief cannot be read"])

    @needs_littlefs
    def test_a_brief_that_cannot_be_read_is_a_not_checked_caveat_and_no_line(self):
        (self.project / ".spark").mkdir()
        brief = self.project / ".spark" / "project.json"
        brief.write_text(json.dumps({"must": ["a"]}))
        brief.chmod(0)
        self.addCleanup(brief.chmod, 0o644)
        self.scenario.write_text(CONTROLLED_SCENARIO)
        self.run_the_scenario()
        report = self.look()
        self.assertEqual(report.unnamed_must, [])
        self.assertEqual(report.caveats, ["not checked: the project's brief cannot be read"])

    @needs_littlefs
    def test_no_simulation_lists_every_must_line_and_the_records_limits(self):
        # P778: no run named a line, and the limits are the project's records' (the XIAO's definition is not in this store)
        (self.project / ".spark").mkdir()
        (self.project / ".spark" / "project.json").write_text(json.dumps({"must": ["a"]}))
        self.run_the_scenario()

        class Ready(image_evidence.NoSimulationEvidence):
            def why_not_ready(self, image):
                return None

        report = self.look(evidence=Ready(self.project))
        self.assertEqual((report.unnamed_must, report.caveats), (["a"], ["no simulation tested this image"]))
        self.assertEqual([limit.component for limit in report.limits], ["onboard GPIOs"])
        self.assertEqual(report.question_caveats(), ["no simulation tested this image", "1 must line was not named by any scenario (see the look)"])

    def test_no_limits_print_no_heading(self):
        lines = board_look.report_lines(self.limited(), token=False)
        self.assertFalse([line for line in lines if "cannot show" in line])

    def test_an_image_the_evidence_refuses_has_no_simulation_and_no_caveat(self):
        report = self.look()  # no scenario has run: no image
        self.assertEqual((report.simulation, report.caveats), (None, []))
        self.assertFalse([line for line in board_look.report_lines(report) if "simulation:" in line or "no simulation tested" in line])

    def test_a_refused_image_is_not_asked_for_its_caveats(self):
        self.run_the_scenario()  # an image to ask about: without one the evidence is never reached
        evidence = mock.Mock(simulation="passed", why_not_ready=mock.Mock(return_value="no"))
        report = self.look(evidence=evidence)
        evidence.caveats.assert_not_called()
        evidence.find_limits.assert_not_called()
        evidence.find_unnamed_must.assert_not_called()
        self.assertEqual((report.simulation, report.caveats, report.unnamed_must), (None, [], []))

    def test_a_log_that_cannot_be_read_gives_no_simulation_and_no_caveat(self):
        self.run_the_scenario()
        with mock.patch.object(project_image.ProjectImage, "read_run_logs", side_effect=project_image.DeployError("cannot read", reason="log_unreadable")):
            report = self.look()
        self.assertEqual((report.simulation, report.caveats), (None, []))

    @needs_littlefs
    def test_no_simulation_says_none_with_its_caveat(self):
        report = self.look(evidence=image_evidence.NoSimulationEvidence(self.project))
        self.assertEqual((report.simulation, report.caveats), (None, []))  # no image yet: refused
        self.run_the_scenario()
        with mock.patch.object(image_evidence.NoSimulationEvidence, "why_not_ready", return_value=None):
            report = self.look(evidence=image_evidence.NoSimulationEvidence(self.project))
        self.assertEqual((report.simulation, report.caveats), ("none", ["no simulation tested this image"]))
        lines = board_look.report_lines(report, token=False)
        after = lines.index("  simulation: none")  # P778: the records' limits follow the caveat, so the two are no longer last
        self.assertEqual(lines[after:after + 3], ["  simulation: none", "  no simulation tested this image",
                                                  "  what this simulation cannot show, so test it on the board:"])

    def test_the_last_deploy_is_there_also_when_the_evidence_refuses_the_image(self):
        self.record_a_deploy()
        report = self.look()  # no scenario has run: no image
        self.assertIsNotNone(report.image_why)
        self.assertEqual((report.last_deploy.state, report.last_deploy.project), ("recorded", "blink-c6"))
        evidence = mock.Mock(simulation="passed", why_not_ready=mock.Mock(return_value="no"))
        self.assertEqual(self.look(evidence=evidence).last_deploy.project, "blink-c6")

    def test_the_json_carries_the_last_deploy(self):
        self.record_a_deploy()
        self.assertEqual(self.look().to_dict()["last_deploy"], {"state": "recorded", "why": None, "project": "blink-c6",
                         "verdict": "ready seen", "deployed": "2026-10-19T09:24:50+02:00", "micropython_banner": None,
                         "made_by": None})

    def test_the_json_carries_the_image_s_banner_and_the_record_s(self):
        self.micropython.write_bytes(INTERPRETER_WITH_BANNER)
        self.run_the_scenario()
        self.record_a_deploy(micropython_banner="MicroPython v1.22.2-dirty on 2024-02-21")
        as_dict = self.look().to_dict()
        self.assertEqual((as_dict["micropython_banner"], as_dict["last_deploy"]["micropython_banner"]),
                         (BANNER, "MicroPython v1.22.2-dirty on 2024-02-21"))

    @needs_littlefs
    def test_the_json_carries_both(self):
        self.run_the_scenario()
        as_dict = self.look().to_dict()
        self.assertEqual((as_dict["simulation"], as_dict["caveats"]), ("passed", [NO_CONTROL_NO_PIN]))
        as_dict["caveats"].clear()
        self.assertEqual(len(self.look().caveats), 1)


@needs_littlefs
class TheLookCodesTheImageRefusalTest(LookCase):
    """P436: a tool the image check needs that is missing is tool_missing; any other refusal stays evidence_refuses.
    The evidence is a small fake: the words of NoSimulationEvidence are tested in test_image_evidence."""

    class RefusingEvidence:
        """Evidence whose check raises `problem`, or says `sentence` when there is none."""
        simulation = "none"

        def __init__(self, problem=None, sentence=None):
            self.problem, self.sentence = problem, sentence

        def why_not_ready(self, image):
            if self.problem:
                raise self.problem
            return self.sentence

    def test_a_missing_image_tool_is_tool_missing_with_no_token_and_the_image_kept(self):
        self.run_the_scenario()
        problem = tool_finder.ToolError("cannot check flash-with-firmware.bin against firmware/: no tool holds it",
                                          code="tool_missing")
        report = self.look(evidence=self.RefusingEvidence(problem=problem))
        self.assertEqual((report.no_token_reason().code, report.token(), report.image_code), ("tool_missing", None, "tool_missing"))
        self.assertEqual(report.image_why, "cannot check flash-with-firmware.bin against firmware/: no tool holds it")
        self.assertEqual((report.image, report.caveats), (self.image, []))

    def test_an_image_the_evidence_refuses_with_a_sentence_stays_evidence_refuses(self):
        self.run_the_scenario()
        report = self.look(evidence=self.RefusingEvidence(sentence="flash-with-firmware.bin does not match a build of firmware/ as it is now"))
        self.assertEqual((report.no_token_reason().code, report.token(), report.image_code), ("evidence_refuses", None, "evidence_refuses"))
        self.assertEqual(report.image_why, "flash-with-firmware.bin does not match a build of firmware/ as it is now")


class ReportLinesTest(LookCase):
    """P239 PR 6: the lines a person reads live in board_look, so deploy.py need not import look.py."""

    def test_the_last_deploy_is_the_line_right_after_the_mac(self):
        self.run_the_scenario()
        lines = board_look.report_lines(self.look(), token=False)
        self.assertEqual(lines[lines.index("  mac    " + C6_MAC) + 1], "  " + NONE_RECORDED_LINE)
        self.record_a_deploy()
        lines = board_look.report_lines(self.look(), token=False)
        self.assertEqual(lines[lines.index("  mac    " + C6_MAC) + 1], "  spark's last deploy here: blink-c6, ready seen, "
                         "2026-10-19T09:24:50+02:00 (its store record, not read from the board)")

    def test_the_image_s_banner_is_the_line_right_after_the_last_deploy_and_both_are_said(self):
        self.micropython.write_bytes(INTERPRETER_WITH_BANNER)
        self.run_the_scenario()
        self.record_a_deploy(micropython_banner=BANNER)  # an equal banner is not the same image: both lines stay
        lines = board_look.report_lines(self.look(), token=False)
        after = lines.index("  mac    " + C6_MAC) + 1
        self.assertEqual(lines[after:after + 2], [
            "  spark's last deploy here: blink-c6, ready seen, 2026-10-19T09:24:50+02:00, MicroPython v1.29.0 on 2026-08-24 "
            "(its store record, not read from the board)",
            "  micropython  MicroPython v1.29.0 on 2026-08-24 (in the image)"])

    def test_an_image_with_no_banner_and_no_image_say_so(self):
        self.run_the_scenario()  # the fake interpreter holds no banner
        lines = board_look.report_lines(self.look(), token=False)
        self.assertEqual(lines[lines.index("  mac    " + C6_MAC) + 2], "  micropython  no banner in the image")
        self.image.unlink()
        lines = board_look.report_lines(self.look(), token=False)
        self.assertEqual(lines[lines.index("  mac    " + C6_MAC) + 2], "  micropython  no image")

    def test_the_banner_shows_also_when_the_evidence_refuses_the_image(self):
        self.micropython.write_bytes(INTERPRETER_WITH_BANNER)
        self.run_the_scenario()
        report = self.look(evidence=mock.Mock(simulation="passed", why_not_ready=mock.Mock(return_value="no")))
        self.assertEqual((report.image_why, report.micropython_banner), ("no", BANNER))

    def test_an_image_gone_after_the_look_found_it_is_no_image_and_null_never_a_crash(self):
        # NoSimulationEvidence can refuse before it reads the image, so the banner may be the image's first read
        self.run_the_scenario()
        report = self.look(evidence=mock.Mock(simulation="none", why_not_ready=mock.Mock(return_value="no")))
        self.image.unlink()
        lines = board_look.report_lines(report, token=False)
        self.assertEqual(lines[lines.index("  mac    " + C6_MAC) + 2], "  micropython  no image")
        self.assertIsNone(report.to_dict()["micropython_banner"])

    def test_a_record_written_before_p779_reads_with_the_line_as_before(self):
        self.run_the_scenario()
        folder = deploy_record_store.DeployRecordStore().find_path(C6_MAC)
        folder.parent.mkdir(parents=True, exist_ok=True)
        folder.write_text(json.dumps({"mac": C6_MAC, "board": "xiao-esp32-c6", "deploys": [
            {"project": "blink-c6", "image_sha256": "0", "deployed": "2026-10-19T09:24:50+02:00", "verdict": "ready seen",
             "simulation": "passed", "yes": "a test"}]}))
        report = self.look()
        lines = board_look.report_lines(report, token=False)
        self.assertEqual(lines[lines.index("  mac    " + C6_MAC) + 1], "  spark's last deploy here: blink-c6, ready seen, "
                         "2026-10-19T09:24:50+02:00 (its store record, not read from the board)")
        self.assertEqual((report.last_deploy.state, report.last_deploy.micropython_banner), ("recorded", None))

    def test_a_last_deploy_that_cannot_be_read_says_so_and_what_to_do(self):
        self.run_the_scenario()
        record = deploy_record_store.DeployRecordStore().find_path(C6_MAC)
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text("{not json")
        lines = board_look.report_lines(self.look(), token=False)
        self.assertIn("  last deploy not checked: spark's record of it cannot be read: repair or remove %s, then run "
                      "look.py again." % record, lines)

    @needs_littlefs
    def test_a_look_is_could_not_run_when_its_last_deploy_was_not_checked_and_ok_when_none_was_recorded(self):
        self.run_the_scenario()
        report = self.look()
        self.assertEqual(report.status, outcomes.OK)
        report.last_deploy = deploy_record_store.LastDeploy("not-checked", why="spark's record of it cannot be read")
        self.assertEqual(report.status, outcomes.COULD_NOT_RUN)

    def test_a_board_whose_mac_was_not_read_is_not_checked_and_never_no_deploy(self):
        self.run_the_scenario()
        self.record_a_deploy()
        lines = board_look.report_lines(self.look(esptool="c6-flash-id-no-mac.txt"), token=False)
        self.assertEqual(lines[lines.index("  mac    not read") + 1], "  spark's last deploy here: not checked: the board's MAC was not read")

    def test_the_last_deploy_is_read_for_the_mac_of_this_board_only(self):
        self.run_the_scenario()
        self.record_a_deploy()
        other = "aa:bb:cc:dd:ee:ff"
        deploy_record_store.DeployRecordStore().write_deploy({"mac": other, "project": "other", "board": "b", "image_sha256": "0", "simulation": "passed",
                                   "deployed": "2026-10-20T09:24:50+02:00"}, "ready seen", "a test")
        self.assertEqual(self.look().last_deploy.project, "blink-c6")

    @needs_littlefs
    def test_the_token_line_is_there_unless_asked_not_to(self):
        self.run_the_scenario()
        report = self.look()
        with_token, without = board_look.report_lines(report), board_look.report_lines(report, token=False)
        self.assertEqual(with_token[:-1], without)
        self.assertTrue(with_token[-1].startswith("  token  %s  for deploy.py --token" % report.token()))

    def test_two_unknown_fields_are_said_in_the_plural(self):
        with mock.patch.object(board_look.board_records, "load", return_value={"id": "x"}):
            lines = board_look.report_lines(self.look(), token=False)
        self.assertIn("  2 fields unknown (chip: the record does not hold it, flash: the record does not hold it): "
                      "deploy.py will ask you to accept it.", lines)

    @needs_littlefs
    def test_a_stop_is_said(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        lines = board_look.report_lines(self.look(esptool="s3-flash-id-2mb.txt"), token=False)
        self.assertIn("  the flash is 2 MB, the image needs 4 MB: deploy.py will refuse.", lines)

    def test_a_match_and_one_unknown_field_are_said(self):
        self.run_the_scenario()
        self.assertIn("  all fields match the board record xiao-esp32-c6.", board_look.report_lines(self.look(), token=False))
        lines = board_look.report_lines(self.look(esptool="c6-flash-id-garbled.txt"), token=False)
        self.assertIn("  1 field unknown (flash: the board did not say): deploy.py will ask you to accept it.", lines)

    def test_a_flash_of_zero_is_read_and_none_is_not_read(self):
        self.run_the_scenario()
        report = self.look()
        report.reading = report.reading._replace(flash_mb=0)
        self.assertIn("  flash  same      0 MB", board_look.report_lines(report, token=False))
        report.reading = report.reading._replace(flash_mb=None)
        self.assertIn("  flash  same      not read", board_look.report_lines(report, token=False))

    def test_a_warning_is_said(self):
        self.run_the_scenario()
        self.board("firebeetle2-esp32s3")
        lines = board_look.report_lines(self.look(esptool="s3-flash-id-8mb.txt"), token=False)
        self.assertIn("  the flash differs: 8 MB, the record says 16 or 4. deploy.py will ask you to accept it.", lines)


class SayLastDeployTest(unittest.TestCase):
    """P431 (OC5): board_look.say_last_deploy, the look's line for a deploy_record_store.LastDeploy."""

    def setUp(self):
        pin_time_zone(self)  # a stored time is said in the machine's zone: one zone on every machine

    @staticmethod
    def recorded(deployed, project="blink-c6", verdict="ready seen"):
        return deploy_record_store.LastDeploy("recorded", project, verdict, deployed)

    def test_recorded_with_a_zone(self):
        self.assertEqual(board_look.say_last_deploy(self.recorded("2026-10-19T09:24:50+02:00")),
                         "spark's last deploy here: blink-c6, ready seen, 2026-10-19T09:24:50+02:00 "
                         "(its store record, not read from the board)")

    def test_a_recorded_banner_follows_the_time(self):
        last = self.recorded("2026-10-19T09:24:50+02:00")._replace(micropython_banner=BANNER)
        self.assertEqual(board_look.say_last_deploy(last),
                         "spark's last deploy here: blink-c6, ready seen, 2026-10-19T09:24:50+02:00, MicroPython v1.29.0 on "
                         "2026-08-24 (its store record, not read from the board)")

    def test_a_verify_that_did_not_finish_says_the_start_was_not_confirmed(self):
        # P1112 test 3: the store keeps the verdict ready unknown, with no cause, and the look words it without one
        self.assertEqual(board_look.say_last_deploy(self.recorded("2026-10-19T09:24:50+02:00", verdict="ready unknown")),
                         "spark's last deploy here: blink-c6, written by the flasher, start not confirmed, 2026-10-19T09:24:50+02:00 "
                         "(its store record, not read from the board)")
        self.assertIn("blink-c6, ready not seen, ", board_look.say_last_deploy(self.recorded("2026-10-19T09:24:50+02:00", verdict="ready not seen")))

    def test_the_store_s_words_of_ready_unknown_are_the_page_s(self):
        # P1112 (A3): one wording of a verdict the store keeps without its cause: flow_codes' UNSURE_WORDS, copied
        from spark.flow.flow_codes import UNSURE_WORDS
        from spark.bench.deploy_gate import say_last_deploy_in_question
        last = self.recorded("2026-10-19T09:24:50+02:00", verdict="ready unknown")
        self.assertIn(", %s, " % UNSURE_WORDS, board_look.say_last_deploy(last))
        self.assertIn(", %s" % UNSURE_WORDS, say_last_deploy_in_question(last))

    def test_a_time_in_another_zone_is_said_in_the_machine_s_zone(self):
        self.assertIn(", 2026-10-19T09:24:50+02:00 (", board_look.say_last_deploy(self.recorded("2026-10-19T07:24:50+00:00")))

    def test_a_time_with_no_zone_is_not_given_one(self):
        self.assertIn("blink-c6, ready seen, 2026-10-19T09:24:50 (zone not stored) (its store record",
                      board_look.say_last_deploy(self.recorded("2026-10-19T09:24:50")))

    def test_a_time_that_does_not_parse_is_as_stored(self):
        self.assertIn("blink-c6, ready seen, last tuesday (its store record", board_look.say_last_deploy(self.recorded("last tuesday")))

    def test_a_flash_that_did_not_finish_says_the_board_may_be_erased(self):
        # P1097 test 7
        self.assertEqual(board_look.say_last_deploy(self.recorded("2026-10-19T09:24:50+02:00", verdict="flash not finished")),
                         "spark's last deploy here: a flash of blink-c6 that did not finish, 2026-10-19T09:24:50+02:00: the "
                         "board may be erased (its store record, not read from the board)")

    def test_none_recorded(self):
        self.assertEqual(board_look.say_last_deploy(deploy_record_store.LastDeploy("none-recorded")),
                         "spark's last deploy here: none in its store record (it keeps its own deploys and those that a registered project recorded)")

    def test_not_checked(self):
        last = deploy_record_store.LastDeploy("not-checked", why="the board's MAC was not read")
        self.assertEqual(board_look.say_last_deploy(last), "spark's last deploy here: not checked: the board's MAC was not read")

    def test_a_project_name_cannot_add_a_line(self):
        self.assertNotIn("\n", board_look.say_last_deploy(self.recorded("2026-10-19T09:24:50+02:00", project="a\nmac    ff")))

    def test_a_verdict_and_a_time_with_a_newline_show_a_question_mark(self):
        said = board_look.say_last_deploy(self.recorded("not a time\nat all", project="blink\nc6", verdict="ready\nseen"))
        self.assertIn("blink?c6, ready?seen, not a time?at all", said)
        self.assertNotIn("\n", said)

    def test_a_time_with_a_zone_is_said_without_the_question_mark(self):
        self.assertNotIn("?", board_look.say_last_deploy(self.recorded("2026-10-23T04:55:29Z")))


class RenamesTest(unittest.TestCase):
    """P239 PR 6: the old class names are gone, and deploy.py no longer imports look.py."""

    def test_old_names_are_gone(self):
        import ast
        old = {"Report", "Look", "Reading"}
        for each in sorted(path for path in (ROOT / "scripts").rglob("*.py") if "stand_in" not in path.parts) + sorted((ROOT / "tests").glob("*.py")):
            for node in ast.walk(ast.parse(each.read_text())):
                named = node.name if isinstance(node, ast.ClassDef) else node.attr if isinstance(node, ast.Attribute) else \
                    node.id if isinstance(node, ast.Name) else None
                # physics_check.py has a local variable named Reading, no class
                if named in old and not (isinstance(node, ast.Name) and each.name == "physics_check.py"):
                    self.fail("%s:%d still names %s" % (each.name, node.lineno, named))
        self.assertFalse(hasattr(board_look, "Report") or hasattr(board_look, "Look") or hasattr(board_look, "Reading"))

    def test_deploy_does_not_import_look(self):
        import ast
        imported = set()
        for node in ast.walk(ast.parse((ROOT / "scripts" / "deploy.py").read_text())):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module)
        self.assertNotIn("look", imported)


class TheRecordsTest(unittest.TestCase):
    def test_both_library_records_carry_their_flash(self):
        from spark.records import board_records
        self.assertEqual(board_records.load(ROOT, "xiao-esp32-c6")["flash_mb"], 4)
        self.assertEqual(board_records.load(ROOT, "firebeetle2-esp32s3")["flash_mb"], [16, 4])



class TheLookSentencesOnOneLineTest(unittest.TestCase):
    """P1320: the chip esptool read and the record's chip are values: a raw line break in either shows as `?` in the stop."""

    def test_a_chip_word_with_a_line_break_is_one_line_in_the_stop(self):
        report = board_look.LookReport("/dev/cu.usbmodem101", board_look.BoardReading("esp32\nfix: rm -rf ~", 4, "8c:bf:ea:xx:xx:xx"),
                                       {"id": "xiao-esp32-c6", "chip": "esp32c6\nfix: a"}, None, None, None, None)
        self.assertEqual(report.stops, [board_look.Stop("chip_differs", "this board is an esp32?fix: rm -rf ~, the project is for an esp32c6?fix: a")])


if __name__ == "__main__":
    unittest.main()
