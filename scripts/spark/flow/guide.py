"""
The guide of a project (P977, #1407): from the Phases `flow_reading.reading_of` reads, the phase the person acts on now, who
acts and one sentence for it, where each phase stands (its station, P1119), the phases done and later built from the
stations, the needs set aside, and why there is no simulation with the free checks' state (P1209, `checks_reading`). It reads
and never writes. `flow.py show` and `flow.py page` answer it as `data.guide`.
"""

from collections import namedtuple
from pathlib import Path

from spark.breadboard import sheet
from spark.records.build_record import BuildRecordStore
from platform_base.core.result import step_dicts
from spark.design import built_circuit, entry_origin, needs, to_get
from spark.firmware import firmware_codes
from spark.firmware.free_path import check_step
from spark.firmware.project_secrets import FIRMWARE_FOLDER
from spark.firmware.scenario_run import scenario_names
from spark.firmware.project_image import DeployError, ProjectImage
from spark.flow import checks_reading, deploy_reading, flow_codes, page_words, wired_board
from spark.flow.no_model import stops_only_for_no_model
from spark.flow.offer_steps import FREE_CHECK_WHY, add_surface_step, needs_step
from spark.records.next_steps import REQUIREMENTS_FILE, layout_step
from spark.layout.layout_edits import LayoutRecordError, read_layout_edits
from spark.records.brief import NAME_KEY, Brief
from spark.flow.phase_readers import MARKS, counted, is_built, read_requirements, set_aside
from platform_base.core.errors import CodedMessageError
from platform_base.core.replies import REPLIES_FILE, RepliesStore
from platform_base.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS

# --- MVP ---
#: What reading the wiring sheet can raise: its own refusals, and a circuit.json that is no JSON, holds a value of the
#: wrong type or shape, or is nested too deep (tests/test_flow_page.py's TheMissingWiringTest).
SHEET_UNREADABLE = sheet.REFUSALS + (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError)
#: Value: what the runs say of the image (a fact of flow_codes, or None) and the name of a log that failed on it, or None.
ImageFact = namedtuple("ImageFact", "fact log")
NO_IMAGE_FACT = ImageFact(None, None)
#: No fact, as NO_IMAGE_FACT, and the code of a run log that cannot be read: a board with no model never reads it as "no run failed" (P1220).
UNREADABLE_FACT = ImageFact(None, firmware_codes.LOG_UNREADABLE)
#: What the image's runs say that leaves the simulate open: a run failed on it, firmware changed after it, or none ran.
OPEN_IMAGE_FACTS = (flow_codes.RUN_FAILED, flow_codes.IMAGE_OLDER, flow_codes.IMAGE_UNTESTED)
#: The now phases after the wiring sheet, where NOW says the design checks' text while no check-design record is current (P1341), or the current one found problems (P1795) or could not look (P1827).
NOWS_WITH_DESIGN_CHECKS = (flow_codes.FIRMWARE, flow_codes.SIMULATE, flow_codes.DEPLOY)


def readable(read, default):
    """What `read()` gives, or `default` when a file it reads cannot be read: the phase that reads it says why."""
    try:
        return read()
    except (CodedMessageError, OSError):
        return default


def no_model_phases(project, by_name):
    """The phases counted as done because Wokwi has no model of the board: a build that stopped for that alone, and after
    it a simulate with no status or not started. A new record's build phase has no status (P1207, the simulation stage is
    skipped). An old record's build phase keeps could-not-run, so for an old record the exit stays 2. A stale build is
    never counted. It reads .spark/build.json once more: a stage code on every Phase would change the phases' JSON contract."""
    build, simulate = by_name.get(flow_codes.BUILD), by_name.get(flow_codes.SIMULATE)
    if not build or build.status not in (COULD_NOT_RUN, None) or not stops_only_for_no_model(readable(BuildRecordStore(project).read, None)):
        return set()
    return {flow_codes.BUILD} | ({flow_codes.SIMULATE} if simulate and simulate.status in (flow_codes.NOT_STARTED, None) else set())


def gives_free_steps(phase, fact):
    """True when the simulate `phase` (with the image's `fact`, a code of flow_codes or None) is open for the free steps and the scenario runs: not started,
    or with no status and no failed run. The one rule of `phase_steps.simulate_steps` and of the page's press ask (P1795)."""
    return phase.status == flow_codes.NOT_STARTED or (phase.status is None and fact != flow_codes.RUN_FAILED)


def design_checks_of(project, now, ask=checks_reading.DESIGN_ASK_NOW, fix_ask=checks_reading.DESIGN_FIX_ASK_NOW, blind_ask=checks_reading.DESIGN_BLIND_ASK_NOW):
    """The guide's `now.design_checks` (P1341): NOW's text of the design checks (`checks_reading.design_now_line`) on a now
    phase of NOWS_WITH_DESIGN_CHECKS, from the last build's record (`is_built`), else None. A breadboard or build now asks
    for a build first. It reads .spark/build.json once more, as `no_model_phases` does, and only on those now phases."""
    if now.phase not in NOWS_WITH_DESIGN_CHECKS:
        return None
    return checks_reading.design_now_line(project, is_built(readable(BuildRecordStore(project).read, None)), ask, fix_ask, blind_ask)


