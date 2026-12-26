"""The words of the layout area: a leaf, which imports nothing of spark but the core's leaf `codes`, so that
every reader can use it."""

import re

from platform_base.core.codes import Code

PLANNER_FAULT = "planner_fault"

#: The same-pins check's codes (P279; Codes since P1355, DC2): what a join plan connects differently from the points.
NOT_JOINED = Code("not_joined", "an end is not joined to the other ends of its point",
                  "wire from the sheet's steps, not from the drawing")
JOINED_TO_OTHER = Code("joined_to_other", "two points are joined, a short",
                       "wire from the sheet's steps, not from the drawing")
JOINED_TO_UNUSED = Code("joined_to_unused", "a point is joined to a pin that no point names, such as board 5V, a short",
                        "wire from the sheet's steps, not from the drawing")
#: The same-pins check's three Codes, which a DrawingDiffersResult and a DifferenceResult carry.
SAME_PINS_CODES = (NOT_JOINED, JOINED_TO_OTHER, JOINED_TO_UNUSED)
#: show-layout's refusal of a surface id the project has no surface of (P1237): `kind_for` gives it.
UNKNOWN_SURFACE = Code("unknown_surface", "the project has no surface of that id", "give --surface one of: %s")
#: The place check's codes (P1237 L2, `placement.why_not_here`), in the order it asks them. The fix is a named template,
#: `code.fix % result.facts`, and says "group", a breadboard's row or a perfboard's pad.
PIN_OFF_HOLE = Code("pin_off_hole", "a pin lies on no hole that takes a pin, at this place and turn",
                    "pick another hole or another turn: pin %(pin)s lies on no hole there")
PIN_OFF_GROUP = Code("pin_off_group", "the pin that must join a group lies in another group",
                     "put pin %(pin)s in a hole of %(group)s, the group it joins")
HOLE_TAKEN = Code("hole_taken", "a hole that a pin or the body needs is taken", "pick a free hole: %(hole)s holds %(by)s")
GROUP_SHARED = Code("group_shared", "two pins share a group, or a pin's group holds another part",
                    "move or turn the part, so that pin %(pin)s has a group of its own")
PLACE_CODES = (PIN_OFF_HOLE, PIN_OFF_GROUP, HOLE_TAKEN, GROUP_SHARED)
#: An edit's refusals (P1237 L3, `layout_edits.claim_part_edits` and `edit-layout`), problems, and the layout record's
#: (`layout_edits.read_layout_edits`), could-not-run. Each fix is a named template; none names a command.
PART_NOT_IN_PLAN = Code("part_not_in_plan", "the edit names a part the plan does not hold",
                        "pick one of the parts the plan holds: %(parts)s")
PIN_UNKNOWN = Code("pin_unknown", "the edit names a pin the part does not have", "pick one of the part's pins: %(pins)s")
HOLE_UNKNOWN = Code("hole_unknown", "the edit names a hole the surface does not hold",
                    "pick a hole the surface holds: %(hole)s is none; %(holes)s")
NO_KEPT_EDIT = Code("no_kept_edit", "there is no kept edit to put back",
                    "nothing to put back: %(part)s has no kept edit on %(surface)s")
LAYOUT_RECORD_UNREADABLE = Code(
    "layout_record_unreadable", "the layout record .spark/layout-edits.json cannot be read",
    "move .spark/layout-edits.json aside, and spark plans without your edits: %(why)s")
LAYOUT_RECORD_NEWER = Code(
    "layout_record_newer", "the layout record has a schema newer than this spark reads",
    "update spark, or move .spark/layout-edits.json aside to plan without your edits: schema %(schema)s")
LAYOUT_RECORD_KEY_UNKNOWN = Code(
    "layout_record_key_unknown", "the layout record holds a key this spark does not know",
    "update spark, or move .spark/layout-edits.json aside to plan without your edits: %(key)s")
#: A join edit's refusals (P1237 L4, `layout_edits.EditKeepingJoinRouter` and a kind's `JoinEditRules`), problems. `hole_unknown`,
#: `hole_taken`, `no_kept_edit` and `bad_argument` serve a join too. Each fix is a named template; none names a command.
JOIN_NOT_IN_PLAN = Code("join_not_in_plan", "the edit names ends that no join of the plan joins",
                        "pick the ends of one of the plan's joins: %(joins)s")
