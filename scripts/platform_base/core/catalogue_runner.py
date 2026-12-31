"""
The one run of a frontend that is not the CLI (P1402): `CatalogueRunner` runs one Operation of the frontend's
registry from its name and its JSON values, as `run_cli` runs one from an argv, and answers with the full envelope.
The MCP server and the local server call it. `RunPolicy` says what a frontend runs. The core does not import the
catalogue or the store: the frontend hands its slice, `operation_catalogue.outside_builder_for` and, in its policy, the
`privacy_for` that masks every run (P1430).
"""

from collections import namedtuple
from typing import Optional

from platform_base.core import codes, outcomes
from platform_base.core.cli import CRASH_MESSAGE, DEFAULT_RUN, _crash_result, bound_builder, checked_values, heard_crash, run_operation
from platform_base.core.describe_operations import DescribeOperations
from platform_base.core.operation import ASKS, READS, WRITES, Operation
from platform_base.core.privacy import MaskingReporter
from platform_base.core.renderers import full_envelope
from platform_base.core.result import Finding, OperationResult
from platform_base.core.text_guards import guard_lines, printable

# --- MVP ---
#: Result: the full envelope of one run (`renderers.full_envelope`), and the diagnostics lines for the frontend's log,
#: each through `guard_lines`, as run_cli prints them on stderr.
EnvelopeResult = namedtuple("EnvelopeResult", "envelope diagnostics")
#: The sentence of an op that the registry does not hold, or that is no str.
NOT_LISTED_MESSAGE = "%s: no operation of this frontend"
#: The sentence of an op that takes no key of the policy's preset, so it could run on a project the request names.
NO_PRESET_MESSAGE = "%s takes no %s, which this frontend sets itself"
#: The sentence of values that are no JSON object.
NOT_AN_OBJECT_MESSAGE = "%s: the values are no JSON object"
#: The sentence of a request that names a path, which the local server never takes: the op and the paths' names.
PATH_GIVEN_MESSAGE = "%s: this frontend takes no path, and the values give %s"
#: The sentence of a run whose effects reach beyond reads and writes: the op and the effects beyond.
BEYOND_WRITES_MESSAGE = "%s: this frontend serves reads and writes only, and the run also %s"
#: The sentence of replies given to a run that asks nothing.
NO_ASKS_MESSAGE = "%s asks no question, so the call takes no replies"
#: The sentence of a write sent with no yes.
NEEDS_YES_MESSAGE = "%s writes, and this frontend runs a write only with yes"


class RunPolicy:
    """Strategy: what a CatalogueRunner runs (P1402). The base is the MCP server's: the client asks the person before a
    model's call of a tool that is not read-only, by its hints, and an App's call of an App-writable tool (P1577) runs with no ask; it refuses nothing. `preset` holds the values the frontend sets itself
    (None: none). `make_consent(line)` gives the ConsentStrategy that asks the person in the frontend, or is None: the
    area's own consent stays. Both are the instance's, never the class's. `make_consent` never raises when it is
    called, because deploy calls it before it looks for a grant (deploy_image.py) and issue-grant reads any SparkError
    as its kept record (issue_grant.py). A strategy that cannot ask refuses in its `ask`, as
    TerminalConsentStrategy does. `privacy_for(project)` gives the Privacy that masks every run of this frontend, an
    Operation with a `privacy_for` of its own too (P1430), or is None: each Operation's own mask alone, as the CLI's."""

    def __init__(self, preset=None, make_consent=None, privacy_for=None):
        self.preset = {} if preset is None else preset  # never changed: run merges it into a new dict
        self.make_consent, self.privacy_for = make_consent, privacy_for

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        """A could-not-run Finding with a NOT_SERVED or a NEEDS_YES code, or None when the run goes on. The base: None. `given` is the
        call's values before the policy's `preset` is merged (`_checked` merges it for the run only), so a policy that reads a preset
        key (a preview's `dry_run`) merges the preset itself."""
        return None

    def hidden(self, operation):
        """The dests of `operation`'s arguments that `describe()` leaves out (P1430), because this policy sets them or
        refuses them, so a model never fills one: the base's, its preset keys."""
        return set(self.preset)


