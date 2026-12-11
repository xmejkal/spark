"""The Parts phase's reader (P976, P993): the pick offers of each need and the lines that say what the picks leave out."""

from spark.breadboard import sheet
from spark.design import need_requirements, needs
from spark.flow import flow_codes, offer_steps
from spark.flow.phase_readers import Offer, PartsNeed, PhaseReader, makes_stale, problem_lines, without_needs
from spark.flow.pick_notes import candidate_label, is_plausible, own_part_of, part_words, pick_id_of, pick_notes
from spark.records import record_kind, store
from spark.core.outcomes import OK, PROBLEMS

# --- MVP ---
#: The parts phase offers at most this many picks per need (P976, the PO, 2026-11-21: "so many unrelated things").
OFFERS_PER_NEED = 3


def reserve_sentence(need, candidate):
    """What a pick of `candidate` (a row of `needs.match`) does with what the person owns (`owned`: a number, "many" or
    "unknown"): uses one, or puts it on the list to get when they own none."""
    owned, label = candidate["owned"], candidate_label(candidate)
    if owned == "unknown":
        return flow_codes.RESERVE_UNKNOWN_MESSAGE % (label, need)
    if owned == "many":
        return flow_codes.RESERVE_MANY_MESSAGE % (label, need)
    return flow_codes.RESERVE_MESSAGE % (owned, label, need) if owned else flow_codes.TO_GET_MESSAGE


def is_listed(project):
    """True when the project is on the person's list, False when it is not, None when the list cannot be read: then the
    build's history sentence is left out and the build is still offered."""
    try:
        return store.find_listed_name(project) is not None
    except store.StoreError:
        return None


def other_pick_sentence(plan, need, problems):
    """The says line of `need` when another need's pick cannot get its part (P993): no new pick can be saved for it, the
    part by its name, and the problem's own sentence."""
    other = problems[0]
    return flow_codes.NO_NEW_PICK_MESSAGE % (need, ", ".join(plan.needs_picking(other["subject"], need)) or "another need",
                                             plan.name_of(other["subject"]), other["sentence"])


def counted_words(count, words):
    """The word of `words` (one, many) that goes with `count`."""
    return words[0] if count == 1 else words[1]


def refused_part(candidate):
    """A pick its own part refuses, as the says line names it (P991 review, the PO: "even if taken"): its name, none or
    too few free, and the other projects that hold it (`held_by`)."""
    held = flow_codes.HELD_BY % ", ".join(candidate["held_by"]) if candidate["held_by"] else ""
    return flow_codes.REFUSED_PART % (candidate_label(candidate),
                                      flow_codes.NONE_FREE if candidate["free"] == 0 else flow_codes.TOO_FEW_FREE, held)


def left_out_lines(need, more, refused):
    """The says lines of a need with picks left out (P976): how many more, and each refused candidate by name (P991
    review); a count of 0 is left out."""
    names = "; ".join(refused_part(candidate) for candidate in refused)
    if more > 0 and refused:
        said = flow_codes.MORE_AND_REFUSED_MESSAGE % (need, more, counted_words(more, flow_codes.PICK_WORDS), names)
    elif more > 0:
        said = flow_codes.MORE_PICKS_MESSAGE % (need, more, counted_words(more, flow_codes.PICK_WORDS))
    elif refused:
        said = flow_codes.REFUSED_PICKS_MESSAGE % (need, names)
    else:
        return []
    return [said + " " + flow_codes.LIST_PICKS_MESSAGE]


def need_picks(project, need, plan, listed):
    """(the pick Offers of one matched `need`, its says lines), P976: its plausible candidates in the matcher's order, but
    its current pick and those `plan` refuses, at most OFFERS_PER_NEED, each with its notes (P1180). A need with candidates
    and none plausible, or one whose pick another need's pick refuses, gets no offers and one line that says why."""
    plausible = [candidate for candidate in need["candidates"] if is_plausible(need, candidate)]
    if need["candidates"] and not plausible:
        return [], [flow_codes.NO_PLAUSIBLE_MESSAGE % need["need"]]
    offered, refused = [], []
    for candidate in (c for c in plausible if not plan.is_current(need["need"], pick_id_of(c))):
        picked, changes, problems = plan.holds(need["need"], pick_id_of(candidate))
        own = next((problem for problem in problems if problem["subject"] == picked), None)
        if own:
            refused.append(candidate)
        elif problems:
            return [], [other_pick_sentence(plan, need["need"], problems)]
        else:
            offered.append(pick_offer(project, need, candidate, listed, freed_sentences(plan, need, changes))
                           ._replace(notes=pick_notes(project, plan, need, candidate)))
    return offered[:OFFERS_PER_NEED], left_out_lines(need["need"], len(offered) - OFFERS_PER_NEED, refused)


def freed_sentences(plan, need, changes):
    """The effect's sentences of what a pick for the matched `need` lets go, by the project's `needs.PickPlan` and the pick's
    drawer `changes`: a hold it lets go says whose it was (`freed`)."""
    of_old, unpicked = plan.freed(changes, need["need"])
    return ([flow_codes.FREES_MESSAGE] if of_old else []) + ([flow_codes.FREES_UNPICKED_MESSAGE] if unpicked else [])


def picked_names(plan, need):
    """The names of the need's picks (P991, P1135): each by the name a person reads (`PickPlan.name_of`), a drawer entry
    of a record spark knows by the record's; [] for a need with no pick."""
    return [plan.name_of(next(iter(needs.as_record(pick, plan.known, plan.entries).values())))
            for pick in need.get("pick") or []]


