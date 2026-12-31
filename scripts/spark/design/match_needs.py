"""
`parts.py --match`: each of a project's needs with the store's candidates, owned first, each with its score and why, as an
Operation on the core (P726). It was `goal_handlers._op_match`. A board that serves a need through its own LED, button or
display has `limits` (P397), and so has a part whose record skips the simulation or names a stand-in (P778). Among what is
owned, what holds the need's words comes first, then a record before a drawer entry with none, and another project's record
ranks with the shelf (P991). It writes nothing.
"""

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, Argument
from platform_base.core.text_guards import flat_line, printable
from spark.records import board_records, store
from spark.records.answer_operation import ANSWER_ARGUMENTS, AnswerOperation
from spark.records.record_kind import Answer, _cannot
from spark.sourcing import matching
from spark.design import design_codes, needs
from spark.design.find_offers import MATCHER_HELP

# --- MVP ---
#: The sentence of a project with no needs yet.
NO_NEEDS_SENTENCE = "%s has no needs yet — /spark:idea writes them"
#: What a candidate's line says of this project (P1141): the pieces it holds, right after the free count and before the
#: other holders, and the needs that pick it.
HELD_HERE, PICKED_FOR = " (%s held by this project)", "[picked for %s]"
#: The owned column of a pick that you do not have (P1869): the sheet's word, `to_get` on the candidate.
TO_GET = "to get"


def own_words(candidate):
    """(the words after the free count, the tag at the line's end): the pieces this project holds of `candidate` and the
    needs whose picks are it (`held_here`, `picked_for`: keys only when there is one), each empty when there is none."""
    return (HELD_HERE % candidate["held_here"] if candidate.get("held_here") else "",
            PICKED_FOR % ", ".join(candidate["picked_for"]) if candidate.get("picked_for") else "")


def limits_for_page(envelope):
    """A `match` answer as a page draws it (P1854): each candidate's `limits` without the note that spark could not compare the board's Wokwi
    definition (`board_records.WHY_NOT_KEPT`). The page runs no simulation, and that note is about spark's store, so the person can do nothing with
    it. A host applies it to its own answer, after the core paged it: a second key in the core's answer would weigh on Claude's 4 KB page."""
    data = envelope.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("needs"), list):
        return envelope

    def drawn(candidate):
        return dict(candidate, limits=[one for one in candidate.get("limits") or [] if board_records.WHY_NOT_KEPT not in one])
    needed = [dict(need, candidates=[drawn(one) for one in need.get("candidates") or []]) for need in data["needs"]]
    return dict(envelope, data=dict(data, needs=needed))


class MatchNeeds(AnswerOperation):
    """Operation: `match` as parts.py answers it: per need, the candidates the matcher keeps, paged from `--from`; the
    problems `needs.match` found; a project with no needs and a matcher name that does not fit are could-not-run items."""

    name = "match"
    serves = ("story-pick-a-part-per-need",)
    data_keys = ('needs',)
    arguments = (Argument(("--match",), "project", str, "each of a project's needs with the store's candidates: owned first, what each owes, "
                          "each with its score and why; --matcher picks the matcher that ranks them; a board that serves a need through its own "
                          "LED, button or display has `limits`, the sentences for what a passed run does not test of it, and so has a part whose record skips the simulation or names a stand-in", metavar="PROJECT", path_token=0),
                 Argument(("--matcher",), "matcher", str, MATCHER_HELP, metavar="NAME"),
                 ANSWER_ARGUMENTS["start"],
                 COMMON_ARGUMENTS[JSON_DEST])

    @classmethod
    def for_page(cls, envelope):
        return limits_for_page(envelope)

    def build_answer(self, project, matcher, start):
        try:
            chosen = matching.matcher(matcher or needs.MATCHER, "match")
        except matching.UnknownMatcherError as wrong:
            return Answer(unchecked=[_cannot(str(wrong), code=wrong.code)])
        matched, problems = needs.match(project, chosen)
        if not matched and not problems:
            return Answer(unchecked=[_cannot(flat_line(NO_NEEDS_SENTENCE, project), code=design_codes.NO_NEEDS_YET)])
        for need in matched:
            kept = [c for rank, c in enumerate(need["candidates"]) if matching.shown(rank, c["what_matches"], c["score"])]
            need["more"], need["candidates"] = len(need["candidates"]) - len(kept), kept
        lines = []
        for need in matched:
            lines.append("  %s — %s / %s%s%s" % (need["need"], need["does"], need["what"], "  (%s)" % need["condition"] if need["condition"] else "",
                                                "  [%s]" % need["mark"] if need["mark"] else "") + ("  [aside]" if need["aside"] else ""))
            for c in need["candidates"]:
                held_here, picked_for = own_words(c)
                lines.append("      %-10s %-46s %s" % ("owned %s" % c["owned"] if c["owned"] else TO_GET + held_here if c.get("to_get") else "", "%s (%s)" % (c["id"] or c["entry"], c["in"]),
                                                      "  ".join(filter(None, [", ".join(c["what"]) + ("" if c["what_matches"] else " [other words]"),
                                                                              ("free %s%s%s" % (c["free"], held_here, ", held by " + ", ".join(map(printable, c["held_by"])) if c["held_by"] else "")) if c["owned"] else "",
                                                                              "owes " + ", ".join(c["owes"]) if c["owes"] else "",
                                                                              c.get("stop_line") or "", picked_for])))
                             + ("  maybe owned — check the drawer" if c["unsure"] else "") + ("  BROKEN" if c["broken"] else ""))
                lines += ["          " + c["about"]] if c["about"] else []
                lines += ["          " + sentence for sentence in c["limits"]]  # P397: the JSON keeps them as data
                del c["about"]  # the text shows it; the JSON gains only `score` and `why`
                c.pop("stop_line", None)  # likewise: the JSON has `stops_why`, the list
            hidden = "none with the need's words" if chosen.name == matching.SameWords.name else "each scoring under %s" % matching.MIN_SHOWN
            lines += ["      … %d more, %s" % (need["more"], hidden)] if need["more"] else []
            lines += ["      nothing in the store does this — a gap"] if not need["candidates"] else []
        lines += ["  %s: %s" % (p["subject"], p["sentence"]) for p in problems]
        shown, truncated = store.page_with_store(matched, start, "match", ["--match", project] + (["--matcher", matcher] if matcher else []))
        return Answer({"needs": shown}, lines, problems=problems, truncated=truncated)
# --- end MVP ---