JOIN_OFF_GROUP = Code("join_off_group", "a hole of the join lies in a group the join does not join",
                      "put the join's holes in the groups it joins, %(groups)s, such as %(free)s")
#: The words of a page for a refusal (P1746, as P1733): (sentence, fix) filled with the facts of the refusal. `layout_edits.refused_findings`
#: gives them to the Finding as `on_page`, and `--web` puts them in place of `sentence` and `fix`. A refusal that has no facts for them keeps its chat words.
ON_PAGE = {JOIN_OFF_GROUP: ("This end stays in row %(row)s", "put it in %(where)s")}
#: `where` of that fix: a run of three or more free holes of the row, else each free hole, or the one hole left (the end's own hole is always
#: free for it, so a row never has none).
WHERE_HOLES, WHERE_LIST, WHERE_HOLE = "one of holes %s to %s", "one of holes %s and %s", "hole %s"
#: A perfboard's join edit is a trail held through one pad (P1552, `--through`): `through_one_pad` when the edit holds another number
#: of holes or comes by --holes, `no_trail_through` when no free way runs from both ends through the pad.
THROUGH_ONE_PAD = Code("through_one_pad", "a perfboard trail is held through one pad, and the edit names another number of holes",
                       "name the one pad the trail runs through with --through PAD, and no --holes")
NO_TRAIL_THROUGH = Code("no_trail_through", "no free way runs from both ends of the trail through that pad",
                        "pick another free pad that both ends can reach: no trail runs from %(ends)s through %(pad)s")
JOIN_HOLES_NOT_THROUGH = Code("join_holes_not_through", "a breadboard join is a jumper held in two holes, and the edit names a pad",
                              "name the jumper's two holes with --holes HOLE HOLE, and no --through")
JOIN_EDIT_CODES = (JOIN_NOT_IN_PLAN, JOIN_OFF_GROUP, THROUGH_ONE_PAD, NO_TRAIL_THROUGH, JOIN_HOLES_NOT_THROUGH)
#: The fix of a move that leaves a plan with no room, when the plan stood without it (`edit-layout`).
NO_ROOM_FIX = "pick another place for %s: the board has no room with it kept there"
#: What a rebuild or show-layout says of a layout edit it did not keep, filled with the reason's fix.
EDIT_NOT_KEPT_MESSAGE = "your layout edit is not kept, so spark placed it: %s"
#: undo-layout-edit and redo-layout-edit find no row (P1485), problems: nothing is written, and the answer's history says so.
NOTHING_TO_UNDO = Code("nothing_to_undo", "the surface has no kept edit left to undo", "nothing to undo on %(surface)s: keep an edit first with edit-layout")
NOTHING_TO_REDO = Code("nothing_to_redo", "the surface has no undone edit left to redo",
                       "nothing to redo on %(surface)s: an undo comes before a redo, and a new edit drops what was undone")
EDIT_CODES = (PART_NOT_IN_PLAN, PIN_UNKNOWN, HOLE_UNKNOWN, NO_KEPT_EDIT, LAYOUT_RECORD_UNREADABLE, LAYOUT_RECORD_NEWER,
              LAYOUT_RECORD_KEY_UNKNOWN)
#: undo-layout-edit and redo-layout-edit's two codes (P1485), a tuple of their own, as ADD_CODES is.
HISTORY_CODES = (NOTHING_TO_UNDO, NOTHING_TO_REDO)
#: add-surface's refusals (P1500): a record that no surface kind takes for a board of its own, could-not-run, and a surface id
#: that another entry or another kind's name holds, a problem. Each fix is a template its site fills.
RECORD_NOT_A_SURFACE = Code("record_not_a_surface", "the record is no board of holes that spark can add as a surface",
                            "give --record the id of a board of one of these kinds: %s")
SURFACE_TAKEN = Code("surface_taken", "the surface id is held by another surface or by a kind's name",
                     "give --surface another id: %s holds another surface")
