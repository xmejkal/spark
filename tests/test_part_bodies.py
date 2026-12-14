"""
Proof that the core picks each breadboard part's 3D body (P2037 #2894): `FamilyBodyMaker` answers for a part of a known
family whose needed sizes are verified and fit together, declines with its reason and the missing fields otherwise, and
`body_notes` says which parts lie flat. The cases are those that left `screens/tests/board_3d.test.ts`.

    python3 -m unittest tests.test_part_bodies
"""

import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401
import made_up_glb  # noqa: E402
from test_kept_model import record_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.breadboard import part_bodies  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "screens" / "tests" / "fixtures" / "button-light.scene.json"
PARTS = {part["id"]: part for part in json.loads(FIXTURE.read_text(encoding="utf-8"))["data"]["parts"]}
FAMILY = {"made_by": "family", "declines": []}


def _part(part_id, block=None, **change):
    """A deep copy of the fixture's part `part_id`, with `change` merged into its family's `block` ("sizes", "conventions",
    "parameters") or, with no block, into the family itself."""
    part = copy.deepcopy(PARTS[part_id])
    target = part["family"][block] if block else part["family"]
    target.update(change)
    return part


def _no_bands(part_id):
    """A deep copy of the fixture's part with no `family.bands`: a value the 4-band code cannot hold."""
    part = copy.deepcopy(PARTS[part_id])
    part["family"].pop("bands", None)
    return part


def _flat(part):
    """The one decline of a part that lies flat, as (reason, missing)."""
    body = part_bodies.body_of(part)
    assert body["made_by"] is None, body
    (decline,) = body["declines"]
    assert decline["maker"] == "family", decline
    return decline["reason"], decline["missing"]


class TheFamilyBodyTest(unittest.TestCase):
    def test_the_led_the_resistor_and_the_button_stand(self):
        bands = dict(PARTS["R1"]["family"], bands=["orange", "orange", "brown", "gold"])
        for part in (PARTS["LedRed5mm"], PARTS["TactileButton"], dict(PARTS["R1"], family=bands)):
            with self.subTest(part=part["id"]):
                self.assertEqual(part_bodies.body_of(part), FAMILY)

    def test_the_board_names_no_family(self):
        self.assertEqual(part_bodies.body_of(PARTS["board"]),
                         {"made_by": None, "declines": [{"maker": "family", "reason": "the part names no family", "missing": []}]})

    def test_a_needed_size_null_or_absent_declines_and_names_it(self):
        absent = copy.deepcopy(PARTS["LedRed5mm"])
        del absent["family"]["sizes"]["flange_thickness_mm"]
        for part, name in ((_part("LedRed5mm", "sizes", height_mm=None), "height_mm"), (absent, "flange_thickness_mm")):
            with self.subTest(name=name):
                reason, missing = _flat(part)
                self.assertEqual(missing, [name])
                self.assertIn(name, reason)

    def test_a_size_it_does_not_need_changes_nothing(self):
        self.assertEqual(part_bodies.body_of(_part("LedRed5mm", "sizes", lead_size_mm=None)), FAMILY)

    def test_a_size_of_the_wrong_form_declines(self):
        for value in (0, -6, "6", True, [], [6.0]):
            with self.subTest(value=value):
                self.assertEqual(_flat(_part("TactileButton", "sizes", body_mm=value))[1], ["body_mm"])

    def test_the_resistor_needs_a_centre_for_each_of_its_four_bands(self):
        for centres in (2.5, [-2.5, -1.4, -0.5], [], [-2.5, -1.4, -0.5, "2.175"]):
            with self.subTest(centres=centres):
                part = _part("R1", "conventions", band_centers_mm=centres)
                part["family"]["bands"] = ["orange", "orange", "brown", "gold"]
                self.assertEqual(_flat(part)[1], ["band_centers_mm"])

    def test_the_led_s_flat_lies_inside_its_flange(self):
        self.assertEqual(_flat(_part("LedRed5mm", "conventions", flat_from_center_mm=3.5)),
                         ("its flat lies outside its flange", []))
        self.assertEqual(part_bodies.body_of(_part("LedRed5mm", "conventions", flat_from_center_mm=2.95)), FAMILY)

    def test_the_button_s_plunger_stands_above_its_body(self):
        for height in (3.0, 3.4):
            with self.subTest(height=height):
                self.assertEqual(_flat(_part("TactileButton", "sizes", height_mm=height)),
                                 ("its plunger does not stand above its body", []))

    def test_a_lens_colour_it_does_not_know_declines(self):
        self.assertEqual(_flat(_part("LedRed5mm", "parameters", lens_color="ultraviolet"))[1], ["family.parameters.lens_color"])

    def test_a_resistor_with_no_bands_declines(self):
        self.assertEqual(_flat(_no_bands("R1"))[1], ["family.parameters.ohms"])

    def test_a_part_on_fewer_than_two_pins_declines(self):
        part = copy.deepcopy(PARTS["LedRed5mm"])
        part["pins"] = part["pins"][:1]
        self.assertEqual(_flat(part), ("it stands on fewer than two pins", []))

    def test_a_family_with_no_body_declines(self):
        self.assertEqual(_flat(_part("LedRed5mm", id="xiao-esp32c6")), ("the family xiao-esp32c6 has no body", []))


