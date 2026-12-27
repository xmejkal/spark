"""
The NOW sentence in the words of the `--web` page (P1733, #2467). The guide's sentences name a chat and a terminal, and the page has
buttons and neither. `NOW_ON_PAGE` holds the page's sentence for each, keyed by the chat sentence's own template (its `%s` and `%d`
stay, in the same order), and `page_says` finds the row of a sentence that was filled in. `flow_reading.with_command` puts the result in the
now as `says_on_page`; a host that is a page puts it in the place of `says` (`core/host_words`). The page holds no sentence of its own.
The flow area keeps three tables of the NOW sentence's words, by who reads them: `flow_codes.NOW_BUTTON` (the published page's button),
`next_words.NOW_WITH_TELL` (NEXT over a tell, in Claude Code) and `NOW_ON_PAGE` (the `--web` page). `STEP_LABEL` is the label of a step's button there.

The rule for "Claude Code" on the page (P1758, P1827 follows it): the page names Claude Code only for a next act in Claude Code that no button on the
page does, and only in a sentence of its own, in one of three forms: "In Claude Code, Claude ...", "Tell your goal to Claude, in Claude Code, ..." or "Paste the line below in Claude Code." A sentence that
asks for a press (it says "button" or "Press ...") names no Claude, and a line that asks for nothing, a station's caption and the sentence over a button
that does the step name no op, no script and no slash command either. The tests in `test_flow.ThePageWordsTest` hold it sentence by sentence.
"""

import re

from platform_base.core.outcomes import PROBLEMS, RECORDED
from platform_base.core.zone_time import day_and_time
from spark.flow import checks_reading, flow_codes, wired_board
from spark.flow.flow_codes import STALE_DEPLOY_NOW as STALE

#: The page says "in Claude Code" only by the rule in the docstring, and "your own terminal" for the one that only a terminal does.
IN_CLAUDE_CODE = "In Claude Code, Claude"
#: What the page says of a stage that stopped, when it has no fix of its own (P1743): `build_board.stage_words` puts it on the row.
STOPPED_FIX_ON_PAGE = "%s reads you what stopped it and what to do." % IN_CLAUDE_CODE
LOOK_THEN_DEPLOY = "run the deploy line in your own terminal."
#: Every NOW sentence that the page words. The simulate's two name the free path (P1738): the button below, one step at a time.
#: The build and the parts list say what NOW_BUTTON says.
FREE_PATH_ON_PAGE = ("Test the design and the firmware for free first: use the button below, one step at a time (the design checks, the firmware checks, the image, the look). "
                     "A simulation runs only in your own terminal and uses Wokwi CI minutes.")
