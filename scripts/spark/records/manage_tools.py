"""
manage-tools as an Operation on the core (P2064): the tools spark depends on, what is here, what is missing, and the choices. This is
what /spark:setup runs, and `tools.py` is its CLI. The tools lists, the picture and the choice files are `tool_finder`,
`setup_report` and `tool_choices`, which say what they hold. (Not to be confused with the repository's `tools/` folder, which holds
the developers' own tools.)
"""

from pathlib import Path

from platform_base.core import codes
from platform_base.core.errors import CodedMessageError, SparkError
from platform_base.core.operation import READS, RUNS, WRITES, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN
from platform_base.core.result import Finding, OperationResult
from platform_base.core.text_guards import flat_line
from spark.records import records_codes
from spark.records.setup_report import status, to_install
from spark.records.tool_choices import choice_file, is_mcp_server, turn_off, turn_on, write_new_tool
from spark.records.tool_finder import DOWNLOADS, PERSONAL, PROJECT_FILE, install, pin, plan, use

# --- MVP ---
MARKS = {"ok": "[ok  ]", "missing": "[????]", "off": "[off ]", "person": "[!   ]"}
#: The modes, by dest: one of them is asked for, and they exclude each other.
MODES = ("status", "install", "on", "off", "use", "pin", "new")
NEW_EXAMPLE = 'my-sim=\'{"kind": "path", "exe": "my-sim", "meets": ["wokwi-project"]}\''


