"""What the web page may run: a RunPolicy for one project folder. A read runs free, anything else needs the person's yes
(`yes_to`), a run that changes something here also needs the project's write lock (or its own job's, `Operation.own_lock`), and no argument leads outside the project. No SDK here."""

from pathlib import Path

from platform_base.core import codes, outcomes
from platform_base.core.catalogue_runner import NEEDS_YES_MESSAGE, RunPolicy
from platform_base.core.operation import BOARD, DELETES, READS, WRITES
from platform_base.core.project_lock import ProjectWriteLock, write_running
from platform_base.core.result import Finding

#: A path that is relative or outside the project, given by the call or by an argument's default.
OUTSIDE_MESSAGE = "%s: a path leads outside the project: %s"
#: The effects of a run that changes something here. Only such a run takes the write lock, so a question to another app or to a service blocks no write.
CHANGES = frozenset({WRITES, DELETES, BOARD})
#: The call key of the person's yes: its value is the name of the tool that the person said yes to.
YES_TO_KEY = "yes_to"


class WebRunPolicy(RunPolicy):
    """Strategy: the page's rules on `project`. `fills` names the arguments that hold the project (`project`, or an
    app's own such as `product`): the server fills them and lists none. `read_effects` are the effects that a run may
    have and still be a read; an app whose reads run another program adds RUNS, or overrides `is_read`. `record(line)` is told of each
    call through `Tools`, a refused one too: its `op`, `status`, the `codes` of its findings and how its yes `came` ("card", "question",
    "page" or None), and no value of the call. `on_call()` runs as each call through `Tools` starts, each minute while it runs, and as it ends, for a server that says when it was last used."""

    on_call = None

    def __init__(self, project, fills=("project",), read_effects=(READS,), privacy_for=None, record=None):
        super().__init__(privacy_for=privacy_for)
        self.record = record
        self.project = Path(project).resolve()
        if not self.project.is_dir() or Path.home().resolve().is_relative_to(self.project):
            raise ValueError("%s is no one project's folder: it must be a folder, and neither the home folder nor above it" % self.project)
        self.fills, self.read_effects = tuple(fills), frozenset(read_effects)
        self.slot = ProjectWriteLock(self.project)

    def is_read(self, operation, effects):
        return set(effects) <= self.read_effects

    def hidden(self, operation):
        return {argument.dest for argument in operation.arguments if argument.dest in self.fills}

    def values_for(self, operation, given):
        """`given` with the project in each empty argument of `fills`."""
        filled = dict(given)
        for dest in self.hidden(operation):
            if filled.get(dest) in (None, ""):
                filled[dest] = str(self.project)
        return filled

    def why_not(self, operation, given, effects, yes):
        outside = {dest for dest in self.hidden(operation) if given.get(dest) != str(self.project)}
        # a path that the call leaves out runs with its default, so the default is held to the same rule
        used = {argument.dest: argument.default for argument in operation.arguments if argument.default is not None}
        used.update({dest: value for dest, value in given.items() if value is not None})
        for dest, _, value in operation.paths_of(used):
            path = Path(value)
            if not path.is_absolute() or not path.resolve().is_relative_to(self.project):
                outside.add(dest)
        if outside:
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.NOT_SERVED_PATH,
                              OUTSIDE_MESSAGE % (operation.name, ", ".join(sorted(outside))))
        if self.is_read(operation, effects):
            return None
        if yes is not True:
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.NEEDS_YES, NEEDS_YES_MESSAGE % operation.name)
        if CHANGES & set(effects) and not self.slot.take(operation.own_lock(effects)):
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.WRITE_RUNNING, str(write_running(operation.name)))
        return None