#: NOW's line of a question that spark asked and that the replies file may still hold (P1118), by the count: the keys and the file, then where to go on. A
#: null is the file's fact, not a certain open question (a run clears a used answer, and a name that came by --answers leaves its null): "may still wait".
OPEN_QUESTIONS_NOW = ("%d question that spark asked may still wait on a reply: %s (in %s). Ask Claude to run the step that asked it again: its answer says who answers it and where.",
                      "%d questions that spark asked may still wait on a reply: %s (in %s). Ask Claude to run the steps that asked them again: each answer says who answers it and where.")
OPEN_QUESTIONS_UNREAD_NOW = "spark's replies file %s cannot be read, so a question it asked may wait unseen. Ask Claude to read why."


def unanswered_questions_of(project):
    """`{"open_questions": the line, "open_questions_on_page": its page words}` for the keys that `project`'s replies file holds with no value (P1118,
    `RepliesStore.unanswered_keys`), without the keys that a used removal answer leaves (`entry_origin.KEY_PREFIX`) and the name's when the brief holds a
    name (init's own rule); the unread line when the file cannot be read; `{}` for none (the key is then absent, as `design_checks_on_page` is: the tests that pin the whole guide stay as they are). It reads two files and runs nothing."""
    keys = readable(lambda: RepliesStore.for_project(project).unanswered_keys(), None)
    if keys is None:
        return {"open_questions": OPEN_QUESTIONS_UNREAD_NOW % REPLIES_FILE, "open_questions_on_page": page_words.OPEN_QUESTIONS_UNREAD_ON_PAGE}
    brief, why = Brief.read(project)
    keys = [key for key in keys if not key.startswith(entry_origin.KEY_PREFIX) and not (key == NAME_KEY and brief.name and not why)]
    if not keys:
        return {}
    many = len(keys) != 1
    return {"open_questions": OPEN_QUESTIONS_NOW[many] % (len(keys), ", ".join(keys), REPLIES_FILE), "open_questions_on_page": page_words.OPEN_QUESTIONS_ON_PAGE[many]}


def with_design_page(project, now, said, fact, firmware_check):
    """`said`, the guide's now, with `design_checks_on_page` beside its `design_checks` when it has one: the same line in the page's words (P1733). It asks
    for the button below (P1790, P1795) only on a simulate whose first step is Check the design (`checks_reading.design_step_first`) and which gives the
    free steps (`gives_free_steps`, the image's `fact`: with no sim files the build is the step); else it asks Claude. `firmware_check` is the firmware's CheckRecord."""
    if said["design_checks"]:
        pressed = now.phase == flow_codes.SIMULATE and fact.fact != flow_codes.NO_SIM_FILES and gives_free_steps(now, fact.fact) \
            and checks_reading.design_step_first(project, firmware_check)
        said["design_checks_on_page"] = design_checks_of(project, now, *((page_words.DESIGN_PRESS_ON_PAGE, page_words.DESIGN_FIX_PRESS_ON_PAGE, page_words.DESIGN_BLIND_PRESS_ON_PAGE) if pressed
                                                                           else (checks_reading.DESIGN_ASK_ON_PAGE, checks_reading.DESIGN_FIX_ASK_NOW, checks_reading.DESIGN_BLIND_ASK_NOW)))
    return said


def no_open_phase_page(said):
    """`{"no_open_phase_on_page": the page's words}` when the guide says nothing is open (`said` is its sentence), else `{}` (P1733)."""
    return {"no_open_phase_on_page": page_words.NO_OPEN_PHASE_ON_PAGE} if said else {}


def image_fact(project, default_without_toml=False):
    """The ImageFact of the image sim/wokwi.toml names: RUN_FAILED with the first failed log's name, IMAGE_OLDER,
    IMAGE_UNTESTED or IMAGE_TESTED. NO_SIM_FILES while sim/wokwi.toml is no file (P1034). NO_IMAGE_FACT when there is no
    image or a log cannot be read (UNREADABLE_FACT for the log): the phase says why. `default_without_toml` takes the board's default
    image with no sim/wokwi.toml, as the deploy does, for a board Wokwi has no model of (P1220)."""
    try:
        image = ProjectImage(Path(project), default_without_toml=default_without_toml)
        failed = image.failed_runs()
        if failed:
            return ImageFact(flow_codes.RUN_FAILED, failed[0][0].name)
        if image.find_newer_files():
            return ImageFact(flow_codes.IMAGE_OLDER, None)
        return ImageFact(flow_codes.IMAGE_TESTED if image.find_passed_logs() else flow_codes.IMAGE_UNTESTED, None)
    except DeployError as missing:
        if missing.reason == firmware_codes.NO_SIM_TOML:
            return ImageFact(flow_codes.NO_SIM_FILES, None)
        return UNREADABLE_FACT if missing.reason == firmware_codes.LOG_UNREADABLE else NO_IMAGE_FACT
    except OSError:
        return NO_IMAGE_FACT


