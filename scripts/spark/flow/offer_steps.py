"""
The step of each flow offer (P1030, #1510): the core's NextStep that runs it, so the CLI's `next`, the page's request and
later an MCP tool name the same step. A NextStep holds plain values only, so an event can carry it later (P793). Each op
is written here as text: importing build_board makes a cycle (build_board imports page_file, which imports
flow_reading, which imports phase_readers). tests/test_flow.py pins each op, argv and effects against its Operation.
"""

from platform_base.core.operation import READS, WRITES
from platform_base.core.result import NextStep
from spark.flow import flow_codes
from spark.layout import layout_codes
from spark.records import store
from spark.records.next_steps import whole

# --- MVP ---
def picks_step(project, pairs, why):
    """The step of a pick of each `NEED=ID` in `pairs`, the one shape of a pick's step (P1141): the offer's pick and the
    parts phase's own step build through it. A pick is the person's choice, so the step needs the person."""
    return NextStep("pick", ["--pick", str(whole(project))] + list(pairs), why, (READS, WRITES), False, True, store.read_given_env())


def pick_step(project, need, pick_id, name):
    """The step of the offer to pick `pick_id` (the part `name`) for `need`: `why` names the part and the need."""
    return picks_step(project, ["%s=%s" % (need, pick_id)], flow_codes.PICK_WHY % (name, need))


def joined_picks(steps):
    """The one step of the pick steps `steps` together (P1067), their pairs in their order and their whys joined: the page's
    Send of several picks. It builds through `picks_step` and reads its argv layout: `--pick`, the project, the pairs."""
    pairs = [pair for step in steps for pair in step.argv[2:]]
    return picks_step(steps[0].argv[1], pairs, flow_codes.LABELS_JOIN.join(step.why for step in steps))


#: The why of the needs step the Needs and Parts stations hold (P1823, P1257): the --web page's needs screen.
NEEDS_STEP_WHY = "Show each need with the parts that fit it and the part picked. It only reads."


#: Why the free checks are a step the Firmware station holds (P1831) and the simulate's first step (P1738): they cost nothing and touch no board.
FREE_CHECK_WHY = "The free checks of the firmware first: the imports, the own tests and the pin names. They cost nothing and touch no board."


def needs_step(project):
    """The step of `needs` on `project` (P1823): the Needs and Parts stations', which opens the page's needs screen."""
    return NextStep("needs", ["--needs", str(whole(project))], NEEDS_STEP_WHY, (READS,), False, None, store.read_given_env())


def needs_instead(step):
    """`step`, a pick step dict whose `<part>` someone still fills in, as the needs step of its project (P1854): a page has no line to paste for it,
    and the needs screen is where the person picks. It keeps the project and the env that the pick holds."""
    return dict({key: value for key, value in step.items() if key != "needs_person"}, op="needs", argv=["--needs", step["argv"][1]],
                why=NEEDS_STEP_WHY, effects=[READS])


def add_surface_step(project):
    """The step of add-surface on `project` with no --record (P1791): the nearest perfboard record is taken, and its dry run shows which."""
    return NextStep("add-surface", ["--project", str(whole(project))], layout_codes.ADD_WHY, (READS, WRITES), False, None, store.read_given_env())


def requirements_step(project):
    """The step of the offer to write the parts list from the picks."""
    return NextStep("requirements", ["--requirements", str(whole(project))], flow_codes.REQUIREMENTS_LABEL, (READS, WRITES),
                    False, None, store.read_given_env())


def drop_step(project, need):
    """The step of the offer to drop `need` (parts.py --needs-drop). It is asked in the chat, never from the page."""
    return NextStep("needs-drop", ["--needs-drop", str(whole(project)), need], flow_codes.DROP_LABEL % need, (READS, WRITES),
                    False, None, store.read_given_env())
# --- end MVP ---