#: A run with no --record when no part record anywhere is a board of holes (P1791), could-not-run.
NO_SURFACE_RECORD = Code("no_surface_record", "no part record, in the project, on the shelf or in spark's library, is a board of holes that spark can add as a surface",
                         "give --record the id of a board's part record, or make one: the project's parts/ folder holds it")
ADD_CODES = (RECORD_NOT_A_SURFACE, SURFACE_TAKEN, NO_SURFACE_RECORD)
#: The one save's refusal (P1608), could-not-run: the layout record is not the text this run read, so another session wrote in between; nothing is written.
LAYOUT_RECORD_CHANGED = Code("layout_record_changed", "the layout record changed since this run read it, so nothing was written",
                             "another session changed the layout since this run read it; run it again")
#: A write that was given `--seen` (P1577): what the layout is drawn from is not what the preview was made from, so nothing is planned or written.
SCENE_CHANGED = Code("scene_changed", "Not kept. The layout changed since this preview, so nothing was changed.", "Ask Claude for a fresh preview.")
#: What the `--web` page says to do after a SCENE_CHANGED refusal, which shows no new preview (P1791): it has no Claude to ask.
SCENE_CHANGED_ON_PAGE = (SCENE_CHANGED.meaning, "Press Preview to see the move again, then Keep.")
CHANGED_CODES = (LAYOUT_RECORD_CHANGED, SCENE_CHANGED)
#: A surface record (a board of holes' part record) that a drawn surface stands for and cannot be drawn from (P1892, `surface_record`), could-not-run: it stops the
#: plan of every surface drawn from it, so a broken copy is named and never drawn at a guessed size. Its own tuple, out of EDIT_CODES.
SURFACE_RECORD_BROKEN = Code("surface_record_broken", "the surface record that a surface is drawn from cannot be used",
                           "correct or remove %(record)s: %(why)s")
SURFACE_RECORD_CODES = (SURFACE_RECORD_BROKEN,)
#: Each Code of the layout area and the one sentence that says what it means (PLANNER_FAULT's is in drawing.CODES).
CODES = {code: code.meaning for code in SAME_PINS_CODES + (UNKNOWN_SURFACE,) + PLACE_CODES + EDIT_CODES + JOIN_EDIT_CODES + ADD_CODES + HISTORY_CODES + CHANGED_CODES + SURFACE_RECORD_CODES}

#: show-layout's `finished_words` (P1854), filled with the count of steps: what a board that was opened on its last step says
#: there, in place of that step's words. The button's label is the shells'.
FINISHED_WORDS = "The board is complete: %d steps. Press Wire it step by step to wire it from step 1."

#: A part's turn in words, for show-layout's text view and an edit's tell.
TURNED, NOT_TURNED = "turned %d", "not turned"
#: edit-layout's `tell` (P1237 L3, D11): one sentence for Claude that states a kept fact, ids only, a dry run's and a
#: write's, of a move, of one part put back and of every part put back.
KEEP_TELL, KEPT_TELL = "Keep %s, pin %s, in hole %s on %s, %s.", "I kept %s, pin %s, in hole %s on %s, %s."
BACK_TELL, BACK_DONE_TELL = "Put %s back in spark's place on %s.", "I put %s back in spark's place on %s."
ALL_BACK_TELL, ALL_BACK_DONE_TELL = "Put every part and join on %s back in spark's place.", "I put every part and join on %s back in spark's place."
#: The same of a join (P1237 L4): kept in holes, and one join put back; ends and holes only, as the ids are.
KEEP_JOIN_TELL, KEPT_JOIN_TELL = "Keep the join %s in holes %s on %s.", "I kept the join %s in holes %s on %s."
KEEP_THROUGH_TELL, KEPT_THROUGH_TELL = "Keep the join %s through pad %s on %s.", "I kept the join %s through pad %s on %s."
BACK_JOIN_TELL, BACK_JOIN_DONE_TELL = "Put the join %s back in spark's place on %s.", "I put the join %s back in spark's place on %s."
#: The second sentence of a tell (P1496), when the edit moves more than its own part or join: a dry run's and a write's.
ALSO_MOVES, ALSO_MOVED = "It also moves %s.", "It also moved %s."
#: A problem that the plan after an edit still holds (P1662): its sentence, then its fix after a semicolon, so a fix never starts a sentence in lower case.
STILL_HOLDS = "The plan still holds a problem: %s; %s."
#: What an edit is called in the history (P1485): the words of a kept edit's label, ids and holes only, each through `printable`; the
#: history block's `last`, and the sentence each of undo-layout-edit and redo-layout-edit tells, a dry run's and a write's.
LABEL_PART, LABEL_JOIN = "%s, pin %s, in hole %s, %s", "the join %s %s %s"
LABEL_IN_HOLES = ("in hole", "in holes")  # P1653; a trail through one pad says `through pad` (P1645)
LABEL_BACK, LABEL_BACK_JOIN, LABEL_ALL_BACK = "%s put back in spark's place", "the join %s put back in spark's place", "every part and join put back in spark's place"
LAST_WORDS = "Last kept: %s"
REDO_LAST_WORDS = "Redo brings back: %s"  # P1629: the redo side's newest row, what a redo brings back
#: A write's tell says no "I": the caller may be Claude or the person's press in the App (P1629).
UNDO_TELL, UNDONE_TELL = "Undo the kept edit on %s: %s.", "The kept edit on %s is undone: %s."
REDO_TELL, REDONE_TELL = "Redo the edit on %s: %s.", "The edit on %s is redone: %s."
#: The viewer's strip over an undo or a redo that was written (P1629): its word, then a sentence for the person.
UNDONE_STRIP, REDONE_STRIP = "Undone.", "Redone."
UNDONE_PART, UNDONE_JOIN, UNDONE_ALL = ("%s, pin %s, is back where it was before.", "The join %s is back where it was before.",
                                        "The layout is back where it was before.")