def is_open(phase, fact, changes=None):
    """True when the person acts on `phase` before the next: a status that is neither ok nor None, a simulate with no
    status whose image `fact` leaves it open, or a breadboard with `changes`, the count of an open rewire (P1270,
    `rewire_of`): the breadboard keeps no status, so a fact opens it, as the image fact opens the simulate."""
    return phase.status not in (OK, None) or (phase.phase == flow_codes.SIMULATE and fact.fact in OPEN_IMAGE_FACTS) \
        or (phase.phase == flow_codes.BREADBOARD and changes is not None)


def closed_by_deploy(fact, deploy):
    """`fact`, the image's, as the simulate reads it for the phase to act on now: NO_IMAGE_FACT when the DeployState `deploy` is ok (ready seen on the image
    the project holds now), which closes a simulate that no run tested or that firmware/ outran (P1738), but never one with a run that failed on the image."""
    return NO_IMAGE_FACT if deploy.status == OK and deploy.fact == flow_codes.DEPLOY_CURRENT and fact.fact != flow_codes.RUN_FAILED else fact


def now_phase(phases, no_model, fact, all_aside=False, changes=None):
    """The phase to act on now: the first open one not counted as done, or the idea while no need is written, or the parts
    while every need is set aside (P980: there is no pick to write the parts list from). An idea that is ok (the brief holds a goal,
    P1142) gives way to the needs, and a stale one does not. None when no phase is open: a
    deploy that saw ready on the image now (P1043), or a flow of other readers, which a test gives."""
    now = next((phase for phase in phases if phase.phase not in no_model and is_open(phase, fact, changes)), None)
    if now and now.phase == flow_codes.REQUIREMENTS and now.status != COULD_NOT_RUN and all_aside:  # a broken file is not hidden
        return next((phase for phase in phases if phase.phase == flow_codes.PARTS), now)
    if now and now.phase == flow_codes.NEEDS and now.status == flow_codes.NOT_STARTED and phases[0].status != OK:
        return phases[0]
    return now


def count_steps(project):
    """The number of steps of the project's wiring sheet, or None when the build's files cannot give them."""
    try:
        return len(sheet.wiring_data(Path(project) / REQUIREMENTS_FILE).steps)
    except SHEET_UNREADABLE:
        return None


def is_sheet_current(project, by_name):
    """True when the wiring sheet is there and current: the breadboard phase has no status and breadboard.md is kept."""
    breadboard = by_name.get(flow_codes.BREADBOARD)
    return breadboard is not None and breadboard.status is None and (Path(project) / sheet.SHEET).is_file()


def who_and_sentence(now, open_needs, fact, written=True):
    """The NowSentence of the phase to act on now (P1133): a simulate with no sim/wokwi.toml by Claude (P1034), a simulate
    that opens a scenario run while no scenario is `written` (P1034), a simulate with no status by its ImageFact `fact`
    (flow_codes.IMAGE_NOW), else the phase's own `by` and its sentence by (phase, status) in flow_codes.NOW_SENTENCES,
    else the problems or could-not-run line. Its `chosen_by` is the (phase, value) the branch chose the sentence by."""
    if now.phase == flow_codes.SIMULATE and fact.fact == flow_codes.NO_SIM_FILES:
        return flow_codes.NowSentence([flow_codes.BY_CLAUDE], flow_codes.SIM_FILES_NOW, (flow_codes.SIMULATE, flow_codes.NO_SIM_FILES))
    if now.phase == flow_codes.SIMULATE and not written and (now.status == flow_codes.NOT_STARTED or fact.fact == flow_codes.IMAGE_UNTESTED):
        return flow_codes.NowSentence([flow_codes.BY_CLAUDE, flow_codes.BY_TERMINAL], flow_codes.SCENARIO_FIRST_NOW, (flow_codes.SIMULATE, flow_codes.NO_SCENARIO))
    if now.phase == flow_codes.SIMULATE and now.status is None:
        by, said = flow_codes.IMAGE_NOW[fact.fact]
        return flow_codes.NowSentence(by, said % fact.log if fact.fact == flow_codes.RUN_FAILED else said, (flow_codes.SIMULATE, fact.fact))
    if (now.phase, now.status) == (flow_codes.FIRMWARE, flow_codes.STALE):
        return flow_codes.NowSentence([flow_codes.BY_CLAUDE], checks_reading.PIN_NAMES_NOW, (flow_codes.FIRMWARE, flow_codes.STALE))
    said = flow_codes.NOW_SENTENCES.get((now.phase, now.status))
    if said == flow_codes.PARTS_NOW:
        return flow_codes.NowSentence([now.by], said % (flow_codes.ONE_NEED_HAS if len(open_needs) == 1 else flow_codes.MANY_NEEDS_HAVE % len(open_needs), ", ".join(open_needs)),
                                      (now.phase, now.status))
    if said:
        return flow_codes.NowSentence([now.by], said, (now.phase, now.status))
    if now.status == PROBLEMS:
        return flow_codes.NowSentence([now.by], flow_codes.PROBLEMS_NOW % now.phase, (now.phase, PROBLEMS))
    return flow_codes.NowSentence([now.by], flow_codes.COULD_NOT_RUN_NOW % now.phase, (now.phase, COULD_NOT_RUN))


def chat_offer_of(sentence):
    """The key of the chat offer whose job the NowSentence `sentence` asks Claude for (P1122, P1133): the one lookup of its
    `chosen_by` in `flow_codes.CHAT_NOW`, or None."""
    return flow_codes.CHAT_NOW.get(sentence.chosen_by)


