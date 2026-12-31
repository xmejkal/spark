"""
`parts.py --drawer`: what you own, as an Operation on the core (P726 PR 2). It was `part_handlers._op_drawer`. One line per
entry: its key (the `entry` `--drawer-set` takes), label, count, the record it is, unsure, skip, who holds how many and what that leaves free (P1769), and `none_left` ("none left, held by <project>") on a held part with a count of 0 (P1869). The text
prints every entry; with --json, a page holds at most 20 entries and about 3,400 bytes, and fewer with long labels. `truncated.next`
asks for the rest. It writes nothing.
"""

import json

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, Argument
from platform_base.core.text_guards import printable
from spark.records import store
from spark.records.answer_operation import ANSWER_ARGUMENTS
from spark.records.record_kind import Answer
from spark.sourcing.drawer import FILTERS, DrawerQuery, question
from spark.sourcing.drawer import listing as drawer_listing  # the Operation's own dest is `drawer`
from spark.sourcing.part_operation import PartOperation


#: The summary of the listing, Python's sentence for every interface (P1769).
SUMMARY_OWNED = "%d %s you own. Spark knows %d of them, and %d %s held by your projects."
SUMMARY_FOUND = "%d %s “%s”."
SUMMARY_NO_MATCH = "No part matches “%s”."
SUMMARY_EMPTY = "Your drawer is empty. Tell Claude what you own, or bring in your orders with /spark:drawer."
#: A held part with a count of 0 (P1869): the drawer's sentence by number, and each such row's own words.
GONE_HELD = ("%d part that your projects hold is gone: you have none of it.", "%d parts that your projects hold are gone: you have none of them.")
NONE_LEFT = "none left, held by %s"


def gone_held(row):
    """A part with a count of 0 that a project still holds."""
    return row["count"] == 0 and bool(row["holds"])


def gone_held_says(rows):
    """The one sentence about the parts that projects hold and you have none of, or "" for none."""
    n = sum(1 for row in rows if gone_held(row))
    return GONE_HELD[n != 1] % n if n else ""


def summary(query, rows, counts):
    """The sentence over the listing: what you own (a count that is not 0), or what the search found."""
    if not rows:
        return SUMMARY_EMPTY
    if not query.search.strip():
        owned = DrawerQuery().select([row for row in rows if row["count"] != 0])[1]  # a held part at 0 is in the rows, not in "you own"
        return " ".join(filter(None, [SUMMARY_OWNED % (owned["all"], "part" if owned["all"] == 1 else "parts", owned["known"], owned["held"],
                                                       "is" if owned["held"] == 1 else "are"), gone_held_says(rows)]))
    if not counts["all"]:
        return SUMMARY_NO_MATCH % query.search
    return SUMMARY_FOUND % (counts["all"], "part matches" if counts["all"] == 1 else "parts match", query.search)


# --- MVP ---
class ListDrawer(PartOperation):
    """Operation: `drawer` as parts.py answers it: the entries a search and a filter leave, paged from `--from`, the count of
    each filter, the summary sentence and the one "maybe owned" question (P1769)."""

    name = "drawer"
    serves = ("story-find-a-part-in-the-drawer",)
    data_keys = ('entries', 'counts', 'summary', 'question')
    project_places = ()  # it acts on the store, not on a project
    arguments = (Argument(("--drawer",), "drawer", bool, "what you own: each entry's key, label, count, the record it is, unsure, skip, holds and free, and none_left on a held part with a count of 0; with --json, a page holds at most 20 entries and about 3,400 bytes, and fewer with long labels. `truncated.next` asks for the rest"),
                 Argument(("--search",), "search", str, "words that must all be in an entry's label, key or record id (any case)", ""),
                 Argument(("--filter",), "filter_by", str, "which entries: all, held (by a project), known (spark has its record), "
                          "unsure (maybe owned), skipped, or gone (a count of 0, which all and held keep only while a project holds it, and a search finds)", "all", choices=FILTERS),
                 ANSWER_ARGUMENTS["start"], COMMON_ARGUMENTS[JSON_DEST])

    def build_answer(self, start, drawer=True, search="", filter_by="all"):
        rows, query = drawer_listing(), DrawerQuery(search, filter_by)
        entries, counts = query.select(rows)
        for row in filter(gone_held, entries):
            row["none_left"] = NONE_LEFT % ", ".join(printable(who) for who in sorted(row["holds"]))
        said = {"counts": counts, "summary": summary(query, rows, counts), "question": question(rows)}
        extra = len(json.dumps(said)) + 2 * len(json.dumps(query.search))  # the page's other data, and the search in its next step
        shown, truncated = store.page_with_store(entries, start, "drawer", ["--drawer", "--search", query.search, "--filter", filter_by],
                                                 budget=3400 - extra)
        lines = ["  %-28s %-44s %6s  %-38s %s" % (printable(e["entry"]), printable(e["label"])[:44], "?" if e["count"] is None else e["count"],
                                             "%s %s" % next(iter(e["is"].items())) if e["is"] else "—",
                                             "  ".join(filter(None, ["maybe owned — check the drawer" if e["unsure"] else ("skip: %s" % e["skip"] if e["skip"] else ""),
                                                                   "held by %s; %s free" % (", ".join("%s %s" % (printable(who), n) for who, n in sorted(e["holds"].items())), e["free"]) if e["holds"] else "", e.get("none_left", "")])))
                 for e in entries]
        lines.append("  " + said["summary"])
        return Answer(dict({"entries": shown}, **said), lines, truncated=truncated)
# --- end MVP ---
