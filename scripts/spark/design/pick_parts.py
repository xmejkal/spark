"""
`parts.py --pick`: what each need picks, and what you own of it reserved, as an Operation on the core (P726 PR 3). It was
`parts._op_pick`; `what_a_pick_wrote` was `goal_handlers`'. A pick never reserves past what another project holds; a board given
a need that its own part serves says what a run does not test of the part (`notes`). `--passed-over` is a JSON list the CLI
reads and hands in (`Argument.payload`).
"""

import re
from pathlib import Path

from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, WRITES, Argument
from spark.records import store
from spark.records.answer_operation import ANSWER_ARGUMENTS, AnswerOperation
from spark.records.record_kind import Answer, _cannot, _note
from spark.sourcing import drawer, record_home
from spark.sourcing.write_answers import change_line, names_your_entries, write_lines
from spark.design import design_codes, needs, to_get
from spark.design.owned_pick import OwnedPick

# --- MVP ---
#: The help of `--passed-over`, worded as parts.py's OPTIONS row was.
PASSED_OVER_HELP = "with --pick: the parts passed over and why, a JSON list in FILE (- for stdin) of {need, id, why, by}"
#: The refusal of a pick with no NEED=ID pairs.
PAIRS_SENTENCE = "--pick takes the project, then NEED=ID for each pick: light=led-red-5mm"
#: The default of `--passed-over`: no file given. An object of its own, so a file that holds `null` is still a payload the
#: planner refuses (a `None` would read as the flag left out).
NO_PASSED_OVER = ()
PAGE_KEPT_PICK = "Kept: %s"  # P1731: the page's line under a written pick, the part's name as the row shows it
#: The help of `--owned` (P1900).
OWNED_HELP = ("with --pick of one part you own none of: you have N, the drawer gets a new entry, linked to the part's record, "
              "and the pick holds it (the answer to the question a preview asks)")
#: The CLI's line of a preview's question, for the agent that relays it to the person (P1900): never answer it for them.
ASK_LINE = "  ask the person: %s — on “I have N”: %s; on “I will order it”: keep the pick as it is"


def kept_picks(after, asked, plan, written, ask_for):
    """The answer's row of each need the pick names: its picks, its "Kept: …" on the page after a write (P1731), and on a
    preview that answers no question (`ask_for`, the project, else None) the question of a part you own none of (P1900)."""
    missing = {}
    for need_id, pick in to_get.picks(after, plan.entries) if ask_for else ():
        missing.setdefault(need_id, pick)
    return [dict({"need": need["id"], "pick": need.get("pick") or []}, **(
        {"says_on_page": PAGE_KEPT_PICK % ", ".join(plan.name_of(next(iter(one.values()))) for one in need["pick"])} if written and need.get("pick") else {}),
                 **({"owned_question": to_get.question(plan, ask_for, need["id"], missing[need["id"]])} if need["id"] in missing else {}))
            for need in after if need["id"] in asked]


def what_a_pick_wrote(name, listed, history, events, new_keys, dry_run):
    """
    What a pick writes beyond the drawer, said in its answer (C-17; the PO, 2026-10-08): the project put on the person's list,
    the `reused` lines its history gains, each reason noted — or already noted, and not changed, since the history keeps a
    need's first reason for a part — and a drawer entry's key that the project's own needs.json names from now on, said once.
    """
    seen, new = list(history), []
    for event in events:
        if not store.recorded(event, seen):
            new.append(event)
            seen.append(event)
    reused = sum(1 for event in new if event["event"] == "reused")
    lines = [] if listed else ["  %s %s on your projects" % ("would list" if dry_run else "listed", name)]
    lines += ["  %s to your history: %d reused" % ("would write" if dry_run else "wrote", reused)] if reused else []
    for event in (event for event in events if event["event"] == "passed_over"):
        passed = "%s (%s)" % (next(event[kind] for kind in ("part", "board", "entry") if kind in event), event["need"])
        lines.append("  %s why you passed over %s" % ("would note" if dry_run else "noted", passed) if event in new else
                     "  already noted, not changed: why you passed over %s — your history keeps the first reason" % passed)
    return lines + names_your_entries("needs.json", new_keys, dry_run)


def names_for_page(envelope, project):
    """A `pick` answer as a page draws it (P1854): in each note, a picked id that stands as a whole token (never inside a path or another name) is the part's name (`PickPlan.name_of`), and the question whether you
    own it (`owned_question`, P1900) names it without the id. A host applies it to its own answer: the core keeps the ids that Claude and the CLI act on."""
    data = envelope.get("data")
    if not isinstance(data, dict) or not data.get("picks"):
        return envelope
    plan = needs.PickPlan(project)
    keys = {key for one in data["picks"] for pick in one.get("pick") or [] for key in pick.values()}
    names = {key: plan.name_of(key) for key in keys}
    if not names:
        return envelope
    # one pass, so a name put in is never read again; no `/` or `.json` beside it, so a path keeps its id
    token = re.compile(r"(?<![\w./-])(%s)(?![\w/-]|\.\w)" % "|".join(map(re.escape, sorted(names, key=len, reverse=True))))

    def named(text):
        return token.sub(lambda found: names[found.group(1)], text)
    notes = [dict(note, **{key: named(note[key]) for key in ("subject", "sentence") if isinstance(note.get(key), str)}) for note in envelope.get("notes") or []]

    def asked(one):
        question = one.get("owned_question")
        if not question:
            return one
        return dict(one, owned_question=dict(question, sentence=question["sentence"].replace(" (%s)" % question["part"], "", 1)))
    return dict(envelope, notes=notes, data=dict(data, picks=[asked(one) for one in data["picks"]]))


