"""
The free path to the look, with no simulation (P1738): the image step, else the look with --no-simulation and then the deploy's
dry run, and the steps of the two free checks (`design_step`, `check_step`, #2670). A library with no Operation: the flow's simulate takes
these steps (`phase_steps.firmware_free_steps`), and check-firmware names the next one after an ok check (P1854), the design check first
as the flow does. It imports nothing of spark.flow, which imports check-firmware.
"""

from pathlib import Path

from spark.bench.board_envelope import look_step
from spark.bench.image_evidence import NO_SIMULATION_FLAG, evidence_for
from platform_base.core.operation import READS, RUNS, WRITES
from platform_base.core.outcomes import RECORDED
from platform_base.core.result import NextStep
from spark.firmware import firmware_codes
from spark.firmware.image_builder import image_step
from spark.firmware.project_image import DeployError, ProjectImage
from spark.firmware.project_secrets import is_secret_path
from spark.firmware.scenario_run import image_in_sim
from spark.records import store
from spark.records.check_record import CheckRecordStore

# --- MVP ---
#: The ops of the two free checks, by name: `CheckDesign` and `CheckFirmware` take theirs from here, so no library imports an Operation for it.
DESIGN_CHECK, FIRMWARE_CHECK = "check-design", "check-firmware"
FREE_DESIGN_WHY = ("The design checks first: they compare the built circuit with the facts of the board, its parts and the project's rules. "
                   "They cost nothing and touch no board.")
FREE_IMAGE_WHY = "Make the flash image of firmware/ as it is now. It costs nothing and touches no board."
FREE_DRY_RUN_WHY = ("The deploy's dry run with no simulation: it reads, and it runs the compile check of firmware/ here. It checks the plan "
                    "before the board is plugged in, and flashes nothing.")
#: Why the look is the deploy's step (P1034): the person wires and plugs the board in first.
LOOK_WHY = ("Wire the breadboard and plug the board into USB first. The look reads the board, and the board restarts while "
            "it is read.")


def design_step(project, why):
    """The step that runs the design checks on the whole project (P1790): op check-design, the project made absolute, reads and writes the check
    record. Claude runs it, so it needs no person and no yes. `why` is the flow's reason."""
    return NextStep(DESIGN_CHECK, ["--project", str(Path(project).absolute())], why, (READS, WRITES), False, False)


def check_step(project, why):
    """The step that runs the free checks on the whole project (P1270): op check-firmware, the project made absolute, reads,
    runs and writes the check record. Claude runs it, so it needs no person and no yes. `why` is the flow's reason."""
    return NextStep(FIRMWARE_CHECK, ["--project", str(Path(project).absolute())], why, (READS, RUNS, WRITES), False, False)


def look_first_step(project, no_simulation):
    """The deploy's first step, the look (`board_envelope.look_step`), with --no-simulation when no simulation tested
    the image. The person wires the board and plugs it into USB first, so it needs the person."""
    whole = Path(project).absolute()
    return NextStep(**look_step(whole, None, evidence_for(whole, no_simulation, False), LOOK_WHY, needs_person=True))


def steps_after_checks(project, older):
    """The free steps once the checks of the firmware stand: the image while sim/ holds none or `older` says the firmware changed
    after it, else the look with --no-simulation, then the deploy's dry run with --no-simulation (it reads and runs the compile
    check). A dry run writes no record, so once the checks and the image stand the look comes first: the home would offer the same
    dry run again after it passed. [] when the image's place cannot be read."""
    try:
        image = image_in_sim(Path(project) / "sim")
    except (ValueError, OSError):  # a firmware line that cannot be read: the build or the simulate says so
        return []
    if not image.is_file() or older:
        return [image_step(project, image, FREE_IMAGE_WHY)]
    return [look_first_step(project, True),
            NextStep("deploy", ["--project", str(Path(project).absolute()), NO_SIMULATION_FLAG, "--dry-run"], FREE_DRY_RUN_WHY,
                     (READS, RUNS), False, None, store.read_given_env())]


def step_after_check(project):
    """The one step after an ok check, as a list, in the order the flow reads the image (`guide.image_fact`): [] after a failed run on
    the image, the image while the firmware changed after it, [] after a passed run, else the first of `steps_after_checks`. The design
    checks come before it while no current record of them stands. [] too with no sim/wokwi.toml, a bad firmware line, or a log or file
    that cannot be read."""
    try:
        image = ProjectImage(Path(project))
        if image.failed_runs():
            return []
        older = bool(image.find_newer_files())
        if not older and image.find_passed_logs():
            return []
    except DeployError as missing:
        if missing.reason != firmware_codes.NO_IMAGE:
            return []
        older = False  # no image yet: the step makes it
    except OSError:
        return []
    # shortcut: the deploy record is not read, so a board already seen ready on this image is still offered the look; the look
    # asks first and changes nothing. Read it here if that offer confuses a person.
    steps = steps_after_checks(project, older)[:1]
    design = CheckRecordStore(project, DESIGN_CHECK, leave_out=is_secret_path).read()
    if steps and not (design.state == RECORDED and design.current):
        return [design_step(project, FREE_DESIGN_WHY)]
    return steps
# --- end MVP ---
