"""
The outside an Operation reaches (P442, W3-3). `OutsideWorld` holds it as callables, so a test gives a Fake, a frontend
gives the real one, and no Operation imports subprocess or the tools list itself, or prints (P507: it reports an Event).
`clock` and `make_consent` came with deploy (P655), `replies` and `fetch` with research (P737); the other fields (`write`,
`environ`) enter with their first Operation.
"""

import os
import re
import subprocess
from collections import namedtuple

from platform_base.core import place
from platform_base.core.clock import SystemClock
from platform_base.core.codes import UNDECLARED_EFFECT
from platform_base.core.errors import SparkError
from platform_base.core.operation import ASKS, FETCHES, RUNS


# --- MVP ---
def refuse_replies(question):
    """The `replies` of an Operation whose effects hold no ASKS: a SparkError with code `undeclared_effect`, and nobody is asked."""
    raise SparkError("the operation declares no `%s` effect, so it cannot ask %r", ASKS, question.key, code=UNDECLARED_EFFECT)


def refuse_fetch(url):
    """The `fetch` of an Operation whose effects hold no FETCHES: a SparkError with code `undeclared_effect`, and nothing is fetched."""
    raise SparkError("the operation declares no `%s` effect, so it cannot fetch %r", FETCHES, url, code=UNDECLARED_EFFECT)


#: Value: `run` runs a program as `subprocess.run` does, and `find_tool` gives the `Tool` for a role or a tool's
#: name in the project the world was built for (`records.tool_finder.ToolFinder(project).find`), or raises `ToolError`, a
#: `ToolMissingError` when the tool is not installed (P725);
#: `report(event)` gives an `events.Event` to the Reporter the frontend picked (P507), and is not an effect: every Operation has it.
#: `clock` has `now`, `monotonic` and `sleep` (`clock.SystemClock`). `make_consent(line)` gives the ConsentStrategy that asks
#: the person for the yes, given the line that runs the Operation again in the person's own terminal; it needs ASKS (P657).
#: `replies(question)` is a `replies.ReplyStrategy`'s `reply`: the Reply to a Question, or None for "not now" (P737); it needs
#: ASKS too, and its default refuses, so the two callers that build the tuple positionally stand. `fetch(url)` gives the bytes
#: of one URL or raises the store's `StoreError`, as `records.store.fetch` does (the frontend gives that one); it needs FETCHES,
#: and its default refuses too. `add_diagnostics(lines)` is the core's (P840): `run_operation` fills it for each run and puts
#: its lines ahead of the result's `diagnostics`, a crash's too. It takes a line said before work that can still fail (an
#: Operation hands it to its Service, P938); a line built into the final result goes in the result's `diagnostics`.
#: Its default is None, so a direct `run()` has none.
#: Each is the real thing, a Fake or a refusing stub, as `build_outside_world` chose.
OutsideWorld = namedtuple("OutsideWorld", "run find_tool report clock make_consent replies fetch add_diagnostics",
                          defaults=(refuse_replies, refuse_fetch, None))


#: The names of the environment variables every program that spark starts gets, and no others (P1678 for a project's own
#: code, P1784 for every child). Each name is a whole name (`fullmatch`, case kept), and the `LC_` names are the seven
#: locale ones. A call adds the names its own tool needs (`pass_env`), and the person adds more with `PASS_ENV_SETTING`.
CHILD_VARIABLES = re.compile(
    r"PATH"  # finds the programs a child starts
    r"|HOME"  # the home folder that tools and a test's `~` look up
    r"|LANG|LC_(?:ALL|CTYPE|COLLATE|MESSAGES|MONETARY|NUMERIC|TIME)"  # the text encoding and locale of what the child prints
    r"|TMPDIR"  # where `tempfile` makes a child's folders
    r"|TZ"  # the zone a child's times are read in
    r"|PYTHONPATH"  # where a Python tool started as `python -m` finds its modules; an `-I` child ignores it
    # whether this machine is the owner's (`place.here`), and what says it is not: a child must not take a host for a Mac
    r"|" + "|".join((place.PLACE,) + place.HOST_MARKERS)
)
#: The setting that holds more variable names for every child, exact names separated by spaces: a person behind a proxy
#: lists `HTTPS_PROXY` there. Default: none. Layer: the person's environment only, never a project file.
PASS_ENV_SETTING = "SPARK_PASS_ENV"


