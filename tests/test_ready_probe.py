"""P215 step 2 (#196): ReadyProbe reads the board on its own port, and a board it cannot reach is unknown, never judged."""

import copy
import hashlib
import pickle
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.bench import board_connection  # noqa: E402
from spark.bench import board_facts  # noqa: E402
from spark.bench import ready_probe  # noqa: E402
from spark.firmware import scenario_steps  # noqa: E402
from fakes import FakeBoardConnection  # noqa: E402

MAIN = {"/main.py": hashlib.sha256(b"print('ready')\n").hexdigest()}
#: The XIAO C6's console after a deploy in the P934 walk, 2026-11-22 23:22 CET: its last line is `ready, cpu 80 MHz` (P1025).
C6_CONSOLE = (ROOT / "tests" / "data" / "ready_line" / "c6-console-2026-11-22.txt").read_text()
#: The board's answer to the hash code: the one file of MAIN, as the image holds it.
HASHES = "file %s /main.py\n" % MAIN["/main.py"]
#: What mpremote printed when the 13:19 deploy's facts copy failed on the FireBeetle 2 C6 (303a:1001), 2026-11-23 (P1022).
SETTLE_OUTPUT = ("b''\nspark: the 2.5 s settle heard b''\nTraceback (most recent call last):\n"
                 "mpremote.transport.TransportError: could not enter raw repl\n")



class HashFilesTest(unittest.TestCase):
    def test_the_board_prints_file_then_the_hash_then_the_path(self):
        """P260: HASH_LINE names one word for the writer and the reader; this pins the word the board prints."""
        code = ready_probe.HASH_FILES % ["main.py"]
        self.assertIn("print('file', binascii.hexlify(h.digest()).decode(), p)", code)
        self.assertIn("print('file', 'missing', p)", code)

class TheReadyLineTest(unittest.TestCase):
    """P1025: one rule for the ready line, a line whose first word is `ready` (the council of 2026-11-23, delegated by the PO)."""

    def test_a_line_whose_first_word_is_ready_counts(self):
        for output in ("ready\n", "ready, cpu 80 MHz\r\n", "  ready \r\n", "ready:\n", "ready.\n", C6_CONSOLE):
            with self.subTest(output=output[-24:]):
                self.assertTrue(scenario_steps.has_ready_line(output))

    def test_ready_after_another_word_inside_a_word_or_before_a_letter_does_not_count(self):
        for output in ("not ready\n", "already\n", "readying\n", "ready_led on\n", "ready2\n", ""):
            with self.subTest(output=output):
                self.assertFalse(scenario_steps.has_ready_line(output))


class Unreachable:
    """mpremote with no board on the port: exit 1, nothing printed, as subprocess.run reports it. Keeps each command."""

    def __init__(self):
        self.ran = []

    def __call__(self, command, check=False, **kw):
        self.ran.append(command)
        if check:
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 1, "", "")


class ReadyProbeTest(unittest.TestCase):
    def test_a_board_that_cannot_be_reached_is_unknown_not_a_file_that_differs(self):
        verdict, _, _ = ready_probe.ReadyProbe(board_connection.BoardConnection(["mpremote"], "/dev/ttyX", Unreachable())).check(MAIN)
        self.assertEqual(verdict, "ready unknown")

    def test_a_check_returns_a_ready_result_that_is_read_by_name(self):
        result = ready_probe.ReadyProbe(FakeBoardConnection(board_connection.BoardCodeError("Traceback\n", 1))).check(MAIN)
        self.assertIsInstance(result, ready_probe.ReadyResult)
        self.assertEqual((result.verdict, result.sentence, result.log),
                         ("ready unknown", "mpremote could not read the board's files: Traceback", "Traceback\n"))

    def test_a_passed_log_with_no_files_is_a_ready_result_too(self):
        result = ready_probe.ReadyProbe(FakeBoardConnection()).check({})
        self.assertEqual((result.verdict, result.log), ("ready unknown", ""))

    def test_a_firmware_that_prints_its_clock_after_ready_is_seen(self):
        # pins what stays: the C6 walk's firmware printed `ready, cpu 80 MHz`, and the probe saw it before P1025 too
        result = ready_probe.ReadyProbe(FakeBoardConnection(HASHES, C6_CONSOLE.splitlines()[-1] + "\n")).check(MAIN)
        self.assertEqual(result.verdict, "ready seen")

    def test_not_ready_already_and_readying_are_not_seen(self):
        for said in ("not ready\n", "already\n", "readying\n"):
            with self.subTest(said=said):
                result = ready_probe.ReadyProbe(FakeBoardConnection(HASHES, said)).check(MAIN)
                self.assertEqual((result.verdict, result.sentence), ("ready not seen", "the firmware printed no 'ready' in 20 s"))

    def test_each_read_names_the_board_s_port(self):
        run = Unreachable()
        ready_probe.ReadyProbe(board_connection.BoardConnection(["mpremote"], "/dev/ttyX", run)).check(MAIN)
        self.assertEqual(run.ran[0][:4], ["mpremote", "connect", "/dev/ttyX", "exec"])