class LocalServerRunPolicy(RunPolicy):
    """Strategy: the local server's rules (P1402, seam 5, rules 2 and 3). The project is fixed at the start. A path
    from the request (`Operation.path_arguments`, P1534) is refused. A run beyond reads and writes is refused. Reads
    alone run free, and a write runs with `yes` true. A `str` that names a path and has no `path_token` passes this rule, and
    the catalogue test walks the help for one. `privacy_for` is the base's, and optional: a frontend hands one (P1430)."""

    def __init__(self, project, make_consent=None, privacy_for=None):
        super().__init__({"project": project}, make_consent, privacy_for)

    def hidden(self, operation):
        """The preset keys and every path, which `why_not` refuses (P1430)."""
        return super().hidden(operation) | {dest for dest, _ in operation.path_arguments()}

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        paths = sorted({dest for dest, _, _ in operation.paths_of(given)})
        if paths:
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.NOT_SERVED_ANY_PATH, PATH_GIVEN_MESSAGE % (operation.name, ", ".join(paths)))
        if not set(effects) <= {READS, WRITES}:
            beyond = ", ".join(sorted(set(effects) - {READS, WRITES}))
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.NOT_SERVED_BEYOND_WRITES, BEYOND_WRITES_MESSAGE % (operation.name, beyond))
        if set(effects) == {READS} or yes is True:
            return None
        return Finding.of(outcomes.COULD_NOT_RUN, None, codes.NEEDS_YES, NEEDS_YES_MESSAGE % operation.name)


