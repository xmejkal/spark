"""
Where a person can search a seller for a part (P1901 #2725): data/sellers.json, each seller's own search address with its
source and the date it was read, and the links of one query for the sellers a brief names, in the brief's order. Spark
fetches nothing and keeps no price (W21).
"""

import json
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

# --- MVP ---
#: The sellers' table.
FILE = Path(__file__).resolve().parents[3] / "data" / "sellers.json"


def _host(address):
    """The host of `address` without a leading `www.`."""
    host = urlsplit(address).hostname or ""
    return host[4:] if host.startswith("www.") else host


class SellerLinks:
    """Value: the search address of each seller spark knows ({seller: {name, search}}), read once."""

    def __init__(self, table):
        self.table = table

    @classmethod
    def load(cls):
        return cls(json.loads(FILE.read_text(encoding="utf-8"))["sellers"])

    def links(self, query, names):
        """[{seller, name, host, url}] of `query` at each of the sellers `names` that has a row, in the order of `names`; `host`
        is the search address's host without `www.`, what a printed sheet keeps of the link."""
        return [{"seller": seller, "name": self.table[seller]["name"], "host": _host(self.table[seller]["search"]),
                 "url": self.table[seller]["search"].replace("{query}", quote_plus(query))} for seller in names if seller in self.table]

    def unlinked(self, names):
        """The sellers of `names` with no row: spark has no search link for them."""
        return [seller for seller in names if seller not in self.table]
# --- end MVP ---
