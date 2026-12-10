"""
The step of the phase the guide names now when that phase holds no offer (P1034, piece 2 of P793): the simulate's
scenario run (or the build, while sim/wokwi.toml is missing), the deploy's look, the brief step of an idea out of date
after a need was dropped (P1027, slice 2), and a pick for each open need of a parts phase whose offers are not one
(P1141). `PHASE_STEPS` holds one step function per phase, so a phase's step changes in one entry. The firmware names
the free checks only while it is out of date (P1270), and the breadboard while a rewire is open: Claude writes
firmware/main.py in the chat. A simulate that no run tested names the free step first (`free_steps`, P1738: the checks, the image or the look with --no-simulation) and the paid scenario runs after it. Each step is next-only for `flow.py`: it shows no button for it, and
`flow.py run-request` never runs a scenario run or a look (the build is the build phase's own offer step). The scenario
run's step is the firmware's own (`firmware_scenario.paid_run_step`, op `run-scenario`, P1078). The image fact is
read once more here (`guide.image_fact`): `guide_of` keeps its own inside, and exposing it costs more than its value. A
NextStep holds plain values only, so an event can carry it later.
"""

from pathlib import Path

from spark.bench.board_envelope import look_step
from spark.bench.image_evidence import NO_SIMULATION_FLAG, evidence_for
from spark.build.project_init import init_step
from spark.checks.check_design import CheckDesign, design_step
from spark.core.operation import READS, RUNS
from spark.core.outcomes import RECORDED
from spark.core.result import NextStep
from spark.firmware.firmware_check import check_step
from spark.firmware.firmware_scenario import paid_run_step, scenario_names
from spark.firmware.image_builder import image_step
from spark.firmware.scenario_run import image_in_sim
from spark.flow import checks_reading, flow_codes
from spark.flow.guide import image_fact
from spark.flow.offer_steps import build_step, picks_step, whole
from spark.records import store

# --- MVP ---
#: Why the free checks are the step after a rewire or after the pin names changed (P1270).
REWIRE_WHY = ("breadboard.md lists changes under Changes since. Make them on the bench if you have not yet. Claude runs the free "
              "checks: the imports, the own tests and the pin names against firmware/pins.py.")
PIN_NAMES_WHY = ("The pin names changed. Claude runs the free checks: the imports, the own tests and the pin names against "
                 "firmware/pins.py.")
#: Why each free step is the simulate's first step (P1738): the free path to the look, with no simulation. None of them spends a minute or touches a board.
FREE_DESIGN_WHY = ("The design checks first: they compare the built circuit with the facts of the board, its parts and the project's rules. "
                   "They cost nothing and touch no board.")
FREE_CHECK_WHY = "The free checks of the firmware first: the imports, the own tests and the pin names. They cost nothing and touch no board."
FREE_IMAGE_WHY = "Make the flash image of firmware/ as it is now. It costs nothing and touches no board."
FREE_DRY_RUN_WHY = ("The deploy's dry run with no simulation: it reads, and it runs the compile check of firmware/ here. It checks the plan "
                    "before the board is plugged in, and flashes nothing.")
#: The scenario a step names while there is none (`firmware_scenario.scenario_names` finds the scenarios).
SCENARIO_PLACEHOLDER = "sim/scenarios/<name>.scenario.yaml"
#: The answers file the brief step names: Claude writes the must lines the person agreed to there, outside any repository.
ANSWERS_PLACEHOLDER = "<answers.json>"
#: The part a parts step names for each open need: Claude fills it with the id the person chose (P1141).
PART_PLACEHOLDER = "<part>"


def brief_step(project):
    """The brief step, `init_project.py --answers` (op `init-project`, `project_init.init_step`, P1419): it writes the must
    lines the person agreed to into the brief, as one commit when git holds it. The person's yes comes first, and then
    Claude runs it, so it needs no person."""
    return init_step(whole(project), ANSWERS_PLACEHOLDER, flow_codes.BRIEF_WHY, store.read_given_env())


def scenario_steps(project):
    """One scenario run per scenario of the project, by name, or one with SCENARIO_PLACEHOLDER while there is none
    (`paid_run_step`). The person runs it in their own terminal, and it spends Wokwi CI minutes, so it needs the person."""
    found = scenario_names(whole(project))
    why = flow_codes.SCENARIO_WHY if found else flow_codes.SCENARIO_FIRST_WHY
    return [paid_run_step(project, name, why) for name in found or [SCENARIO_PLACEHOLDER]]


def look_first_step(project, no_simulation):
    """The deploy's first step, the look (`board_envelope.look_step`), with --no-simulation when no simulation tested
    the image. The person wires the board and plugs it into USB first, so it needs the person."""
    return NextStep(**look_step(whole(project), None, evidence_for(whole(project), no_simulation, False), flow_codes.LOOK_WHY,
                                needs_person=True))


