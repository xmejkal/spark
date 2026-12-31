"""The Parts phase's reader (P976, P993): the pick offers of each need and the lines that say what the picks leave out."""

from spark.breadboard import sheet
from spark.design import needs, to_get
from spark.flow import flow_codes, offer_steps
from spark.flow.phase_readers import (Offer, PartsNeed, PhaseReader, counted, makes_stale, problem_lines, set_aside,
                                      without_needs)
from spark.flow.pick_notes import (candidate_label, held_words, is_plausible, own_part_of, part_words, pick_id_of, pick_notes,
                                    to_get_says)
from spark.records import store
from platform_base.core.outcomes import OK, PROBLEMS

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
    return flow_codes.RESERVE_MESSAGE % (owned, label, need) if owned else to_get.TO_GET_MESSAGE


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
    too few free, and who holds it: the other projects (`held_by`), then this one (`held_here`)."""
    return flow_codes.REFUSED_PART % (candidate_label(candidate),
                                      flow_codes.NONE_FREE if candidate["free"] == 0 else flow_codes.TOO_FEW_FREE, held_words(candidate))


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
            parts.append(PartsNeed(need["need"], picked_names(plan, need), lines + to_get_says(need, plan.entries)))
        return self.phase(status, said, picks, parts)
# --- end MVP ---
