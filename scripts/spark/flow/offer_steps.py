"""
The step of each flow offer (P1030, #1510): the core's NextStep that runs it, so the CLI's `next`, the page's request and
later an MCP tool name the same step. A NextStep holds plain values only, so an event can carry it later (P793). Each op
is written here as text: importing build_board makes a cycle (build_board imports write_flow_page, which imports
show_flow, which imports phase_readers). tests/test_flow.py pins each op, argv and effects against its Operation.
"""

from pathlib import Path

from spark.core.operation import READS, RUNS, WRITES
from spark.core.result import NextStep
from spark.flow import flow_codes
from spark.layout import layout_codes
from spark.records import store

# --- MVP ---
#: The project's requirements file, as every stage names it. phase_readers takes it from here.
REQUIREMENTS_FILE = "requirements.json"


def kept_requirements(keep):
    """The requirements file of the project that a build keeps into (`keep`), as a whole path: the flow's build step names it, and so
    does a frontend that serves that step only (P1534)."""
    return whole(keep) / REQUIREMENTS_FILE


def whole(project):
    """The project as a whole path: a project whose name starts with `-` never reads as a flag."""
    return Path(project).absolute()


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


#: The why of the show-layout step a station holds (P1770).
LAYOUT_STEP_WHY = "draw the board with its parts and wires: show-layout reads the layout record"


def layout_step(project, surface=None, why=LAYOUT_STEP_WHY, env=...):
    """The step of show-layout on `surface` of `project` (the breadboard with no `surface`). `env` is the step's env: the store this run was
    given (`store.read_given_env`) unless one is passed, None included."""
    env = store.read_given_env() if env is ... else env
    argv = ["--project", str(whole(project))] + (["--surface", surface] if surface else [])
    return NextStep("show-layout", argv, why, (READS,), False, None, env)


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


def build_step(project):
    """The step of the offer to build the board from the project's requirements.json, kept in the project."""
    return NextStep("build-board", [str(kept_requirements(project)), "--keep", str(whole(project))], flow_codes.BUILD_LABEL,
                    (READS, RUNS, WRITES), False, None, store.read_given_env())


def drop_step(project, need):
    """The step of the offer to drop `need` (parts.py --needs-drop). It is asked in the chat, never from the page."""
    return NextStep("needs-drop", ["--needs-drop", str(whole(project)), need], flow_codes.DROP_LABEL % need, (READS, WRITES),
                    False, None, store.read_given_env())
# --- end MVP ---
