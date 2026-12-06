"""
The image a project would put on a board, and the run logs that tested it (P219, P239).

A library for deploy.py and board_look.py: `ProjectImage` finds the image sim/wokwi.toml names, reads the run logs in
sim/runs/ that name an image's sha256, and says why an image is not yet one to put on a board. It writes nothing.
"""

import functools
import hashlib

from spark.core import outcomes
from spark.core.text_guards import ValueMessageError, flat_line
from spark.records import folder_walk
from spark.firmware import firmware_codes, image_builder, scenario_steps, sim_project


#: The flag that deploys an image from firmware/ with no simulation.
NO_SIMULATION_FLAG = "--no-simulation"
#: P463: the way to an image when no simulation is run. %s of the first is the build command; %s of the second leads with
#: "build it with this line:", the line alone on its own line, then "then " when the image is not built yet, else with nothing (P1293).
BUILD_IMAGE_HINT = "build it with this line:\n  %s"
NO_SIMULATION_HINT = "or, with no simulation, the board is the test: %srun look.py " + NO_SIMULATION_FLAG


# --- MVP ---
class DeployError(ValueMessageError):
    """Error: why the image cannot go on the board yet, a template and its values, each value on one line (P1320). `reason`
    is the code that names the cause, firmware_codes' here and board_codes' in the bench, a required keyword, so no raise
    site goes without one (P433). A sentence of a masked code names the project absolute, so Privacy masks it."""

    def __init__(self, template, *values, reason):
        super().__init__(template, *values)
        self.reason = reason
# --- end MVP ---


class ProjectImage:
    """
    Value: the flash image of one project and the run logs about it. Its methods read the project's files and never
    write. `ProjectImage(project)` raises DeployError when sim/wokwi.toml or the image it names is missing; it reads no
    log. `sha256` is read once, so build a new ProjectImage to see a changed file. With `default_without_toml`, a project
    with no sim/wokwi.toml stands for sim/flash-with-firmware.bin (P1001): the build writes no wokwi.toml for a board
    that Wokwi has no part for, and a deploy with no simulation needs none.
    """

    def __init__(self, project, default_without_toml=False):
        toml = project / "sim" / "wokwi.toml"
        if toml.is_file():
            named = sim_project.firmware_in(toml)
            if named.state == outcomes.NOT_CHECKED:
                raise DeployError("sim/wokwi.toml %s%s", named.why, named.fix(), reason=firmware_codes.FIRMWARE_LINE_BAD)
            self.path = toml.parent / (named.name or sim_project.DEFAULT_IMAGE)
            outside = sim_project.why_outside_sim(toml.parent, self.path, absolute=True)  # P1320: masked as <project>
            if outside:
                raise DeployError("%s", outside, reason=firmware_codes.FIRMWARE_LINE_BAD)
        elif default_without_toml:
            self.path = toml.parent / sim_project.DEFAULT_IMAGE
        else:
            raise DeployError("no sim/wokwi.toml in %s: build with /spark:build --keep . first", project.absolute(),
                              reason=firmware_codes.NO_SIM_TOML)
        if not self.path.is_file():
            raise DeployError("no %s yet: run a scenario first (run_scenario.py), which writes the image and tests it, or, with no "
                              "simulation, the board is the test: build it with this line:\n  %s\nthen run look.py --no-simulation",
                              self.path, image_builder.build_command(project, self.path), reason=firmware_codes.NO_IMAGE)
        self.project = project
        #: run_scenario.py writes every log here, in whichever sub-folder of sim/ the image is
        self.runs = project / "sim" / "runs"

    @functools.cached_property
    def sha256(self):
        """The image file's sha256, as hex."""
        return hashlib.sha256(self.path.read_bytes()).hexdigest()

    def read_run_logs(self):
        """
        [(log, verdict, the tested image's sha256 or None)] for each log in the runs folder, by name. A path that is no
        file is skipped. DeployError when a log cannot be read.
        """
        records = []
        for log in sorted(self.runs.glob("*.log")):
            if not log.is_file():
                continue
            try:
                records.append((log,) + scenario_steps.run_record(log))
            except OSError as cannot:
                raise DeployError("cannot read %s: %s", log.absolute(), cannot, reason=firmware_codes.LOG_UNREADABLE)
        return records

    def why_untested(self):
        """
        None when a passed run in the runs folder names this image's sha256 and no run with another verdict does.
        Else why not. It blames an older spark only for a log that names no image, and with no log it says to run a
        scenario, not to run one again (P878).
        """
        logs = self.read_run_logs()
        named = [(log, verdict) for log, verdict, sha256 in logs if sha256 == self.sha256]
        failed = self.failed_runs(logs)
        if failed:
            return flat_line("%s did not pass on this image (verdict: %s): deploy.py flashes only an image that passed",
                             failed[0][0].name, failed[0][1])
        if not named:
            older = ", and a log from an older spark names no image" if any(sha256 is None for _, _, sha256 in logs) else ""
            return flat_line("no run in sim/runs/ tested %s as it is now%s: %s with run_scenario.py, %s", self.path.name, older,
                             "run its scenario again" if logs else "run a scenario", NO_SIMULATION_HINT % "")
        return None

    def failed_runs(self, logs=None):
        """[(log, verdict)] of each run on this image's sha256 that did not pass (P977: the flow's guide reads it), from
        `logs` (None: the runs folder's). DeployError when a log cannot be read."""
        named = [(log, verdict) for log, verdict, sha256 in (self.read_run_logs() if logs is None else logs) if sha256 == self.sha256]
        failed = [(log, verdict) for log, verdict in named if verdict != scenario_steps.PASSED]
        return failed

    # --- MVP ---
    def find_passed_logs(self):
        """Every log in the runs folder that passed on this image's sha256, in name order. DeployError when a log cannot be read."""
        return [log for log, verdict, sha256 in self.read_run_logs() if sha256 == self.sha256 and verdict == scenario_steps.PASSED]
    # --- end MVP ---

    def find_passed_log(self):
        """The first log in the runs folder that passed on this image's sha256, or None. Its file lines are what a board must hold."""
        return next(iter(self.find_passed_logs()), None)

    def find_newer_files(self):
        """The files under firmware/ changed after the image was made, as project paths. The board gets the image, not them."""
        made = self.path.stat().st_mtime
        return sorted(str(path.relative_to(self.project)) for path in folder_walk.files_under(self.project / "firmware")
                      if path.stat().st_mtime > made)

    def why_other_runs(self):
        """A sentence naming each log in the runs folder that does not name this image's sha256, or None when every log does."""
        logs = [(log.name, sha256) for log, _, sha256 in self.read_run_logs() if sha256 != self.sha256]
        if not logs:
            return None
        others = [name for name, sha256 in logs if sha256]
        older = [name for name, sha256 in logs if not sha256]
        said = []
        if others:
            said.append(flat_line("%s tested another image, not this one", ", ".join(others)))
        if older:
            said.append(flat_line("%s %s no image (an older spark)", ", ".join(older), "names" if len(older) == 1 else "name"))
        again = "that scenario" if len(logs) == 1 else "those scenarios"
        return "%s: run %s again to test this one" % (", and ".join(said), again)
