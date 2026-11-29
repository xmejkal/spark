"""
P1237 L3 (design row 11): the layout record, `.spark/layout-edits.json` (`spark.layout.layout_edits`): its reader, which
refuses what it does not know, its text, the claim of its part edits through the one place check, and the scene's
`edits`. On the hand-made surface of tests.test_layout_placement.

    python3 -m unittest tests.test_layout_edits
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit
from test_layout_placement import FOOTPRINT, hand_surface  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.core.errors import SparkError  # noqa: E402
from spark.core.outcomes import COULD_NOT_RUN  # noqa: E402
from spark.layout import layout_edits  # noqa: E402
from spark.layout.layout_edits import (LayoutEdits, LayoutRecordError, PartEdit, claim_part_edits,  # noqa: E402
                                       read_layout_edits, scene_edits)
from spark.layout.placement import NotHereResult, PlaceRules  # noqa: E402
from spark.layout.surface import HoleLedger  # noqa: E402

KINDS = {"breadboard": "breadboard"}
RECORD = {"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "record": None, "parts": [
    {"part": "TactileButton", "pin": "1.l", "hole": "50t.e", "turn": 90}]}}}


def project_with(record):
    """A scratch project whose .spark/layout-edits.json holds `record`, as JSON, or a str as it is."""
    project = Path(tempfile.mkdtemp())
    (project / ".spark").mkdir()
    text = record if isinstance(record, str) else json.dumps(record)
    (project / layout_edits.RECORD_FILE).write_text(text)
    return project


def with_part(**changed):
    record = json.loads(json.dumps(RECORD))
    record["surfaces"]["breadboard"]["parts"][0].update(changed)
    return record


class TheReaderTest(unittest.TestCase):
    def refused(self, record):
        with self.assertRaises(LayoutRecordError) as said:
            read_layout_edits(project_with(record), KINDS)
        self.assertIsInstance(said.exception, SparkError)
        self.assertEqual(said.exception.status, COULD_NOT_RUN)
        self.assertNotIn("%(", said.exception.fix)
        return said.exception.code

    def test_a_record_round_trips_byte_for_byte(self):
        text = json.dumps(RECORD, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        edits = read_layout_edits(project_with(text), KINDS)
        self.assertEqual(edits.text(), text)
        self.assertEqual(edits.parts_of("breadboard"), (PartEdit("TactileButton", "1.l", "50t.e", 90),))

    def test_no_file_is_an_empty_record(self):
        edits = read_layout_edits(Path(tempfile.mkdtemp()), KINDS)
        self.assertEqual(edits.parts_of("breadboard"), ())
        self.assertEqual(edits, LayoutEdits({}))

    def test_a_record_that_is_no_json_or_no_object_is_unreadable(self):
        self.assertEqual(self.refused("{"), "layout_record_unreadable")
        self.assertEqual(self.refused([RECORD]), "layout_record_unreadable")

    def test_a_newer_schema_is_newer_and_true_is_no_schema(self):
        self.assertEqual(self.refused(dict(RECORD, schema=2)), "layout_record_newer")
        self.assertEqual(self.refused(dict(RECORD, schema=True)), "layout_record_unreadable")

    def test_an_unknown_key_at_each_level_is_refused(self):
        self.assertEqual(self.refused(dict(RECORD, joins=[])), "layout_record_key_unknown")
        entry = dict(RECORD["surfaces"]["breadboard"], context="x")
        self.assertEqual(self.refused(dict(RECORD, surfaces={"breadboard": entry})), "layout_record_key_unknown")
        self.assertEqual(self.refused(with_part(name="6x6 mm tactile push button")), "layout_record_key_unknown")

    def test_a_turn_not_a_quarter_a_part_twice_and_another_kind_are_unreadable(self):
        self.assertEqual(self.refused(with_part(turn=45)), "layout_record_unreadable")
        twice = json.loads(json.dumps(RECORD))
        twice["surfaces"]["breadboard"]["parts"] *= 2
        self.assertEqual(self.refused(twice), "layout_record_unreadable")
        entry = dict(RECORD["surfaces"]["breadboard"], kind="perfboard")
        self.assertEqual(self.refused(dict(RECORD, surfaces={"breadboard": entry})), "layout_record_unreadable")
        self.assertEqual(self.refused(with_part(hole=12)), "layout_record_unreadable")


class TheEditsValueTest(unittest.TestCase):
    def test_a_new_edit_goes_last_and_drops_the_part_s_older_one(self):
        edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("A", "1", "1.a", 0))
        edits = edits.with_part("breadboard", "breadboard", PartEdit("B", "1", "2.a", 0))
        edits = edits.with_part("breadboard", "breadboard", PartEdit("A", "1", "3.a", 90))
        self.assertEqual(edits.parts_of("breadboard"), (PartEdit("B", "1", "2.a", 0), PartEdit("A", "1", "3.a", 90)))

    def test_without_drops_one_part_or_every_part_of_the_surface(self):
        edits = LayoutEdits({}).with_part("breadboard", "breadboard", PartEdit("A", "1", "1.a", 0))
        edits = edits.with_part("breadboard", "breadboard", PartEdit("B", "1", "2.a", 0))
        self.assertEqual(edits.without("breadboard", "A").parts_of("breadboard"), (PartEdit("B", "1", "2.a", 0),))
        self.assertEqual(edits.without("breadboard").parts_of("breadboard"), ())
        self.assertEqual(json.loads(edits.text())["surfaces"]["breadboard"]["record"], None)


class TheClaimTest(unittest.TestCase):
    def setUp(self):
        self.ledger = HoleLedger(hand_surface())

    def claim(self, *edits):
        footprints = {"Btn": FOOTPRINT, "Led": FOOTPRINT}
        return claim_part_edits(edits, self.ledger, footprints, lambda part: PlaceRules((), None))

    def test_an_edit_that_passes_claims_its_holes(self):
        claimed, refused = self.claim(PartEdit("Btn", "1", "1.a", 0))
        self.assertEqual((sorted(claimed["Btn"].pins), refused), (["1", "2"], {}))
        self.assertEqual(self.ledger.taken, {"1.a": "Btn 1", "3.a": "Btn 2", "2.a": "Btn, which covers it"})

    def test_a_second_edit_on_a_taken_hole_is_refused_and_names_the_first(self):
        claimed, refused = self.claim(PartEdit("Btn", "1", "1.a", 0), PartEdit("Led", "1", "3.b", 0))
        self.assertEqual(list(claimed), ["Btn"])
        self.assertEqual(refused, {"Led": NotHereResult("group_shared", {"pin": "1", "group": "3"})})
        claimed, refused = self.claim(PartEdit("Led", "2", "3.a", 0))
        self.assertEqual(refused, {"Led": NotHereResult("hole_taken", {"hole": "1.a", "by": "Btn 1"})})

    def test_an_unknown_part_pin_or_hole_is_refused_by_its_code_with_its_facts(self):
        claimed, refused = self.claim(PartEdit("Fan", "1", "1.a", 0), PartEdit("Btn", "9", "1.a", 0),
                                      PartEdit("Led", "1", "99.z", 0))
        self.assertEqual(claimed, {})
        self.assertEqual(refused, {"Fan": NotHereResult("part_not_in_plan", {"part": "Fan", "parts": "Btn, Led"}),
                                   "Btn": NotHereResult("pin_unknown", {"pin": "9", "pins": "1, 2"}),
                                   "Led": NotHereResult("hole_unknown", {"hole": "99.z"})})
        for found in refused.values():
            self.assertNotIn("%(", found.code.fix % found.facts)


class TheSceneEditsTest(unittest.TestCase):
    def test_each_edit_is_kept_or_not_and_null_when_the_plan_stopped(self):
        edits = (PartEdit("Btn", "1", "1.a", 0), PartEdit("Led", "1", "3.b", 90))
        refused = {"Led": NotHereResult("hole_taken", {})}
        self.assertEqual(scene_edits(edits, refused, False), [
            {"part": "Btn", "pin": "1", "hole": "1.a", "turn": 0, "kept": True},
            {"part": "Led", "pin": "1", "hole": "3.b", "turn": 90, "kept": False}])
        self.assertEqual([one["kept"] for one in scene_edits(edits, refused, True)], [None, None])


if __name__ == "__main__":
    unittest.main()