class TheBodyNotesTest(unittest.TestCase):
    def _parts(self):
        parts = [_no_bands(part_id) if part_id == "R1" else copy.deepcopy(part) for part_id, part in PARTS.items()]
        for part in parts:
            part["body"] = part_bodies.body_of(part)
        return parts

    def test_the_flat_parts_but_the_board(self):
        """The resistor with no bands lies flat; the board, which lies flat too, is left out."""
        self.assertEqual(part_bodies.body_notes(self._parts()), [{"words": "Flat, as its shape or size is not known: {parts}.", "parts": ["R1"]}])

    def test_no_flat_part_gives_no_note(self):
        parts = [part for part in self._parts() if part["id"] != "R1"]
        self.assertEqual(part_bodies.body_notes(parts), [])

    def test_the_note_of_a_model_that_is_not_shown_names_the_parts_once(self):
        self.assertEqual(part_bodies.FLAT_NOTE, "Flat on this screen, as its model is not shown: {parts}.")
        self.assertEqual(part_bodies.FLAT_NOTE.count("{parts}"), 1)

    def test_the_words_are_the_viewer_s_and_name_the_parts_once(self):
        self.assertEqual(part_bodies.FLAT_WORDS, "Flat, as its shape or size is not known: {parts}.")
        for note in part_bodies.body_notes(self._parts()):
            self.assertEqual(note["words"].count("{parts}"), 1)


class TheStoredBodyTest(unittest.TestCase):
    """P2037 #2894 PR 2b-1: a board whose record keeps a model gets the `stored` body, in front of the family's."""

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        each = mock.patch.dict(os.environ, {"SPARK_HOME": self.home})
        each.start()
        self.addCleanup(each.stop)
        data = made_up_glb.glb()
        place = Path(self.home) / "sources" / hashlib.sha256(data).hexdigest()
        place.mkdir(parents=True)
        (place / "rough.glb").write_bytes(data)
        self.data, self.record = data, dict(record_for(data), wokwi_part_type="board-xiao-esp32-c6")  # Wokwi's drawing turns the frame 180 degrees

    def body(self, turn=0, record=False):
        part = dict(copy.deepcopy(PARTS["board"]), turn=turn)
        return part_bodies.body_of(part, self.record if record is False else record)

    def test_a_valid_block_gives_the_stored_body_with_its_facts(self):
        body = self.body()
        self.assertEqual((body["made_by"], body["declines"]), ("stored", []))
        self.assertEqual(body["model"], {"part_id": "xiao", "sha256": hashlib.sha256(self.data).hexdigest(), "bytes": len(self.data), "triangles": 12,
                                         "box_mm": {"lo": [-8.89, 0.0, -11.90], "hi": [8.89, 4.84, 10.41]}})
        self.assertEqual(body["seat"], {"turn_deg": 0, "lift_mm": 0})
        self.assertEqual(body["not_verified"], [{"name": "thickness_mm", "words": "board thickness", "value": 1.6, "origin": "a guess"}])

    def test_the_turn_is_the_part_s_and_the_frame_s_and_the_model_s_end(self):
        """0 + 180 (the frame) + 180 (the USB end at -z) gives 0; 90 gives 90; a USB end at +z gives the frame's alone."""
        self.assertEqual([self.body(turn)["seat"]["turn_deg"] for turn in (0, 90, 270)], [0, 90, 270])
        plus = dict(self.record, models={"rough": dict(self.record["models"]["rough"], seat=dict(self.record["models"]["rough"]["seat"], usb_end="+z",
                                                                                                    box_mm={"lo": [-8.89, 0.0, -10.41], "hi": [8.89, 4.84, 11.90]}))})
        self.assertEqual(self.body(0, plus)["seat"]["turn_deg"], 180)

    def test_a_record_with_no_models_block_is_not_the_makers_and_leaves_no_decline(self):
        without = {key: value for key, value in self.record.items() if key != "models"}
        for record in (without, None):
            self.assertEqual(self.body(0, record), {"made_by": None, "declines": [{"maker": "family", "reason": "the part names no family", "missing": []}]})
        self.assertEqual(part_bodies.body_of(PARTS["LedRed5mm"], {"id": "led"}), FAMILY)

    def test_a_block_that_fails_its_check_declines_with_the_reason_and_the_family_is_asked_next(self):
        record = dict(self.record, models={"rough": dict(self.record["models"]["rough"], triangles=99)})
        body = self.body(0, record)
        self.assertEqual(body["made_by"], None)
        self.assertEqual([each["maker"] for each in body["declines"]], ["stored", "family"])
        self.assertIn("its triangles are 12", body["declines"][0]["reason"])


class TheStoredNotesTest(unittest.TestCase):
    STORED = {"id": "board", "body": {"made_by": "stored", "declines": [], "not_verified": [
        {"name": "thickness_mm", "words": "board thickness", "value": 1.6, "origin": "x"},
        {"name": "shield_height_mm", "words": "shield height", "value": 2.0, "origin": "x"},
        {"name": "usb_socket_mm", "words": "USB socket", "value": [1, 2, 3], "origin": "x"}]}}

    def test_a_stored_part_adds_what_is_not_verified_and_where_it_sits(self):
        notes = part_bodies.body_notes([self.STORED])
        self.assertEqual(notes, [{"words": "{parts}: board thickness, shield height and USB socket not verified.", "parts": ["board"]},
                                 {"words": "On the board's face, as its header height is not known: {parts}.", "parts": ["board"]}])
        for note in notes:
            self.assertEqual(note["words"].count("{parts}"), 1)

    def test_a_stored_part_with_nothing_unverified_adds_only_where_it_sits(self):
        part = dict(self.STORED, body=dict(self.STORED["body"], not_verified=[]))
        self.assertEqual([note["words"] for note in part_bodies.body_notes([part])], ["On the board's face, as its header height is not known: {parts}."])


if __name__ == "__main__":
    unittest.main()