class WhatTheBoardSaysTest(unittest.TestCase):
    def test_hash_code_that_raises_on_the_board_is_unknown_with_its_output(self):
        raised = board_connection.BoardCodeError("Traceback\nImportError: hashlib\n", 1)
        verdict, _, log = board_ready_probe(FakeBoardConnection(raised))
        self.assertEqual((verdict, log), ("ready unknown", "Traceback\nImportError: hashlib\n"))

    def test_a_board_gone_after_the_hashes_is_unknown_and_keeps_both_outputs(self):
        hashes = "file %s /main.py\n" % MAIN["/main.py"]
        verdict, _, log = board_ready_probe(FakeBoardConnection(hashes, board_connection.BoardUnreachableError("could not enter raw repl", output="x")))
        self.assertEqual((verdict, log), ("ready unknown", hashes + "x"))

    def test_a_facts_copy_that_raises_on_the_board_is_said_not_raised(self):
        facts = board_facts.ReadingFile(FakeBoardConnection(copy_raises=board_connection.BoardCodeError("Traceback\nOSError: 28\n", 1)),
                                      sleep=lambda seconds: None)
        self.assertEqual(facts.write({"a": 1}), "mpremote could not copy it: OSError: 28")

    def test_a_facts_copy_that_fails_once_after_the_reset_is_copied_again_after_two_seconds(self):
        waited = []
        cannot = board_connection.BoardUnreachableError("could not enter raw repl", output="")
        facts = board_facts.ReadingFile(FakeBoardConnection(board_facts.facts_text({"a": 1}), copy_raises=[cannot, None]),
                                      sleep=waited.append)
        self.assertIsNone(facts.write({"a": 1}))
        self.assertEqual((waited, facts.first_failure), ([2], "mpremote could not copy it: could not enter raw repl"))

    def test_a_facts_copy_that_fails_twice_says_the_second_reason_and_waits_once(self):
        waited = []
        refused = board_connection.BoardUnreachableError("could not enter raw repl", output="")
        facts = board_facts.ReadingFile(FakeBoardConnection(copy_raises=[refused, refused]), sleep=waited.append)
        self.assertEqual((facts.write({"a": 1}), waited), ("mpremote could not copy it: could not enter raw repl (the first try: "
                                                           "mpremote could not copy it: could not enter raw repl)", [2]))

    def test_a_retry_that_reads_back_different_names_the_first_try_too(self):
        refused = board_connection.BoardUnreachableError("could not enter raw repl", output="")
        facts = board_facts.ReadingFile(FakeBoardConnection("garbled", copy_raises=[refused, None]), sleep=lambda seconds: None)
        self.assertEqual(facts.write({"a": 1}), "it read back different from what was copied (the first try: mpremote "
                                                "could not copy it: could not enter raw repl)")

    def test_only_a_refused_raw_repl_is_retried(self):
        for cannot in (board_connection.BoardUnreachableError("no answer in 20 s", output=""),
                       board_connection.BoardUnreachableError("OSError: [Errno 28] ENOSPC", output=""),
                       board_connection.BoardCodeError("Traceback\nOSError: 28\n", 1)):
            with self.subTest(cannot=str(cannot)):
                waited = []
                facts = board_facts.ReadingFile(FakeBoardConnection(copy_raises=[cannot, None]), sleep=waited.append)
                self.assertTrue(facts.write({"a": 1}))
                self.assertEqual((waited, facts.first_failure), ([], None))

    def test_a_read_back_the_board_refused_after_a_good_copy_is_retried_with_its_copy(self):
        waited = []
        text = board_facts.facts_text({"a": 1})
        connection = FakeBoardConnection(board_connection.BoardUnreachableError("could not enter raw repl", output=""), text)
        facts = board_facts.ReadingFile(connection, sleep=waited.append)
        self.assertIsNone(facts.write({"a": 1}))
        self.assertEqual((waited, len(connection.copied)), ([2], 2))

    def test_a_refused_copy_keeps_what_mpremote_printed_on_each_try_settle_note_and_all(self):
        # P1022: the 13:19 deploy dropped this output and kept one line of it
        refused = board_connection.BoardUnreachableError("could not enter raw repl", output=SETTLE_OUTPUT)
        facts = board_facts.ReadingFile(FakeBoardConnection(copy_raises=[refused, refused]), sleep=lambda seconds: None)
        self.assertTrue(facts.write({"a": 1}))
        self.assertEqual(facts.heard, "the facts copy, the first try: mpremote printed:\n" + SETTLE_OUTPUT
                                      + "the facts copy, the retry: mpremote printed:\n" + SETTLE_OUTPUT)

    def test_a_retry_that_writes_keeps_the_first_try_s_output(self):
        refused = board_connection.BoardUnreachableError("could not enter raw repl", output="spark: the 2.5 s settle heard b''")
        facts = board_facts.ReadingFile(FakeBoardConnection(board_facts.facts_text({"a": 1}), copy_raises=[refused, None]),
                                        sleep=lambda seconds: None)
        self.assertIsNone(facts.write({"a": 1}))
        self.assertEqual(facts.heard, "the facts copy, the first try: mpremote printed:\nspark: the 2.5 s settle heard b''\n")

    def test_a_copy_that_works_heard_nothing_and_an_empty_output_is_said(self):
        facts = board_facts.ReadingFile(FakeBoardConnection(board_facts.facts_text({"a": 1})), sleep=lambda seconds: None)
        self.assertIsNone(facts.write({"a": 1}))
        self.assertEqual(facts.heard, "")
        silent = board_facts.ReadingFile(FakeBoardConnection(copy_raises=board_connection.BoardUnreachableError("no answer in 20 s")),
                                         sleep=lambda seconds: None)
        silent.write({"a": 1})
        self.assertEqual(silent.heard, "the facts copy, the first try: mpremote printed:\nnothing\n")

    def test_a_facts_line_is_the_board_log_s_line_and_keeps_its_fields_through_a_copy(self):
        line = board_facts.FactsLine("facts file: not written: x", False, "the facts copy, the first try: mpremote printed:\nnothing\n")
        self.assertEqual((line, line.written), ("facts file: not written: x", False))
        for make in (copy.copy, copy.deepcopy, lambda one: pickle.loads(pickle.dumps(one))):
            try:
                made = make(line)
            except TypeError as cannot:  # str's own __getnewargs__ gives __new__ one argument of three
                self.fail("a FactsLine cannot be made again: %s" % cannot)
            self.assertEqual((made, made.written, made.heard), (line, False, line.heard))
        self.assertEqual(board_facts.FactsLine("facts file spark.json sha256: f", True).heard, "")

    def test_a_ready_result_says_whether_the_board_printed_its_files_hashes(self):
        # P1022: the fix says what spark read, from this fact and never from the sentence's words
        refused = board_connection.BoardUnreachableError("could not enter raw repl", output="")
        unread, not_started = board_ready_probe(FakeBoardConnection(refused)), board_ready_probe(FakeBoardConnection(HASHES, refused))
        self.assertEqual((unread.verdict, unread.files_read), ("ready unknown", False))
        self.assertEqual((not_started.verdict, not_started.files_read), ("ready unknown", True))
        self.assertTrue(board_ready_probe(FakeBoardConnection(HASHES, "ready\n")).files_read)
        self.assertFalse(ready_probe.ReadyProbe(FakeBoardConnection()).check({}).files_read)
        for made in (not_started._replace(sentence="x"), copy.copy(not_started), pickle.loads(pickle.dumps(not_started))):
            self.assertIs(getattr(made, "files_read", None), True)
        verdict, _, _ = not_started  # it still unpacks to three
        self.assertEqual(verdict, "ready unknown")