class ManageTools(Operation):
    """
    Operation: what is here and what is missing of the tools spark depends on (`status`), and the choices of the person or the
    project: install, turn on or off, point a role at a tool, pin a version, describe a tool of one's own. Its lines are the text the CLI
    prints. A tools file or a tool that refuses is one could-not-run Finding, and a picture that holds a missing tool ends could-not-run
    too. `run` is how an install command runs (default: as given, failing loudly); a test gives a fake.
    """

    name = "manage-tools"
    serves = ("story-install-and-start",)
    summary = "The tools spark depends on: what is here, what is missing, and the choices: what /spark:setup runs."
    details = ("A choice is written to the person's file, or to the project's with --project (--personal overrides). Not to be confused with the "
               "repository's `tools/` folder, which holds the developers' own tools.")
    arguments = (Argument(("--status",), "status", bool, "the picture: [ok  ] here, [????] missing, [off ] turned off, [!   ] only the person can", group="does"),
                 Argument(("--install",), "install", str, "install the named tools that are not here, their needs first", group="does", nargs="+", metavar="NAME"),
                 Argument(("--on",), "on", str, "turn an integration on (and install it)", group="does", metavar="NAME"),
                 Argument(("--off",), "off", str, "turn an integration off", group="does", metavar="NAME"),
                 Argument(("--use",), "use", str, "point a job at another tool", group="does", metavar="ROLE=TOOL"),
                 Argument(("--pin",), "pin", str, "pin a version, e.g. tscircuit.core=0.0.2700 (FIELD defaults to version)", group="does", metavar="NAME[.FIELD]=VERSION"),
                 Argument(("--new",), "new", str, "describe a tool of your own, e.g. " + NEW_EXAMPLE, group="does", metavar="NAME=JSON"),
                 Argument(("--project",), "project", Path, "the project: read its .spark/tools.json, and write a choice there"),
                 Argument(("--personal",), "personal", bool, "write a choice to the person's file even with --project"),
                 Argument(("--dry-run",), "dry_run", bool, "with --install: print each command and run nothing"))
    effects = (READS, RUNS, WRITES)
    project_places = ()  # the project is named by `--project`, or none: the person's own file
    data_keys = ("missing",)  # how many tools the picture says are missing: 0 for a choice

    def __init__(self, run=None):
        self.runs_as = run

    def effects_of(self, values):
        return (READS,) if values["status"] or (values["install"] and values["dry_run"]) else self.effects

    def run(self, project=None, personal=False, dry_run=False, *, outside, **mode):
        asked = [dest for dest in MODES if mode.get(dest)]
        if not asked:
            return self.stopped(SparkError("one of --status, --install, --on, --off, --use, --pin or --new is required", code=codes.BAD_ARGUMENT, fix=codes.BAD_ARGUMENT.fix % "tools.py"))
        where, scope = choice_file(project, personal)
        try:
            lines, missing = getattr(self, "do_" + asked[0])(mode[asked[0]], project, where, scope, dry_run)
        except CodedMessageError as problem:  # a ToolError, or the store's refusal under choose's lock (P1817)
            return self.stopped(problem)
        found = [Finding.of(COULD_NOT_RUN, None, records_codes.TOOL_MISSING, "%d tool(s) are missing" % missing)] if missing else []
        return OperationResult({"missing": missing}, found, lines=lines)

    @staticmethod
    def stopped(problem):
        """The answer of a refusal: one could-not-run Finding, and the sentence on stderr."""
        return OperationResult(None, [Finding.of(COULD_NOT_RUN, None, problem.code, str(problem), getattr(problem, "fix", None))], diagnostics=["tools.py: %s" % problem])

    def do_status(self, _, project, where, scope, dry_run):
        """(the picture, one row per line, and how many rows read missing: a broken entry counts, though nothing installs it)."""
        lines = [flat_line("  spark's tools — personal: %s · project: %s\n", PERSONAL, Path(project) / PROJECT_FILE if project else "(none)")]
        rows = status(project, None)
        lines += [flat_line("  %s %-17s %s", MARKS[state], label, text) for state, label, text in rows]
        missing = to_install(project, None)
        lines += ["\n  %d to install: %s" % (len(missing), " ".join(missing))] if missing else []
        return lines, sum(1 for state, _, _ in rows if state == "missing")

    def do_install(self, names, project, where, scope, dry_run):
        if not dry_run:
            return [flat_line("  ran: %s", " ".join(ran)) for ran in install(names, project, None, self.runs_as)], 0
        lines = []
        for step in plan(names, project, None):
            if step["problem"]:
                lines.append(flat_line("  cannot:    %s", step["problem"]))
            elif step["here"]:
                lines.append(flat_line("  already here: %s (%s)", step["name"], step["here"]))
            else:
                lines.append(flat_line("  would run: %s%s", " ".join(step["argv"]), "   ← chosen by this project's .spark/tools.json"
                                       " — check it before you say yes" if step["from_project"] else ""))
                lines += [flat_line("             keeps it as %s if its sha256 is %s...", DOWNLOADS / step["fetch"][0], step["fetch"][2][:12])] if step["fetch"] else []
                lines += ["             (from .spark/tools.json)"] if step["from_project"] else []
        return lines, 0

    def do_on(self, name, project, where, scope, dry_run):
        lines = [flat_line("  ran: %s", " ".join(ran)) for ran in turn_on(name, project, where, scope, self.runs_as)]
        return lines + [flat_line("  %s is on (%s)", name, where)] + self.restart_note(name, project), 0

    def do_off(self, name, project, where, scope, dry_run):
        note = turn_off(name, project, where, scope, self.runs_as)
        return (["  %s" % note] if note else []) + [flat_line("  %s is off (%s)", name, where)] + self.restart_note(name, project), 0

    def do_use(self, text, project, where, scope, dry_run):
        role, _, tool_name = text.partition("=")
        return [flat_line("  %s → %s (%s)", role, tool_name, use(role, tool_name, project if scope == "project" else None, None))], 0

    def do_new(self, text, project, where, scope, dry_run):
        name, written = write_new_tool(text, where)
        return [flat_line("  %s written (%s); point a job at it: /spark:setup use <role>=%s", name, written, name)], 0

    def do_pin(self, text, project, where, scope, dry_run):
        target, _, value = text.partition("=")
        name, field, written = pin(target, value, project, where)
        return [flat_line("  %s %s pinned to %s (%s); to install it: tools.py --install %s%s",
                          name, field, value, written, name, " --project %s" % project if project else "")], 0

    @staticmethod
    def restart_note(name, project):
        return ["  Claude Code loads MCP servers when a session starts: restart it for this to take effect."] if is_mcp_server(name, project) else []
# --- end MVP ---
