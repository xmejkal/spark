"""
Proof that a part family (P1467 F1 #2093) is read from data/part-families.json with every fact cited, and that the
resistor colour code turns ohms into the colours of its bands, by the 4-band code and by literals.

    python3 -m unittest tests.test_part_families
"""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_temp  # noqa: E402,F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from spark.sourcing import part_families  # noqa: E402

RESISTOR = "resistor-axial-quarter-watt"


def _family(change=None):
    """The repository's resistor family, `change` called on a deep copy of its JSON first."""
    parts = copy.deepcopy(part_families.read_families_json()[RESISTOR])
    if change:
        change(parts)
    return part_families.PartFamily.from_json(RESISTOR, parts)


class TheFamilyFileTest(unittest.TestCase):
    def test_the_repository_file_has_no_problem(self):
        families = part_families.read_families()
        self.assertEqual(sorted(families), [RESISTOR])
        self.assertEqual(part_families.family_problems(families[RESISTOR]), [])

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


if __name__ == "__main__":
    unittest.main()