class PickParts(AnswerOperation):
    """Operation: `pick` as parts.py answers it: each need's picks, what was reserved and released, what the pick wrote
    beyond the drawer, the notes; a refusal writes nothing."""

    name = "pick"
    lists_project = True
    details = ("After a pick that wrote, next ends with the step flow.py show names now for the project, and a page.html "
               "the project has is written again on disk, never published (P1035). A preview of a part you own none of asks "
               "`owned_question`, and `--owned N` is the answer 'I have N' (P1900).")
    data_keys = ('project', 'picks', 'reserved', 'released', 'written', 'fingerprint')
    arguments = (Argument(("--pick",), "project_and_picks", str,
                          "set what each need picks (NEED=ID: a record, or a drawer entry) and reserve what you own of it — never past what another project holds; "
                          "what it notes is under `notes`: a board given a need that its own part serves says what a run does not test of the part, "
                          "and the other choice; a part whose record skips the simulation or names a stand-in says so; a need set aside is brought back by its pick (P1731)", nargs="+", metavar=("PROJECT", "NEED=ID"), path_token=0),
                 Argument(("--passed-over",), "passed_over", str, PASSED_OVER_HELP, NO_PASSED_OVER, metavar="FILE", payload=0),
                 Argument(("--owned",), "owned", int, OWNED_HELP, None, metavar="N"),
                 ANSWER_ARGUMENTS["dry_run"], ANSWER_ARGUMENTS["seen"], COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, WRITES)
    project_places = ("project_and_picks",)
    previewed_from = (".spark/needs.json", "store:drawer")  # P1696: the needs and the drawer's entries a pick reserves
    previewed_subject = "The needs or your drawer"

    @classmethod
    def for_screen(cls, envelope, project):
        return names_for_page(envelope, project)

    def effects_of(self, values):
        return (READS,) if values["dry_run"] else self.effects

    def written_project(self, values):
        return Path(values["project_and_picks"][0])

    def build_answer(self, project_and_picks, passed_over, dry_run, owned=None):
        target, given = project_and_picks[0], project_and_picks[1:]
        pairs = [tuple(one.split("=", 1)) for one in given if "=" in one]
        if not pairs or len(pairs) != len(given):
            return Answer(unchecked=[_cannot(PAIRS_SENTENCE, design_codes.BAD_ARGUMENT_PICK_PAIRS.fix, code=design_codes.BAD_ARGUMENT_PICK_PAIRS)])
        reasons = [] if passed_over is NO_PASSED_OVER else passed_over
        history = store.events()  # read whole before the first write: one that cannot be read refuses the pick, with nothing written
        before = needs.read(target)
        listed, keys_before = store.find_listed_name(target) is not None, needs.entry_keys(before)
        plan = needs.PickPlan(target)  # P1731: read before the write, so what names the parts cannot fail after it
        owning = OwnedPick(plan, target).plan(pairs, owned)
        after, holds, events, notes, problems = needs.plan_pick(target, owning.given, reasons, entries=owning.entries)
        problems, changes = owning.problems + problems, owning.merge(holds)
        _, adopted = record_home.list_project(target, dry_run) if not problems else (None, [])  # lists the folder first
        written = not problems and not dry_run
        if written:
            drawer.apply(changes)
            for event in events:
                store.append_event(event)
            # the project's own file last: a store that refuses leaves it as it was, and the same pick, retried, finishes the rest
            needs.write(target, after)
        asked, name = dict(pairs), store.plan_listed_name(target)
        picks = kept_picks(after, asked, plan, written, target if dry_run and owned is None and not problems else None)
        was_aside = [need["id"] for need in before if need.get("aside") and need["id"] in asked]
        cleared = [] if problems else [change_line({"need": one, "new": False, "was": {"aside": True}, "now": {"aside": None}}, dry_run) for one in was_aside]  # P1731
        said = [] if problems else cleared + ["  %s: %s" % (one["need"], ", ".join(next(iter(pick.values())) for pick in one["pick"])) for one in picks]
        said += [ASK_LINE % (one["owned_question"]["sentence"], one["owned_question"]["command"]) for one in picks if "owned_question" in one]
        released = needs.released_holds(holds, name)
        said += [] if problems else ["  %s%s: %s — no pick of this project explains it" % (
            "would release" if dry_run else "released", "" if hold["now"] == 0 else " %d of %d" % (hold["was"] - hold["now"], hold["was"]),
            hold["entry"]) for hold in released]
        wrote = [] if problems else what_a_pick_wrote(name, listed, history, events, needs.entry_keys(after) - keys_before, dry_run)
        return Answer({"project": name, "picks": picks,
                       "reserved": [{"entry": change["entry"], "used_in": change["now"]["used_in"]} for change in holds],
                       "released": released, "written": written,
                       "adopted": record_home.adopted_ids(adopted)},
                      write_lines(changes, problems, dry_run, said + ["  %s" % note for note in notes] + wrote + record_home.adoption_lines(adopted)), problems=problems,
                      notes=[_note(note) for note in notes])
# --- end MVP ---