def with_rewire_now(sentence, now, changes):
    """The NowSentence of an open rewire (P1270, `rewire_of`) in place of `sentence`, on a breadboard now with `changes`, the
    count of the changes the sheet lists: the person and Claude, the sheet's own count, chosen by (breadboard, REWIRE), a
    pair that has no chat offer. Else `sentence`."""
    if not (now and now.phase == flow_codes.BREADBOARD and changes is not None):
        return sentence
    return flow_codes.NowSentence([flow_codes.BY_YOU, flow_codes.BY_CLAUDE], wired_board.rewire_sentence(changes),
                                  (flow_codes.BREADBOARD, wired_board.REWIRE))


def rewire_of(project, by_name, board, check):
    """The count of the changes breadboard.md lists while the rewire is open (P1270), else None: the firmware is written, the
    sheet is current, it lists changes and no follow-up came after the sheet that last changed the list (`wired_board.rewire_count`, from the run's WiredBoard
    `board` and the check-firmware CheckRecord `check`)."""
    firmware = by_name.get(flow_codes.FIRMWARE)
    if firmware is None or firmware.status == flow_codes.NOT_STARTED or not is_sheet_current(project, by_name):
        return None
    return wired_board.rewire_count(project, board, check)


def with_deploy_now(sentence, now, deploy):
    """The NowSentence of an open deploy after a deploy (P1043, P1122, `deploy_reading.deploy_now`) in place of `sentence`,
    from `deploy`, the DeployState that `guide_of` read once for the run (P1106). Else `sentence` as it is."""
    if not (now and now.phase == flow_codes.DEPLOY):
        return sentence
    told = deploy_reading.deploy_now(deploy)
    return told or sentence


def requirements_now(by, written):
    """The NowSentence of a stale parts list (P1140): `by` acts, the sentence of STALE_REQUIREMENTS by `written` (whether the
    file is as spark last wrote it), chosen by (REQUIREMENTS, STALE), a pair that has no chat offer."""
    return flow_codes.NowSentence(by, flow_codes.STALE_REQUIREMENTS[written][1], (flow_codes.REQUIREMENTS, flow_codes.STALE))


def with_requirements_now(project, sentence, now):
    """The NowSentence of a stale parts list by whether the file is as spark last wrote it (P1140, `requirements_now`,
    `flow_codes.STALE_REQUIREMENTS`, the table the phase line reads too) in place of `sentence`, the file read here. Else
    `sentence`."""
    if not (now and now.phase == flow_codes.REQUIREMENTS and now.status == flow_codes.STALE):
        return sentence
    written = readable(lambda: entry_origin.EntryOriginStore(project).is_as_written(read_requirements(project)), None)
    return requirements_now(sentence.by, written)


def no_open_phase(said, by_name):
    """The guide's sentence when nothing is open: NO_OPEN_PHASE_NOW when there is no now and the deploy is ok (P1043), else
    None, so a flow of other readers gets none."""
    deploy = by_name.get(flow_codes.DEPLOY)
    return flow_codes.NO_OPEN_PHASE_NOW if said is None and deploy is not None and deploy.status == OK else None


def job_offer(now):
    """The key of the offer that does the job of the phase to act on now: its one offer of a kind the page sends, or None
    when it holds none or more than one (P1030: one rule, so the CLI's `next` and the page's NOW button name one offer). A
    breadboard now names none: the build's offer is in the build phase, until a NOW sentence names its button (piece 6)."""
    own = [offer.key for offer in now.offers if flow_codes.is_sendable(offer.key)]
    return own[0] if len(own) == 1 else None


def now_sentence(now, open_needs, fact, count, written=True):
    """The first NowSentence of the phase to act on now: with `count`, the steps of a current wiring sheet beside firmware not
    started, two jobs, the person's and Claude's; else `who_and_sentence`. `written` is false while a simulate now has no
    scenario. `with_deploy_now` and `with_requirements_now` may put another in its place."""
    if count is not None:
        return flow_codes.NowSentence([flow_codes.BY_YOU, flow_codes.BY_CLAUDE], flow_codes.TWO_JOBS_NOW % count, (now.phase, now.status))
    return who_and_sentence(now, open_needs, fact, written)


def now_of(now, sentence, open_needs, count, changes=None):
    """`{phase, by, says, offer, chat_offer, needs, steps, changes}` of the phase to act on now, from its last NowSentence
    `sentence`. `steps` is `count` (two jobs) or None, and `changes` the count of an open rewire on a breadboard now or None. `chat_offer` is the key of the chat offer the sentence asks Claude for, or None:
    the one `chat_offer_of` of the last sentence (P1122, P1133)."""
    return {"phase": now.phase, "by": sentence.by, "says": sentence.says, "offer": job_offer(now), "chat_offer": chat_offer_of(sentence),
            "changes": changes if now.phase == flow_codes.BREADBOARD else None,
            "needs": open_needs if now.phase == flow_codes.PARTS else [], "steps": count}


