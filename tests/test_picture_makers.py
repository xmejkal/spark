"""
Proof that a part's picture comes from an ordered list of exchangeable makers (P946 #1349): the first that answers gives
the picture, each one says what it uses, and the build draws a kept picture with spark's pads and labels over it.

    python3 -m unittest tests.test_picture_makers
"""

import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
from fakes import placed_part  # noqa: E402
from test_picture_transform import on_the_sheet  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.breadboard import breadboard_scene, drawing, part_pictures, part_shape, picture_makers, sheet, svg_diagram  # noqa: E402
from spark.layout.surface import Hole  # noqa: E402
from spark.breadboard.picture_makers import (  # noqa: E402
    Decline, FramePictureMaker, MadePartPictures, PartPictureMaker, PictureCandidate, PictureMakerChain, PictureRequest,
    StoredPictureMaker)

FIXTURE = ROOT / "tests" / "data" / "pictures" / "epaper-synthetic.svg"
EPAPER_FOLDER = ROOT / "tests" / "data" / "breadboard" / "epaper"
EPAPER = EPAPER_FOLDER / "parts" / "epaper-2in9-bwr-mh-et-live.json"
SVG = "{http://www.w3.org/2000/svg}"


def epaper():
    return json.loads(EPAPER.read_text())


def keep(home, data, name="epaper-breadboard-top.svg"):
    """The documents entry of `data` put in the store at `home` as `keep` would put it."""
    sha = hashlib.sha256(data).hexdigest()
    folder = Path(home) / "sources" / sha
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return {"url": None, "file": name, "sha256": sha}


def kept_epaper(home, data=None):
    """The e-paper's record with the synthetic picture kept in the store at `home` and listed as its breadboard-top."""
    record = epaper()
    record["documents"]["picture"] = keep(home, data or FIXTURE.read_bytes())
    record["pictures"] = {"breadboard-top": {"document": "picture", "made_by": "photo", "likeness": "near",
                                             "credit": "a synthetic picture", "verified": False}}
    return record


def request(record):
    return PictureRequest(record, "breadboard-top", picture_makers.shape_of(record))


class FakeMaker(PartPictureMaker):
    """Fake: a maker that answers with a marked candidate, or declines, and counts its calls."""

    def __init__(self, name, answers):
        self.NAME, self.answers, self.calls = name, answers, 0

    def uses(self):
        return picture_makers.MakerUses((), (), None, False)

    def make(self, request):
        self.calls += 1
        if not self.answers:
            return Decline(self.NAME, "the fake declines", ())
        return PictureCandidate("<rect/>", (0, 0, 1, 1), self.NAME, "rough", "the fake %s" % self.NAME)


