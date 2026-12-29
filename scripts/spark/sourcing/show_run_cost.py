"""
show-run-cost as an Operation on the core (P2064): what one run cost, read from its transcript (P97). `cost.py` is its CLI.
The count is `run_cost`, which says what it counts and what it leaves out.
"""

from pathlib import Path

from platform_base.core.operation import COMMON_ARGUMENTS, READS, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN
from platform_base.core.result import Finding, OperationResult
from platform_base.core.text_guards import flat_line
from spark.sourcing import sourcing_codes
from spark.sourcing.run_cost import _moment, _read, count

# --- MVP ---
#: The keys of the answer in the order its lines print them; `unreadable_lines` follows when a line was left out.
COUNTED = ("requests", "by_tool", "runs", "documents", "tokens", "minutes")


#: What a run with no transcript, or one that is no file, says on stderr, as the script always did.
USAGE = "usage: cost.py <transcript.jsonl> — what one run cost, from its transcript"


def stopped(sentence, said=None):
    """The answer of a transcript that cannot be counted: one could-not-run Finding, and `said`, else the sentence, on stderr."""
    return OperationResult(None, [Finding.of(COULD_NOT_RUN, None, sourcing_codes.TRANSCRIPT_UNREADABLE, sentence)], diagnostics=[said or "cost.py: " + sentence])


class ShowRunCost(Operation):
    """
    Operation: what one run did, from its transcript: its requests to the network, what ran, the documents it read, its new
    tokens and its minutes (`run_cost.count`). Its lines are the text the CLI prints. A transcript that is no file, cannot be
    read or holds no time is one could-not-run Finding, never a zero. It reads one file.
    """

    name = "show-run-cost"
    serves = ("story-research-a-missing-part",)
    summary = "What one run cost, read from its transcript (a research agent's, for instance)."
    arguments = (Argument(("transcript",), "transcript", Path, "the run's transcript, a .jsonl file", nargs="?"), COMMON_ARGUMENTS["json"])
    effects = (READS,)
    project_places = ()  # it takes no project folder: the transcript is its own argument
    data_keys = COUNTED  # `unreadable_lines` joins them when a line was left out

    def run(self, transcript=None, *, outside):
        if transcript is None or not transcript.is_file():
            return stopped(flat_line("%s is not a file", transcript or "no transcript"), USAGE)
        try:
            entries, unreadable = _read([transcript])
        except OSError as cannot:
            return stopped(flat_line("%s", cannot))
        stamps = sorted(moment for moment in map(_moment, entries) if moment)
        if not stamps:
            return stopped(flat_line("%s holds no time cost.py can read, so what the run cost is not known", transcript.name))
        counted = count(entries)
        counted["minutes"] = round((stamps[-1] - stamps[0]).total_seconds() / 60)
        counted.update({"unreadable_lines": unreadable} if unreadable else {})
        return OperationResult(counted, lines=["%-9s %s" % (key, counted[key]) for key in (*COUNTED, "unreadable_lines") if key in counted])
# --- end MVP ---