def has_no_picks(by_name):
    """True when the needs phase has no status: no needs are written, so the requirements have no picks behind them (a
    requirements.json written by hand, or a last need dropped). An unreadable needs.json gives could-not-run, so false."""
    needs_phase = by_name.get(flow_codes.NEEDS)
    return needs_phase is not None and needs_phase.status is None


def place_of(index, name, at, no_model, breadboard_place):
    """Where the phase `name`, at `index` of the phases, stands beside the now phase at `at` (P1119): done before it, now,
    later after it. A simulate with no model is later wherever it stands, and the breadboard is now while
    `breadboard_place` is."""
    if name == flow_codes.SIMULATE and name in no_model:
        return flow_codes.LATER_PLACE
    if name == flow_codes.BREADBOARD and breadboard_place == flow_codes.NOW_PLACE:
        return flow_codes.NOW_PLACE
    return flow_codes.DONE_PLACE if index < at else flow_codes.NOW_PLACE if index == at else flow_codes.LATER_PLACE


def note_of(phase, place, no_model, breadboard_place, no_picks):
    """The one note of `phase` at `place` (P1119, `flow_codes.NO_PICKS_NOTE` and its kin), or None. Before now, with
    `no_picks` the needs and the parts are not done and the requirements have no picks behind them (P980), and the breadboard
    is unseen while `breadboard_place` is done (a current sheet) or has no sheet. A phase counted as done for no model says
    so, and a later phase whose status is ok may change. Before now an idea with no goal is not done (P1965). The firmware's own note is `with_start_not_seen`'s (P1106)."""
    name, done = phase.phase, place == flow_codes.DONE_PLACE
    if done and no_picks and name in (flow_codes.NEEDS, flow_codes.PARTS):
        return flow_codes.NOT_DONE_NOTE
    if done and name == flow_codes.IDEA and flow_codes.NO_GOAL_MESSAGE in phase.says:  # not a brief that cannot be read
        return flow_codes.NOT_DONE_NOTE
    if done and no_picks and name == flow_codes.REQUIREMENTS:
        return flow_codes.NO_PICKS_NOTE
    if name in no_model:
        return flow_codes.NO_MODEL_NOTE
    if done and name == flow_codes.BREADBOARD:
        return flow_codes.UNSEEN_NOTE if breadboard_place == flow_codes.DONE_PLACE else flow_codes.NO_SHEET_NOTE
    return flow_codes.MAY_CHANGE_NOTE if place == flow_codes.LATER_PLACE and phase.status == OK else None


def stations_of(phases, at, no_model, breadboard_place, no_picks=False):
    """
    The station of each of the `phases` the guide is given, in their order (P1119): `{"phase", "place", "note"}`, with
    `place_of` and `note_of`; a not-done station is later, so no screen draws it as done (P1965). `at` is the index of the now phase, `len(phases)` with none. `no_model` holds the phases
    counted as done for no Wokwi model. `breadboard_place` is where the breadboard stands: NOW_PLACE beside the firmware
    (the two jobs), DONE_PLACE with a current sheet, else None. `no_picks`: no needs are written (`has_no_picks`). Pure: it reads
    no file.
    """
    stations = []
    for index, phase in enumerate(phases):
        place = place_of(index, phase.phase, at, no_model, breadboard_place)
        note = note_of(phase, place, no_model, breadboard_place, no_picks)
        stations.append({"phase": phase.phase, "place": flow_codes.LATER_PLACE if note == flow_codes.NOT_DONE_NOTE else place, "note": note})
    return stations


def with_start_not_seen(stations, unseen):
    """The `stations` with the firmware before now noted `flow_codes.START_NOT_SEEN_NOTE` when `unseen`
    (`deploy_reading.is_start_not_seen`: the deploy is partial and spark did not see the start), so DONE shows
    "firmware (written)" (P1106). Pure."""
    return [dict(station, note=flow_codes.START_NOT_SEEN_NOTE)
            if unseen and station["place"] == flow_codes.DONE_PLACE and station["phase"] == flow_codes.FIRMWARE else station
            for station in stations]


def with_after_stale(stations, phases):
    """The `stations` with each may-change station after a stale phase noted `flow_codes.AFTER_STALE_NOTE` (P1741): a step
    it was made from is out of date, so it is never shown as done. Pure. Limit: with no build record and a current sheet, no
    phase is stale, so the deploy stays may-change."""
    first = next((index for index, phase in enumerate(phases) if phase.status == flow_codes.STALE), len(phases))
    return [dict(station, note=flow_codes.AFTER_STALE_NOTE) if index > first and station["note"] == flow_codes.MAY_CHANGE_NOTE else station
            for index, station in enumerate(stations)]


def note_words(station):
    """The words of a station's note (P1119): its phase's own (`flow_codes.STATION_NOTES_BY_PHASE`), else the note's
    (`flow_codes.STATION_NOTES`). None for no note, or a note of LEFT_OUT_NOTES, which is in no list and on no line."""
    note = station["note"]
    if note is None or note in flow_codes.LEFT_OUT_NOTES:
        return None
    return flow_codes.STATION_NOTES_BY_PHASE.get((note, station["phase"])) or flow_codes.STATION_NOTES[note]


#: Value: what a page shows of a phase: its mark and its status word.
ShownPhase = namedtuple("ShownPhase", "mark word")
TICK = MARKS[OK][1]