class TheChainTest(unittest.TestCase):
    def test_the_first_maker_that_answers_gives_the_picture_and_the_declines_before_it(self):
        makers = [FakeMaker("a", False), FakeMaker("b", True), FakeMaker("c", True)]
        result = PictureMakerChain(makers).first(request(epaper()))
        self.assertEqual(result.candidate.made_by, "b")
        self.assertEqual([decline.maker for decline in result.declines], ["a"])
        self.assertEqual([maker.calls for maker in makers], [1, 1, 0])

    def test_no_maker_answers_gives_no_candidate_and_every_decline(self):
        result = PictureMakerChain([FakeMaker("a", False), FakeMaker("b", False)]).first(request(epaper()))
        self.assertEqual((result.candidate, [decline.maker for decline in result.declines]), (None, ["a", "b"]))

    def test_a_reordered_list_changes_which_maker_answers(self):
        one, other = FakeMaker("one", True), FakeMaker("other", True)
        self.assertEqual(PictureMakerChain([one, other]).first(request(epaper())).candidate.made_by, "one")
        self.assertEqual(PictureMakerChain([other, one]).first(request(epaper())).candidate.made_by, "other")
        home = tempfile.mkdtemp()
        with mock.patch.dict(os.environ, {"SPARK_HOME": home}):
            record = kept_epaper(home)
            stored_first = PictureMakerChain([StoredPictureMaker(), FramePictureMaker()]).first(request(record))
            frame_first = PictureMakerChain([FramePictureMaker(), StoredPictureMaker()]).first(request(record))
        self.assertEqual((stored_first.candidate.made_by, stored_first.candidate.likeness), ("photo", "near"))
        self.assertEqual((frame_first.candidate.made_by, frame_first.candidate.likeness), ("frame", "rough"))

    def test_build_order_is_stored_then_family_then_features(self):
        # P956 adds spark's drawing of the measured features after the kept picture, and P1467 F1 spark's drawing of a family
        # between them; the frame is never the build's
        self.assertEqual(picture_makers.BUILD_MAKERS, ("stored", "family", "features"))
        self.assertEqual(sorted(picture_makers.MAKERS), ["family", "features", "frame", "stored"])

    def test_stored_picture_wins_over_features(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        with mock.patch.dict(os.environ, {"SPARK_HOME": home}):
            board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
            frame = FramePictureMaker.svg(picture_makers.shape_of(board)).replace(' data-guide="pads"', "")
            frame = frame.split("<g>")[0] + "</svg>\n"
            board["documents"] = dict(board.get("documents") or {}, picture=keep(home, frame.encode("utf-8"), "board.svg"))
            board["pictures"] = {"breadboard-top": {"document": "picture", "made_by": "drawing", "likeness": "rough",
                                                    "credit": "a kept board picture", "verified": False}}
            board["physical"]["features"] = [{"name": "MCU", "kind": "chip", "x": 8.0, "y": 25.0, "w": 4.0, "h": 4.0,
                                              "colour": "#838383", "verified": False, "source": "the suite"}]
            chain = PictureMakerChain(picture_makers.MAKERS[name]() for name in picture_makers.BUILD_MAKERS)
            made = chain.first(request(board))
            del board["pictures"]
            drawn = chain.first(request(board))
        self.assertEqual((made.candidate.made_by, made.declines), ("drawing", ()))
        self.assertEqual((drawn.candidate.made_by, [decline.maker for decline in drawn.declines]), ("features", ["stored", "family"]))

    def test_every_maker_says_what_it_uses(self):
        self.assertEqual(StoredPictureMaker().uses(), picture_makers.MakerUses((), ("kept-file",), None, False))
        self.assertEqual(FramePictureMaker().uses(), picture_makers.MakerUses((), ("physical",), None, False))
        self.assertEqual((StoredPictureMaker.NAME, FramePictureMaker.NAME), ("stored", "frame"))


class TheStoredMakerTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        environment = mock.patch.dict(os.environ, {"SPARK_HOME": self.home})
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_it_reads_the_kept_file_by_its_sha256(self):
        made = StoredPictureMaker().make(request(kept_epaper(self.home)))
        self.assertIsInstance(made, PictureCandidate)
        self.assertEqual((made.view_box, made.credit), ((0.0, 0.0, 85.0, 44.0), "a synthetic picture"))
        self.assertIn("data:image/jpeg;base64,", made.markup)
        self.assertNotIn("<title", made.markup)

    def test_it_declines_each_broken_input_and_never_raises(self):
        def changed(change):
            record = kept_epaper(self.home)
            change(record)
            return record

        def bytes_changed(record):
            entry = record["documents"]["picture"]
            (Path(self.home) / "sources" / entry["sha256"] / entry["file"]).write_bytes(b"<svg/>")

        def refused(record):
            record["documents"]["picture"] = keep(self.home, FIXTURE.read_bytes().replace(b"<rect x=\"68\"", b"<script/><rect x=\"68\""))

        cases = {
            "no pictures": (lambda record: record.pop("pictures"), "no kept picture for breadboard-top"),
            "pictures no object": (lambda record: record.update(pictures=["x"]), "no kept picture for breadboard-top"),
            "no block for the view": (lambda record: record["pictures"].pop("breadboard-top"), "no kept picture for breadboard-top"),
            "a document key not in documents": (lambda record: record["pictures"]["breadboard-top"].update(document="other"),
                                                "the document 'other' names no kept file"),
            "documents no object": (lambda record: record.update(documents=[]), "the document 'picture' names no kept file"),
            "an entry with no plain file name": (lambda record: record["documents"]["picture"].update(file="../x.svg"),
                                                 "the document 'picture' names no kept file"),
            "a file not in the store": (lambda record: record["documents"]["picture"].update(sha256="b" * 64),
                                        "the kept file is not in the store"),
            "changed bytes": (bytes_changed, "the kept file's bytes are not the ones kept"),
            "a picture the check refuses": (refused, "the picture breaks picture_element at svg/script[0]"),
        }
        for name, (change, reason) in cases.items():
            with self.subTest(name):
                made = StoredPictureMaker().make(request(changed(change)))
                self.assertIsInstance(made, Decline)
                self.assertEqual((made.maker, made.reason), ("stored", reason))

    def test_a_missing_picture_names_the_command_that_keeps_one(self):
        record = epaper()
        made = StoredPictureMaker().make(request(record))
        self.assertEqual(made.missing, ("pictures.breadboard-top: parts.py --keep-picture FILE --part epaper-2in9-bwr-mh-et-live "
                                        "--made-by WORD --likeness near --credit LINE --project .",))  # P1719: the command that runs

    def test_a_picture_of_another_size_than_the_frame_declines(self):
        record = kept_epaper(self.home, FIXTURE.read_bytes().replace(b'viewBox="0 0 85 44"', b'viewBox="0 0 90 44"'))
        self.assertEqual(StoredPictureMaker().make(request(record)).reason, "the picture breaks picture_view_box at svg")

    def test_a_kept_picture_carries_its_frame_s_pins_and_a_record_of_none_is_declined(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        with mock.patch.dict(os.environ, {"SPARK_HOME": home}):
            record = kept_epaper(home)
            made = StoredPictureMaker().make(request(record))
        self.assertEqual(made.pins, dict(picture_makers.shape_of(record).pins))
        self.assertTrue(made.pins)
        for maker in picture_makers.MAKERS.values():
            self.assertIsInstance(maker().make(PictureRequest(None, "breadboard-top", None)), Decline)


class TheFrameMakerTest(unittest.TestCase):
    def test_the_frame_is_the_body_with_a_ring_and_a_label_per_pad_in_the_guide_group(self):
        record = epaper()
        text = FramePictureMaker().svg(picture_makers.shape_of(record))
        root = ElementTree.fromstring(text)
        self.assertEqual((root.get("viewBox"), root.get("width"), root.get("height")), ("0 0 85 44", "85mm", "44mm"))
        guide = root.find(SVG + "g")
        self.assertEqual(guide.get("data-guide"), "pads")
        rings = [(float(ring.get("cx")), float(ring.get("cy"))) for ring in guide.iter(SVG + "circle")]
        shape = picture_makers.shape_of(record)
        self.assertEqual(rings, [tuple(place) for place in shape.pins.values()])
        self.assertEqual([text.text for text in guide.iter(SVG + "text")],
                         ["VCC", "GND", "SDI", "SCLK", "CS", "D/C", "Reset", "Busy"])
        made = FramePictureMaker().make(request(record))
        self.assertEqual((made.made_by, made.likeness, made.credit), ("frame", "rough", "spark's frame of epaper-2in9-bwr-mh-et-live"))

    def test_a_board_s_frame_is_its_outline_and_its_pads(self):
        board = json.loads((ROOT / "boards" / "firebeetle2-esp32s3.json").read_text())
        root = ElementTree.fromstring(FramePictureMaker().svg(picture_makers.shape_of(board)))
        self.assertEqual(root.get("viewBox"), "0 0 25.4 60")
        self.assertEqual(len(list(root.iter(SVG + "circle"))), 32)

    def test_a_record_with_no_physical_block_gets_no_frame_and_the_decline_names_the_field(self):
        record = epaper()
        del record["physical"]
        self.assertIsNone(picture_makers.shape_of(record))
        made = FramePictureMaker().make(request(record))
        self.assertEqual((made.maker, made.missing[0].split(":")[0]), ("frame", "physical"))

    def test_a_record_that_lacks_a_field_of_its_frame_raises_with_the_field(self):
        record = epaper()
        del record["body_mm"]["width"]
        with self.assertRaises(drawing.NotDrawnError) as caught:
            picture_makers.shape_of(record)
        self.assertEqual(caught.exception.subject, "body_mm.width")


class TheBuildDrawsAKeptPictureTest(unittest.TestCase):
    """The e-paper fixture built with its synthetic picture kept in a temporary store."""

    def draw(self, change=None):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        project = Path(tempfile.mkdtemp()) / "epaper"
        self.addCleanup(shutil.rmtree, project.parent, True)
        shutil.copytree(EPAPER_FOLDER, project)
        record = kept_epaper(home)
        if change:
            change(home, record)
        (project / "parts" / EPAPER.name).write_text(json.dumps(record, indent=2))
        with mock.patch.dict(os.environ, {"SPARK_HOME": home}):
            read = sheet._read_build(project / "requirements.json")
            layout = drawing.BreadboardPlanner(*sheet._drawing_inputs(read)).plan(read.steps)
            pictures = MadePartPictures(PictureMakerChain([StoredPictureMaker()]))
            return ElementTree.fromstring(svg_diagram.SvgBreadboardDiagram().text(
                breadboard_scene.BreadboardSceneMaker(pictures=pictures).make(layout)))

    def test_a_kept_picture_replaces_the_box_and_spark_draws_every_pad_and_label_over_it(self):
        root = self.draw()
        groups = list(root)
        picture = next(index for index, group in enumerate(groups) if group.get("data-part") == "Epaper2in9BwrMhEtLive")
        self.assertEqual(len(list(groups[picture].iter(SVG + "image"))), 1)
        self.assertEqual(groups[picture].find(SVG + "title").text, "a synthetic picture")
        # VCC is the FireBeetle's pad too, and so is GND since P953 PR 4b (its GND1 to GND3 read GND, as the steps say)
        for label in ("SDI", "SCLK", "CS", "D/C", "Reset", "Busy"):
            with self.subTest(label=label):
                drawn = [index for index, element in enumerate(groups)
                         for text in element.iter(SVG + "text") if text.text == label]
                self.assertEqual(len(drawn), 1)
                self.assertGreater(drawn[0], picture)
        # the review of PR #1379: GND is pinned by its count, the S3's three pads and the e-paper's one, each after its
        # part's picture (the walk-c6 fixture's three, the C6's two and the e-paper's, are in test_breadboard_svg)
        grounds = [index for index, element in enumerate(groups) for text in element.iter(SVG + "text") if text.text == "GND"]
        self.assertEqual(len(grounds), 4)
        self.assertTrue(all(index > picture for index in grounds))
        def broken(home, record):
            entry = record["documents"]["picture"]
            (Path(home) / "sources" / entry["sha256"] / entry["file"]).write_bytes(b"<svg/>")

        root = self.draw(broken)
        group = next(group for group in root if group.get("data-part") == "Epaper2in9BwrMhEtLive")
        self.assertEqual(list(group.iter(SVG + "image")), [])
        notes = [text.text for text in root.iter(SVG + "text") if text.text and "kept picture not shown" in text.text]
        self.assertEqual(len(notes), 1)
        self.assertIn("e-paper: kept picture not shown (the kept file's bytes are not the ones kept)", notes[0])

    def test_a_part_with_no_kept_picture_gets_the_no_top_view_mark_and_no_kept_picture_note(self):
        root = self.draw(lambda home, record: record.pop("pictures"))
        self.assertFalse([text for text in root.iter(SVG + "text") if text.text and "kept picture" in text.text])
        epaper = next(group for group in root if group.get("data-part") == "Epaper2in9BwrMhEtLive")
        self.assertTrue(any(rect.get("stroke-dasharray") for rect in epaper.iter(SVG + "rect")))
        self.assertIn("no top view", [text.text for text in epaper.iter(SVG + "text")])

    def test_the_sheet_draws_with_the_build_s_makers(self):
        self.assertIsInstance(sheet.SCENE_MAKER.pictures, MadePartPictures)
        self.assertEqual([maker.NAME for maker in sheet.SCENE_MAKER.pictures.chain.makers], ["stored", "family", "features"])  # P956, P1467

    def test_the_kept_picture_is_placed_by_its_pins_and_each_pin_lands_on_its_pin_dot(self):
        # P1450 L1: the e-paper's frame pins are its picture's pins, so its group is at true scale on its holes
        root = self.draw()
        group = next(group for group in root.findall(SVG + "g") if group.get("data-part") == "Epaper2in9BwrMhEtLive"
                     and group.get("class") == "part")
        inner = next(child for child in group if child.tag == SVG + "g")
        self.assertTrue(inner.get("transform").startswith("translate("), inner.get("transform"))
        self.assertIn("scale(3.78", inner.get("transform"))
        self.assertEqual([text.text for text in root.iter(SVG + "text") if text.text and "picture not shown" in text.text], [])
        # each pin of the frame, run through the part's own transform, lies within 1 mm of its pin dot's centre
        shape = picture_makers.shape_of(epaper())
        move = re.match(r"translate\(([-\d.]+) ([-\d.]+)\) rotate\((\d+) ([-\d.]+) ([-\d.]+)\)", group.get("transform"))
        left, top, turn, cx, cy = (float(number) for number in move.groups())
        part = placed_part("x", left=left, top=top, rotate=int(turn))
        dots = {dot.get("data-pin"): (float(dot.get("cx")), float(dot.get("cy"))) for dot in root.iter(SVG + "circle")
                if dot.get("data-part") == "Epaper2in9BwrMhEtLive"}
        self.assertEqual(set(dots), set(shape.pins))
        for name, (x, y) in shape.pins.items():
            landed = on_the_sheet(inner.get("transform"), part, x, y, (cx, cy))
            self.assertLess(math.hypot(landed[0] - dots[name][0], landed[1] - dots[name][1]) / (96 / 25.4), 1.0, name)  # 96 px to the inch


def holes_of(**places):
    return {name: Hole(name, x, y, None, 0) for name, (x, y) in places.items()}


class PinMaker(PartPictureMaker):
    """Fake: a maker that answers with a marked candidate that holds `pins`, and keeps the requests it was given."""

    NAME = "pins"

    def __init__(self, pins=None):
        self.pins, self.requests = pins, []

    def uses(self):
        return picture_makers.MakerUses((), (), None, False)

    def make(self, request):
        self.requests.append(request)
        return PictureCandidate("<rect/>", (0, 0, 5, 3), self.NAME, "rough", "the fake", self.pins)


class ThePinsRuleTest(unittest.TestCase):
    """A picture with pins is shown only where its pins are the part's holes, each within a millimetre."""

    RECORD = {"id": "thing", "short_name": "the thing"}

    def picture(self, pins, holes=None, record=RECORD):
        part = placed_part("wokwi-led", record, holes or holes_of(A=(100, 100), C=(109.6, 100)))
        return MadePartPictures(PictureMakerChain([PinMaker(pins)])).picture(part)

    def test_pins_that_are_the_holes_are_kept_and_the_picture_says_so(self):
        picture = self.picture({"A": (1.0, 1.0), "C": (3.54, 1.0)})
        self.assertEqual((picture.markup, picture.note, picture.pins), ("<rect/>", "", {"A": (1.0, 1.0), "C": (3.54, 1.0)}))

    def test_a_pin_within_a_millimetre_of_its_hole_is_kept(self):
        self.assertEqual(self.picture({"A": (1.0, 1.5), "C": (3.54, 0.5)}).pins, {"A": (1.0, 1.5), "C": (3.54, 0.5)})

    def test_a_pin_a_millimetre_and_a_half_off_gives_no_picture_and_the_note(self):
        picture = self.picture({"A": (1.0, 0.0), "C": (3.54, 3.0)})
        self.assertEqual((picture.pins, picture.note), (None, "the thing: picture not shown (pin A lies 1.5 mm from its hole)"))
        self.assertEqual(picture.missing, ("pin A lies 1.5 mm from its hole",))  # the reason is for Claude too
        self.assertIsInstance(picture, part_pictures.NoPicture)

    def test_a_mirrored_pair_of_pins_gives_no_picture_and_the_note(self):
        picture = self.picture({"A": (3.54, 1.0), "C": (1.0, 1.0)})
        self.assertEqual((picture.pins, picture.note), (None, "the thing: picture not shown (pin A lies 2.5 mm from its hole)"))

    def test_a_pin_name_the_holes_lack_gives_no_picture_and_the_note(self):
        picture = self.picture({"A": (1.0, 1.0), "D": (3.54, 1.0)})
        self.assertEqual(picture.pins, None)
        self.assertEqual(picture.note, "the thing: picture not shown (its pins ['A', 'D'] are not the part's holes ['A', 'C'])")

    def test_a_hole_the_pins_lack_gives_no_picture_and_the_exact_note(self):
        # the holes lie 0.26 mm apart, so pin A (placed by its own mean) is on its hole: only the names rule refuses it
        picture = self.picture({"A": (1.0, 1.0)}, holes_of(A=(100, 100), C=(101, 100)))
        self.assertEqual((picture.pins, picture.note),
                         (None, "the thing: picture not shown (its pins ['A'] are not the part's holes ['A', 'C'])"))

    def test_a_candidate_with_no_pins_is_kept_as_it_is(self):
        picture = self.picture(None)
        self.assertEqual((picture.markup, picture.pins, picture.note), ("<rect/>", None, ""))


class TheFrameGateIsGoneTest(unittest.TestCase):
    """The chain is asked for every part, the record with no frame and the part with no record too (P1450 L1)."""

    def asked(self, record):
        maker = PinMaker()
        MadePartPictures(PictureMakerChain([maker])).picture(placed_part("wokwi-led", record))
        return maker.requests

    def test_a_record_with_no_frame_reaches_the_makers_with_no_shape(self):
        record = {"id": "plain"}
        self.assertEqual(self.asked(record), [PictureRequest(record, "breadboard-top", None)])

    def test_a_part_with_no_record_reaches_the_makers_with_no_record(self):
        self.assertEqual(self.asked(None), [PictureRequest(None, "breadboard-top", None)])

    def test_the_real_makers_decline_a_part_with_no_record_and_the_part_gets_no_picture(self):
        chain = PictureMakerChain([picture_makers.MAKERS[name]() for name in picture_makers.MAKERS])
        part = placed_part("wokwi-led")
        result = chain.first(PictureRequest(None, "breadboard-top", None))
        self.assertEqual((result.candidate, [decline.maker for decline in result.declines]), (None, ["stored", "frame", "features", "family"]))
        picture = MadePartPictures(chain).picture(part)
        self.assertIsInstance(picture, part_pictures.NoPicture)
        self.assertEqual(picture.missing[0], result.declines[0].missing[0])  # the stored maker's first (P1450 L4, U3)
        self.assertEqual(len(set(picture.missing)), len(picture.missing))
        self.assertEqual(picture.note, "%s: no top view (%s)" % (part.id, picture.missing[0]))
        self.assertEqual((picture.markup, picture.pins, picture.made_by), ("", None, None))

    def test_a_kept_picture_on_a_record_with_no_frame_says_so_and_that_no_features_are_held(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        with mock.patch.dict(os.environ, {"SPARK_HOME": home}):
            record = kept_epaper(home)
            del record["physical"]
            chain = PictureMakerChain(picture_makers.MAKERS[name]() for name in picture_makers.BUILD_MAKERS)
            picture = MadePartPictures(chain).picture(placed_part("wokwi-e-paper", record))
        self.assertEqual(picture.note, "e-paper: kept picture not shown (the record has no frame; the record names no family; the record holds no measured features)")
        self.assertEqual(picture.missing, (picture.note.split(" (", 1)[1][:-1],))


class TheKeptFileRootsTest(unittest.TestCase):
    """P1450 L4: a kept file is read from the person's store, then from spark's own data/sources, each under its sha256."""

    def setUp(self):
        self.store, self.spark = tempfile.mkdtemp(), Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.store, True)
        self.addCleanup(shutil.rmtree, self.spark, True)
        self.data = b"<svg/>"
        self.entry = {"sha256": hashlib.sha256(self.data).hexdigest(), "file": "a.svg"}
        each = mock.patch.dict(os.environ, {"SPARK_HOME": self.store})
        each.start()
        self.addCleanup(each.stop)
        self.maker = StoredPictureMaker(self.spark)

    def keep(self, root, data):
        place = Path(root) / self.entry["sha256"]
        place.mkdir(parents=True, exist_ok=True)
        (place / "a.svg").write_bytes(data)

    def test_a_file_only_spark_holds_is_read(self):
        self.keep(self.spark, self.data)
        self.assertEqual(self.maker.kept_bytes(self.entry), self.data)

    def test_a_store_file_with_the_wrong_bytes_gives_way_to_spark_s_whole_one(self):
        self.keep(Path(self.store) / "sources", b"broken")
        self.keep(self.spark, self.data)
        self.assertEqual(self.maker.kept_bytes(self.entry), self.data)

    def test_a_file_that_is_whole_nowhere_is_read_so_that_its_bytes_are_refused_and_a_missing_one_is_none(self):
        self.assertIsNone(self.maker.kept_bytes(self.entry))
        self.keep(Path(self.store) / "sources", b"broken")
        self.assertEqual(self.maker.kept_bytes(self.entry), b"broken")


class TheNoPictureTest(unittest.TestCase):
    """A part that no maker draws gets `NoPicture`, never an icon (P1450 L4)."""

    def test_a_record_that_lacks_a_field_of_its_frame_gets_no_picture_that_names_the_field(self):
        part = placed_part("wokwi-led", {"id": "b", "short_name": "the b", "physical": {"width_mm": 10}})
        picture = MadePartPictures(PictureMakerChain([])).picture(part)
        self.assertIsInstance(picture, part_pictures.NoPicture)
        self.assertEqual(picture.missing, (picture.note[len("b: no top view ("):-1],))
        self.assertTrue(picture.missing[0])

    def test_no_file_of_spark_stands_in_for_a_part_that_no_maker_draws(self):
        self.assertFalse((ROOT / "data" / "pictograms").exists())

    def test_a_drawn_part_names_its_maker_and_how_near_in_its_picture(self):
        picture = MadePartPictures(PictureMakerChain([PinMaker(None)])).picture(placed_part("wokwi-led", {"id": "thing"}))
        self.assertEqual((picture.made_by, picture.likeness, part_pictures.picture_key(picture)["missing"]), ("pins", "rough", []))


class ScriptDrawing:
    """Fake: a family drawing that gives a picture with a script in it, so that only `PictureCheck` can stop it."""

    def svg(self, family, parameters):
        from spark.breadboard import part_shape
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16.04 3.2"><script/></svg>',
                part_shape.PartShape((16.04, 3.2), {"1": (0.4, 1.6), "2": (15.64, 1.6)}, None, {}))


class TheRequestTest(unittest.TestCase):
    """`request_of` is the one way a request is built, for the build and for make-picture (P1467 F4)."""

    def test_a_part_with_no_record_and_a_value_asks_for_the_resistor_family_that_spark_chose(self):
        asked = picture_makers.request_of(None, {"value": "330"})
        self.assertEqual(asked, PictureRequest(None, "breadboard-top", None, {"value": "330"}, picture_makers.FamilyChoice(
            "resistor-axial-quarter-watt", {"ohms": "330"}, assumed=True)))
        self.assertTrue(asked.family.assumed)

    def test_the_scene_s_rule_carries_the_family_s_sizes_and_conventions(self):
        """P1893: `scene_family_of` fills a family's numbers from the families file, for the scene's `parts[].family`."""
        choice = picture_makers.scene_family_of()(None, {"value": "330"})
        self.assertEqual((choice.sizes["body_length_mm"], choice.conventions["band_width_mm"]), (6.3, 0.5))
        self.assertEqual(picture_makers.scene_family_of()({"family": {"id": "no-such-family", "parameters": {}}}, None),
                         picture_makers.FamilyChoice("no-such-family", {}, False, None, None))

    def test_the_scene_s_rule_carries_the_resistor_s_bands(self):
        """P2037: the scene's rule fills `bands` from `PartFamily.bands`; the 2D choice and a family with no colour code carry None."""
        self.assertEqual(picture_makers.scene_family_of()(None, {"value": "4.7k"}).bands, ["yellow", "violet", "red", "gold"])
        self.assertIsNone(picture_makers.family_of(None, {"value": "330"}).bands)
        self.assertIsNone(picture_makers.scene_family_of()({"family": {"id": "led-round-5mm", "parameters": {"lens_color": "red"}}}, None).bands)

    def test_a_broken_families_file_stops_the_scene_s_rule_and_never_the_2d_choice(self):
        """P1893 (A1): `family_of` carries no numbers; only the scene's rule reads the families, and a broken read stops it."""
        def broken():
            raise ValueError("data/part-families.json is not JSON")
        self.assertEqual(picture_makers.family_of(None, {"value": "330"}).sizes, None)
        with self.assertRaises(ValueError):
            picture_makers.scene_family_of(broken)

    def test_no_value_asks_for_no_family(self):
        for attrs in (None, {}, {"other": "1"}):
            with self.subTest(attrs=attrs):
                self.assertIsNone(picture_makers.request_of(None, attrs).family)
                self.assertIsNone(picture_makers.request_of({}, attrs).family)

    def test_a_record_keeps_its_frame_its_attrs_and_no_chosen_family(self):
        record = epaper()
        asked = picture_makers.request_of(record, {"value": "330"})
        self.assertEqual((asked.record, asked.shape, asked.attrs, asked.family),
                         (record, picture_makers.shape_of(record), {"value": "330"}, None))

    def test_the_family_a_caller_names_is_kept_and_no_value_replaces_it(self):
        named = picture_makers.FamilyChoice("led-round-5mm", {"lens_color": "red"})
        self.assertEqual(picture_makers.request_of(None, {"value": "330"}, named).family, named)
        self.assertFalse(named.assumed)

    def test_a_record_that_lacks_a_frame_field_raises_as_shape_of_does(self):
        record = epaper()
        del record["body_mm"]["width"]
        with self.assertRaises(drawing.NotDrawnError):
            picture_makers.request_of(record, None)


class TheLibraryXiaoPictureLiesOnWokwisHolesTest(unittest.TestCase):
    """P1719: spark's drawing of the XIAO is in the frame (USB-C at the bottom) and Wokwi draws the board with the USB-C at
    the top, so the picture is turned by the entry's `frame_turn` to lie on the holes."""

    def test_the_kept_picture_fits_the_holes_with_the_turn_and_not_without_it(self):
        xiao = json.loads((ROOT / "boards" / "xiao-esp32-c6.json").read_text())
        made = StoredPictureMaker().make(request(xiao))
        self.assertIsInstance(made, PictureCandidate)
        pins = part_shape.find_part_px(xiao)[0]["pins"]  # Wokwi's pins, the holes of the board laid unturned at (100, 50)
        placed = placed_part("board-xiao-esp32-c6", holes={name: Hole(name, 100 + x, 50 + y, None, 0) for name, (x, y) in pins.items()},
                             left=100, top=50, rotate=0)
        self.assertIsNone(MadePartPictures.misplaced(made.pins, placed, part_shape.frame_turn(xiao)))
        self.assertIn("lies", MadePartPictures.misplaced(made.pins, placed))

    def test_the_build_on_the_library_xiao_draws_the_kept_top_view_turned_180_and_no_box(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        project = ROOT / "tests" / "data" / "breadboard" / "button-light-xiao-library"
        with mock.patch.dict(os.environ, {"SPARK_HOME": home}):
            read = sheet._read_build(project / "requirements.json")
            layout = drawing.BreadboardPlanner(*sheet._drawing_inputs(read)).plan(read.steps)
            pictures = MadePartPictures(PictureMakerChain([StoredPictureMaker()]))
            text = svg_diagram.SvgBreadboardDiagram().text(breadboard_scene.BreadboardSceneMaker(pictures=pictures).make(layout))
        self.assertTrue("XIAO ESP32-C6: spark's own drawing" in text)
        self.assertRegex(text, r"translate\([\d. ]+\) rotate\(180\) scale\(3\.78 3\.78\) translate\(-8\.9 -10\.5\)")
        self.assertTrue("not shown" not in text and "XIAO ESP32-C6: no top view" not in text)


class PlaceAloneTest(unittest.TestCase):
    """`place_alone` puts a record's Wokwi part alone on an empty breadboard, where the build's first fit puts it."""

    def test_the_led_is_placed_with_a_hole_for_each_of_its_pins(self):
        record = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        placed = picture_makers.place_alone(record)
        self.assertEqual((placed.id, placed.type, sorted(placed.holes), placed.rotate), ("led-red-5mm", "wokwi-led", ["A", "C"], 0))
        self.assertIsNone(picture_makers.MadePartPictures.misplaced(
            picture_makers.FamilyPictureMaker().make(picture_makers.request_of(record, None)).pins, placed))

    def test_the_catalog_and_place_alone_build_the_drawn_part_in_one_way(self):
        record = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        drawn = drawing.drawn_part_of(record)
        self.assertEqual((drawn.type, drawn.pins, drawn.record), ("wokwi-led", {"A": "A", "K": "C"}, record))
        self.assertIsNone(drawing.drawn_part_of({"id": "x"}))
        self.assertEqual(picture_makers.place_drawn(drawn).holes.keys(), picture_makers.place_alone(record).holes.keys())

    def test_a_circuit_s_resistor_is_placed_by_its_drawn_part(self):
        from spark.breadboard import drawing_catalog
        placed = picture_makers.place_drawn(drawing_catalog.resistor_part("330"))
        self.assertEqual((placed.type, sorted(placed.holes)), ("wokwi-resistor", ["1", "2"]))

    def test_a_board_or_a_record_with_no_wokwi_part_geometry_is_not_placed(self):
        for record in ({"id": "firebeetle2-esp32s3"}, {"id": "x", "simulation": {"wokwi": {"part": "wokwi-nothing", "pins": {}}}}, {}):
            with self.subTest(record=record):
                self.assertIsNone(picture_makers.place_alone(record))

    def test_a_record_whose_pin_the_geometry_lacks_is_not_placed(self):
        record = json.loads((ROOT / "parts" / "led-red-5mm.json").read_text())
        record["simulation"]["wokwi"]["pins"] = {"A": "A", "K": "NOPE"}
        self.assertIsNone(picture_makers.place_alone(record))


class TheFamilyMakerTest(unittest.TestCase):
    """spark's drawing of a family (P1467 F1 #2093): a part with no record and its ohms is a resistor of the family."""

    ASKED = PictureRequest(None, "breadboard-top", None, {"value": "330"},
                           picture_makers.FamilyChoice(picture_makers.FamilyPictureMaker.RESISTOR_FAMILY, {"ohms": "330"}, assumed=True))

    def test_a_resistor_with_its_ohms_gives_a_candidate_with_pins_made_by_the_family(self):
        made = picture_makers.FamilyPictureMaker().make(self.ASKED)
        self.assertEqual((made.made_by, made.likeness, made.view_box), ("family", "near", (0.0, 0.0, 16.04, 3.2)))
        self.assertEqual(sorted(made.pins), ["1", "2"])
        self.assertIn("330 ohm", made.credit)
        self.assertNotIn("http", made.credit)
        self.assertEqual(made.markup.count("<rect"), 5)

    def test_a_request_with_a_record_is_declined_for_it_names_no_family(self):
        asked = self.ASKED._replace(record={"id": "thing"})
        self.assertEqual(picture_makers.FamilyPictureMaker().make(asked), Decline("family", "the record names no family", ()))

    LED_RECORD = {"id": "led-red-5mm", "family": {"id": "led-round-5mm", "parameters": {"lens_color": "red"}},
                  "simulation": {"wokwi": {"part": "wokwi-led", "attrs": {"color": "red"}, "pins": {"A": "A", "K": "C"}}}}

    def led(self, **changed):
        record = dict(self.LED_RECORD, **changed)
        return self.ASKED._replace(record=record, attrs={"color": "red"})

    def test_a_record_with_a_family_gives_a_candidate_made_by_the_family_with_the_wokwi_pin_names(self):
        made = picture_makers.FamilyPictureMaker().make(self.led())
        self.assertEqual((made.made_by, made.likeness), ("family", "near"))
        self.assertEqual(sorted(made.pins), ["A", "C"])
        self.assertGreater(made.pins["A"][0], made.pins["C"][0])
        self.assertNotIn("http", made.credit)
        self.assertEqual(made.credit, "spark's drawing of led-red-5mm as its family, 5 mm round LED, T-1 3/4, red diffused lens "
                                      "(Kingbright L-7113ID), from its datasheet Rev V.29A, 09/04/2020 (Spec No DSAA6645).")

    def test_a_family_the_file_lacks_is_declined_by_its_id(self):
        made = picture_makers.FamilyPictureMaker(families={}).make(self.led())
        self.assertEqual(made.reason, "no family led-round-5mm in data/part-families.json")

    def test_a_family_id_that_is_no_family_is_declined(self):
        made = picture_makers.FamilyPictureMaker().make(self.led(family={"id": "x", "parameters": {}}))
        self.assertEqual(made.reason, "no family x in data/part-families.json")

    def test_a_lens_color_it_cannot_draw_is_declined_with_the_drawings_sentence(self):
        made = picture_makers.FamilyPictureMaker().make(self.led(family={"id": "led-round-5mm", "parameters": {"lens_color": "blue"}}))
        self.assertEqual((made.maker, made.reason), ("family", "the family draws no blue lens, only red"))

    def test_a_broken_family_block_is_declined_and_never_raises(self):
        for block in ("led-round-5mm", ["led-round-5mm"], {"parameters": {}}, {"id": 5, "parameters": {}},
                      {"id": "led-round-5mm", "parameters": ["red"]}, {"id": "led-round-5mm"}, {"id": ["led-round-5mm"], "parameters": {}}):
            with self.subTest(block=block):
                made = picture_makers.FamilyPictureMaker().make(self.led(family=block))
                self.assertEqual(made, Decline("family", "the record names no family", ()))

    def test_a_wokwi_block_of_the_wrong_shape_never_raises_and_leaves_the_pins_unrenamed(self):
        wokwi = self.LED_RECORD["simulation"]["wokwi"]
        shapes = {"simulation a list": {"simulation": ["x"]}, "simulation a string": {"simulation": "x"},
                  "wokwi a list": {"simulation": {"wokwi": ["x"]}}, "wokwi a string": {"simulation": {"wokwi": "x"}},
                  "pins a list": {"simulation": {"wokwi": dict(wokwi, pins=["A", "C"])}},
                  "pins a string": {"simulation": {"wokwi": dict(wokwi, pins="A")}},
                  "a pin's name a list": {"simulation": {"wokwi": dict(wokwi, pins={"A": "A", "K": ["C"]})}}}
        for name, changed in shapes.items():
            with self.subTest(name):
                made = picture_makers.FamilyPictureMaker().make(self.led(**changed))
                self.assertEqual(sorted(made.pins), ["A", "K"])

    BUTTON_RECORD = {"id": "tactile-button", "family": {"id": "tactile-button-6mm", "parameters": {}},
                     "simulation": {"wokwi": {"part": "wokwi-pushbutton-6mm", "pins": {"A": "1.l", "B": "2.l"},
                                              "picture_pin_names": {"4": "1.l", "3": "1.r", "2": "2.l", "1": "2.r"}}}}

    def button(self, **wokwi):
        record = dict(self.BUTTON_RECORD, simulation={"wokwi": dict(self.BUTTON_RECORD["simulation"]["wokwi"], **wokwi)})
        return self.ASKED._replace(record=record, attrs={})

    def test_a_button_names_its_four_pins_by_its_picture_pin_names(self):
        made = picture_makers.FamilyPictureMaker().make(self.button())
        self.assertEqual((made.made_by, made.likeness), ("family", "near"))
        self.assertEqual(sorted(made.pins), ["1.l", "1.r", "2.l", "2.r"])
        self.assertLess(made.pins["1.l"][0], made.pins["1.r"][0])
        self.assertLess(made.pins["1.l"][1], made.pins["2.l"][1])
        self.assertIn("Omron B3F-1000", made.credit)

    def test_picture_pin_names_of_the_wrong_shape_never_raises_and_leaves_the_pins_unrenamed(self):
        for name, value in {"a list": ["1.l"], "a string": "1.l", "a number": 5,
                            "a name that is no string": {"4": ["1.l"], "3": "1.r", "2": "2.l", "1": "2.r"}}.items():
            with self.subTest(name):
                made = picture_makers.FamilyPictureMaker().make(self.button(picture_pin_names=value))
                self.assertEqual(len(made.pins), 4)
                self.assertNotEqual(sorted(made.pins), ["1.l", "1.r", "2.l", "2.r"])

    def test_a_record_with_no_picture_pin_names_keeps_the_pins_it_has(self):
        wokwi = {key: value for key, value in self.BUTTON_RECORD["simulation"]["wokwi"].items() if key != "picture_pin_names"}
        made = picture_makers.FamilyPictureMaker().make(self.ASKED._replace(record=dict(self.BUTTON_RECORD, simulation={"wokwi": wokwi})))
        self.assertEqual(sorted(made.pins), ["1", "2", "3", "4"])

    def broken(self, family_id, change):
        """The repository's family `family_id` with `change` called on a copy of its facts and conventions."""
        from spark.sourcing import part_families
        family = part_families.read_families()[family_id]
        facts, conventions = dict(family.facts), dict(family.conventions)
        change(facts, conventions)
        return family._replace(facts=facts, conventions=conventions)

    def test_a_button_family_with_broken_facts_or_conventions_is_declined_and_never_raises(self):
        shapes = {"a missing convention key": lambda facts, conventions: conventions.pop("plunger_color_hex"),
                  "body_mm a string": lambda facts, conventions: facts.update(body_mm={"value": "6", "verified": True, "source": "omron-b3f"}),
                  "terminal_span_mm missing": lambda facts, conventions: facts.pop("terminal_span_mm")}
        for name, change in shapes.items():
            with self.subTest(name):
                family = self.broken("tactile-button-6mm", change)
                made = picture_makers.FamilyPictureMaker(families={"tactile-button-6mm": family}).make(self.button())
                self.assertIsInstance(made, Decline)
        nothing = self.broken("tactile-button-6mm", lambda facts, conventions: None)._replace(conventions=None)
        self.assertIsInstance(picture_makers.FamilyPictureMaker(families={"tactile-button-6mm": nothing}).make(self.button()), Decline)

    def test_an_led_family_with_broken_facts_or_conventions_is_declined_and_never_raises(self):
        shapes = {"a missing convention key": lambda facts, conventions: conventions.pop("flat_from_center_mm"),
                  "lead_spacing_mm a string": lambda facts, conventions: facts.update(lead_spacing_mm={"value": "2.54", "verified": True, "source": "x"}),
                  "flange_diameter_mm missing": lambda facts, conventions: facts.pop("flange_diameter_mm")}
        for name, change in shapes.items():
            with self.subTest(name):
                family = self.broken("led-round-5mm", change)
                made = picture_makers.FamilyPictureMaker(families={"led-round-5mm": family}).make(self.led())
                self.assertIsInstance(made, Decline)
        nothing = self.broken("led-round-5mm", lambda facts, conventions: None)._replace(conventions=None)
        self.assertIsInstance(picture_makers.FamilyPictureMaker(families={"led-round-5mm": nothing}).make(self.led()), Decline)

    def test_a_lens_color_that_is_not_a_string_is_declined(self):
        for color in (["red"], {"red": 1}, 5, None):
            with self.subTest(color=color):
                made = picture_makers.FamilyPictureMaker().make(self.led(family={"id": "led-round-5mm", "parameters": {"lens_color": color}}))
                self.assertIsInstance(made, Decline)

    def test_no_record_and_no_value_is_declined(self):
        for attrs in (None, {}, {"other": "1"}):
            with self.subTest(attrs=attrs):
                self.assertEqual(picture_makers.FamilyPictureMaker().make(self.ASKED._replace(attrs=attrs, family=None)),
                                 Decline("family", "the part has no record and no resistance", ()))

    def test_a_value_the_code_cannot_hold_is_declined_with_the_drawings_sentence(self):
        made = picture_makers.FamilyPictureMaker().make(self.ASKED._replace(family=self.ASKED.family._replace(parameters={"ohms": "332"})))
        self.assertEqual((made.maker, made.reason), ("family", "332 ohm has more than two significant figures, so the 4-band code cannot hold it"))

    def test_an_unknown_family_and_an_unknown_drawing_are_declined(self):
        maker = picture_makers.FamilyPictureMaker(families={})
        self.assertEqual(maker.make(self.ASKED).reason, "no family resistor-axial-quarter-watt in data/part-families.json")
        maker = picture_makers.FamilyPictureMaker(drawings={})
        self.assertEqual(maker.make(self.ASKED).reason,
                         "the family resistor-axial-quarter-watt names the drawing 'axial-resistor', which spark does not have")

    def test_a_drawing_that_breaks_the_picture_check_is_declined_with_its_code_and_element(self):
        made = picture_makers.FamilyPictureMaker(drawings={"axial-resistor": ScriptDrawing}).make(self.ASKED)
        self.assertEqual((made.maker, made.reason), ("family", "the drawing breaks picture_element at svg/script[0]"))

    def test_a_family_a_request_names_with_no_record_gives_that_family_and_its_own_credit(self):
        named = picture_makers.FamilyChoice("led-round-5mm", {"lens_color": "red"})
        made = picture_makers.FamilyPictureMaker().make(picture_makers.request_of(None, None, named))
        self.assertEqual(sorted(made.pins), ["A", "K"])
        self.assertTrue(made.credit.startswith("spark's drawing of a part of the family 5 mm round LED"))
        self.assertTrue(made.credit.endswith(" (lens_color red)."))
        self.assertNotIn("wattage or tolerance", made.credit)
        assumed = picture_makers.FamilyPictureMaker().make(self.ASKED)
        self.assertIn("The circuit names no wattage or tolerance", assumed.credit)

    def test_the_record_wins_over_a_family_the_request_names(self):
        resistor = picture_makers.FamilyChoice(picture_makers.FamilyPictureMaker.RESISTOR_FAMILY, {"ohms": "330"})
        made = picture_makers.FamilyPictureMaker().make(self.led()._replace(family=resistor))
        self.assertEqual(sorted(made.pins), ["A", "C"])
        self.assertIn("led-red-5mm as its family", made.credit)
        board = self.ASKED._replace(record={"id": "firebeetle2-esp32s3"}, family=resistor)
        self.assertEqual(picture_makers.FamilyPictureMaker().make(board), Decline("family", "the record names no family", ()))

    def test_it_says_what_it_uses(self):
        self.assertEqual(picture_makers.FamilyPictureMaker().uses(), picture_makers.MakerUses((), ("family", "attrs.value"), None, False))
        self.assertEqual(picture_makers.FamilyPictureMaker.NAME, "family")

    def test_the_part_s_attrs_reach_the_chain_and_a_part_with_none_asks_with_none(self):
        maker = PinMaker()
        part = placed_part("wokwi-resistor")._replace(attrs={"value": "330"})
        MadePartPictures(PictureMakerChain([maker])).picture(part)
        self.assertEqual(maker.requests, [PictureRequest(None, "breadboard-top", None, {"value": "330"}, picture_makers.FamilyChoice(
            picture_makers.FamilyPictureMaker.RESISTOR_FAMILY, {"ohms": "330"}, assumed=True))])


if __name__ == "__main__":
    unittest.main()
