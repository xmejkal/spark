"""
`parts.py --needs`: a project's needs, what each does, its condition, its mark and its picks (P1141), as an Operation on
the core (P726). It was `goal_handlers._op_needs`. It writes nothing.
"""

from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, Argument
from spark.records.answer_operation import AnswerOperation
from spark.records.record_kind import Answer, _note
from spark.design import needs
from spark.records.brief import Brief

# --- MVP ---
#: The one line when a project has no needs yet.
NO_NEEDS_LINE = "  no needs yet — /spark:idea writes them"
#: The words of a need's picks (P1141): the key of each part it picks.
PICKED = "  picked: %s"
#: The same line in the words of the `--web` page (P1733), the note's `sentence_on_page`: the page has no slash command.
#: Its first sentences are the home's page words for no goal (`page_words.NOW_ON_PAGE[IDEA_NOW]`; the design area imports no flow, so a test pins them): P1758.
NO_NEEDS_ON_PAGE = "No needs yet. Tell your goal to Claude, in Claude Code, in your own words. Claude writes the needs from it."
#: With no needs and a goal in the brief (P1257): the note's page words promise the line below, which is `WRITE_NEEDS_LINE`.
NO_NEEDS_PASTE_ON_PAGE = "No needs yet. Paste the line below in Claude Code, and Claude writes them from your goal."
#: The line a person pastes in Claude Code to have the needs written (P1257, the plan council's words).
WRITE_NEEDS_LINE = "Write the needs of this project from my goal."


def picked_words(need):
    """The words of the need's picks, each pick's key (a record's id, or a drawer entry's key), or "" with no pick."""
    keys = [next(iter(pick.values())) for pick in need.get("pick") or []]
    return PICKED % ", ".join(keys) if keys else ""


class ListNeeds(AnswerOperation):
    """Operation: `needs` as parts.py answers it: one line per need, with its picks, or the one line that says there are none yet."""

    name = "needs"
    serves = ("story-idea-to-needs",)
    data_keys = ('needs', 'paste_line')
    arguments = (Argument(("--needs",), "project", str, "a project's needs: what each does, its condition, its mark, its picks", metavar="PROJECT", path_token=0),
                 COMMON_ARGUMENTS[JSON_DEST])

    def build_answer(self, project):
        listed = needs.read(project)
        paste_line = WRITE_NEEDS_LINE if not listed and Brief.read(project)[0].has_goal else None  # P1257: a line to paste only where there is a goal to write from
        return Answer({"needs": listed, "paste_line": paste_line}, ["  %-10s %s / %s%s%s" % (n["id"], n.get("does"), n.get("what"),
                                                                   "  (%s)" % n["condition"] if n.get("condition") else "",
                                                                   "  [%s]" % n["mark"] if n.get("mark") else "")
                                                       + picked_words(n) + ("  [aside]" if n.get("aside") else "") for n in listed]
                      or [NO_NEEDS_LINE],
                      notes=[] if listed else [dict(_note(NO_NEEDS_LINE.strip()), sentence_on_page=NO_NEEDS_PASTE_ON_PAGE if paste_line else NO_NEEDS_ON_PAGE)])  # P1689: the web page reads notes, not lines
# --- end MVP ---