class CatalogueRunner:
    """Service: runs one Operation of `registry` (op to class: the frontend's slice of the catalogue) for a frontend
    that is not the CLI, from its name and its JSON values (P1402). `outside_for(op)` gives the area's outside builder,
    `policy` (a RunPolicy) says what runs, and `tool` is the envelope's. `reporter` gets every run's Events: it is
    shared by every run, or made for one call by a frontend that builds a runner per call (`--web`, P1700), so no run calls its `finish`. The runner holds no run state either."""

    def __init__(self, registry, outside_for, reporter, policy, tool):
        self.registry, self.outside_for, self.reporter, self.policy, self.tool = registry, outside_for, reporter, policy, tool

    def describe(self):
        """DescribeOperations' data over the registry: the one tool list of every frontend, each row's `arguments` without
        those the policy hides (`RunPolicy.hidden`, P1430)."""
        data = DescribeOperations(self.registry).run(outside=None).data
        for row in data["operations"]:
            hidden = self.policy.hidden(self.registry[row["op"]])
            row["arguments"] = {dest: schema for dest, schema in row["arguments"].items() if dest not in hidden}
        return data

    def run(self, op, values, yes=False, replies=None):
        """The EnvelopeResult of `op` with `values`: a refusal of `_checked`, or the run of `_run`. `replies` is the call's own ReplyStrategy
        (P1727): the person answered a question in the frontend, and it goes into the world of a run that asks, before the area's own;
        a call that gives it to a run with no `asks` is refused. When the policy hands a
        `privacy_for`, its Privacy of the run's project (the folder the Operation writes to, else its `project`, P1534; the preset's for a refusal with no checked values) masks a refusal
        and the op's name too, since they can quote the request (P1430 review). A `privacy_for` that raises fails closed,
        as the core run's: the crash's result, and nothing runs."""
        operation, checked, refusal = self._checked(op, {} if values is None else values, yes, replies)
        name = operation.name if operation else printable(str(op))
        try:
            project = self.policy.preset.get("project") if checked is None else operation.written_project(checked) or checked.get("project")
            privacy = None if self.policy.privacy_for is None else self.policy.privacy_for(project)
        except Exception as crashed:  # noqa: BLE001  fail closed: nothing runs, and no refusal quotes what nothing masks
            result = heard_crash(operation or Operation(), [crashed], _crash_result(operation or Operation(), crashed))
        else:
            result = self._refused(refusal, privacy) if refusal else self._run(operation, checked, privacy, replies)
            name = name if privacy is None else privacy.mask_text(name)
        lines = guard_lines("\n".join(result.diagnostics)).split("\n") if result.diagnostics else []
        return EnvelopeResult(full_envelope(result, self.tool, name), lines)

    @staticmethod
    def _refused(refusal, privacy):
        """The OperationResult of a refusal, masked by the policy's Privacy when it has one (P1430 review)."""
        result = OperationResult(findings=[refusal])
        return result if privacy is None else privacy.mask_result(result)

    def _run(self, operation, checked, privacy, replies):
        """The OperationResult of the run through `run_operation`, masked by the policy's Privacy when it has one (P1430):
        around the Reporter, so each Event and the consent question, and over the answer after the core run, which masks
        with the Operation's own mask when it has one, so a token only the frontend knows goes too. Under a preset each
        NextStep's `argv` and `env` are masked as well: this frontend runs an op by name and never pastes an argv."""
        options = DEFAULT_RUN._replace(reporter=self.reporter)
        if privacy is None:
            return run_operation(operation, checked, None, self._builder(operation, checked, replies), options)
        options = options._replace(reporter=MaskingReporter(self.reporter, privacy))
        result = privacy.mask_result(run_operation(operation, checked, None, self._builder(operation, checked, replies), options))
        if not self.policy.preset:
            return result
        return result._replace(next=[step._replace(argv=privacy.masked(step.argv), env=privacy.masked(step.env)) for step in result.next])

    def _checked(self, op, values, yes, replies):
        """(the Operation or None, its checked values or None, a refusal Finding or None): steps 1 to 4."""
        if not isinstance(op, str) or op not in self.registry:
            return None, None, Finding.of(outcomes.COULD_NOT_RUN, None, codes.NOT_SERVED, NOT_LISTED_MESSAGE % printable(str(op)))
        operation = self.registry[op]()
        if set(self.policy.preset) - {argument.dest for argument in operation.arguments}:
            preset = ", ".join(sorted(self.policy.preset))
            return operation, None, Finding.of(outcomes.COULD_NOT_RUN, None, codes.NOT_SERVED_NO_PRESET, NO_PRESET_MESSAGE % (op, preset))
        if not isinstance(values, dict):
            return operation, None, Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NOT_AN_OBJECT_MESSAGE % op)
        try:
            checked = checked_values(operation, dict(values, **self.policy.preset))
        except outcomes.BadArgumentError as bad:
            return operation, None, Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, str(bad))
        if replies is not None and ASKS not in operation.effects_of(checked):  # the one place that keeps a frontend's answers to the runs that ask
            return operation, None, Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NO_ASKS_MESSAGE % op)
        try:
            refusal = self.policy.why_not(operation, values, operation.effects_of(checked), yes)
        except Exception as crashed:  # noqa: BLE001  a policy that crashes refuses with the error's own code (a broken store says so), never a raw crash
            code = crashed.code if isinstance(getattr(crashed, "code", None), codes.Code) else codes.CRASH
            refusal = Finding.of(outcomes.COULD_NOT_RUN, None, code, str(crashed) if code is not codes.CRASH else CRASH_MESSAGE % type(crashed).__name__,
                                 None if code is codes.CRASH else getattr(crashed, "fix", None))
            heard_crash(operation, [crashed], OperationResult(findings=[refusal]))
        return operation, checked, refusal

    def _builder(self, operation, checked, replies):
        """The two-argument builder of the run: the area's, bound with `json` true and `terminal` false (P1661: the frontend's person
        is not at this process's terminal), the policy's `make_consent` put into the world when the run's effects hold `asks`, and so
        the call's `replies` (a ReplyStrategy), which answer before the area's own (P1727)."""
        bound = bound_builder(self.outside_for(operation.name), checked, True, terminal=False)
        consent = self.policy.make_consent
        if consent is None and replies is None:
            return bound

        def build(effects, reporter):
            world = bound(effects, reporter)
            if ASKS not in effects:
                return world
            world = world if consent is None else world._replace(make_consent=consent)
            if replies is None:
                return world
            area = world.replies
            return world._replace(replies=lambda question: replies.reply(question) or area(question))
        return build
# --- end MVP ---
