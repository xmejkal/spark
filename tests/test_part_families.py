"""
Proof that a part family (P1467 F1 #2093) is read from data/part-families.json with every fact cited, and that the
resistor colour code turns ohms into the colours of its bands, by the 4-band code and by literals.

    python3 -m unittest tests.test_part_families
"""

import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.sourcing import part_families  # noqa: E402

RESISTOR = "resistor-axial-quarter-watt"
LED = "led-round-5mm"
BUTTON = "tactile-button-6mm"


def _family(change=None):
    """The repository's resistor family, `change` called on a deep copy of its JSON first."""
    parts = copy.deepcopy(part_families.read_families_json()[RESISTOR])
    if change:
        change(parts)
    return part_families.PartFamily.from_json(RESISTOR, parts)


class TheTactileButtonFamilyTest(unittest.TestCase):
    def test_it_reads_the_datasheets_facts(self):
        family = part_families.read_families()[BUTTON]
        facts = [family.fact(name) for name in ("body_mm", "plunger_diameter_mm", "hole_pattern_across_mm", "hole_pattern_along_mm",
                                                "terminal_width_mm", "terminal_span_mm", "plunger_color")]
        self.assertEqual(facts, [6.0, 3.5, 6.5, 4.5, 0.7, 7.7, "ivory"])
        self.assertEqual(family.drawing, "tactile-button")

    def test_the_joined_pins_are_4_3_and_2_1(self):
        self.assertEqual(part_families.read_families()[BUTTON].fact("joined_pins"), [["1", "2"], ["3", "4"]])

    def test_its_heights_are_the_b3f_1000_s_side_view(self):
        """P1893: the 3D view stands the button on these: the plunger's top 4.3 and the body's top 3.4 above the seat."""
        family = part_families.read_families()[BUTTON]
        self.assertEqual([family.fact(name) for name in ("height_mm", "body_height_mm")], [4.3, 3.4])


class TheButtonRecordsPicturePinsTest(unittest.TestCase):
    """The record's `picture_pin_names` sends each pair that the datasheet joins to a pair that Wokwi's part joins."""

    def test_each_joined_pair_of_the_family_is_a_joined_pair_of_wokwis_part(self):
        root = Path(__file__).resolve().parent.parent
        record = json.loads((root / "parts" / "tactile-button.json").read_text(encoding="utf-8"))
        names = record["simulation"]["wokwi"]["picture_pin_names"]
        geometry = json.loads((root / "data" / "wokwi-geometry.json").read_text(encoding="utf-8"))
        wokwi_pairs = {frozenset(pair) for pair in geometry["parts"][record["simulation"]["wokwi"]["part"]]["joined_pins"]}
        family_pairs = part_families.read_families()[BUTTON].fact("joined_pins")
        self.assertEqual({frozenset(names[pin] for pin in pair) for pair in family_pairs}, wokwi_pairs)
        self.assertEqual(sorted(names), ["1", "2", "3", "4"])


class TheFamilyFileTest(unittest.TestCase):
    def test_the_repository_file_has_no_problem(self):
        families = part_families.read_families()
        self.assertEqual(sorted(families), sorted([LED, RESISTOR, BUTTON]))
        for family_id, family in families.items():
            with self.subTest(family=family_id):
                self.assertEqual(part_families.family_problems(family), [])

    def test_the_resistor_reads_its_cited_facts(self):
        family = _family()
        self.assertEqual((family.fact("body_length_mm"), family.fact("body_diameter_mm"), family.fact("lead_diameter_mm")),
                         (6.3, 2.4, 0.55))
        self.assertEqual(family.drawing, "axial-resistor")
        self.assertEqual(family.conventions["lead_spacing_mm"], 15.24)

    def test_a_fact_with_no_source_fails(self):
        problems = part_families.family_problems(_family(lambda parts: parts["facts"]["body_length_mm"].pop("source")))
        self.assertEqual(len(problems), 1)
        self.assertIn("facts.body_length_mm has no 'source'", problems[0])

    def test_a_document_with_no_sha256_fails(self):
        problems = part_families.family_problems(_family(lambda parts: parts["documents"]["yageo-cfr"].pop("sha256")))
        self.assertEqual(problems, ["documents.yageo-cfr names no kept file: it needs a 64-hex sha256 and a plain file name"])

    def test_a_document_with_no_url_or_version_fails(self):
        problems = part_families.family_problems(_family(lambda parts: parts["documents"]["yageo-cfr"].pop("url")))
        self.assertEqual(problems, ["documents.yageo-cfr has no 'url'"])
        problems = part_families.family_problems(_family(lambda parts: parts["documents"]["yageo-cfr"].pop("version")))
        self.assertEqual(problems, ["documents.yageo-cfr has no 'version'"])

    def test_a_fact_whose_source_names_no_document_fails(self):
        def change(parts):
            parts["facts"]["body_length_mm"]["source"] = "a shop page, page 3"
        problems = part_families.family_problems(_family(change))
        self.assertEqual(problems, ["facts.body_length_mm: its source 'a shop page, page 3' names none of the documents ['yageo-cfr']"])


