"""
The one run of a frontend that is not the CLI (P1402): `CatalogueRunner` runs one Operation of the frontend's registry
from its name and its JSON values, as `run_cli` runs one from an argv, and answers with the full envelope. The MCP server
and the local server call it. `RunPolicy` says what a frontend runs. The core does not import the catalogue: the
frontend hands its slice and `operation_catalogue.outside_builder_for`.
"""

from collections import namedtuple

from spark.core import codes, outcomes
from spark.core.cli import DEFAULT_RUN, bound_builder, checked_values, run_operation
from spark.core.describe_operations import DescribeOperations
from spark.core.renderers import full_envelope
from spark.core.result import Finding, OperationResult
from spark.core.text_guards import guard_lines, printable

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


def _refused(code, sentence):
    """The could-not-run Finding of a refusal, with `code`'s fix."""
    return Finding.of(outcomes.COULD_NOT_RUN, None, code, sentence)


class RunPolicy:
    """Strategy: what a CatalogueRunner runs (P1402). The base is the MCP server's: the client asks the person before a
    tool that is not read-only, by its hints, so it refuses nothing. `preset` holds the values the frontend sets itself."""

    preset = {}  # never changed: run merges it into a new dict

    def why_not(self, operation, given, effects, yes):
        """A could-not-run Finding with a NOT_SERVED code, or None when the run goes on. The base: None."""
        return None


class CatalogueRunner:
    """Service: runs one Operation of `registry` (op to class: the frontend's slice of the catalogue) for a frontend that
    is not the CLI, from its name and its JSON values (P1402). `outside_for(op)` gives the area's outside builder,
    `policy` (a RunPolicy) says what runs, and `tool` is the envelope's. `reporter` gets every run's Events: it is
    shared by every run and holds no run state, so no run calls its `finish`. The runner holds no run state either."""

    def __init__(self, registry, outside_for, reporter, policy, tool):
        self.registry, self.outside_for, self.reporter, self.policy, self.tool = registry, outside_for, reporter, policy, tool

    def describe(self):
        """DescribeOperations' data over the registry: the one tool list of every frontend."""
        return DescribeOperations(self.registry).run(outside=None).data

    def run(self, op, values, yes=False):
        """The EnvelopeResult of `op` with `values`: a refusal of `_checked`, or the run through `run_operation`."""
        operation, checked, refusal = self._checked(op, {} if values is None else values, yes)
        result = OperationResult(findings=[refusal]) if refusal else run_operation(
            operation, checked, None, self._builder(operation, checked), DEFAULT_RUN._replace(reporter=self.reporter))
        lines = guard_lines("\n".join(result.diagnostics)).split("\n") if result.diagnostics else []
        return EnvelopeResult(full_envelope(result, self.tool, operation.name if operation else printable(str(op))), lines)

    def _checked(self, op, values, yes):
        """(the Operation or None, its checked values or None, a refusal Finding or None): steps 1 to 4."""
        if not isinstance(op, str) or op not in self.registry:
            return None, None, _refused(codes.NOT_SERVED, NOT_LISTED_MESSAGE % printable(str(op)))
        operation = self.registry[op]()
        if set(self.policy.preset) - {argument.dest for argument in operation.arguments}:
            return operation, None, _refused(codes.NOT_SERVED, NO_PRESET_MESSAGE % (op, ", ".join(sorted(self.policy.preset))))
        if not isinstance(values, dict):
            return operation, None, _refused(codes.BAD_ARGUMENT_VALUES, NOT_AN_OBJECT_MESSAGE % op)
        try:
            checked = checked_values(operation, dict(values, **self.policy.preset))
        except outcomes.BadArgumentError as bad:
            return operation, None, _refused(codes.BAD_ARGUMENT_VALUES, str(bad))
        refusal = self.policy.why_not(operation, values, operation.effects_of(checked), yes)
        return operation, checked, refusal

    def _builder(self, operation, checked):
        """The two-argument builder of the run: the area's, bound with `json` true."""
        return bound_builder(self.outside_for(operation.name), checked, True)
# --- end MVP ---
