"""
Proof that `parts.py --make-picture` gives one part's picture as the build would draw it (P1467 F4 #2093): the same request
(`picture_makers.request_of`), the same pin check (`MadePartPictures.misplaced`), the part placed alone as the build's first
fit places it, and that it writes nothing.

    python3 -m unittest tests.test_make_picture
"""

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import parts  # noqa: E402
from spark.breadboard import part_pictures, picture_makers  # noqa: E402
from spark.breadboard import make_picture  # noqa: E402

EPAPER = ROOT / "tests" / "data" / "breadboard" / "epaper"
PART = "epaper-2in9-bwr-mh-et-live"
SVG = "{http://www.w3.org/2000/svg}"
RESISTOR = ["--make-picture", "--family", "resistor-axial-quarter-watt", "--parameter", "ohms=330"]


def run(argv, json_out=True):
    """parts.py: (the envelope, or the text it printed, and its exit code)."""
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
        code = parts.main(argv + (["--json"] if json_out else []))
    return (json.loads(out.getvalue()) if json_out else out.getvalue()), code


def files_under(folder):
    return sorted((str(path.relative_to(folder)), path.stat().st_size) for path in Path(folder).rglob("*") if path.is_file())


class OffByTwoMillimetres(picture_makers.PartPictureMaker):
    """Fake: a maker that answers for any part with the LED's pins, the pins 2 mm off their places about their mean (4 mm too far apart)."""

    NAME = "family"

    def uses(self):
        return picture_makers.MakerUses((), (), None, False)

    PINS = {"A": (6.62, 3.35), "C": (0.08, 3.35)}

    def make(self, request):
        return picture_makers.PictureCandidate("<rect/>", (0, 0, 6.7, 6.7), self.NAME, "rough", "the fake", self.PINS)


class OffResistor(OffByTwoMillimetres):
    """Fake: the same for a resistor: its leads 4 mm too far apart."""

    PINS = {"1": (0.4, 1.6), "2": (19.64, 1.6)}


