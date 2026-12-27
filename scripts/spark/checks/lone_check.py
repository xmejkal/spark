"""
What the four checks that run alone share as Operations (P2064): `check-bom`, `check-footprints`, `check-physics` and
`check-vendor-pins`. Each asks its own question and prints its own text, so only the Findings they hand the core are one
function here.
"""

from spark.checks import check_codes
from spark.checks.build_check import PROBLEM
from platform_base.core.outcomes import COULD_NOT_RUN, PROBLEMS
from platform_base.core.result import Finding


# --- MVP ---
def refused(refusal, subject=None):
    """The Finding of a Refusal: the check could not look (at `subject`), with the code and the sentence the Refusal holds."""
    return Finding.of(COULD_NOT_RUN, subject, refusal.code, str(refusal))


def found_in(rows):
    """The Findings of a check's `rows`, each a dict with `rule`, `subject`, `detail`, `fix` and `severity` (`Finding.as_data`): the
    problems first, then the rows that could not look. Any other severity (an advisory, a measurement owed) says something and
    fails nothing, so it is no Finding: the status is `outcomes.status_of` over these two."""
    return ([Finding.of(PROBLEMS, row["subject"], check_codes.CHECK_FOUND_PROBLEMS, "[%s] %s" % (row["rule"], row["detail"]))
             for row in rows if row["severity"] == PROBLEM]
            + [Finding.of(COULD_NOT_RUN, row["subject"], check_codes.CHECK_COULD_NOT_LOOK, "[%s] %s" % (row["rule"], row["detail"]))
               for row in rows if row["severity"] == COULD_NOT_RUN])
# --- end MVP ---
