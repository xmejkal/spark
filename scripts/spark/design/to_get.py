"""
The list to get (P1900, #2723): the picks whose part you own none of (`needs.owned`, the tally's rule), and every sentence
about them. A pick's preview asks the question of each (`question`); `--pick … --owned N` is its answer "I have N"
(`owned_pick`). P1901's shopping list reads `rows`, `unpicked` and `PRESS`.
"""

import shlex

from spark.design import needs
from spark.sourcing import drawer

# --- MVP ---
#: What a pick's question asks after `drawer.OWN_QUESTION` (the UX lens: the board goes on either way).
RECORD_ASKS = "Say how many you own, or say you will order it. The board goes on either way."
#: The same of a drawer entry with no record, at 0.
NO_RECORD_ASKS = "Your drawer has none left. " + RECORD_ASKS
#: The run that answers the question "I have N", for an agent that has the person's answer.
ANSWER_COMMAND = "parts.py --pick %s %s=%s --owned N"
#: The line of a need whose pick you own none of (P1869; moved from flow_codes, P1900, with the PO's words of 2026-12-11).
TO_GET_MESSAGE = "You have none yet, so it goes on the list to get. Say when you have it."
#: The line of the tally, the needs page and the home's Parts station (the UX lens: one word for one thing; spark never says
#: the board works at the needs stage). It names the screen and the step, which a person takes, so a chat relays it as it is.
#: PRESS is its tail, where a person says that a part arrived; P1901's shopping list ends with it too.
PRESS = "On the needs screen, open the need and press “I have this part now” when you have it."
LINE = "To get: %s. " + PRESS


def unowned(picks, entries):
    """The `picks` (each {kind: id}) whose part the drawer `entries` holds none of: the one rule of the list to get."""
    return [pick for pick in picks if not needs.owned(pick, entries)]


def picks(listed, entries):
    """[(need id, pick)] of each pick of the needs `listed` whose part the drawer `entries` holds none of."""
    return [(need["id"], pick) for need in listed for pick in unowned(need.get("pick") or [], entries)]


def unpicked(listed):
    """The ids of the needs `listed` with no pick yet (C-2): the tally's needs line and the shopping list's `not_picked`."""
    return [need["id"] for need in listed if not need.get("pick")]


def rows(plan):
    """{need, pick, name} of each pick to get of the pick plan `plan`, the part by its name: the tally's `to_get`."""
    return [{"need": need_id, "pick": pick, "name": plan.name_of(next(iter(pick.values())))} for need_id, pick in picks(plan.current, plan.entries)]


def line(getting):
    """LINE naming each part of the `rows` `getting` once; "" with none."""
    names = dict.fromkeys(row["name"] for row in getting)
    return LINE % ", ".join(names) if names else ""


def question(plan, project, need_id, pick):
    """`owned_question` of a pick to get (P1900): {need, part, sentence, sentence_on_page, command}, the part by its name and its id; on a page by its
    name alone (P1854, `host_words.on_page`)."""
    kind, key = next(iter(pick.items()))
    name, asks = plan.name_of(key), NO_RECORD_ASKS if kind == "entry" else RECORD_ASKS
    sentence, on_page = ("%s %s" % (drawer.OWN_QUESTION % said, asks) for said in ("%s (%s)" % (name, key), name))
    return {"need": need_id, "part": key, "sentence": sentence, "sentence_on_page": on_page, "command": ANSWER_COMMAND % (shlex.quote(str(project)), need_id, key)}
# --- end MVP ---