REDONE_SENTENCE = "This move is the layout again."
#: The finding of an undo or a redo given a `--seen` that is not the fingerprint now: the sentence, its fix and the status lines.
UNDO_CHANGED = "Not undone. The layout changed since this view, so nothing was changed."
REDO_CHANGED = "Not redone. The layout changed since this view, so nothing was changed."
HISTORY_CHANGED_FIX = "Look at the layout as it is now, then press again."
UNDO_CHANGED_HEADLINE = "nothing is undone: the layout changed since the view you hold"
REDO_CHANGED_HEADLINE = "nothing is redone: the layout changed since the view you hold"
#: The why of a dry run's next step (the write), the why of the next after a write, and the status lines of undo-layout-edit and redo-layout-edit.
UNDO_WHY, REDO_WHY = "undo this kept layout edit in .spark/layout-edits.json", "redo this layout edit in .spark/layout-edits.json"
UNDO_SHOW_WHY = "draw the layout as the step leaves it: show-layout reads the layout record"
UNDO_STANDS_HEADLINE = "the undo stands: the next line writes it to .spark/layout-edits.json"
UNDONE_HEADLINE = "the edit is undone in .spark/layout-edits.json: show-layout draws it now"
REDO_STANDS_HEADLINE = "the redo stands: the next line writes it to .spark/layout-edits.json"
REDONE_HEADLINE = "the edit is redone in .spark/layout-edits.json: show-layout draws it now"
NOTHING_UNDO_HEADLINE, NOTHING_REDO_HEADLINE = "nothing is undone: no kept edit is left to undo", "nothing is redone: no undone edit is left to redo"
REFUSED_UNDO_HEADLINE, REFUSED_REDO_HEADLINE = ("nothing is undone: the place check refuses the earlier layout",
                                               "nothing is redone: the place check refuses the later layout")
#: How a join is named in a finding, a record and a tell: its ends, joined by this (the scene's `ends`).
JOIN_ENDS_SEPARATOR = " to "
#: The why of a dry run's next step, the write; the note of a write; the fix of a move that moves another kept part.
KEEP_WHY = "keep this layout edit in .spark/layout-edits.json"
#: The viewer's strip over a move it draws on the finished board (P1504): a dry run's, whose move is kept by nobody yet, and a write's. The tags
#: it puts by a mark: what the person asked for, what spark moved to make it fit (a part, a join by its holes, a join by its way alone), and a put-back.
PREVIEW_STRIP, PREVIEW_KEPT, PREVIEW_CLEARED = "Preview: nothing is kept yet.", "Kept. This move is now the layout.", "Put back. This is now the layout."
PREVIEW_MOVED, PREVIEW_REPLANNED, PREVIEW_REWIRED, PREVIEW_REROUTED, PREVIEW_PUT_BACK = (
    "moved", "moved to fit", "rewired", "re-routed", "put back")
