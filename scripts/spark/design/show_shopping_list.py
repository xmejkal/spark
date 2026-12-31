"""
`parts.py --shopping-list`: the parts a project picks that you own none of (P1901 #2725), one row per part from the list to
get (`to_get.rows`, P1900), with its maker, its exact numbers and a search link per number at each seller the brief names
(`SellerLinks`). Spark keeps and shows no price (W21, the PO's "Links only" of 2026-12-11) and places no order. In design,
beside the tally, because it reads `needs` and `to_get`, which sourcing may not import (P721). It writes nothing.
"""

import json
import shlex
from collections import namedtuple
from pathlib import Path

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, Argument
from platform_base.core.outcomes import step
from platform_base.core.text_guards import flat_line
from spark.records import store
from spark.records.answer_operation import AnswerOperation
from spark.records.record_kind import Answer, _cannot
from spark.sourcing import brief_choices, part_facts
from spark.sourcing.seller_links import SellerLinks
from spark.design import design_codes, needs, to_get

# --- MVP ---
HELP = ("the parts this project's picks need that you own none of, with their maker and numbers, and a search link per number "
        "for each seller your brief names. Spark shows no prices and places no order")
#: The list's one name and its title (the screen's heading and the text's first words).
TITLE = "Shopping list for %s"
#: The line over a list with parts on it: the title names the project, so the line does not.
LINE = "%d part%s you own none of yet. Spark shows no prices: each link opens the seller's search for the part's number."
NOTHING_TO_GET = "You own every part this project picks."
NOTHING_PICKED = "No part is picked yet. Pick one for each need."
NEEDS_WHY = "the needs and their candidates: set them with --needs-set, then pick one for each with --pick"
#: What the list leaves out, on every list: a resistor comes from a record's `host_parts`, so not every project has one.
NOT_ON_LIST = "Not on this list: any resistor that the parts need, a breadboard and jumper wires. The breadboard sheet lists them after the build."
NOT_PICKED = "Not picked yet: %s."
UNLINKED = "%s is in your brief, and spark has no search link for it: search for the number there."
NO_SELLERS = ("Your brief names no sellers, so no part has a link. Name where you buy, local first, in a FILE such as "
              '{"sellers": ["laskakit", "gme"]}, and run the step below.')
SELLERS_WHY = "name the sellers in the brief: write FILE first, and the run without --dry-run writes them on the person's yes"
#: Why the first part's "I have N" comes next, with sellers known (the UX lens).
ARRIVE_WHY = "when this part arrives: N is how many the person has; the dry run first"
BY_NAME = "no number recorded: searched by its name, which finds many"
#: The command that shows every fact of a part, its size and specification too (`ShowOffer`), and its text line.
FACTS = "parts.py --offer %s --project %s"
FACTS_LINE = "      its facts: %s"
#: A part with more than one number: any one of them is the part (a board's sku list, P737), so the list says so (the UX lens).
ONE_OF = "one of %s"
#: A need on a row: its id and its own words, the verb and what (as the needs page says it).
FOR = "%s (%s %s)"
#: Each row's "I have N" command in the text, for when its part arrives (the UX lens).
ARRIVE_LINE = "      when it arrives: %s"
#: A part to get whose record cannot be read: said, never searched by its name in silence.
UNREAD = "%s (for %s): its record cannot be read, so it is not on this list"
UNREAD_FIX = "parts.py --show %s says what is wrong with the record"
ARRIVAL = "When a part arrives, say so. " + to_get.PRESS


def _record(plan, part):
    """The record of `part` (a pick as `as_record` reads it), {} for a drawer entry with no record, or None for a part or
    board whose record spark cannot find or read."""
    kind, key = next(iter(part.items()))
    if kind == "entry":
        return {}
    try:
        said = json.loads(Path(plan.paths[(kind, key)]).read_text(encoding="utf-8"))
    except (KeyError, OSError, ValueError):
        return None
    return said if isinstance(said, dict) else None


def _row(plan, project, group, search, said):
    """One part to get: `group` holds the `part` (as `as_record` reads a pick), its `name` and `picked`, the (need id, key
    as the need stored it) of each need that picks it; `search(query)` gives the links of the brief's sellers and `said`
    the words of each need by its id. Its facts come from its record, else from its drawer entry's `part_number`. None
    when its record cannot be read."""
    part, picked, name = group["part"], group["picked"], group["name"]
    kind, key = next(iter(part.items()))
    record, entry = _record(plan, part), (plan.entries.get(key) or {}) if kind == "entry" else {}
    if record is None:
        return None
    number = entry.get("part_number") or {}
    numbers = part_facts.skus(record)
    numbers = numbers or ([number["number"]] if isinstance(number.get("number"), str) else [])
    maker = record.get("vendor") if record else number.get("maker")
    need_ids = [need_id for need_id, _ in picked]
    found = [dict(link, number=each) for each in numbers for link in search(each)] if numbers \
        else [dict(link, number=None) for link in search(name)]
    return {"part": key, "kind": kind, "name": name, "maker": maker if isinstance(maker, str) else None, "numbers": numbers,
            "facts": FACTS % (shlex.quote(key), shlex.quote(str(project))),
            "qty": 1 if kind == "board" else len(need_ids),  # a project builds on one board, however many needs pick it (plan_holds, P387)
            "numbers_says": (ONE_OF % ", ".join(numbers)) if len(numbers) > 1 else (numbers[0] if numbers else None),
            "needs": need_ids, "for": [said[need_id] for need_id in need_ids], "by_name_says": None if numbers else BY_NAME, "links": found,
            "commands": [to_get.ANSWER_COMMAND % (shlex.quote(str(project)), need_id, stored) for need_id, stored in picked]}


