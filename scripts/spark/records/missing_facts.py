"""
The facts a stage needs and the record lacks (P464): the onboard LED's and button's active level. A stage that
meets one stops short of guessing it, and says so as a Finding with the code `missing_fact`, which every interface
renders through `platform_base.core.result.envelope_item`. A person tells the fact (`parts.py --fact-set`), research finds it,
or a bench measures it; `level_write_problems` is the rule for what that write may hold.
"""

from spark.records import board_records
from spark.records import provenance
from spark.records import records_codes
from platform_base.core import outcomes
from platform_base.core.result import Finding

# --- MVP ---
#: Each role whose active level a stage needs, and what the level means for it. One table feeds the Findings and the pin map.
ACTIVE_LEVEL_MEANING = {
    board_records.ONBOARD_LED: "the level that lights it",
    board_records.ONBOARD_BUTTON: "the level it reads when pressed",
}
LEVEL_FACT = "active_level"
#: What the `--web` page says to do (P1743): the chat's fix names a script and a command.
FIX_ON_PAGE = "In Claude Code, Claude finds it with you and names the token cost first. Or measure it with a multimeter."
SENTENCE = "%s has no %s in the board record (%s), so the firmware would guess it"


def list_missing_facts(board):
    """
    One Finding per onboard part of the board whose level a stage needs and whose record names no level, in table order.
    A part with no names for its pins gets none (pins.py writes no line for it), and a null level is missing.
    """
    found = []
    for role, spec, entry in board_records.onboard_entries(board):
        if role in ACTIVE_LEVEL_MEANING and board_records.names_pins(entry) and provenance.read_value(entry, LEVEL_FACT) is None:
            sentence = SENTENCE % (spec.what, LEVEL_FACT.replace("_", " "), ACTIVE_LEVEL_MEANING[role])
            found.append(Finding.of(outcomes.COULD_NOT_RUN, "pin_roles.%s.%s" % (role, LEVEL_FACT), records_codes.MISSING_FACT, sentence,
                                    records_codes.MISSING_FACT.fix % board.get("id", "<board>"))._replace(on_page=(sentence, FIX_ON_PAGE)))
    return found


#: The keys a write to a board record may hold: the onboard levels (P464) and the pads the board joins (P962).
BOARD_WRITE_KEYS = ("pin_roles", "joined_pads")
JOINED_PADS = "joined_pads"


def level_write_problems(values):
    """
    Every way `values` is no write to a board (the name is P464's): only `BOARD_WRITE_KEYS`. `pin_roles` is
    {role: {"active_level": fact}}, a role of the table, the fact a {value, verified, source} that passes
    `provenance.fact_problems`. `joined_pads` is a fact that passes it too, with a value that is not empty. Empty means it holds.
    """
    if not values or not set(values) <= set(BOARD_WRITE_KEYS):
        return ["a board takes only pin_roles and joined_pads: {role: {%s: {value, verified, source}}}, "
                "{value: [[pad, pad], ...], verified, source}" % LEVEL_FACT]
    problems = _level_problems(values["pin_roles"]) if "pin_roles" in values else []
    if JOINED_PADS in values:
        fact = values[JOINED_PADS]
        if isinstance(fact, dict) and fact.get("value") in (None, []):
            problems.append("%s is absent — a write fills a fact, it never empties one" % JOINED_PADS)
        else:
            problems += provenance.fact_problems(JOINED_PADS, fact)
    return problems


def _level_problems(roles):
    """`level_write_problems` of the `pin_roles` of a write."""
    if not isinstance(roles, dict) or not roles:
        return ["a board takes only pin_roles and joined_pads, and pin_roles is {role: {%s: {value, verified, source}}}" % LEVEL_FACT]
    problems = []
    for role, entry in roles.items():
        if role not in ACTIVE_LEVEL_MEANING:
            problems.append("%r is no role whose level a stage needs: %s" % (role, ", ".join(ACTIVE_LEVEL_MEANING)))
        elif not isinstance(entry, dict) or set(entry) != {LEVEL_FACT}:
            problems.append("pin_roles[%r] takes only %s" % (role, LEVEL_FACT))
        elif isinstance(entry[LEVEL_FACT], dict) and entry[LEVEL_FACT].get("value") is None:
            problems.append("pin_roles[%r].%s is absent — a write fills a fact, it never empties one" % (role, LEVEL_FACT))
        else:
            problems += provenance.fact_problems("pin_roles[%r].%s" % (role, LEVEL_FACT), entry[LEVEL_FACT])
    return problems


def merged_roles(record, values):
    """(the record's `pin_roles` with `values["pin_roles"]` merged role by role, what each role held under the written names), so a role keeps its gpio and note."""
    held = record.get("pin_roles") if isinstance(record.get("pin_roles"), dict) else {}
    merged, was = dict(held), {}
    for role, entry in values["pin_roles"].items():
        before = held.get(role) if isinstance(held.get(role), dict) else {}
        merged[role], was[role] = (dict(before, **entry), {key: before.get(key) for key in entry}) if isinstance(entry, dict) else (entry, before)
    return merged, was


def board_write_problems(record, after, path, values):
    """
    What refuses a write of `values` to a board record: `level_write_problems`, else each problem `board_records.validate`
    finds in `after` that `record` did not have. A board only another listed project holds never reaches here: the writer's
    `record_home.record_path` refuses it (`other_project_record`, P987), and a board of spark's library is refused before.
    """
    return level_write_problems(values) or sorted(set(board_records.validate(after, path))
                                                  - set(board_records.validate(record, path)))
# --- end MVP ---
