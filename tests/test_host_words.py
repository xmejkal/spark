"""P1733 (#2467): `spark.core.host_words.on_page`, the core's one walk that puts each `<key>_on_page` sibling in the place of its key."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from spark.core.host_words import on_page  # noqa: E402


class OnPageTest(unittest.TestCase):
    def test_a_nested_sibling_takes_the_place_of_its_key_and_goes(self):
        found = on_page({"data": {"now": {"says": "Ask Claude.", "says_on_page": "Use the button.", "phase": "build"}}})
        self.assertEqual(found, {"data": {"now": {"says": "Use the button.", "phase": "build"}}})

    def test_a_key_with_no_sibling_is_as_it_was(self):
        self.assertEqual(on_page({"says": "Ask Claude."}), {"says": "Ask Claude."})

    def test_a_sibling_whose_key_is_missing_takes_the_keys_name(self):
        self.assertEqual(on_page({"heading_on_page": "NOW (build)"}), {"heading": "NOW (build)"})

    def test_a_list_is_walked_and_a_scalar_is_returned_as_it_is(self):
        found = on_page({"notes": [{"sentence": "a", "sentence_on_page": "b"}, "plain", 3, None]})
        self.assertEqual(found, {"notes": [{"sentence": "b"}, "plain", 3, None]})
        self.assertEqual((on_page("x"), on_page(None), on_page(7)), ("x", None, 7))

    def test_a_sibling_that_is_not_a_string_is_a_data_key_and_is_left_as_it_is(self):
        data = {"x": {"id": "x"}, "x_on_page": {"id": "x_on_page"}, "note": "n", "note_on_page": None}
        self.assertEqual(on_page({"needs": [data]}), {"needs": [data]})

    def test_the_answer_is_a_new_value_and_the_given_one_is_not_changed(self):
        given = {"a": [{"s": 1, "s_on_page": 2}]}
        on_page(given)
        self.assertEqual(given, {"a": [{"s": 1, "s_on_page": 2}]})


if __name__ == "__main__":
    unittest.main()
