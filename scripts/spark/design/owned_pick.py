"""
The answer "I have N" at a pick of a part you own none of (P1900, #2723): `parts.py --pick PROJECT NEED=ID --owned N`.
`OwnedPick` plans the drawer half with `drawer.plan_set`, the planner of `--drawer-set`: a new entry linked to the part's
record, or the count of the one entry at 0 that is the part. The pick then holds it on the drawer after that change, and
`merge` makes one change per entry, so a preview says one add. It never changes a count you have, and it refuses what a
pick's preview cannot show (a record put on your shelf). Nothing is written here.
"""

import json

from spark.core.text_guards import printable
from spark.design import design_codes, needs
from spark.records.record_kind import _problem
from spark.sourcing import drawer

# --- MVP ---
#: The refusals of `--owned` (the PO's choices 2 and 10 A, and the reviews of the plan), each a sentence and its fix.
OWNED_ONE_PICK = ("--owned answers for one pick: it was given %d NEED=ID",
                  "run the pick with one NEED=ID and --owned N, and the other picks in a pick of their own")
OWNED_NONE = ("--owned takes how many you have, 1 or more: %s is not owning",
              "to keep the pick and get the part later, run the same pick without --owned")
OWNED_TWO_ENTRIES = ("%s is in %d drawer entries (%s), so --owned cannot tell which one you have",
                     "set the count of the one you have: a file holding [{\"entry\": KEY, \"count\": N}], given to --drawer-set <file> after a dry run, then pick it again")
OWNED_ALREADY = ("your drawer already owns %s (%s: %s), and --owned never changes a count you have",
                 "if the count is wrong, give a file holding [{\"entry\": \"%s\", \"count\": N}] to --drawer-set <file> after a dry run, then pick it without --owned")
OWNED_LABEL_TAKEN = ("your drawer has another entry called %s (%s), not linked to %s, so --owned would land on it",
                     "give that entry its `is` or another label with --drawer-set <file> after a dry run, then pick it again")
OWNED_SHELVES = ("%s is a record of the project %s, and a drawer entry for it also puts the record on your shelf, which a pick's preview does not show",
                 "add it with a file holding [%s], given to --drawer-set <file> --project <project> after a dry run, whose preview shows the shelf, then pick it again")
OWNED_SHELVES_ON_PAGE = ("%s is a record of the project %s, so its drawer entry would also put the record on your shelf.",
                         "Add it to your drawer first, where the preview shows the shelf, then pick it again.")
OWNED_QUESTION = "a drawer write of --owned asked: %s"


class OwnedPick:
    """Service: the drawer change of `--owned N` for one pick, on the pick plan `plan` (`needs.PickPlan`) of `project`.
    After `plan`: `changes`, `entries` (the drawer after them), `given` (the pairs to pick) and `problems`."""

    def __init__(self, plan, project):
        self.pick_plan, self.project = plan, project
        self.changes, self.entries, self.given, self.problems = [], plan.entries, [], []

    def plan(self, pairs, count):
        """Plan `count` owned of the one pick in `pairs` [(need id, id)]; with a `count` of None, the pairs as given."""
        self.given = list(pairs)
        if count is None:
            return self
        if len(pairs) != 1:
            return self.refused(None, OWNED_ONE_PICK, len(pairs))
        if count < 1:
            return self.refused(pairs[0][1], OWNED_NONE, count)
        (need_id, pick_id), pick = pairs[0], self.pick_plan.resolve(pairs[0][1])
        if pick is None:  # `plan_pick` refuses it with its own sentence
            return self
        held = needs.holding(pick, self.pick_plan.entries)
        if len(held) > 1:
            return self.refused(pick_id, OWNED_TWO_ENTRIES, pick_id, len(held), ", ".join(key for key, _ in held))
        if held and held[0][1].get("count") not in (0, count):
            return self.refused(pick_id, OWNED_ALREADY, pick_id, held[0][0], json.dumps(held[0][1].get("count")), fix_with=held[0][0])
        item = {"entry": held[0][0], "count": count} if held else {"label": self.pick_plan.name_of(pick_id), "count": count, "is": pick}
        changes, questions, problems = drawer.plan_set([item], self.project)
        self.problems = problems + [_problem(pick_id, OWNED_QUESTION % one["sentence"], code=design_codes.BAD_ARGUMENT_OWNED) for one in questions]
        for change in changes:
            if "label" in item and not change["new"]:
                self.refused(pick_id, OWNED_LABEL_TAKEN, printable(item["label"]), change["entry"], pick_id)
            elif change["shelve"]:
                self.shelving(pick_id, item, change["shelve"][1])
        current = [(need_id, next(iter(one.values()))) for need in self.pick_plan.current if need["id"] == need_id for one in need.get("pick") or []]
        self.given = current + ([] if self.pick_plan.is_current(need_id, pick_id) else [(need_id, pick_id)])
        self.changes, self.entries = (changes, drawer.after(self.pick_plan.entries, changes)) if not self.problems else ([], self.pick_plan.entries)
        return self

    def refused(self, subject, words, *values, fix_with=None):
        self.problems.append(_problem(subject, words[0] % values, words[1] % fix_with if fix_with else words[1], code=design_codes.BAD_ARGUMENT_OWNED))
        return self

    def shelving(self, pick_id, item, project):
        """The refusal of a record that lives only in a project (the PO's choice 10 A): its fix gives the item to write."""
        self.problems.append(dict(_problem(pick_id, OWNED_SHELVES[0] % (pick_id, printable(project or "")),
                                           OWNED_SHELVES[1] % json.dumps({key: item[key] for key in ("label", "count", "is")}, ensure_ascii=False),
                                           code=design_codes.BAD_ARGUMENT_OWNED),
                                  sentence_on_page=OWNED_SHELVES_ON_PAGE[0] % (printable(self.pick_plan.name_of(pick_id)), printable(project or "")),
                                  fix_on_page=OWNED_SHELVES_ON_PAGE[1]))

    def merge(self, hold_changes):
        """One change per entry: an entry the hold changes too keeps the hold's `after` and `now`, after the owned `now`
        keys, with the owned change's `new` and both `was`; a change that sets nothing goes (a retry)."""
        owned = {change["entry"]: change for change in self.changes if change["now"]}
        merged = [dict(change, new=owned[change["entry"]]["new"], was=dict(change["was"], **owned[change["entry"]]["was"]),
                       now=dict(owned[change["entry"]]["now"], **change["now"])) if change["entry"] in owned else change
                  for change in hold_changes]
        return merged + [change for key, change in owned.items() if key not in {one["entry"] for one in hold_changes}]
# --- end MVP ---