#: The tag of a join whose holes moved and whose way the picture draws nowhere (P1598): the sheet says "finds no way around the parts and is not drawn".
PREVIEW_NOT_DRAWN = "not drawn"
#: The count alone, when a count of joins came before it (P1598): "2 jumpers are rewired, and 1 is not drawn".
PREVIEW_COUNT_ONLY = (("%d is %s", "%d are %s"), ("%d was %s", "%d were %s"))
#: The sentence that follows the strip's word, for the person (P1593), one template of each by tense: [0] a dry run's, [1] a kept move's. Python writes
#: it from the edit and the tagged parts and joins; edit-layout's `tell` is for Claude and stays out of the strip. `%s` is a part, a join
#: or a list of names; a count of joins picks the singular or the plural.
PREVIEW_PART_MOVE = ("%s moves to %s%s.", "%s moved to %s%s.")
PREVIEW_PIN, PREVIEW_TURNED = "%s, pin %s,", ", turned %d\u00b0"
PREVIEW_NOTHING_MOVED = "Nothing moved."  # the strip's word of a kept edit that moved nothing (P1597), with no "now the layout"
PREVIEW_TURN_IN_PLACE = ("%s turns %d\u00b0, pin %s stays in %s.", "%s turned %d\u00b0, pin %s stayed in %s.")
PREVIEW_STAYS = ("%s stays where it is.", "%s stayed where it was.")
PREVIEW_JOIN_MOVE = ("%s moves %s %s.", "%s moved %s %s.")  # P1653: the middle is `to hole`, `to holes` or `through pad`
PREVIEW_TO_HOLES, PREVIEW_THROUGH_PAD = ("to hole", "to holes"), "through pad"
PREVIEW_BACK = ("%s goes back to where spark placed it.", "%s went back to where spark placed it.")
#: A join by its two ends, by its one end, and everything at once. `%s %s` is the surface kind's noun for a join and its ends.
PREVIEW_JOIN_SUBJECT, PREVIEW_JOIN_AT, PREVIEW_ALL_SUBJECT = "The %s %s", "The %s at %s", "Every move"
PREVIEW_FIT = (("%s moves to fit", "%s move to fit"), ("%s moved to fit", "%s moved to fit"))
PREVIEW_FIT_ALSO = (("%s also moves to fit", "%s also move to fit"), ("%s also moved to fit", "%s also moved to fit"))
PREVIEW_JOINS = (("%d %s is %s", "%d %ss are %s"), ("%d %s was %s", "%d %ss were %s"))
#: The change list of a preview (P1705): the words of one changed part or join, its subject and its holes before and after (or after alone, for a
#: join or part that had none); why a change that follows another moves, by tense like PREVIEW_FIT; the strip's last sentence when something stays;
#: and the words of the three groups, Moved, Fitted and Wires, each with its count.
PREVIEW_CHANGE, PREVIEW_CHANGE_NEW = "%s: was %s, now %s.", "%s: new, now %s."
PREVIEW_CHANGE_PART = "%s: pin %s from %s to %s."  # a part names one pin's hole only, never all its holes
PREVIEW_BECAUSE_MOVED = ("because %s moves", "because %s moved")
PREVIEW_BECAUSE_FIT = ("because %s moves to fit", "because %s moved to fit")
PREVIEW_MOVED_GROUP, PREVIEW_FITTED_GROUP = "Moved", "Moved to fit"  # the third group is the surface's join noun, in the plural
#: The why of the first next of a kept edit, show-layout, which Claude's MCP server serves.
SHOW_WHY = "draw the layout with the kept edit: show-layout reads the layout record"
#: What edit-layout adds to an unknown hole's fix: a hole it tried, which is free and which the plan keeps (P1507).
HOLE_THAT_STANDS = "%s; %s is free and the plan keeps it for pin %s"
#: A refusal of edit-layout, filled with the edit's words (`EDIT_NAMED`, or `THIS_EDIT` where none is at hand); its fix is the Finding's `fix`, said once.
#: The end of the words of a part that only moves with another (P1646): why it has no grab, and what to drag instead.
MOVES_WITH_WORDS = "%s moves with %s. Drag %s to move both."
EDIT_REFUSED = "%s is refused and the layout record is unchanged"
EDIT_NAMED = "the edit %s"
DEFINITE = "the "  # words that start with it (a join's) are named as they are
THIS_EDIT = "this edit"
ADDS_NOT_KEPT_FIX = "pick another place for %s: this one moves a part or join the person keeps"
#: The fix of a part move that would leave a kept join edit of one of its pins not kept (R-4): put the join back first.
JOIN_BACK_FIX = "put the join %s back in spark's place first (--clear for that join), then move %s: the move leaves the join in holes of the old group"
#: add-surface's `tell` (P1500, ids only): a dry run's, a write's, and a surface that is already there. The why of the dry run's
#: next step, the write; of the next after a write, show-layout; and the three status lines.
ADD_TELL, ADDED_TELL = "Add the board %s as the surface %s.", "I added the board %s as the surface %s."
ALREADY_TELL = "The surface %s already holds the board %s: nothing changed."
ADD_WHY = "keep this surface in .spark/layout-edits.json"
ADD_SHOW_WHY = "draw the new surface: show-layout reads the layout record"
ADD_STANDS_HEADLINE = "the surface can be added: the next line keeps it in .spark/layout-edits.json"
ADDED_HEADLINE = "the surface is kept in .spark/layout-edits.json: show-layout draws it now"
ALREADY_HEADLINE = "the surface is already in .spark/layout-edits.json: nothing is written"
#: What a hole of a plan's ledger is claimed by: a part's pin, and a hole under its body (`placement.claim_place`).
PIN_CLAIM, BODY_CLAIM = "%s %s", "%s, which covers it"