def child_environment(environ, pass_env=()):
    """The variables of `environ` that a child gets: the names of CHILD_VARIABLES and the exact names in `pass_env`."""
    return {name: value for name, value in environ.items() if CHILD_VARIABLES.fullmatch(name) or name in pass_env}


class ProgramRunner:
    """Adapter: `run` runs a program on this machine, as `subprocess.run` does; the one place in the core that may (rule T1).
    `echo_fd` is the file descriptor a child's stdout goes to when the caller neither captures it nor gives `stdout` (E2:
    fd 2 under `--json`, so the flash tool's own output stays out of the envelope), or None: as it is. `environ` is the
    environment a child starts from, the process's own (`os.environ`) when None; every child gets only its
    `child_environment` (P1784), and the names of the setting `PASS_ENV_SETTING` are read from it once per runner."""

    def __init__(self, echo_fd=None, environ=None):
        self.echo_fd = echo_fd
        self.environ = os.environ if environ is None else environ
        self.setting_names = tuple(self.environ.get(PASS_ENV_SETTING, "").split())

    def environment(self, env=None, pass_env=()):
        """The child environment of `env` (this runner's `environ` when None): CHILD_VARIABLES, `pass_env` and the setting's names."""
        return child_environment(self.environ if env is None else env, tuple(pass_env) + self.setting_names)

    def run(self, command, *, pass_env=(), **options):
        """`subprocess.run(command, **options)` with `env` cut to `environment`, the given `env` too; `pass_env` names the
        variables the program needs beyond CHILD_VARIABLES."""
        if self.echo_fd is not None and "stdout" not in options and not options.get("capture_output"):
            options["stdout"] = self.echo_fd
        options["env"] = self.environment(options.get("env"), pass_env)
        return subprocess.run(command, **options)


def refuse_run(command, **options):
    """The `run` of an Operation whose effects hold no RUNS: a SparkError with code `undeclared_effect`, and no program runs."""
    raise SparkError("the operation declares no `%s` effect, so it cannot run %r", RUNS, command, code=UNDECLARED_EFFECT)


def refuse_consent(line):
    """The `make_consent` of an Operation whose effects hold no ASKS: a SparkError with code `undeclared_effect`, and nobody is asked."""
    raise SparkError("the operation declares no `%s` effect, so it cannot ask the person for a yes", ASKS, code=UNDECLARED_EFFECT)


#: The slots a frontend may fill in `build_outside_world`, each by keyword: the rest of the tuple the core builds itself.
SLOTS = ("find_tool", "make_consent", "replies", "fetch")


def build_outside_world(effects, reporter, **slots):
    """The OutsideWorld for these effects, the `SLOTS` given by keyword (rule R3 keeps the signature at five): `run` is a
    ProgramRunner's, echoing where the Reporter says, with RUNS and `refuse_run` without; `make_consent` the given one with ASKS
    and `refuse_consent` without; `replies` the given ReplyStrategy's `reply` with ASKS and `refuse_replies` without; `fetch` the
    given callable with FETCHES and `refuse_fetch` without; `find_tool` the given one; `report` the given Reporter's; `clock` the
    computer's (a test `_replace`s it with a FakeClock). A slot name outside `SLOTS` is a TypeError, as a wrong keyword was."""
    unknown = set(slots) - set(SLOTS)
    if unknown:
        raise TypeError("build_outside_world() got an unexpected keyword argument %r" % sorted(unknown)[0])
    find_tool, make_consent, replies, fetch = (slots.get(name) for name in SLOTS)
    return OutsideWorld(ProgramRunner(reporter.echo_fd()).run if RUNS in effects else refuse_run, find_tool, reporter.report,
                        SystemClock(), make_consent if ASKS in effects and make_consent else refuse_consent,
                        replies=replies.reply if ASKS in effects and replies else refuse_replies,
                        fetch=fetch if FETCHES in effects and fetch else refuse_fetch)


def build_bare_outside_world(project, effects, reporter, values=None):
    """The OutsideWorld of an Operation that runs no program, finds no tool and asks nothing (READS, WRITES): `run_cli`'s
    builder for an area with no Adapter, design first (P707). `project` and `values` pick nothing here."""
    return build_outside_world(effects, reporter)
# --- end MVP ---
