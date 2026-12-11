"""
The list to get (P1900, #2723): the picks whose part you own none of (`needs.owned`, the tally's rule), and every sentence
about them. A pick's preview asks the question of each (`question`); `--pick … --owned N` is its answer "I have N"
(`owned_pick`). P1901's shopping list reads `picks`.
"""

import shlex

from spark.design import needs
from spark.sourcing import drawer

# --- MVP ---
#: What a pick's question asks after `drawer.OWN_QUESTION` (the UX lens: the board goes on either way).
RECORD_ASKS = "Say how many you have, or say you will order it. The board goes on either way."
#: The same of a drawer entry with no record, at 0.
NO_RECORD_ASKS = "Your drawer has none left. " + RECORD_ASKS
#: The run that answers the question "I have N", for an agent that has the person's answer.
ANSWER_COMMAND = "parts.py --pick %s %s=%s --owned N"
#: The line of a need whose pick you own none of (P1869; moved from flow_codes, P1900, with the PO's words of 2026-12-11).
TO_GET_MESSAGE = "You have none yet, so it goes on the list to get. Say when you have it."
#: The tally's and the page's line (the UX lens: one word for one thing; spark never says the board works at the needs stage).
LINE = "To get: %s. Press “I have this part now” on its card when you have it."
#: The home's shorter form, on the Parts station, which names the screen the card is on.
STATION_LINE = "To get: %s. On the needs screen, press “I have this part now” on its card when you have it."


def picks(listed, entries):
    """[(need id, pick)] of each pick of the needs `listed` whose part the drawer `entries` holds none of."""
    return [(need["id"], pick) for need in listed for pick in need.get("pick") or [] if not needs.owned(pick, entries)]


def line(plan, words=LINE):
    """`words` (LINE, or STATION_LINE) naming each part to get of the pick plan `plan` once, by its name; "" with none."""
    names = dict.fromkeys(plan.name_of(next(iter(pick.values()))) for _, pick in picks(plan.current, plan.entries))
    return words % ", ".join(names) if names else ""


def question(plan, project, need_id, pick):
    """`owned_question` of a pick to get (P1900): {need, part, sentence, command}, the part by its name and its id."""
    kind, key = next(iter(pick.items()))
    sentence = "%s %s" % (drawer.OWN_QUESTION % ("%s (%s)" % (plan.name_of(key), key)), NO_RECORD_ASKS if kind == "entry" else RECORD_ASKS)
    return {"need": need_id, "part": key, "sentence": sentence, "command": ANSWER_COMMAND % (shlex.quote(str(project)), need_id, key)}
# --- end MVP ---