def pick_offer(project, matched, candidate, listed, freed):
    """The Offer to pick `candidate` for the `matched` need (a need of `needs.match`), one the project's `needs.PickPlan`
    does not refuse. `freed` are the sentences `freed_sentences` gave of it. `listed` says whether the project is on the
    person's list. A board's label names its own part that serves the need (P1136); the effect names the board alone."""
    need, pick_id, own_part = matched["need"], pick_id_of(candidate), own_part_of(matched, candidate)
    key = "%s:%s:%s" % (flow_codes.PICK, need, pick_id)
    label = flow_codes.PICK_LABEL % (part_words(candidate_label(candidate), own_part), need)
    said = [flow_codes.PICK_MESSAGE % (candidate_label(candidate), need), reserve_sentence(need, candidate)] + freed
    said += [] if listed else [flow_codes.LIST_PROJECT_MESSAGE]
    return Offer(key, label, " ".join(said + [flow_codes.PICK_HISTORY_MESSAGE]), makes_stale(project, flow_codes.PICK),
                 offer_steps.pick_step(project, need, pick_id, candidate_label(candidate)), candidate_label(candidate),
                 sheet.have_of(candidate), own_part=own_part)


def pick_need(key):
    """The need of a pick offer's key, as `pick_offer` makes it (`pick:<need>:<pick id>`), else None (P1062): the page
    puts each pick in its need's row, and the key's format keeps this one owner."""
    rest = key.partition(":")[2]
    return rest.split(":", 1)[0] if flow_codes.kind_of(key) == flow_codes.PICK and ":" in rest else None


def counted(listed):
    """The needs that count for the parts (P977): each with a pick, and each the person did not set aside. `listed` are
    needs as `needs.read` or `needs.match` gives them; the guide reads the same rule."""
    return [need for need in listed if need.get("pick") or not need.get("aside")]


def is_all_picked(listed):
    """True when some need counts and each that counts has a pick (P993): the parts phase is done, so what refuses the
    parts list is the requirements phase's own problem."""
    open_needs = counted(listed)
    return bool(open_needs) and all(need.get("pick") for need in open_needs)


def owed_facts(plan, key):
    """The facts the record of the part pick `key` owes that the circuit needs (P993), as the parts list's rule reads
    them; [] when spark has no readable record of it."""
    path = plan.paths.get(("part", key))
    record = record_kind._parse(path) if path else None
    return need_requirements.blocking_facts(record_kind.owes(record)) if isinstance(record, dict) else []


def named_pick(plan, key):
    """A part pick as a person reads it: “<name>” for <needs>, or “<name>” when no need's pick is that record. `key` is a
    part record's id (the parts list's part picks), so only the needs that pick that part count (P1141)."""
    named, by = "“%s”" % plan.name_of(key), ", ".join(plan.picked_for(key, "part"))
    return flow_codes.PICKED_BY % (named, by) if by else named


def no_stance_lines(project, unsimulated):
    """One warning line per part pick the parts list takes that spark cannot simulate yet (P996), or none."""
    plan = needs.PickPlan(project) if unsimulated else None
    return [flow_codes.NO_STANCE_MESSAGE % named_pick(plan, key) for key, _how in unsimulated]


def blocker_lines(project, problems):
    """The parts list's problems as the person reads them (P993): a pick that owes a fact by its name, the needs that pick
    it and what it owes, in plain words; any other as its own line (`problem_lines`). The record decides, never the
    rule's sentence: a part pick whose record owes a fact the circuit needs has that one problem from the rule."""
    plan, said = needs.PickPlan(project), []
    for problem in problems:
        owed = owed_facts(plan, problem["subject"])
        said += ([flow_codes.OWED_MESSAGE % (named_pick(plan, problem["subject"]), ", ".join(owed))] if owed
                 else problem_lines([problem]))
    return said


def set_aside(listed):
    """The needs the person set aside (P977), picked or not: a picked one still counts as picked."""
    return [need for need in listed if need.get("aside")]


class PartsReader(PhaseReader):
    """Strategy: the picks of the needs (`needs.match`): problems when a need cannot be matched, partial while some need
    that counts has no pick, and every candidate offered as a pick. A need set aside with no pick does not count, has no
    pick offer and is named (P977). Each need that counts is a PartsNeed with its picks and its own lines (P1135)."""

    PHASE, BY = flow_codes.PARTS, flow_codes.BY_YOU

    def read(self, project):
        matched, problems = needs.match(project)
        if problems:
            return self.phase(PROBLEMS, problem_lines(problems))
        if not matched:
            status, said = without_needs(project, self.PHASE)
            return self.phase(status, [said], needs=[])
        open_needs, aside = counted(matched), [need["need"] for need in set_aside(matched)]
        picked = sum(1 for need in open_needs if need.get("pick"))
        status = OK if picked == len(open_needs) else flow_codes.PARTIAL if picked else flow_codes.NOT_STARTED
        # the list is read as the pick reads it: one that cannot be read stops this phase, as needs.match does
        plan, listed = needs.PickPlan(project), store.find_listed_name(project) is not None
        picks, parts = [], []
        said = [flow_codes.PICKED_MESSAGE % (picked, len(open_needs))] + ([flow_codes.ASIDE_MESSAGE % ", ".join(aside)] if aside else [])
        for need in open_needs:
            offered, lines = need_picks(project, need, plan, listed)
            picks += offered
            parts.append(PartsNeed(need["need"], picked_names(plan, need), lines))
        return self.phase(status, said, picks, parts)
# --- end MVP ---