NOW_ON_PAGE = {
    **flow_codes.NOW_BUTTON,
    flow_codes.SIMULATE_NOW: FREE_PATH_ON_PAGE,
    flow_codes.SCENARIO_FIRST_NOW: "No scenario is written yet. " + FREE_PATH_ON_PAGE,
    flow_codes.IDEA_NOW: "Tell your goal to Claude, in Claude Code, in your own words.",
    flow_codes.IDEA_STALE_NOW: ("A need was dropped. %s names it and the must lines it served: tell Claude whether they still hold. "
                                "Claude can change them for you." % IN_CLAUDE_CODE),
    flow_codes.NEEDS_NOW: "Claude writes the needs from your goal, in Claude Code.",
    flow_codes.NEEDS_STALE_NOW: ("Your goal or must lines changed after the needs were written. %s goes through the needs and the must "
                                 "lines with you." % IN_CLAUDE_CODE),
    flow_codes.PARTS_NOW: "%s no part yet: %s. Pick a part for each here, or tell Claude in Claude Code to set one aside.",
    flow_codes.ALL_ASIDE_NOW: ("Every need is set aside, so no pick can make the parts list. In Claude Code, tell Claude which need to "
                               "bring back, then pick a part here."),
    flow_codes.BUILD_PARTIAL_NOW: "The build stopped. " + STOPPED_FIX_ON_PAGE,
    flow_codes.SHEET_NOW: "No wiring sheet yet. %s builds the board." % IN_CLAUDE_CODE,
    flow_codes.SHEET_STALE_NOW: "The wiring sheet is out of date. Build the board again. " + flow_codes.USE_BUTTON_SAYS,
    flow_codes.FIRMWARE_NOW: "Claude writes the firmware for this board, in Claude Code. " + flow_codes.THIN_MAIN_RULE,
    flow_codes.TWO_JOBS_NOW: (flow_codes.TWO_JOBS_START + " and get the firmware from Claude, in Claude Code. " + flow_codes.WIRING_UNSEEN_MESSAGE
                              + " " + flow_codes.THIN_MAIN_RULE),
    flow_codes.DEPLOY_NOW: "When the breadboard is wired, plug the board into USB. Look at the board first, then " + LOOK_THEN_DEPLOY,
    flow_codes.DEPLOY_NO_START_NOW: ("Spark could not confirm that the firmware started after the last deploy. Look at the board with "
                                     "spark. If the look asks for it, run the deploy again in your own terminal."),
    flow_codes.DEPLOY_LOST_NOW: ("Spark saw ready after the last deploy, then lost the board, and cannot tell from here whether the "
                                 "firmware still runs. If your gadget works, nothing is wrong. Else look at the board with spark."),
    flow_codes.DEPLOY_AWAY_NOW: "After the last deploy, %s. Look at the board with spark.",
    flow_codes.DEPLOY_UNKNOWN_NOW: ("The log does not say whether the firmware started after the last deploy. Look at the board "
                                    "with spark."),
    flow_codes.DEPLOY_PROBLEMS_NOW: "After the last deploy, %s. " + IN_CLAUDE_CODE + " goes through the board log with you.",
    flow_codes.DEPLOY_NOT_FINISHED_NOW: ("The last flash did not finish, so the board may be erased. The board log says what failed. "
                                         "Look at the board with spark, then run the deploy again in your own terminal."),
    STALE[flow_codes.FIRMWARE_NEWER][1]: (flow_codes.FIRMWARE_NEWER_MESSAGE + " " + IN_CLAUDE_CODE + " makes the image again. Then look at "
                                          "the board and " + LOOK_THEN_DEPLOY),
    STALE[flow_codes.DEPLOY_NO_IMAGE][1]: (flow_codes.NO_IMAGE_NOW_MESSAGE + " " + IN_CLAUDE_CODE + " makes the image. Then look at the "
                                           "board and " + LOOK_THEN_DEPLOY),
    STALE[flow_codes.IMAGE_DIFFERS][1]: flow_codes.OTHER_IMAGE_MESSAGE + " Look at the board, then " + LOOK_THEN_DEPLOY,
    flow_codes.RUN_FAILED_NOW: "A run failed on this image (%s). " + IN_CLAUDE_CODE + " goes through its log with you.",
    flow_codes.IMAGE_OLDER_NOW: "Your firmware changed after the image. Use the button below, one step at a time, until the image is made again.",
    flow_codes.SIM_FILES_NOW: ("No simulation files yet (sim/wokwi.toml). Build the board again with the button below. It takes seconds "
                               "and costs nothing."),
    checks_reading.PIN_NAMES_NOW: ("The pin names changed after the free checks last read them. Check the firmware again with the "
                                   "button below: it checks the firmware's pin names against the new pins.py, for free."),
    flow_codes.PROBLEMS_NOW: "The %s phase has problems. " + IN_CLAUDE_CODE + " goes through them with you.",
    flow_codes.COULD_NOT_RUN_NOW: "The %s phase could not run. " + IN_CLAUDE_CODE + " reads you why.",
    wired_board.REWIRE_NOW: ("breadboard.md lists %s under Changes since, for a breadboard wired from the earlier sheet. If you have not "
                             "made them yet, unplug the USB cable and make them. Then check the firmware with the button below: it "
                             "checks the firmware's pin names against pins.py. Spark cannot see your wiring."),
}
#: The free path's next step, by the op of the first step (P1758): the simulate's two sentences name it, with what passed before it. Each claim is a
#: fact that `phase_steps.firmware_free_steps` proves before it gives that op. The design checks have no row: a first step of Check the design keeps
#: FREE_PATH_ON_PAGE, which tells the whole path.
NEXT_FREE_STEP_ON_PAGE = {
    "check-firmware": ("Next, check the firmware with the button below: its imports, its own tests and its pin names. "
                       "It is free and touches no board."),
    "flash-image": "The free checks of the firmware passed. Next, make the image (the file you flash) with the button below. It is free and touches no board.",
    "look": ("The free checks passed and the image is made. Next, plug the board into USB and look at it with the button below. "
             "It reads the board and changes nothing on it."),
}
#: What the last look found, by the row of its current check record (P1758 PR 2), filled with its time (`day_and_time`).
LOOK_AFTER_ON_PAGE = {
    "no_board": "The last look, %s, found no board on USB. Plug the board in with a data cable, then look again with the button below.",
    "asleep": ("The last look, %s, found no board on USB. The firmware may have put it to sleep: look again with the button below, "
               "and it says what to try."),
    "not_passed": "The last look, %s, did not pass. Look again with the button below: it says why.",
    "passed": ("The last look, %s, read the board: it matches the project. Look again with the button below for the deploy line, "
               "then run it in your own terminal."),
}
FREE_PATH_NOWS = (flow_codes.SIMULATE_NOW, flow_codes.SCENARIO_FIRST_NOW)