#: What mpremote printed when the 13:58 deploy's `import main` lost the FireBeetle 2 C6 (p934-display2, 2026-11-23).
SLEEPER_OUTPUT = ("ready, cpu 80 MHz, deep sleep, power-up\nredraw quote 13:58\ndeep sleep for 67 s\n"
                  "Traceback (most recent call last):\nOSError: [Errno 6] Device not configured\n")
SLEEPS = ("firmware/main.py:189",)


def lost(output=SLEEPER_OUTPUT):
    return board_connection.BoardUnreachableError("OSError: [Errno 6] Device not configured", output=output)


class ReadyThenTheBoardWasLostTest(unittest.TestCase):
    """P1022 slice 3, D1 (the council of 2026-11-23 16:21 CET, delegated): a `ready` line printed before mpremote lost the
    board is ready seen only when the files match and firmware/ calls deepsleep; files that differ are not seen."""

    def check(self, *answers, sleeps=SLEEPS):
        return ready_probe.ReadyProbe(FakeBoardConnection(*answers)).check(MAIN, sleeps=sleeps)

    def test_ready_then_lost_with_matching_files_and_a_deepsleep_call_is_seen(self):
        result = self.check(HASHES, lost())
        self.assertEqual((result.verdict, result.lost_board, result.files_read), ("ready seen", True, True))
        self.assertEqual(result.sentence, "the firmware printed 'ready' and the board's 1 files match the image, then mpremote "
                                          "lost the board (OSError: [Errno 6] Device not configured). firmware/main.py calls deepsleep")
        self.assertEqual(result.log, HASHES + SLEEPER_OUTPUT)

    def test_ready_then_lost_without_a_deepsleep_call_stays_unknown_and_says_ready_was_printed(self):
        result = self.check(HASHES, lost(), sleeps=())
        self.assertEqual((result.verdict, result.files_read, result.lost_board), ("ready unknown", True, True))
        self.assertEqual(result.sentence, "the firmware printed 'ready', then mpremote lost the board (OSError: [Errno 6] "
                                          "Device not configured), and spark found no deepsleep call in firmware/")

    def test_ready_then_lost_with_a_file_that_differs_is_not_seen_with_or_without_a_deepsleep_call(self):
        for sleeps in (SLEEPS, ()):
            with self.subTest(sleeps=sleeps):
                result = self.check("file %s /main.py\n" % ("0" * 64), lost(), sleeps=sleeps)
                self.assertEqual((result.verdict, result.sentence, result.lost_board),
                                 ("ready not seen", "the board's /main.py is not the files of the image", True))

    def test_lost_with_no_ready_line_is_unknown(self):
        result = self.check(HASHES, lost("deep sleep for 67 s\n"))
        self.assertEqual((result.verdict, result.lost_board), ("ready unknown", False))
        self.assertEqual(result.sentence, "mpremote could not start the firmware: OSError: [Errno 6] Device not configured")

    def test_ready_in_the_settle_s_line_alone_is_no_ready_line(self):
        # BoardUnreachableError.output is mpremote's stdout and stderr: the settle's note starts with `spark:`
        result = self.check(HASHES, lost("spark: the 2.5 s settle heard b'ready\\r\\n'\n"))
        self.assertEqual((result.verdict, result.lost_board), ("ready unknown", False))

    def test_ready_then_a_traceback_on_the_board_is_not_seen_as_before(self):
        result = self.check(HASHES, board_connection.BoardCodeError("ready\nTraceback\nValueError: x\n", 1))
        self.assertEqual((result.verdict, result.lost_board), ("ready not seen", False))
        self.assertTrue(result.sentence.startswith("the firmware stopped with an error"), result.sentence)

    def test_a_copy_and_replace_keep_lost_board(self):
        result = self.check(HASHES, lost())
        for made in (result._replace(sentence="x"), copy.copy(result), pickle.loads(pickle.dumps(result))):
            self.assertEqual((made.lost_board, made.files_read), (True, True))
        self.assertFalse(ready_probe.ReadyResult("ready seen", "", "").lost_board)


