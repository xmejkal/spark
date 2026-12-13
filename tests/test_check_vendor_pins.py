"""
Proof that the vendor check bites, and that it fails loudly when it cannot look.

This is the only check in the plugin that looks outside the project, which gives it a failure
mode none of the others have: the thing it compares against can be unreachable. A tool that
silently degrades to "no news is good news" the moment a fetch fails is worse than no tool,
because it still prints a tick and everybody believes it. So the tests below spend as much
effort on the refusals as on the detections.

The error class it exists for is a transcription. Someone reads a pinout and types numbers into
JSON, and every other check then compares things TO that file — so a wrong number is invisible
to all of them: the firmware, the board and the simulator agree, and all three are wrong
together. `D3 = GPIO3` is the canonical instance and is asserted here.

    python3 -m unittest discover -s tests
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_vendor_pins  # noqa: E402
from spark.checks import vendor_pins_check  # noqa: E402
import golden_checks  # noqa: E402

#: A believable fragment of an Espressif variant header, including the forms that are NOT
#: silkscreen labels and must not be demanded of a board file.
HEADER = """
#define USB_VID 0x3343
static const uint8_t TX = 43;
static const uint8_t RX = 44;
static const uint8_t SDA = 1;
static const uint8_t D3 = 38;
static const uint8_t D13 = 21;
static const uint8_t LED_BUILTIN = D13;
static const uint8_t T1 = 1;
static const uint8_t T2 = 2;
"""


class ABoardFileTheCheckCannotReadTest(unittest.TestCase):
    """P688: a file that is not there, or not JSON, is a could-not-run entry with its code, never a traceback."""

    def test_a_missing_file_and_a_file_that_is_not_json_are_unchecked_with_their_codes(self):
        import tempfile
        from pathlib import Path
        from spark.checks import vendor_pins_check
        folder = Path(tempfile.mkdtemp())
        gone, broken = folder / "gone.json", folder / "broken.json"
        broken.write_text("{")
        missing = vendor_pins_check.check_board(gone, True, "")
        not_json = vendor_pins_check.check_board(broken, True, "")
        self.assertEqual((missing["status"], missing["code"], str(missing["reason"])), ("could-not-run", "board_file_missing", "no board file at %s" % gone))
        self.assertEqual((not_json["status"], not_json["code"]), ("could-not-run", "record_file_broken"))
        self.assertTrue(str(not_json["reason"]).startswith("broken.json is not JSON: "))

class ParsingTest(unittest.TestCase):
    def test_it_reads_the_pin_aliases_and_ignores_the_rest(self):
        pins = vendor_pins_check.parse_pins(HEADER)
        self.assertEqual(pins["D3"], 38)
        self.assertEqual(pins["D13"], 21)
        self.assertEqual(pins["SDA"], 1)
        # `#define`s are not pin aliases, and an alias of an alias has no number of its own.
        self.assertNotIn("USB_VID", pins)
        self.assertNotIn("LED_BUILTIN", pins)

    def test_a_header_it_cannot_parse_yields_nothing_rather_than_a_guess(self):
        self.assertEqual(vendor_pins_check.parse_pins("/* no pins here */"), {})


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.vendor = vendor_pins_check.parse_pins(HEADER)

    def test_the_silkscreen_read_as_a_gpio_number_is_caught(self):
        # The whole reason this check exists. D3 is GPIO38; reading the label as the number
        # gives GPIO3, which is a real pin on a real chip and therefore silent everywhere else.
        problems, compared, *_ = vendor_pins_check.compare({"pins": {"D3": 3}}, self.vendor)
        self.assertEqual(len(problems), 1)
        self.assertIn("GPIO3 in the board file but GPIO38", problems[0])
        self.assertEqual(compared, 1)

    def test_a_correct_map_is_silent(self):
        problems, compared, *_ = vendor_pins_check.compare(
            {"pins": {"D3": 38, "D13": 21, "SDA": 1}}, self.vendor)
        self.assertEqual(problems, [])
        self.assertEqual(compared, 3)

    def test_a_label_the_vendor_never_defines_is_caught(self):
        problems, *_ = vendor_pins_check.compare({"pins": {"INVENTED": 15}}, self.vendor)
        self.assertEqual(len(problems), 1)
        self.assertIn("defines no pin called", problems[0])

    def test_an_unrecorded_vendor_pin_is_noted_but_is_not_a_failure(self):
        # Not knowing about a pin is worth reporting; it is not a wrong pin map.
        problems, _, missing, *_ = vendor_pins_check.compare({"pins": {"D3": 38}}, self.vendor)
        self.assertEqual(problems, [])
        self.assertIn("SDA", missing)
        # Touch-sensor aliases and LED_BUILTIN are not silkscreen labels; demanding them would
        # make every board file noisy for no gain.
        self.assertNotIn("T1", missing)
        self.assertNotIn("LED_BUILTIN", missing)


    def test_a_label_that_is_its_own_gpio_number_is_held_to_it_and_said(self):
        problems, compared, _, by_number, unclear = vendor_pins_check.compare(
            {"pins": {"4": 4, "SDA": 1}}, self.vendor)
        self.assertEqual((problems, compared, by_number, unclear), ([], 1, ["4"], []))

    def test_a_number_label_on_another_gpio_is_caught(self):
        problems, compared, _, by_number, _ = vendor_pins_check.compare({"pins": {"4": 5}}, self.vendor)
        self.assertEqual(problems, ["4 = GPIO5 in the board file, but a label that is a number names its own GPIO, GPIO4. "
                                    "Fix the number, or name the label as the silkscreen prints it."])
        self.assertEqual((compared, by_number), (0, []))

    def test_a_unicode_digit_is_no_number_label(self):
        problems, *_ = vendor_pins_check.compare({"pins": {"\u00b2": 2}}, self.vendor)
        self.assertIn("defines no pin called", problems[0])


#: The d1_mini32 shape: the header names D3 and D4 as other GPIOs, and D21 as the same one.
D_NAMES_HEADER = """
static const uint8_t SDA = 21;
static const uint8_t D3 = 17;
static const uint8_t D4 = 16;
static const uint8_t D21 = 21;
"""


class ANumberLabelBesideADNameTest(unittest.TestCase):
    def setUp(self):
        self.vendor = vendor_pins_check.parse_pins(D_NAMES_HEADER)

    def _board(self, pins):
        directory = Path(tempfile.mkdtemp())
        (directory / "boards").mkdir()
        (directory / ".spark" / "cache").mkdir(parents=True)
        (directory / ".spark" / "cache" / "v.pins_arduino.h").write_text(D_NAMES_HEADER)
        path = directory / "boards" / "d1-mini32.json"
        path.write_text(json.dumps({"pins": pins, "vendor": {"arduino_variant": "v"}}))
        return path

    def test_a_number_label_whose_d_name_is_another_gpio_could_not_run(self):
        path = self._board({"3": 3})
        result = vendor_pins_check.check_board(path, offline=True, repo="x/y")
        self.assertEqual((result["status"], result["code"]), ("could-not-run", "number_label_unclear"))
        self.assertEqual(str(result["reason"]),
                         "3 is labelled by its GPIO number, but the vendor's header names D3 as GPIO17, so the check "
                         "cannot tell whether the silkscreen prints 3 or D3")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(check_vendor_pins.main(["--offline", str(path)]), check_vendor_pins.EXIT_COULD_NOT_RUN)
        self.assertIn("could not run: 3 is labelled by its GPIO number", out.getvalue())

    def test_a_number_label_with_a_leading_zero_reads_the_same_d_name(self):
        result = vendor_pins_check.check_board(self._board({"04": 4}), offline=True, repo="x/y")
        self.assertEqual((result["status"], result["code"]), ("could-not-run", "number_label_unclear"))
        self.assertEqual(str(result["reason"]),
                         "04 is labelled by its GPIO number, but the vendor's header names D4 as GPIO16, so the check "
                         "cannot tell whether the silkscreen prints 04 or D4")

    def test_a_number_label_with_no_d_name_passes(self):
        result = vendor_pins_check.check_board(self._board({"21": 21}), offline=True, repo="x/y")
        self.assertEqual((result["status"], result["by_number"], result["compared"]), ("ok", ["21"], 0))

    def test_a_d_name_on_the_same_gpio_is_not_unclear(self):
        problems, _, _, by_number, unclear = vendor_pins_check.compare({"pins": {"21": 21}}, self.vendor)
        self.assertEqual((problems, by_number, unclear), ([], ["21"], []))

    def test_a_wrong_number_is_a_mismatch_before_it_is_unclear(self):
        result = vendor_pins_check.check_board(self._board({"3": 17}), offline=True, repo="x/y")
        self.assertEqual(result["status"], "mismatch")

    def test_every_board_has_the_by_number_key(self):
        result = vendor_pins_check.check_board(self._board({"SDA": 21}), offline=True, repo="x/y")
        self.assertEqual(result["by_number"], [])


#: The nine lines of DFRobot's dfrobot_beetle_esp32c6/pins_arduino.h that name pins (P735's walk, tag 3.3.12).
BEETLE_C6_HEADER = """
static const uint8_t LED_BUILTIN = 15;
static const uint8_t TX = 16;
static const uint8_t RX = 17;
static const uint8_t SDA = 19;
static const uint8_t SCL = 20;
static const uint8_t SS = 4;
static const uint8_t MOSI = 22;
static const uint8_t MISO = 21;
static const uint8_t SCK = 23;
"""


class TheWalkedBeetleTest(unittest.TestCase):
    def test_the_dfr1117_record_passes_against_its_header(self):
        walked = ROOT / "docs/discovery/2026-11-10-p735-dfrobot-records/walk/dfr1117/beetle-esp32-c6.json"
        directory = Path(tempfile.mkdtemp())
        (directory / "boards").mkdir()
        (directory / ".spark" / "cache").mkdir(parents=True)
        (directory / ".spark" / "cache" / "dfrobot_beetle_esp32c6.pins_arduino.h").write_text(BEETLE_C6_HEADER)
        path = directory / "boards" / walked.name
        path.write_text(walked.read_text())
        result = vendor_pins_check.check_board(path, offline=True, repo="x/y")
        self.assertEqual((result["status"], result["compared"], len(result["by_number"])), ("ok", 8, 11), result)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(check_vendor_pins.main(["--offline", str(path)]), check_vendor_pins.EXIT_OK)
        self.assertIn("note: 4, 5, 6, 7, 16, 17, 19, 20, 21, 22, 23 are labelled by their GPIO number.", out.getvalue())


class ARefusalIsNotAPass(unittest.TestCase):
    """
    Every way this check can fail to look must be distinguishable from finding nothing.

    `status` is the contract. "ok" means it compared and agreed; "could-not-run" means it never
    compared at all, and the exit codes differ so a caller that reads only the code can still
    tell those apart.
    """

    def _board_file(self, contents):
        directory = Path(tempfile.mkdtemp())
        (directory / "boards").mkdir()
        path = directory / "boards" / "someboard.json"
        path.write_text(json.dumps(contents))
        return path

    def test_a_board_that_names_no_vendor_source_cannot_be_checked(self):
        path = self._board_file({"pins": {"D3": 38}})
        result = vendor_pins_check.check_board(path, offline=True, repo="x/y")
        self.assertEqual(result["status"], "could-not-run")
        self.assertIn("arduino_variant", result["reason"])
        self.assertEqual(result["reason"].code, "no_vendor_variant")  # P693

    def test_offline_with_no_cache_refuses_rather_than_passing(self):
        path = self._board_file({"pins": {"D3": 38}, "vendor": {"arduino_variant": "nope"}})
        result = vendor_pins_check.check_board(path, offline=True, repo="x/y")
        self.assertEqual(result["status"], "could-not-run")
        self.assertIn("no cached header", result["reason"])
        self.assertEqual(result["reason"].code, "no_cached_header")  # P693

    def test_a_projects_own_copy_of_a_shipped_board_is_checked_against_the_plugins_cache(self):
        # P10: the override you are told to make for a verified board found no cache beside
        # itself and switched the check off. The irrigation project, 2026-09-29: `????`.
        shipped = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        path = self._board_file(shipped)
        result = vendor_pins_check.check_board(path, offline=True, repo="")
        self.assertEqual(result["status"], "ok", result.get("reason"))
        self.assertIn("cache", result["source"])
        wrong = dict(shipped, pins=dict(shipped["pins"], D3=3))
        self.assertEqual(vendor_pins_check.check_board(self._board_file(wrong), offline=True, repo="")["status"], "mismatch",
                         "and a wrong pin in the copy is still caught")

    def test_a_cached_header_is_used_and_said_so(self):
        path = self._board_file({"pins": {"D3": 38}, "vendor": {"arduino_variant": "v"}})
        cache = path.parent.parent / ".spark" / "cache"
        cache.mkdir(parents=True)
        (cache / "v.pins_arduino.h").write_text(HEADER)

        result = vendor_pins_check.check_board(path, offline=True, repo="x/y")
        self.assertEqual(result["status"], "ok")
        self.assertIn("cache", result["source"])

    def test_a_cached_header_still_catches_a_wrong_pin(self):
        path = self._board_file({"pins": {"D3": 3}, "vendor": {"arduino_variant": "v"}})
        cache = path.parent.parent / ".spark" / "cache"
        cache.mkdir(parents=True)
        (cache / "v.pins_arduino.h").write_text(HEADER)

        result = vendor_pins_check.check_board(path, offline=True, repo="x/y")
        self.assertEqual(result["status"], "mismatch")

    def test_the_exit_codes_tell_the_three_outcomes_apart(self):
        self.assertNotEqual(check_vendor_pins.EXIT_OK, check_vendor_pins.EXIT_MISMATCH)
        self.assertNotEqual(check_vendor_pins.EXIT_MISMATCH, check_vendor_pins.EXIT_COULD_NOT_RUN)
        self.assertNotEqual(check_vendor_pins.EXIT_OK, check_vendor_pins.EXIT_COULD_NOT_RUN)


class TheRealBoardsAgreeWithTheirVendors(unittest.TestCase):
    """The boards this plugin ships, against the headers cached beside them."""

    def test_every_shipped_board_matches_its_vendor_header(self):
        for path in sorted((ROOT / "boards").glob("*.json")):
            board = json.loads(path.read_text())
            if not (board.get("vendor") or {}).get("arduino_variant"):
                continue
            with self.subTest(board=path.stem):
                result = vendor_pins_check.check_board(path, offline=True, repo="x/y")
                if result["status"] == "could-not-run":
                    self.skipTest("no cached header for %s" % path.stem)
                self.assertEqual(result["status"], "ok", result.get("problems"))



class TheExitCodeTellsTheThreeApartTest(unittest.TestCase):
    """
    P42. `main` never ran in this suite, so a mutation that made a refusal read as a pass stayed
    green — in the one check whose whole job is to catch a board file that disagrees with its
    vendor.
    """

    def _exit(self, *boards):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return check_vendor_pins.main(["--offline", *boards])

    def test_a_board_that_agrees_with_its_vendor_exits_ok(self):
        self.assertEqual(self._exit(str(ROOT / "boards" / "firebeetle2-esp32s3.json")), check_vendor_pins.EXIT_OK)

    def test_a_board_naming_no_vendor_source_exits_could_not_run(self):
        import json
        import tempfile
        root = Path(tempfile.mkdtemp())
        (root / "boards").mkdir()
        path = root / "boards" / "mystery.json"
        path.write_text(json.dumps({"pins": {"D3": 38}}))
        self.assertEqual(self._exit(str(path)), check_vendor_pins.EXIT_COULD_NOT_RUN)

    def test_a_board_that_disagrees_exits_mismatch(self):
        import json
        import tempfile
        shipped = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        root = Path(tempfile.mkdtemp())
        (root / "boards").mkdir()
        path = root / "boards" / "wrong.json"
        path.write_text(json.dumps(dict(shipped, pins=dict(shipped["pins"], D3=3))))
        self.assertEqual(self._exit(str(path)), check_vendor_pins.EXIT_MISMATCH)


class WhereTheHeaderIsKept(unittest.TestCase):
    """
    P179. A live check writes the header it fetched into the cache of the project that owns the
    board file, found by the walk every script shares (`board_records.project_root`), and says which file.
    An offline check reads that copy first and says whose cache answered. Before the fix the
    write followed P10's read fallback, so the first live check of any new board wrote into
    spark's own folder, and a later `--offline` passed from a file in nobody's project (P100
    round 0, 2026-10-09).

    spark's own folder is a stand-in here (`PLUGIN_ROOT` patched to a temporary copy), so no run,
    red, green or interrupted, can change the real one.
    """

    SHIPPED = "firebeetle2-esp32s3"

    def setUp(self):
        self.plugin = Path(tempfile.mkdtemp()).resolve()
        shipped_cache = ROOT / ".spark" / "cache"
        (self.plugin / ".spark" / "cache").mkdir(parents=True)
        for header in shipped_cache.glob("*.pins_arduino.h"):
            (self.plugin / ".spark" / "cache" / header.name).write_bytes(header.read_bytes())
        self.seeded = self._plugin_files()
        patcher = mock.patch.object(vendor_pins_check, "PLUGIN_ROOT", self.plugin)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _plugin_files(self):
        return {f.name: f.read_bytes() for f in (self.plugin / ".spark" / "cache").iterdir()}

    def _project(self, contents):
        """A board file in `<project>/boards/`, in a folder that is a project (it holds `.spark/`)."""
        project = Path(tempfile.mkdtemp()).resolve()
        (project / "boards").mkdir()
        (project / ".spark").mkdir()
        path = project / "boards" / "someboard.json"
        path.write_text(json.dumps(contents))
        return project, path

    def _board(self, variant, d3=38):
        return {"pins": {"D3": d3}, "vendor": {"arduino_variant": variant}}

    def _live(self, path, fetched=HEADER):
        with mock.patch.object(vendor_pins_check, "fetch_variant_header", return_value=fetched):
            return vendor_pins_check.check_board(path, offline=False, repo="x/y")

    def _line(self, path, fetched=HEADER):
        out = io.StringIO()
        with mock.patch.object(vendor_pins_check, "fetch_variant_header", return_value=fetched), \
                contextlib.redirect_stdout(out):
            check_vendor_pins.main([str(path)])
        return out.getvalue()

    @staticmethod
    def _kept(project, variant):
        return project / ".spark" / "cache" / (variant + ".pins_arduino.h")

    def test_a_live_fetch_for_a_new_board_is_kept_in_its_project_not_in_spark(self):
        project, path = self._project(self._board("p179_new"))
        result = self._live(path)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(self._kept(project, "p179_new").read_text(), HEADER)
        self.assertEqual(self._plugin_files(), self.seeded, "nothing is written into spark's own folder")
        self.assertEqual(result["wrote"], str(self._kept(project, "p179_new")), "and the answer says which file")

    def test_a_live_fetch_for_a_projects_copy_of_a_shipped_board_leaves_sparks_header_alone(self):
        shipped = json.loads((ROOT / "boards" / (self.SHIPPED + ".json")).read_text())
        variant = shipped["vendor"]["arduino_variant"]
        project, path = self._project(shipped)
        fetched = self.seeded[variant + ".pins_arduino.h"].decode() + "\n// fetched by P179's test\n"
        self._live(path, fetched)
        self.assertEqual(self._plugin_files(), self.seeded, "spark's shipped header is not overwritten")
        self.assertEqual(self._kept(project, variant).read_text(), fetched)

    def test_a_relative_path_from_inside_boards_is_kept_in_the_project(self):
        project, _ = self._project(self._board("p179_rel"))
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(project / "boards")
        result = self._live(Path("someboard.json"))
        self.assertTrue(self._kept(project, "p179_rel").is_file())
        self.assertFalse((project / "boards" / ".spark").exists(), "not two folders up from the path as typed")
        self.assertEqual(result["wrote"], str(self._kept(project, "p179_rel")), "and the file is named whole")

    def _loose(self, variant):
        """A board file in a folder no project owns."""
        loose = Path(tempfile.mkdtemp()).resolve()
        path = loose / "someboard.json"
        path.write_text(json.dumps(self._board(variant)))
        return loose, path

    def test_a_board_file_in_no_project_is_refused_live_and_nothing_is_written(self):
        loose, path = self._loose("p179_loose")
        with mock.patch.object(vendor_pins_check, "fetch_variant_header", return_value=HEADER) as fetch:
            result = vendor_pins_check.check_board(path, offline=False, repo="x/y")
        fetch.assert_not_called()  # no network call is spent on a refusal (refuter B9)
        self.assertEqual(result["status"], "could-not-run")
        self.assertIn("no project", result["reason"])
        self.assertIn(str(path), result["reason"], "and names the board file it could not place")
        self.assertEqual(result["reason"].code, "board_has_no_project")  # P693
        self.assertFalse((loose / ".spark").exists() or (loose.parent / ".spark").exists())
        self.assertEqual(self._plugin_files(), self.seeded)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root writes anywhere")
    def test_a_cache_that_cannot_be_written_is_could_not_run_and_names_the_file(self):
        project, path = self._project(self._board("p179_locked"))
        (project / ".spark").chmod(0o500)
        self.addCleanup((project / ".spark").chmod, 0o700)
        result = self._live(path)
        self.assertEqual(result["status"], "could-not-run")
        self.assertIn(str(self._kept(project, "p179_locked")), result["reason"])
        self.assertEqual(result["reason"].code, "header_not_kept")  # P693

    def test_the_live_refusal_offers_offline_only_when_spark_keeps_the_header(self):
        # Refuter B8: "or use --offline" for a header spark does not keep was a second refusal.
        _, unshipped = self._loose("p179_unshipped")
        self.assertIn("--offline would not help", self._live(unshipped)["reason"])
        shipped = json.loads((ROOT / "boards" / (self.SHIPPED + ".json")).read_text())
        _, path = self._loose(shipped["vendor"]["arduino_variant"])
        self.assertIn("or use --offline", self._live(path)["reason"])

    def test_an_offline_refusal_names_both_places_it_looked(self):
        project, path = self._project(self._board("p179_nowhere"))
        result = vendor_pins_check.check_board(path, offline=True, repo="")
        self.assertEqual(result["status"], "could-not-run")
        self.assertIn(str(self._kept(project, "p179_nowhere")), result["reason"], "the project's place")
        self.assertIn(str(self.plugin / ".spark" / "cache"), result["reason"], "and spark's")

    def test_an_offline_refusal_for_a_board_in_no_project_says_so(self):
        loose = Path(tempfile.mkdtemp()).resolve()
        path = loose / "someboard.json"
        path.write_text(json.dumps(self._board("p179_nowhere")))
        result = vendor_pins_check.check_board(path, offline=True, repo="")
        self.assertEqual(result["status"], "could-not-run")
        self.assertIn("no project owns %s" % path, result["reason"])
        self.assertIn(str(self.plugin / ".spark" / "cache"), result["reason"])

    def test_a_fetch_that_fails_is_told_by_its_code(self):
        # P693: the fake gh of the golden net, alone on PATH, fails as gh does on a 404; no network is reached.
        project, path = self._project(self._board("p693_unfetched"))
        shim = golden_checks.name_the_gh(Path(tempfile.mkdtemp()))
        with mock.patch.dict(os.environ, {"PATH": str(shim), "FAKE_GH_EXIT": "1"}):
            result = vendor_pins_check.check_board(path, offline=False, repo="x/y")
        self.assertEqual((result["status"], result["reason"].code), ("could-not-run", "header_not_fetched"))
        self.assertIn("could not fetch", result["reason"])
        self.assertFalse(self._kept(project, "p693_unfetched").exists())

    def test_a_missing_gh_is_told_by_its_code_and_says_gh_is_missing(self):
        # P975: with no gh on PATH the run raised FileNotFoundError, not the RuntimeError the handler catches.
        project, path = self._project(self._board("p975_no_gh"))
        with mock.patch.dict(os.environ, {"PATH": str(Path(tempfile.mkdtemp()))}):
            result = vendor_pins_check.check_board(path, offline=False, repo="x/y")
        self.assertEqual((result["status"], result["reason"].code), ("could-not-run", "header_not_fetched"))
        self.assertIn("gh is not installed or cannot run: spark reads the vendor's header with it", result["reason"])
        self.assertFalse(self._kept(project, "p975_no_gh").exists())

    def test_a_gh_that_cannot_run_is_told_by_the_same_code(self):
        # P975 review: a gh on PATH that is not executable raised PermissionError, which the handler did not catch either.
        project, path = self._project(self._board("p975_gh_not_executable"))
        folder = Path(tempfile.mkdtemp())
        (folder / "gh").write_text("#!/bin/sh\n")
        (folder / "gh").chmod(0o644)
        with mock.patch.dict(os.environ, {"PATH": str(folder)}):
            result = vendor_pins_check.check_board(path, offline=False, repo="x/y")
        self.assertEqual((result["status"], result["reason"].code), ("could-not-run", "header_not_fetched"))
        self.assertIn("gh is not installed or cannot run", result["reason"])

    def test_the_live_line_says_which_file_it_wrote(self):
        project, path = self._project(self._board("p179_said"))
        self.assertIn("wrote %s" % self._kept(project, "p179_said"), self._line(path))

    def test_a_fetch_that_parses_no_pins_still_says_which_file_it_wrote(self):
        project, path = self._project(self._board("p179_empty"))
        result = self._live(path, "/* no pins here */")
        self.assertEqual(result["status"], "could-not-run")
        self.assertEqual(result["wrote"], str(self._kept(project, "p179_empty")))
        self.assertEqual(result["reason"].code, "header_has_no_pins")  # P693
        self.assertIn("wrote %s" % self._kept(project, "p179_empty"), self._line(path, "/* no pins here */"))

    def test_an_offline_read_says_spark_answered_when_the_project_has_no_copy(self):
        shipped = json.loads((ROOT / "boards" / (self.SHIPPED + ".json")).read_text())
        _, path = self._project(shipped)
        result = vendor_pins_check.check_board(path, offline=True, repo="")
        self.assertEqual(result["status"], "ok", result.get("reason"))
        self.assertTrue(result["source"].startswith("spark's cache"), result["source"])

    def test_an_offline_read_prefers_the_projects_own_copy(self):
        # spark's copy says D3 is GPIO3, the project's says GPIO38, the board says 38: only the
        # project's copy agrees, so an `ok` proves which one answered (TL-2b).
        (self.plugin / ".spark" / "cache" / "p179_both.pins_arduino.h").write_text(HEADER.replace("D3 = 38", "D3 = 3"))
        project, path = self._project(self._board("p179_both"))
        self._kept(project, "p179_both").parent.mkdir(parents=True)
        self._kept(project, "p179_both").write_text(HEADER)
        result = vendor_pins_check.check_board(path, offline=True, repo="")
        self.assertEqual(result["status"], "ok", result.get("problems"))
        self.assertTrue(result["source"].startswith("the project's cache"), result["source"])

    def test_what_a_live_check_wrote_is_what_a_later_offline_check_reads(self):
        project, path = self._project(self._board("p179_again"))
        self._live(path)
        result = vendor_pins_check.check_board(path, offline=True, repo="")
        self.assertEqual(result["status"], "ok", result.get("reason"))
        self.assertTrue(result["source"].startswith("the project's cache"), result["source"])


class TheHelpSaysWhatItDoes(unittest.TestCase):
    """
    P181: `--help` is what a person and an agent read first, and it did not say that a live run
    writes a file, or where, or which cache `--offline` reads (the documentation review of P179,
    2026-10-10).
    """

    def _help(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            check_vendor_pins.main(["--help"])
        return " ".join(out.getvalue().split())  # argparse wraps lines; compare the words

    def test_it_says_where_a_live_run_keeps_the_header(self):
        self.assertIn(".spark/cache/ of the project that owns the board file", self._help())

    def test_it_says_a_board_no_project_owns_is_refused_live(self):
        self.assertIn("A live run on a board file no project owns is refused", self._help())

    def test_it_tells_an_agent_to_check_shipped_boards_offline(self):
        # The refuter's X3 (P181): nothing pinned the sentence that keeps a live run off spark's own copies.
        self.assertIn("check those with --offline unless asked to refresh them", self._help())

    def test_it_says_what_owns_means_and_that_spark_owns_its_shipped_boards(self):
        text = self._help()
        self.assertIn("the nearest folder up from it holding boards/active.json or .spark/", text)
        self.assertIn("A board spark ships is owned by spark, so a live run refreshes spark's own copy", text)

    def test_it_says_which_cache_offline_reads(self):
        self.assertIn("the project's first, then spark's own", self._help())

    def test_repo_and_json_say_what_they_are_for(self):
        text = self._help()
        for words in ("the GitHub repository holding the variant headers", "a JSON list, one entry per board"):
            with self.subTest(option=words):
                self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
