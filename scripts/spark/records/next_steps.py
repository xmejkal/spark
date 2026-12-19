"""
The steps that the areas below the flow name (P2010, #2856): the core's NextStep of show-layout and of the build, and the
project paths they hold, so `layout`, `perfboard` and `breadboard` import nothing of `spark.flow` (a test holds the
direction). The flow's own offer steps are in `flow/offer_steps.py`, which takes these from here.
"""

from pathlib import Path

from spark.core.operation import READS, RUNS, WRITES
from spark.core.result import NextStep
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


#: The why of the show-layout step a station holds (P1770).
LAYOUT_STEP_WHY = "draw the board with its parts and wires: show-layout reads the layout record"


def layout_step(project, surface=None, why=LAYOUT_STEP_WHY, env=...):
    """The step of show-layout on `surface` of `project` (the breadboard with no `surface`). `env` is the step's env: the store this run was
    given (`store.read_given_env`) unless one is passed, None included."""
    env = store.read_given_env() if env is ... else env
    argv = ["--project", str(whole(project))] + (["--surface", surface] if surface else [])
    return NextStep("show-layout", argv, why, (READS,), False, None, env)


#: The why of the build step, and the label of the flow's build offer (`flow_codes.BUILD_LABEL`, a leaf that imports nothing of spark;
#: `test_flow` pins each by the literal).
BUILD_STEP_WHY = "Build the board"


def build_step(project):
    """The step of the offer to build the board from the project's requirements.json, kept in the project."""
    return NextStep("build-board", [str(kept_requirements(project)), "--keep", str(whole(project))], BUILD_STEP_WHY,
                    (READS, RUNS, WRITES), False, None, store.read_given_env())
# --- end MVP ---