class TheLedFamilyTest(unittest.TestCase):
    FAMILY = part_families.read_families()[LED]

    def test_it_reads_the_datasheets_sizes_as_literals(self):
        facts = [self.FAMILY.fact(name) for name in ("lens_diameter_mm", "flange_diameter_mm", "lead_spacing_mm", "lead_size_mm")]
        self.assertEqual(facts, [5.0, 5.9, 2.54, 0.5])
        self.assertEqual((self.FAMILY.drawing, sorted(self.FAMILY.parameters)), ("round-led", ["lens_color"]))

    def test_its_heights_are_the_side_view_s(self):
        """P1893: the 3D view stands the LED on these: 8.6 from the flange's back to the lens's top, the flange 1.0 thick."""
        self.assertEqual([self.FAMILY.fact(name) for name in ("height_mm", "flange_thickness_mm")], [8.6, 1.0])

    def test_the_flat_is_on_the_cathode_and_unverified_with_its_reason(self):
        flat = self.FAMILY.facts["flat_side"]
        self.assertEqual((flat["value"], flat["verified"]), ("cathode", False))
        self.assertTrue(flat["why_it_matters"])

    def test_its_red_lens_has_three_stops(self):
        self.assertEqual(len(self.FAMILY.conventions["lens_colors"]["red"]["stops"]), 3)


class TheFamilySizesTest(unittest.TestCase):
    """P1893: `sizes()`, a family's `_mm` facts as the scene carries them (a verified value, else None), and
    `conventions_mm()`, its `_mm` drawing choices, for the 3D view's shapes."""

    FAMILIES = part_families.read_families()

    def test_the_led_s_sizes_are_its_verified_mm_facts(self):
        self.assertEqual(self.FAMILIES[LED].sizes(), {"lens_diameter_mm": 5.0, "flange_diameter_mm": 5.9, "lead_spacing_mm": 2.54,
                                                      "lead_size_mm": 0.5, "height_mm": 8.6, "flange_thickness_mm": 1.0})

    def test_the_led_s_conventions_are_its_mm_numbers_only(self):
        """`lead_opacity` (0.5) is a number whose name does not end in _mm, and `lens_colors` is no number."""
        self.assertEqual(self.FAMILIES[LED].conventions_mm(), {"flat_from_center_mm": 2.5})

    def test_the_resistor_s_conventions_hold_its_band_places(self):
        self.assertEqual(self.FAMILIES[RESISTOR].conventions_mm(), {"lead_spacing_mm": 15.24, "band_centers_mm": [-2.5, -1.4, -0.5, 2.175],
                                                                     "band_width_mm": 0.5, "band_outline_mm": 0.05})

    def test_no_family_names_one_word_as_a_size_and_a_convention(self):
        """P1893 (review A2): the 3D look merges the two, so a shared name would hide one; none is shared."""
        self.assertEqual({family_id: sorted(set(family.sizes()) & set(family.conventions_mm())) for family_id, family in self.FAMILIES.items()},
                         {RESISTOR: [], LED: [], BUTTON: []})

    def test_a_null_fact_stays_a_key_with_none(self):
        family = _family(lambda block: block["facts"].update(x_mm={"value": None, "verified": False, "source": "yageo-cfr, page 3"}))
        self.assertIsNone(family.sizes()["x_mm"])
        self.assertIn("x_mm", family.sizes())

    def test_an_unverified_value_is_never_a_size(self):
        family = _family(lambda block: block["facts"].update(x_mm={"value": 1.6, "verified": False, "source": "yageo-cfr, page 3"}))
        self.assertIsNone(family.sizes()["x_mm"])

    def test_a_verified_mm_fact_in_words_is_no_size(self):
        family = _family(lambda block: block["facts"].update(x_mm={"value": "1.6", "verified": True, "source": "yageo-cfr, page 3"}))
        self.assertIsNone(family.sizes()["x_mm"])