class MakePictureTest(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        environment = mock.patch.dict(os.environ, {"SPARK_HOME": str(self.home)})
        environment.start()
        self.addCleanup(environment.stop)

    def problems(self, said):
        return [(item["code"], item.get("subject")) for item in said["problems"]]


class TheAnswerTest(MakePictureTest):
    def test_the_data_keys_are_the_keys_of_every_answer_that_reaches_the_chain(self):
        for argv in (RESISTOR, ["--make-picture", "led-red-5mm"], ["--make-picture", "firebeetle2-esp32s3", "--maker", "family"]):
            with self.subTest(argv=argv):
                said, _ = run(argv)
                self.assertEqual(tuple(said["data"]), make_picture.MakePicture.data_keys)

    def test_a_family_with_its_parameter_gives_the_resistor_in_its_bands_and_its_pins_on_the_holes(self):
        said, code = run(RESISTOR)
        data = said["data"]
        self.assertEqual((code, said["status"], said["problems"]), (0, "ok", []))
        fills = [element.get("fill") for element in ElementTree.fromstring(data["svg"]).iter(SVG + "rect")]
        self.assertEqual(fills, ["#d6c094", "#ff6600", "#ff6600", "#993300", "#ffcc99"])
        self.assertEqual((data["pins_on_holes"], data["families"], data["declines"], data["made_by"], data["likeness"]),
                         (True, None, [], "family", "near"))
        self.assertEqual(sorted(data["pins"]), ["1", "2"])
        self.assertIn("a part of the family 1/4 W carbon film resistor", data["credit"])
        self.assertTrue(data["credit"].endswith("2023-09-27 (ohms 330)."), data["credit"])
        self.assertNotIn("wattage or tolerance", data["credit"])

    def test_a_value_with_a_k_suffix_is_drawn_and_checked_as_its_ohms_P2052(self):
        written, plain = (run(RESISTOR[:-1] + [value])[0] for value in ("ohms=4.7k", "ohms=4700"))
        seen = [(said["status"], said["data"]["likeness"],
                 [element.get("fill") for element in ElementTree.fromstring(said["data"]["svg"]).iter(SVG + "rect")])
                for said in (written, plain)]
        self.assertEqual(seen[0], seen[1])
        self.assertEqual(seen[0][2][1:], ["#ffff00", "#cc99ff", "#ff0000", "#ffcc99"])  # yellow, violet, red, gold

    def test_a_record_gives_its_family_picture_with_its_pins_on_the_holes_after_the_makers_that_declined(self):
        said, code = run(["--make-picture", "led-red-5mm"])
        data = said["data"]
        self.assertEqual((code, data["made_by"], sorted(data["pins"]), data["pins_on_holes"]), (0, "family", ["A", "C"], True))
        self.assertEqual([one["maker"] for one in data["declines"]], ["stored"])
        self.assertEqual(data["view_box"], [0.0, 0.0, 6.7, 6.7])
        self.assertIsNone(data["families"])

    def test_a_resistor_whose_pins_lie_off_the_holes_is_refused_as_the_build_refuses_it(self):
        real = picture_makers.MAKERS["family"]
        picture_makers.MAKERS["family"] = OffResistor
        self.addCleanup(picture_makers.MAKERS.__setitem__, "family", real)
        said, code = run(RESISTOR)
        self.assertEqual((code, said["data"]["svg"], said["data"]["pins_on_holes"]), (1, None, False))
        self.assertEqual(self.problems(said), [("no_picture", None)])

    def test_a_family_with_no_wokwi_part_is_not_checked(self):
        said, code = run(["--make-picture", "--family", "led-round-5mm", "--parameter", "lens_color=red"])
        self.assertEqual((code, said["data"]["pins_on_holes"]), (0, None))

    def test_the_button_is_checked_as_the_led_is(self):
        said, code = run(["--make-picture", "tactile-button"])
        self.assertEqual((code, said["data"]["pins_on_holes"], sorted(said["data"]["pins"])), (0, True, ["1.l", "1.r", "2.l", "2.r"]))

    def test_a_picture_whose_pins_lie_2_mm_from_their_holes_is_refused_as_the_build_refuses_it(self):
        real = picture_makers.MAKERS["family"]
        picture_makers.MAKERS["family"] = OffByTwoMillimetres
        self.addCleanup(picture_makers.MAKERS.__setitem__, "family", real)
        said, code = run(["--make-picture", "led-red-5mm", "--maker", "family"])
        data = said["data"]
        self.assertEqual((code, said["status"], data["svg"], data["pins_on_holes"], data["made_by"]), (1, "problems", None, False, None))
        self.assertEqual(self.problems(said), [("no_picture", None)])
        self.assertIn("pin A lies", said["problems"][0]["sentence"])
        self.assertEqual([(one["maker"], one["reason"].startswith("picture not shown (")) for one in data["declines"]], [("family", True)])
        record = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        part = picture_makers.place_alone(record)
        shown = picture_makers.MadePartPictures(picture_makers.PictureMakerChain([OffByTwoMillimetres()])).picture(part)
        self.assertIn("picture not shown", shown.note)
        self.assertNotIn("<rect/>", shown.markup)

    def test_a_maker_that_declines_gives_its_reason_and_no_picture(self):
        said, code = run(["--make-picture", "firebeetle2-esp32s3", "--maker", "family"])
        self.assertEqual((code, said["status"], said["data"]["svg"], said["data"]["pins_on_holes"]), (1, "problems", None, None))
        self.assertEqual(said["data"]["declines"], [{"maker": "family", "reason": "the record names no family", "missing": []}])
        self.assertEqual(self.problems(said), [("no_picture", None)])
        self.assertEqual(said["problems"][0]["fix"], "the answer's declines say why, and each maker's missing entry says what it lacks")

    def test_maker_asks_that_one_maker_alone(self):
        said, code = run(["--make-picture", "led-red-5mm", "--maker", "stored"])
        self.assertEqual((code, [one["maker"] for one in said["data"]["declines"]]), (1, ["stored"]))
        said, code = run(["--make-picture", "firebeetle2-esp32s3", "--maker", "frame"])
        self.assertEqual((code, said["data"]["made_by"], said["data"]["pins_on_holes"], said["data"]["declines"]), (0, "frame", None, []))

    def test_the_first_declines_missing_entry_is_the_fix(self):
        said, code = run(["--make-picture", "led-red-5mm", "--maker", "stored"])
        self.assertTrue(said["data"]["declines"][0]["missing"])
        self.assertEqual(said["problems"][0]["fix"], said["data"]["declines"][0]["missing"][0])

    def test_a_board_whose_frame_the_file_does_not_say_is_a_problem_with_the_errors_code_and_no_data(self):
        # P1719 changes this on purpose: the library XIAO now has a frame, so the board that lacks one is the project's copy.
        said, code = run(["--make-picture", "xiao-esp32-c6-fresh", "--project", str(ROOT / "tests" / "data" / "breadboard" / "button-light-xiao")])
        self.assertEqual((code, said["data"], said["problems"][0]["code"]), (1, None, "no_doubtful_pad_fact"))

    def test_an_unknown_part_is_no_such_part(self):
        said, code = run(["--make-picture", "nobody"])
        self.assertEqual((code, said["problems"][0]["code"], said["problems"][0]["subject"]), (1, "no_such_part", "nobody"))

    def test_an_unknown_family_lists_the_families_with_their_words(self):
        said, code = run(["--make-picture", "--family", "nobody"])
        data = said["data"]
        self.assertEqual((code, said["status"], self.problems(said)), (1, "problems", [("no_such_family", "nobody")]))
        self.assertEqual([one["id"] for one in data["families"]], ["resistor-axial-quarter-watt", "led-round-5mm", "tactile-button-6mm"])
        self.assertIn("ohms", data["families"][0]["parameters"])
        self.assertEqual((data["svg"], data["declines"]), (None, []))
        text, _ = run(["--make-picture", "--family", "nobody"], json_out=False)
        self.assertIn("resistor-axial-quarter-watt: ohms (the resistance in ohms", text)

    def test_a_value_the_drawing_cannot_draw_is_the_makers_decline(self):
        said, code = run(["--make-picture", "--family", "resistor-axial-quarter-watt", "--parameter", "ohms=332"])
        self.assertEqual((code, said["data"]["svg"]), (1, None))
        self.assertIn("332 ohm has more than two significant figures", said["data"]["declines"][0]["reason"])


class TheBadArgumentTest(MakePictureTest):
    def test_each_bad_argument_is_could_not_run_with_bad_argument(self):
        for argv in (["--make-picture", "led-red-5mm", "--family", "led-round-5mm"],
                     ["--make-picture"],
                     ["--make-picture", "led-red-5mm", "--parameter", "a=1"],
                     ["--make-picture", "--family", "led-round-5mm", "--parameter", "lens_color"],
                     ["--make-picture", "--family", "led-round-5mm", "--parameter", "=red"],
                     ["--make-picture", "--family", "led-round-5mm", "--parameter", "lens_color=red", "--parameter", "lens_color=red"],
                     ["--make-picture", "--family", "led-round-5mm", "--maker", "frame"]):
            with self.subTest(argv=argv):
                said, code = run(argv)
                self.assertEqual((code, said["status"], [item["code"] for item in said["unchecked"]], said["data"]),
                                 (2, "could-not-run", ["bad_argument"], None))

    def test_a_parameter_with_an_equals_sign_in_its_value_keeps_it(self):
        said, code = run(["--make-picture", "--family", "led-round-5mm", "--parameter", "lens_color=a=b"])
        self.assertEqual(code, 1)
        self.assertIn("a=b", said["data"]["declines"][0]["reason"])


class TheTextTest(MakePictureTest):
    def test_the_text_is_the_svg_alone_and_reads_back_with_its_credit(self):
        text, code = run(RESISTOR, json_out=False)
        self.assertEqual(code, 0)
        self.assertTrue(text.startswith("<svg "))
        self.assertTrue(text.rstrip().endswith("</svg>"))
        picture = part_pictures.read_picture(text)
        said, _ = run(RESISTOR)
        self.assertEqual((picture.credit, list(picture.view_box)), (said["data"]["credit"], said["data"]["view_box"]))
        self.assertEqual(text, said["data"]["svg"].rstrip("\n") + "\n")

    def test_the_file_holds_the_namespace_once(self):
        said, _ = run(["--make-picture", "led-red-5mm"])
        self.assertEqual(said["data"]["svg"].count("xmlns="), 1)

    def test_no_picture_prints_each_decline_with_what_it_lacks(self):
        text, code = run(["--make-picture", "led-red-5mm", "--maker", "stored"], json_out=False)
        self.assertEqual(code, 1)
        self.assertIn("stored: no kept picture for breadboard-top", text)
        self.assertIn("  missing: pictures.breadboard-top: parts.py --keep-picture", text)


class ItWritesNothingTest(MakePictureTest):
    def test_the_store_and_the_project_are_the_same_after_a_run(self):
        scratch = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, scratch, True)
        shutil.copytree(EPAPER, scratch / "epaper")
        before = (files_under(self.home), files_under(scratch))
        for argv in (RESISTOR, ["--make-picture", PART, "--project", str(scratch / "epaper")], ["--make-picture", "--family", "nobody"],
                     ["--make-picture", "led-red-5mm"]):
            run(argv)
        self.assertEqual((files_under(self.home), files_under(scratch)), before)


if __name__ == "__main__":
    unittest.main()
