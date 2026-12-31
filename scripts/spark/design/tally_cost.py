"""
`parts.py --tally`: the cost line of a project, as an Operation on the core (P726). It was `goal_handlers._op_tally`, in
design because it reads `needs`, which sourcing may not import (P721). The picks, how many came from the store and how
many you own, and what the project's steps cost (C-2, C-16). It writes nothing.
"""

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, Argument
from platform_base.core.outcomes import step
from platform_base.core.text_guards import flat_line
from spark.records import store
from spark.records.answer_operation import AnswerOperation
from spark.records.record_kind import Answer, _cannot
from spark.sourcing import run_cost
from spark.design import design_codes, needs, to_get

# --- MVP ---
#: The fix of a step whose cost is not known.
NO_TRANSCRIPT_FIX = "mark each step with parts.py --step <project> <step> in a Claude Code session"
#: Why the shopping list comes next, with a part to get (P1901).
SHOPPING_WHY = "the parts to get, each with its maker, numbers and a search link per seller of the brief, to print"


class TallyCost(AnswerOperation):
    """Operation: `tally` as parts.py answers it: the cost line, the needs picked, the gloss of what was counted, and why a
    cost was not counted; a folder nobody listed is a could-not-run item with its code."""

    name = "tally"
    serves = ("story-keep-my-picks-on-the-page",)
    data_keys = ('picks', 'from_store', 'owned', 'cost', 'built', 'line', 'picks_line', 'work_line', 'gloss', 'needs', 'needs_picked', 'needs_line', 'to_get', 'to_get_line')
    arguments = (Argument(("--tally",), "project", str, "the cost line: the picks, how many came from the store (known to spark before the project: "
                          "its library, your store, your projects) and how many you own, and what the project's steps cost", metavar="PROJECT", path_token=0),
                 COMMON_ARGUMENTS[JSON_DEST])

    def build_answer(self, project):
        name = store.find_listed_name(project)
        if name is None:
            return Answer(unchecked=[_cannot(flat_line("%s is not on your list of projects, so no step of it was marked", project),
                                             design_codes.PROJECT_NOT_LISTED.fix, code=design_codes.PROJECT_NOT_LISTED)])
        history, plan = store.events(), needs.PickPlan(project)
        listed = plan.current
        picks = [(need["id"], pick) for need in listed for pick in need.get("pick") or []]
        unpicked = to_get.unpicked(listed)  # C-2: the picks are counted against the needs they serve
        reused = [event for event in history if event.get("event") == "reused" and event.get("project") == name]
        from_store = sum(1 for need_id, pick in picks if dict({"event": "reused", "project": name, "need": need_id}, **pick) in reused)
        getting = to_get.rows(plan)  # P1900: the list to get, by the one rule, named once
        getting_line = to_get.line(getting)
        owned = len(picks) - len(getting)
        try:
            counted, unchecked = run_cost.cost([event for event in history if event.get("event") == "step"], name), []
        except run_cost.NoTranscriptError as missing:
            counted, unchecked = None, [_cannot(str(missing), NO_TRANSCRIPT_FIX, code=missing.code)]
        said, unreadable = run_cost.line(len(picks), from_store, owned, counted), run_cost.unreadable_note(counted)
        built = any(event.get("event") == "built" and event.get("project") == name for event in history)
        needs_said = "%d of %d needs picked%s" % (len(listed) - len(unpicked), len(listed),
                                                  " — not picked: %s" % ", ".join(unpicked) if unpicked else "")
        return Answer({"picks": len(picks), "from_store": from_store, "owned": owned, "cost": counted, "built": built, "line": said,
                       "picks_line": run_cost.picks_line(len(picks), from_store, owned), "work_line": run_cost.work_line(counted),
                       "gloss": run_cost.gloss(counted), "needs": len(listed), "needs_picked": len(listed) - len(unpicked),
                       "needs_line": needs_said,  # P1731: the page's picks sentence, its work fold and the meter's label
                       "to_get": getting, "to_get_line": getting_line},
                      ["  " + said, "  " + needs_said] + ["  " + glossed for glossed in run_cost.gloss(counted)]
                      + ["  " + item["sentence"] for item in unchecked] + (["  " + unreadable] if unreadable else [])
                      + ([] if built else ["  not built yet — check_spine records it when the chain runs end to end, and a board-only build records none"])
                      + (["  " + getting_line] if getting_line else []),
                      unchecked=unchecked, next=[step("shopping-list", ["--shopping-list", project], SHOPPING_WHY)] if getting else [])
# --- end MVP ---