def next_free_step_says(says, steps, project):
    """The page's sentence for the simulate's NOW `says` (one of FREE_PATH_NOWS) when the first of `steps` has a row in NEXT_FREE_STEP_ON_PAGE, else None.
    A current check-firmware record that found problems is no "next": the check ran, so the page keeps the whole path (R1)."""
    if steps and steps[0].op == "look" and says == flow_codes.DEPLOY_NOW:  # R1: only a current look is a fact there; else the deploy's own words
        return look_after_says(project, None)
    if says not in FREE_PATH_NOWS or not steps:
        return None
    if steps[0].op == "look":  # P1758 PR 2: the free path is done; what the last look found, or the look as the next press
        return look_after_says(project, NEXT_FREE_STEP_ON_PAGE["look"])
    if steps[0].op == "check-firmware":
        check = checks_reading.read_firmware_check(project)
        if check.state == RECORDED and check.current and check.status == PROBLEMS:
            return None
    return NEXT_FREE_STEP_ON_PAGE.get(steps[0].op)


def look_after_says(project, otherwise):
    """What the last look found (LOOK_AFTER_ON_PAGE) when its check record is current, else `otherwise`. An older or an unread record
    says nothing of the board."""
    check = checks_reading.read_look(project)
    if check.state != RECORDED or not check.current:
        return otherwise
    return LOOK_AFTER_ON_PAGE[checks_reading.look_row(check)] % day_and_time(check.at)


#: `flow_codes.NO_OPEN_PHASE_NOW` in the page's words: the guide's line when no phase is open (not a NOW sentence, so not in the table).
NO_OPEN_PHASE_ON_PAGE = "Nothing is waiting on you. The board started the firmware you last put on the board."
#: The sentence that asks for the design checks on the simulate's NOW (P1790): the home's first button runs them.
DESIGN_PRESS_ON_PAGE = "Press Check the design below. It is free."
#: The same after the design checks found problems (P1795, the board's words): (one problem, several), by the count.
DESIGN_FIX_PRESS_ON_PAGE = ("Press Check the design to read it, fix it, and run the checks again.",
                            "Press Check the design to read them, fix them, and run the checks again.")
