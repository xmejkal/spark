"""P1901 #2725: the sellers' table (data/sellers.json) and the search link of a part's number at each seller of a brief."""

import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ itself: suite_temp, however the suite is run
import suite_temp  # noqa: E402,F401  (P172) this process's temp folder, removed at exit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from spark.sourcing.seller_links import SellerLinks  # noqa: E402


class TheSellersTableTest(unittest.TestCase):
    """Each row is a seller's own search address, with its source and the date it was read."""

    def test_each_row_is_an_https_search_with_one_query_and_a_dated_note(self):
        table = json.loads((ROOT / "data" / "sellers.json").read_text(encoding="utf-8"))["sellers"]
        self.assertIn("laskakit", table)
        for seller, row in table.items():
            with self.subTest(seller=seller):
                self.assertTrue(row["search"].startswith("https://"))
                self.assertEqual(row["search"].count("{query}"), 1)
                self.assertRegex(row["//search"], r"read \d{4}-\d{2}-\d{2}")
                self.assertTrue(row["name"])


class TheLinksTest(unittest.TestCase):
    """The links of one query, in the order of the names a brief gives."""

    LINKS = SellerLinks({"gme": {"name": "GME", "search": "https://gme.example/find?q={query}"},
                         "tme": {"name": "TME", "search": "https://tme.example/s/?p={query}&x=1"}})

    def test_a_query_with_spaces_is_encoded(self):
        self.assertEqual(self.LINKS.links("6x6 mm button&co", ["gme"]),
                         [{"seller": "gme", "name": "GME", "host": "gme.example", "url": "https://gme.example/find?q=6x6+mm+button%26co"}])

    def test_the_links_follow_the_order_of_the_names_given(self):
        self.assertEqual([link["seller"] for link in self.LINKS.links("L-7113ID", ["tme", "gme"])], ["tme", "gme"])
        self.assertEqual(self.LINKS.links("L-7113ID", ["tme"])[0]["url"], "https://tme.example/s/?p=L-7113ID&x=1")

    def test_a_name_with_no_row_has_no_link_and_is_unlinked(self):
        self.assertEqual([link["seller"] for link in self.LINKS.links("L-7113ID", ["nosuch", "gme"])], ["gme"])
        self.assertEqual(self.LINKS.unlinked(["tme", "nosuch", "gme", "other"]), ["nosuch", "other"])

    def test_the_shipped_table_loads(self):
        links = SellerLinks.load().links("DFR0975", ["botland"])
        self.assertEqual(links, [{"seller": "botland", "name": "Botland", "host": "botland.cz", "url": "https://botland.cz/hledat?s=DFR0975"}])
        self.assertEqual(SellerLinks.load().links("x", ["laskakit"])[0]["host"], "laskakit.cz")  # the printed sheet's words, without www.
        self.assertTrue(re.match(r"https://", SellerLinks.load().links("x", ["tme"])[0]["url"]))


if __name__ == "__main__":
    unittest.main()