def free_steps(project, fact):
    """The design checks first while the project holds no current check-design record, at any status (P1790: after a problem the firmware's step is
    the first, and the record names the problem), then `firmware_free_steps`."""
    design = checks_reading.read_check(project, CheckDesign.name)
    return ([] if design.state == RECORDED and design.current else [design_step(project, FREE_DESIGN_WHY)]) + firmware_free_steps(project, fact)


def firmware_free_steps(project, fact):
    """The free steps on the way to the look, with no simulation (P1738): the free checks while no current record says ok, else the
    image while the sim/ folder holds none or `fact` says the firmware changed after it, else the look with --no-simulation, then the deploy's
    dry run with --no-simulation (it reads and runs the compile check). A dry run writes no record, so once the checks and the image stand
    the look comes first: the home would offer the same dry run again after it passed. [] when the image's place cannot be read."""
    if not checks_reading.is_current_ok(checks_reading.read_firmware_check(project)):
        return [check_step(project, FREE_CHECK_WHY)]
    try:
        image = image_in_sim(Path(project) / "sim")
    except (ValueError, OSError):  # a firmware line that cannot be read: the build or the simulate says so
        return []
    if not image.is_file() or fact == flow_codes.IMAGE_OLDER:
        return [image_step(project, image, FREE_IMAGE_WHY)]
    return [look_first_step(project, True),
            NextStep("deploy", ["--project", str(Path(project).absolute()), NO_SIMULATION_FLAG, "--dry-run"], FREE_DRY_RUN_WHY,
                     (READS, RUNS), False, None, store.read_given_env())]


def simulate_steps(project, phase, guide=None):
    """The simulate's steps: the build while sim/wokwi.toml is no file, else while no run tested the image or the firmware changed
    after it, the free step first (`free_steps`) and the scenario runs after it, else none (a failed run, problems, a phase that could not run)."""
    fact = image_fact(project).fact if phase.status in (flow_codes.NOT_STARTED, None) else None
    if fact == flow_codes.NO_SIM_FILES:
        return [build_step(project)]
    if phase.status == flow_codes.NOT_STARTED or (phase.status is None and fact != flow_codes.RUN_FAILED):
        return free_steps(project, fact) + scenario_steps(project)
    return []


def breadboard_steps(project, phase, guide):
    """The breadboard's step while a rewire is open (`guide.now.changes`, P1270): the free checks, else none."""
    return [check_step(project, REWIRE_WHY)] if guide["now"].get("changes") else []


def firmware_steps(project, phase, guide):
    """The firmware's step while it is out of date after a change of pin names (P1270): the free checks, else none."""
    return [check_step(project, PIN_NAMES_WHY)] if phase.status == flow_codes.STALE else []


def idea_steps(project, phase, guide):
    """The idea's step: the brief step while the idea is out of date (P1027), else none."""
    return [brief_step(project)] if phase.status == flow_codes.STALE else []


def parts_steps(project, phase, guide):
    """The parts phase's step (P1141): one pick with a PART_PLACEHOLDER for each open need (`guide.now.needs`: no pick,
    not set aside), while the phase is not started or partial, else none (a phase with problems, or one that could not
    run, says why in its own line)."""
    open_needs = guide["now"]["needs"] if phase.status in (flow_codes.NOT_STARTED, flow_codes.PARTIAL) else []
    return [picks_step(project, ["%s=%s" % (need, PART_PLACEHOLDER) for need in open_needs], flow_codes.PICK_OPEN_WHY)] if open_needs else []


def deploy_steps(project, phase, guide):
    """The deploy's step: the look, with --no-simulation when no simulation tested the image."""
    return [look_first_step(project, bool(guide["no_simulation"]))]


#: The step function of each phase that names one when it holds no offer, each `(project, phase, guide)`: a phase's
#: step changes in its one entry. The needs name none. The breadboard and the firmware name the free checks, each with its
#: reason, while a rewire is open or the firmware is out of date; the firmware is written in the chat.
PHASE_STEPS = {flow_codes.IDEA: idea_steps, flow_codes.PARTS: parts_steps, flow_codes.BREADBOARD: breadboard_steps,
               flow_codes.FIRMWARE: firmware_steps,
               flow_codes.SIMULATE: simulate_steps, flow_codes.DEPLOY: deploy_steps}


def steps_of(project, phases, guide):
    """The `next` of the guide's now phase when it holds no offer (P1034): its entry of `PHASE_STEPS`, or none."""
    now = next((phase for phase in phases if guide["now"] and phase.phase == guide["now"]["phase"]), None)
    return PHASE_STEPS[now.phase](project, now, guide) if now and now.phase in PHASE_STEPS else []
# --- end MVP ---