def join_subject(ends):
    """The one name of a join, for a finding's subject and a tell: its ends joined by " to " (`board D3 to TactileButton A`)."""
    return JOIN_ENDS_SEPARATOR.join(ends)


def label_words(label):
    """The words of a history label (P1485), as edit-layout's `edit` names its parts: a part move, a join move or a put-back."""
    if label.get("clear"):
        if label.get("part"):
            return LABEL_BACK % label["part"]
        return LABEL_BACK_JOIN % join_subject(label["join"]) if label.get("join") else LABEL_ALL_BACK
    if label.get("join"):
        holes = label.get("holes") or ()
        where = PREVIEW_THROUGH_PAD if label.get("through") else LABEL_IN_HOLES[len(holes) > 1]
        return LABEL_JOIN % (join_subject(label["join"]), where, ", ".join(holes))
    return LABEL_PART % (label.get("part"), label.get("pin"), label.get("hole"), turn_words(label.get("turn") or 0))


def article(word):
    """"a" or "an" for a word as it is said: an orange jumper, an 820Ω resistor, a 330Ω one, an A module (P1538; the one rule of the
    breadboard's changes and the perfboard's steps). A name that starts with an acronym said with a vowel, "an LED", is not known."""
    digits = re.match(r"\d+", word)
    if digits:
        return "an" if digits.group().startswith("8") or digits.group() in ("11", "18") else "a"
    return "an" if word[:1].lower() in "aeiou" else "a"


def names_list(names):
    """`A`, `A and B`, `A, B and C`."""
    return " and ".join([", ".join(names[:-1])] * (len(names) > 1) + list(names[-1:]))


def turn_words(turn):
    """`turned 90`, or `not turned` for 0."""
    return TURNED % turn if turn else NOT_TURNED


class LayoutError(Exception):
    """Error: the steps cannot be laid out: a fact the layout needs is missing, or the board has no room. `code` (one of
    the codes of the board's kind, required) and `subject` say which, so a caller never reads the message. `record` is
    the id of the part record that lacks the fact, None when no record is known. `drawing.NotDrawnError` is its old
    name, the same class, until N-K."""

    def __init__(self, message, code, subject=None, record=None):
        super().__init__(message)
        self.code = code
        self.subject = subject
        self.record = record