class ShoppingList(namedtuple("ShoppingList", "rows sellers unlinked not_picked unread")):
    """Value: the parts to get of one pick plan, one row per part with the needs that pick it, the brief's sellers, and the
    (part, need ids) of each part whose record cannot be read."""

    @classmethod
    def of(cls, plan, project, sellers, links):
        said = {need["id"]: flat_line(FOR, need["id"], need.get("does"), need.get("what")) for need in plan.current}
        grouped = {}  # one row per part: a pick of a record and a pick of its drawer entry are one part (`as_record`)
        for row in to_get.rows(plan):
            part = needs.as_record(row["pick"], plan.known, plan.entries)
            group = grouped.setdefault(tuple(part.items()), {"part": part, "name": row["name"], "picked": []})
            group["name"] = row["name"] if row["pick"] == part else group["name"]  # the record's own name over an entry's label
            group["picked"].append((row["need"], next(iter(row["pick"].values()))))
        made = [(group, _row(plan, project, group, lambda query: links.links(query, sellers), said)) for group in grouped.values()]
        unread = [(next(iter(group["part"].values())), [need_id for need_id, _ in group["picked"]]) for group, row in made if row is None]
        return cls([row for _, row in made if row is not None], list(sellers), links.unlinked(sellers), to_get.unpicked(plan.current), unread)


def _row_lines(row):
    """The text of one row: the count, the name, the maker and numbers or the name search, the needs; the note; the links."""
    facts = ", ".join(([flat_line("maker %s", row["maker"])] if row["maker"] else [])
                      + ([flat_line("number %s", row["numbers_says"])] if row["numbers_says"] else [])
                      + ([row["by_name_says"]] if row["by_name_says"] else []))
    lines = [flat_line("  %s × %s  %s  for %s", row["qty"], row["name"], facts, ", ".join(row["for"]))]
    lines += [FACTS_LINE % row["facts"]] + [ARRIVE_LINE % command for command in row["commands"]]
    return lines + [flat_line("      %s  %s", " ".join(filter(None, (link["seller"], link["number"]))), link["url"]) for link in row["links"]]


def _next(project, listed, picked):
    """The step after the list: with no pick, the needs; with parts to get and no sellers, the brief's sellers (a dry run);
    with sellers, the first part's "I have N" at its pick; else none."""
    if not picked:
        return [step("needs", ["--needs", str(project)], NEEDS_WHY)]
    if listed.rows and not listed.sellers:
        return [step("init-project", ["--project", str(project), "--answers", "FILE", "--dry-run"], SELLERS_WHY, ["reads"])]
    first = listed.rows[0] if listed.rows else None
    return [step("pick", ["--pick", str(project), "%s=%s" % (first["needs"][0], first["part"]), "--owned", "N", "--dry-run"], ARRIVE_WHY, ["reads"])] if first else []


class ShowShoppingList(AnswerOperation):
    """Operation: `shopping-list` as parts.py answers it: the parts to get, each with its maker, numbers and a search link per
    number and seller of the brief, and no price; a folder nobody listed is a could-not-run item with the tally's code."""

    name = "shopping-list"
    serves = ("story-shopping-list",)
    data_keys = ('project', 'title', 'date', 'rows', 'sellers', 'unlinked', 'not_picked', 'not_on_list', 'line', 'remarks', 'arrival')
    arguments = (Argument(("--shopping-list",), "project", str, HELP, metavar="PROJECT", path_token=0), COMMON_ARGUMENTS[JSON_DEST])

    def before_lock(self, outside, values):
        """The day of the list, from the outside world's clock (rule T1: only an Adapter reads the clock)."""
        return {"today": outside.clock.now().date().isoformat()}

    def build_answer(self, project, today):
        name = store.find_listed_name(project)
        if name is None:
            return Answer(unchecked=[_cannot(flat_line("%s is not on your list of projects, so spark has no picks of it", project),
                                             design_codes.PROJECT_NOT_LISTED.fix, code=design_codes.PROJECT_NOT_LISTED)])
        plan = needs.PickPlan(project)
        listed = ShoppingList.of(plan, project, brief_choices.sellers(project), SellerLinks.load())
        picked = any(need.get("pick") for need in plan.current)
        title = TITLE % name
        line = (LINE % (len(listed.rows), "" if len(listed.rows) == 1 else "s")) if listed.rows else NOTHING_TO_GET if picked else NOTHING_PICKED
        unread = [_cannot(flat_line(UNREAD, key, ", ".join(need_ids)), flat_line(UNREAD_FIX, key)) for key, need_ids in listed.unread]
        remarks = ([NOT_PICKED % ", ".join(listed.not_picked)] if listed.not_picked and picked else []) \
            + [flat_line(UNLINKED, seller) for seller in listed.unlinked] + ([NO_SELLERS] if listed.rows and not listed.sellers else [])
        arrival = ARRIVAL if listed.rows else ""
        lines = ["  %s: %s" % (title, line)] + [each for row in listed.rows for each in _row_lines(row)] + (["  " + NOT_ON_LIST] if listed.rows else [])
        lines += ["  " + remark for remark in remarks] + (["  " + arrival] if arrival else [])
        return Answer({"project": name, "title": title, "date": today, "rows": listed.rows, "sellers": listed.sellers,
                       "unlinked": listed.unlinked, "not_picked": listed.not_picked, "not_on_list": NOT_ON_LIST, "line": line,
                       "remarks": remarks, "arrival": arrival}, lines, unchecked=unread, next=_next(project, listed, picked))
# --- end MVP ---
