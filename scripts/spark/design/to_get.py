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


def picks(listed, entries):
    """[(need id, pick)] of each pick of the needs `listed` whose part the drawer `entries` holds none of."""
    return [(need["id"], pick) for need in listed for pick in need.get("pick") or [] if not needs.owned(pick, entries)]


def question(plan, project, need_id, pick):
    """`owned_question` of a pick to get (P1900): {need, part, sentence, command}, the part by its name and its id."""
    kind, key = next(iter(pick.items()))
    sentence = "%s %s" % (drawer.OWN_QUESTION % ("%s (%s)" % (plan.name_of(key), key)), NO_RECORD_ASKS if kind == "entry" else RECORD_ASKS)
    return {"need": need_id, "part": key, "sentence": sentence, "command": ANSWER_COMMAND % (shlex.quote(str(project)), need_id, key)}
# --- end MVP ---