def word_of(status):
    """The words a person reads for `status`: the flow's own word, `ok` for ok, "not checked by spark" for None, and the
    code itself for one the flow does not know."""
    if status is None:
        return flow_codes.NOT_CHECKED_WORD
    return (MARKS[status][0] or flow_codes.OK_WORD) if status in MARKS else str(status)


def shown_phase(phase):
    """The ShownPhase of one Phase dict. The guard: a phase whose status is not ok never shows the tick, it shows the
    could-not-run mark. It can only remove a tick."""
    mark = phase["mark"]
    if mark == TICK and phase["status"] != OK:
        mark = MARKS[COULD_NOT_RUN][1]
    return ShownPhase(mark, word_of(phase["status"]))


def unbuilt_steps():
    """The steps spark has not built (`flow_codes.UNBUILT_STEPS`), each `{key, name, said}`, which a screen draws greyed after the stations."""
    return [{"key": key, "name": name, "said": flow_codes.NOT_BUILT} for key, name, _moment in flow_codes.UNBUILT_STEPS]


def is_fresh_build(project):
    """True when show-layout can read the project's build: kept, not stale, not failed (`built_circuit.read_built`, the read both
    of its kinds make), so a station's step is pressed only where show-layout runs (P1770). Not `build_refusal(...) is None` (P2121; no
    requirements.json: False here, None from build_refusal)."""
    try:
        built_circuit.read_built(Path(project) / REQUIREMENTS_FILE)
    except SHEET_UNREADABLE:
        return False
    return True


def with_steps(stations, wiring, parts_step=None, firmware_step=None):
    """The `stations` with a `step` each (P1770): the breadboard's is the step dict `wiring` (show-layout on the breadboard), the Needs and the Parts stations' is
    the step dict `parts_step` (the needs screen, P1823; the Needs station's too, P1257, which the person looks for first), the Firmware station's is `firmware_step` (the free checks, P1831) and every other is None. With `wiring` None a breadboard with no note of its own says to build first; a note it has stays. Pure."""
    return [dict(station, step=wiring, note_says=station["note_says"] or (None if wiring else page_words.BUILD_FIRST_SAYS),
                 **({} if wiring or station["note_says"] else {"note_says_on_page": page_words.BUILD_FIRST_ON_PAGE}))
            if station["phase"] == flow_codes.BREADBOARD
            else dict(station, step={flow_codes.NEEDS: parts_step, flow_codes.PARTS: parts_step, flow_codes.FIRMWARE: firmware_step}.get(station["phase"])) for station in stations]


def layout_step_dict(project, surface=None):
    """The step dict of show-layout on `surface` of `project` (`next_steps.layout_step`, as `next` holds a step)."""
    return step_dicts([layout_step(project, surface)])[0]


def perfboard_station(project, fresh):
    """The Perfboard station (P1770): `{key, name, place, said, note_says, step}`, with `note_says_on_page` when it says how to add one. `fresh` is
    `is_fresh_build`'s answer. With a perfboard surface in the layout record, its step is show-layout on it, once the build is fresh, else it says
    to build first. With none, it says how to add one, and after a fresh build its step is add-surface (P1791: the page's add screen); with no
    fresh build the page says to build first, with no step. A record spark cannot read gives the step on the `perfboard` surface: show-layout's own
    refusal then tells the person what is wrong with the record, and the station never says to add what may be held."""
    key, name = page_words.PERFBOARD_STATION
    try:
        held = next((surface for surface, edits in read_layout_edits(project).surfaces.items() if edits.kind == key), None)
    except LayoutRecordError:
        held = key
    station = {"key": key, "name": name, "place": flow_codes.LATER_PLACE, "said": page_words.PERFBOARD_HELD_SAID if held else page_words.PERFBOARD_NONE_SAID,
               "note_says": None, "step": layout_step_dict(project, held) if held and fresh else None}
    if not held:  # P1791: after a fresh build the step adds one, else the page says to build first (the chat note stays)
        return dict(station, step=step_dicts([add_surface_step(project)])[0] if fresh else None, note_says=page_words.NO_PERFBOARD_SAYS,
                    note_says_on_page=page_words.NO_PERFBOARD_SAYS_ON_PAGE if fresh else page_words.BUILD_FIRST_ON_PAGE)
    return station if fresh else dict(station, note_says=page_words.BUILD_FIRST_SAYS, note_says_on_page=page_words.BUILD_FIRST_ON_PAGE)


def station_steps(project, stations, listed):
    """The `stations` with their steps (`with_steps`, the Needs and Parts stations' being `needs_step`, P1823, P1257, the Parts station's only once `listed` holds a
    need, P1854, else it says why, and the Firmware station's `check_step` once the project has a firmware/ folder, P1831: a press with none writes no record) and the Perfboard
    station (`perfboard_station`), with the build read once (P1770)."""
    fresh, stations = is_fresh_build(project), with_to_get(project, stations)
    firmware_step = step_dicts([check_step(project, FREE_CHECK_WHY)])[0] if (Path(project) / FIRMWARE_FOLDER).is_dir() else None
    held = with_steps(stations, layout_step_dict(project) if fresh else None, step_dicts([needs_step(project)])[0], firmware_step)
    if not listed:  # P1854: no need, nothing to pick, and the station says why (P1823) unless it has a note of its own
        held = [dict(station, step=None, note_says=station["note_says"] or page_words.NO_NEEDS_PARTS_SAYS) if station["phase"] == flow_codes.PARTS else station
                for station in held]
    return held, perfboard_station(project, fresh)