class TheRecordFamilyTest(unittest.TestCase):
    """`record_family_problems`: the sentences of a part record's `family` block."""
    FAMILIES = part_families.read_families()

    def problems(self, block):
        return part_families.record_family_problems({"family": block}, self.FAMILIES)

    def test_a_record_with_no_family_has_no_problem(self):
        self.assertEqual(part_families.record_family_problems({}, self.FAMILIES), [])

    def test_the_buttons_family_has_no_problem_and_takes_no_parameter(self):
        self.assertEqual(self.problems({"id": BUTTON, "parameters": {}}), [])
        self.assertEqual(self.problems({"id": BUTTON, "parameters": {"color": "x"}}),
                         ["family.parameters.color is no parameter of tactile-button-6mm ()"])

    def test_the_leds_family_has_no_problem(self):
        self.assertEqual(self.problems({"id": LED, "parameters": {"lens_color": "red"}}), [])

    def test_an_id_that_is_no_family_lists_the_ids(self):
        self.assertEqual(self.problems({"id": "x", "parameters": {}}),
                         ["family.id is 'x', which is no family of data/part-families.json (led-round-5mm, resistor-axial-quarter-watt, tactile-button-6mm)"])

    def test_a_parameter_the_family_does_not_name(self):
        self.assertEqual(self.problems({"id": LED, "parameters": {"lens_color": "red", "size": 3}}),
                         ["family.parameters.size is no parameter of led-round-5mm (lens_color)"])

    def test_a_parameter_the_family_names_and_the_record_lacks(self):
        self.assertEqual(self.problems({"id": LED, "parameters": {}}), ["family.parameters lacks lens_color, which led-round-5mm names"])

    def test_a_missing_parameters_block_lacks_them_all(self):
        self.assertEqual(self.problems({"id": LED}), ["family.parameters lacks lens_color, which led-round-5mm names"])


class TheColorCodeTest(unittest.TestCase):
    CODE = part_families.ResistorColorCode(_family().fact("color_code"))

    def test_bands_by_literals(self):
        for ohms, colors in ((330, ("orange", "orange", "brown")), (10000, ("brown", "black", "orange")),
                             (4700, ("yellow", "violet", "red")), (1000000, ("brown", "black", "green")),
                             (4.7, ("yellow", "violet", "gold")), (1, ("brown", "black", "gold")),
                             ("330", ("orange", "orange", "brown")), (0.47, ("yellow", "violet", "silver"))):
            with self.subTest(ohms=ohms):
                self.assertEqual(self.CODE.bands(ohms), colors)

    def test_a_colors_hex_is_the_datasheets_swatch(self):
        self.assertEqual([self.CODE.hex(name) for name in ("orange", "brown", "gold")], ["#ff6600", "#993300", "#ffcc99"])

    def test_a_value_the_code_cannot_hold_raises_with_the_value_in_the_sentence(self):
        for ohms, text in ((332, "332"), (0, "0"), (-5, "-5"), ("abc", "abc"), (1e9, "1000000000.0"), (float("inf"), "inf")):
            with self.subTest(ohms=ohms):
                with self.assertRaises(ValueError) as raised:
                    self.CODE.bands(ohms)
                self.assertIn(text, str(raised.exception))


class TheOhmsRuleTest(unittest.TestCase):
    """P2037: `ohms_of` reads the k and M suffixes, then the family's colour code gives the four bands."""

    def test_ohms_of_reads_the_suffixes(self):
        for value, ohms in (("4.7k", 4700), ("10k", 10000), ("1M", 1000000), ("2K", 2000)):
            with self.subTest(value=value):
                self.assertEqual(part_families.ohms_of(value), ohms)

    def test_ohms_of_leaves_any_other_value_as_it_is(self):
        for value in ("330", "abc", "330 ohm", "", "k", 330, None):
            with self.subTest(value=value):
                self.assertEqual(part_families.ohms_of(value), value)

    def test_the_four_bands_by_literals(self):
        family = _family()
        for ohms, colors in (("330", ["orange", "orange", "brown", "gold"]), ("4.7k", ["yellow", "violet", "red", "gold"]),
                             ("0.47", ["yellow", "violet", "silver", "gold"])):
            with self.subTest(ohms=ohms):
                self.assertEqual(family.bands({"ohms": ohms}), colors)

    def test_a_value_the_code_cannot_hold_gives_no_bands(self):
        family = _family()
        for parameters in ({"ohms": "4.75k"}, {"ohms": ""}, {"ohms": "abc"}, {"ohms": "0"}, {"ohms": "330 ohm"}, {}, None):
            with self.subTest(parameters=parameters):
                self.assertIsNone(family.bands(parameters))

    def test_a_family_with_no_tolerance_band_gives_no_bands_never_a_null_band(self):
        family = _family(lambda block: block["facts"].pop("tolerance_band"))
        self.assertIsNone(family.bands({"ohms": "330"}))

    def test_a_family_with_no_color_code_gives_no_bands(self):
        led = part_families.read_families()[LED]
        self.assertIsNone(led.bands({"ohms": "330"}))


if __name__ == "__main__":
    unittest.main()