#: The same after a design check could not look (P1827): the press sentence, then the chat's ask of it (`checks_reading.DESIGN_BLIND_ASK_NOW`), which holds "In Claude Code, Claude"
#: in a sentence of its own, as P1758's rule asks. Built from the ask, so the two never differ.
DESIGN_BLIND_PRESS_ON_PAGE = tuple("Press Check the design to read why. " + ask for ask in checks_reading.DESIGN_BLIND_ASK_NOW)
#: The page's line of a question that spark asked and that the replies file may still hold (P1118), by the count: no key, no path, and Claude Code in a
#: sentence of its own (the rule above). The file's unread line says it cannot read it, with no path.
OPEN_QUESTIONS_ON_PAGE = ("A question that spark asked may still wait on your reply. %s runs the step that asked it again and answers it with you." % IN_CLAUDE_CODE,
                          "Questions that spark asked may still wait on your reply. %s runs the steps that asked them again and answers them with you." % IN_CLAUDE_CODE)
OPEN_QUESTIONS_UNREAD_ON_PAGE = "spark cannot read its file of open questions. %s reads you why." % IN_CLAUDE_CODE
#: The label of the button of a step, by its op, for each op that the page draws as a button (P1733): the step's own `why` is a sentence for
#: Claude and is too long for a button. An op with no row keeps its `why`. The server adds the row as the step's `label`, which a station's button draws as its last line (P1831).
STEP_LABEL = {"needs": "Show the needs", "show-layout": "Show the layout", "add-surface": "Add a perfboard", "build-board": flow_codes.BUILD_LABEL, "requirements": flow_codes.REQUIREMENTS_LABEL,
              "check-firmware": "Check the firmware", "check-design": "Check the design", "flash-image": "Make the image", "look": flow_codes.LOOK_AT_BOARD_LABEL,
              "deploy": "Dry run, no simulation"}
#: The values a step's op must hold for its STEP_LABEL row to be its label (P1738): deploy's label names the dry run with no simulation, no other deploy step.
LABEL_NEEDS = {"deploy": ("dry_run", "no_simulation")}


def label_of(op, values):
    """The button label of a step of `op` with the server's `values`, or None: STEP_LABEL's row, once every value LABEL_NEEDS names is true."""
    if op not in STEP_LABEL or not all(values.get(name) is True for name in LABEL_NEEDS.get(op, ())):
        return None
    return STEP_LABEL[op]


#: The row of a sentence that was filled in: each template as a pattern, "%s" and "%d" the groups that the page words take over in order.
_PATTERNS = [(re.compile(re.escape(chat).replace("%s", "(.*)").replace("%d", "(\\d+)") + r"\Z", re.S), page.replace("%d", "%s")) for chat, page in NOW_ON_PAGE.items()]


def page_says(says):
    """The page's sentence for the guide's NOW sentence `says` (filled in or not), or None when the page words none: the simulate's two."""
    for pattern, page in _PATTERNS:
        found = pattern.match(says)
        if found:
            return page % found.groups() if found.groups() else page
    return None

#: What the Wiring and Perfboard stations say before a fresh, good build (P1770), and the same on the page (P1758): no script name.
BUILD_FIRST_SAYS = "Build the board first: show-layout draws a fresh build."
BUILD_FIRST_ON_PAGE = "Build the board first."
#: Why the Parts station has no press before a need is written (P1854, P1823): one sentence for the chat and the page.
NO_NEEDS_PARTS_SAYS = "No need is written yet, so there is no part to pick."
#: The Perfboard station (P1770): its key and name (the key is the perfboard kind's own name, which guide.py may not import:
#: tests/test_flow.py pins the two), what it says by its name, and what it tells a person who has no perfboard in the layout record.
PERFBOARD_STATION = ("perfboard", "Perfboard")
PERFBOARD_LABEL = "PERFBOARD"  # the label of its line in `flow.py show`
PERFBOARD_HELD_SAID = ": in the layout record"
PERFBOARD_NONE_SAID = ": none yet"
NO_PERFBOARD_SAYS = ("No perfboard yet: layout.py add --project PROJECT --record ID adds one (ID: a perfboard's part record, such as "
                     "dfrobot-fit0193), then layout.py show --surface perfboard draws it.")
NO_PERFBOARD_SAYS_ON_PAGE = "No perfboard yet."