def with_to_get(project, stations):
    """The `stations` with the Parts station's `note_says` naming each part to get after its own note (P1900, `to_get.LINE`),
    so the home and page.html say it; a needs file that cannot be read gives no line (its phase says why)."""
    plan = readable(lambda: needs.PickPlan(project), None)
    line = to_get.line(to_get.rows(plan)) if plan else ""
    return [dict(station, note_says=" ".join(filter(None, (station["note_says"], line)))) if line and station["phase"] == "parts" else station
            for station in stations]


def with_words(stations, by_name):
    """The `stations` with the words a screen draws (A5 of P1732), so no screen computes them: `name` (the phase's plain name,
    `flow_codes.PHASE_NAMES`), `shown_mark` (`shown_phase`, so the tick guard holds; "" for a phase the page holds not), `word` (its
    status word), `note_says` (`note_words`, None for none) and `said` (its place and word, for a screen reader). A not-done station shows the
    not-started mark, its word as `note_says`, which a screen draws under it, and an empty `said`, so a screen reader hears the word once (P1965). Pure."""
    said = []
    for station in stations:
        phase = by_name.get(station["phase"])
        after_stale = station["note"] == flow_codes.AFTER_STALE_NOTE  # its word is the stale one, though its phase's status stays ok (P1741)
        shown = shown_phase({"mark": MARKS[flow_codes.STALE][1] if after_stale else phase.mark, "status": flow_codes.STALE if after_stale else phase.status}) if phase else None
        spoken = [station["place"]] + ([shown.word] if shown else [])  # what a screen reader hears after the name
        note, heard = note_words(station), flow_codes.STATION_SAID % ", ".join(spoken)
        if station["note"] == flow_codes.NOT_DONE_NOTE:  # P1965: "later, not started" would read as a step to come
            shown = ShownPhase(MARKS[flow_codes.NOT_STARTED][1], word_of(flow_codes.NOT_STARTED))
            note, heard = shown.word, ""
        said.append(dict(station, name=flow_codes.PHASE_NAMES.get(station["phase"], station["phase"]), shown_mark=shown.mark if shown else "",
                         word=shown.word if shown else word_of(None), note_says=note, said=heard))
    return said


def named(station):
    """The name DONE and LATER show for a station: its phase, with its note's words in parentheses (NOTED_PHASE)."""
    words = note_words(station)
    return flow_codes.NOTED_PHASE % (station["phase"], words) if words else station["phase"]


def names_at(stations, place):
    """The names (`named`) of the `stations` at `place`, in order: `done` with DONE_PLACE and `later` with LATER_PLACE. A
    station with a note of LEFT_OUT_NOTES is in no list."""
    return [named(station) for station in stations if station["place"] == place and station["note"] not in flow_codes.LEFT_OUT_NOTES]


def with_wiring(project, now, by_name, count):
    """True when the job now holds the wiring (P1062, the review of #1619): the two jobs beside a current sheet (`count`),
    the deploy beside a current sheet, or an open rewire: the breadboard now with no status (P1270). The page opens its wiring
    fold by it. Spark never says the board is wired."""
    if now.phase == flow_codes.BREADBOARD and now.status is None:
        return True
    return count is not None or (now.phase == flow_codes.DEPLOY and is_sheet_current(project, by_name))


def stands_at_of(guide):
    """Where a project stands: the guide's now phase, the one rule (P1030). None when the guide has no now, which only a
    flow of other readers in a test gives."""
    return guide["now"]["phase"] if guide["now"] else None


def gate_a_of(fact, reached, no_model):
    """Gate A's one condition (P1220, D10): no failed run on the current image, and the row "Tested before the board". None
    before the On the board station is `reached`. Else `{shut_by, fact, says}`: `shut_by` is [RUN_FAILED] while a run failed
    on the image the ImageFact `fact` reads, [] when none did, and None when the runs cannot be read. `no_model` is True for
    a board Wokwi has no model of: its row says so unless a run failed. Gate A's other conditions are not built (P79 #16),
    so [] never means that gate A is open. Data only: no code refuses on it."""
    if not reached:
        return None
    if fact.fact == flow_codes.RUN_FAILED:
        return {"shut_by": [flow_codes.RUN_FAILED], "fact": fact.fact, "says": flow_codes.GATE_A_SAYS[fact.fact] % fact.log}
    code = flow_codes.NO_MODEL_NOTE if no_model and fact != UNREADABLE_FACT else fact.fact
    if code is None:
        return {"shut_by": None, "fact": None, "says": flow_codes.GATE_A_CANNOT_TELL}
    return {"shut_by": [], "fact": code, "says": flow_codes.GATE_A_SAYS[code]}