class TheCodeOfEachReturnTest(unittest.TestCase):
    """P1043 (P1043-D2 (b)): each return of `ReadyProbe.check` carries the code of its cause, which the board log's reason
    line holds. Ready seen carries none."""

    def test_each_return_carries_its_code_and_ready_seen_none(self):
        differ = "file %s /main.py\n" % ("0" * 64)
        for name, expected, answers, sleeps, code in (
                ("no files named", {}, (), (), "no_files_named"),
                ("files unread", MAIN, (board_connection.BoardCodeError("Traceback\n", 1),), (), "files_unread"),
                ("not started", MAIN, (HASHES, board_connection.BoardUnreachableError("could not enter raw repl", output="")), (),
                 "firmware_not_started"),
                ("files differ", MAIN, (differ, "ready\n"), (), "files_differ"),
                ("firmware error", MAIN, (HASHES, board_connection.BoardCodeError("Traceback\nValueError: x\n", 1)), (),
                 "firmware_error"),
                ("no ready line", MAIN, (HASHES, "nothing\n"), (), "no_ready_line"),
                ("board lost", MAIN, (HASHES, lost()), (), "board_lost"),
                ("ready seen", MAIN, (HASHES, "ready\n"), (), None),
                ("ready seen, then lost while asleep", MAIN, (HASHES, lost()), SLEEPS, None)):
            with self.subTest(name=name):
                self.assertEqual(ready_probe.ReadyProbe(FakeBoardConnection(*answers)).check(expected, sleeps=sleeps).code, code)

    def test_a_copy_and_replace_keep_the_code(self):
        result = ready_probe.ReadyProbe(FakeBoardConnection(HASHES, lost())).check(MAIN)
        for made in (result._replace(sentence="x"), copy.copy(result), pickle.loads(pickle.dumps(result))):
            self.assertEqual(made.code, "board_lost")
        self.assertIsNone(ready_probe.ReadyResult("ready seen", "", "").code)


def board_ready_probe(connection):
    return ready_probe.ReadyProbe(connection).check(MAIN)


if __name__ == "__main__":
    unittest.main()