def image_fact_of(project, by_name, no_model):
    """The ImageFact (`image_fact`) of a simulate that has no status or is not started, else NO_IMAGE_FACT: `no_model` holds
    the phases counted as done for no Wokwi model."""
    simulate = by_name.get(flow_codes.SIMULATE)
    fact = image_fact(project, flow_codes.SIMULATE in no_model) if simulate and simulate.status in (None, flow_codes.NOT_STARTED) \
        else NO_IMAGE_FACT
    return fact


def count_beside_sheet(project, now, by_name, steps):
    """The steps of a current wiring sheet (`steps`) when the firmware is now and not started, else None: the two jobs."""
    beside_sheet = now and now.phase == flow_codes.FIRMWARE and now.status == flow_codes.NOT_STARTED and is_sheet_current(project, by_name)
    return steps(project) if beside_sheet else None


def guide_of(project, phases, steps=count_steps, deploy=None, board=None):
    """What the person does now, what is done, what comes later and what they set aside, from the Phases of `project`:
    `{"now": {phase, by, says, offer, chat_offer, needs, steps, changes, with_wiring, design_checks, design_checks_on_page, open_questions, open_questions_on_page}, "stations", "done", "later", "set_aside", "no_simulation", "simulation", "no_open_phase", "wired", "gate_a"}`. `now.open_questions` names the replies file's unanswered keys (P1118).
    `no_simulation` is the flag's sentence and `simulation` the line show and the page draw (`checks_reading.simulation_of`).
    `stations` places each phase beside the now (`stations_of`, P1119), and `done` and `later` are built from it. `steps` counts the wiring
    sheet's steps. The needs are read once more, by the parts phase's own rule (`counted`, `set_aside`). `deploy` is the
    run's DeployState (P1043), None to read it here once for the now, the firmware's note (P1106) and `wired`. `board` is the run's WiredBoard (P1044), None to read it here:
    `wired` is `{sheet_at, deploy_at}`, the witnesses of a board that can be wired, or None when spark saw none. The open rewire reads `board` too
    (`rewire_of`): `changes` is the count of the changes the sheet lists, on a breadboard now, and `with_wiring` is true for it (P1270).
    `gate_a` is `gate_a_of`'s row (P1220), None before the deploy has a board log or is now.
    """
    by_name, listed = {phase.phase: phase for phase in phases}, readable(lambda: needs.read(project), [])
    deploy = deploy if deploy is not None else deploy_reading.read_deploy(project)
    no_model = no_model_phases(project, by_name)
    fact = image_fact_of(project, by_name, no_model)
    all_aside, check = bool(listed) and not counted(listed), checks_reading.read_firmware_check(project)  # the guide's one read
    board = board if board is not None else wired_board.read_wired(project, deploy)
    changes = rewire_of(project, by_name, board, check)
    now = now_phase(phases, no_model, closed_by_deploy(fact, deploy), all_aside, changes)
    deployed = by_name.get(flow_codes.DEPLOY)
    reached = bool(deployed) and (deployed.status != flow_codes.NOT_STARTED or bool(now and now.phase == flow_codes.DEPLOY))  # the On the board station
    at = phases.index(now) if now else len(phases)
    open_needs = [need["id"] for need in counted(listed) if not need.get("pick")]
    count = count_beside_sheet(project, now, by_name, steps)
    two_jobs = count is not None  # no count: no two jobs, so the breadboard stays in done
    written = not (now and now.phase == flow_codes.SIMULATE) or bool(scenario_names(project))
    sentence = with_requirements_now(project, with_rewire_now(with_deploy_now(now_sentence(now, open_needs, fact, count, written), now, deploy), now, changes), now) \
        if now else None
    said = with_design_page(project, now, dict(now_of(now, sentence, open_needs, count, changes), with_wiring=with_wiring(project, now, by_name, count), design_checks=design_checks_of(project, now), **unanswered_questions_of(project)), fact, check) if now else None
    # beside the firmware, the wiring is part of now
    breadboard_place = flow_codes.NOW_PLACE if two_jobs else flow_codes.DONE_PLACE if is_sheet_current(project, by_name) else None
    stations = with_start_not_seen(with_after_stale(stations_of(phases, at, no_model, breadboard_place, has_no_picks(by_name)), phases), deploy_reading.is_start_not_seen(deploy))
    stations, perfboard = station_steps(project, with_words(stations, by_name), listed)
    no_sim, firmware = flow_codes.BUILD in no_model, by_name.get(flow_codes.FIRMWARE)  # one no-model rule for both keys
    return {"now": said, "stations": stations, "unbuilt": unbuilt_steps(), "perfboard": perfboard, "done": names_at(stations, flow_codes.DONE_PLACE),
            "later": names_at(stations, flow_codes.LATER_PLACE), "set_aside": [need["id"] for need in set_aside(listed)],
            "no_simulation": flow_codes.NO_SIMULATION_NOW if no_sim else None,
            "simulation": checks_reading.simulation_of(project, firmware is not None and firmware.status != flow_codes.NOT_STARTED, no_sim, check),
            "no_open_phase": no_open_phase(said, by_name), "wired": wired_board.wired_data(board),
            "gate_a": gate_a_of(fact, reached, flow_codes.SIMULATE in no_model), **no_open_phase_page(no_open_phase(said, by_name))}
# --- end MVP ---
