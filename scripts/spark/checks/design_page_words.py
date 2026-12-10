"""
The words of the design checks page (P1790, #2555), in the words of the `--web` page: the board ViewerWebCheckDesignP1790Proposed that
the PO approved on 2026-12-09. `with_page_words` gives a copy of check-design's answer with each sentence of the screen as an `_on_page`
sibling (`core/host_words`): `what_on_page` and `says_on_page` per check, `verdict_on_page` and `counts_on_page` for the run, and the lists
that the page draws under a row (`fixes_on_page`, `unmeasured_on_page`). The page holds no sentence, no count and no verdict: it draws these.
The flow area keeps its own words in `flow/page_words.py`; this module is the checks area's.
"""

from spark.checks import check, check_codes
from spark.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS, SKIPPED

#: The name of each check on the page, by its `check` name, in the order of `check.CHECKS`.
WHAT_ON_PAGE = {
    "vendor-truth": "The board definition matches the vendor's own pin header",
    "buildability": "Holes take their pins, packages hold their values",
    "the-order": "The fab package orders the parts the schematic specifies",
    "physics": "The board obeys physics",
    "rules-vs-netlist": "Your written rules hold in the design that was built",
}
#: Why a check did not run, by the input it was not given. A check that lacks several says the first, in the order of its `needs`:
#: the person fixes that one and runs the checks again.
SKIPPED_ON_PAGE = {
    "package": "no fab package yet. It matters when you order a PCB.",
    "circuit": "the board is not built yet. Build the board first.",
    "rules": "no rules file yet.",
    "boards": "no board definition found.",
}
DID_NOT_RUN, COULD_NOT_LOOK = "Did not run: %s", "Could not look: %s"
#: A fix that names a script or a flag is the chat's: the page has none of them. Its page form is here, by the rule of the problem.
FIX_ON_PAGE = {"floating-input": "it has no defined level at reset or whenever its driver lets go; add a pull-up or pull-down, or remove "
                                 "the rule if the part pulls it itself."}
#: The verdict's words: each (singular, plural). A form with `%d` is filled in with the count by `plural`.
CHECKS = ("%d check", "%d checks")
FOUND_PROBLEM = ("%s found a problem.", "%s found problems.")
COULD_NOT_LOOK_VERDICT = ("%s could not look.", "%s could not look.")
RAN_CLEAN = ("The check that ran found no problem.", "The %d checks that ran found no problem.")
NO_CHECK_RAN = "No check ran, so nothing is known about the design."
TAIL_AFTER_PROBLEM = {"clean": "%d found none", "blind": "%d could not look", "skipped": "%d did not run"}
TAIL_AFTER_BLIND = dict(TAIL_AFTER_PROBLEM, clean="%d found no problem")
READ_PROBLEMS = ("Read the problem below, fix it, and run the checks again.", "Read the problems below, fix them, and run the checks again.")
SKIPPED_COUNT = ("%d check did not run", "%d checks did not run")
UNMEASURED_COUNT = ("%d thing could not be measured", "%d things could not be measured")
LISTED = ("It is listed below.", "They are listed below.")
#: The words of the screen's firmware button (P1790): the step's `why` for Claude, and the button's label after a problem, which `with_page_words`
#: gives as `firmware_button_on_page`. With no problem the label is the flow's (`STEP_LABEL`).
FIRMWARE_STEP_WHY = "The design checks are done. Claude can run the free checks of the firmware next: the imports, the own tests and the pin names."
FIRMWARE_ANYWAY = "Check the firmware anyway"
#: The Findings' page words (`page_findings`): the check's name and its count, and the one fix there is on the page.
FOUND_FINDING = ('"%s" found %d problem.', '"%s" found %d problems.')
BLIND_FINDING = '"%s" could not look.'
RUN_AGAIN_FIX = "Read what the page says under it, then press Run the checks again."
NOTHING_ASKED_FINDING = ("No check had anything to look at, so nothing is known about the design.",
                         "Build the board first, then press Run the checks again.")


def plural(count, forms):
    """`forms` (singular, plural) for `count`, filled in with it when the form holds a `%d`."""
    form = forms[0] if count == 1 else forms[1]
    return form % count if "%d" in form else form


def kind_of(result):
    """What a result is, for the counts: `skipped`, `problems`, `blind` (it could not look, or left an item unchecked) or `clean`."""
    if result["status"] == SKIPPED:
        return SKIPPED
    if result.get("problems"):
        return PROBLEMS
    return "blind" if result["status"] == COULD_NOT_RUN or result.get("unchecked") else "clean"


def joined(parts):
    """`parts` as the board writes them: "a", "a, and b" or "a, b, and c"."""
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + ", and " + parts[-1]


def tail_of(counts, words):
    """The sentence after a verdict's head: the counts of `clean`, `blind` and `skipped` (the ones above zero) in `words`, or ""."""
    parts = [words[kind] % counts[kind] for kind in ("clean", "blind", "skipped") if counts[kind]]
    return " %s." % joined(parts) if parts else ""


def verdict_of(counts):
    """The run's verdict line: the problems first, then the checks that could not look, else what the checks that ran found."""
    if counts[PROBLEMS]:
        return plural(counts[PROBLEMS], FOUND_PROBLEM) % plural(counts[PROBLEMS], CHECKS) + tail_of(counts, TAIL_AFTER_PROBLEM)
    if counts["blind"]:
        return plural(counts["blind"], COULD_NOT_LOOK_VERDICT) % plural(counts["blind"], CHECKS) + tail_of(dict(counts, blind=0), TAIL_AFTER_BLIND)
    return plural(counts["clean"], RAN_CLEAN) if counts["clean"] else NO_CHECK_RAN


def counts_of(counts, problems, unmeasured):
    """The second line: how to go on after a problem, else the checks that did not run (the verdict says them after a check that could
    not look) and the things not measured, and that they are listed below. "" when there is nothing to say."""
    if counts[PROBLEMS]:
        return plural(problems, READ_PROBLEMS)
    skipped = counts["skipped"] if not counts["blind"] else 0
    parts = ([plural(skipped, SKIPPED_COUNT)] if skipped else []) + ([plural(unmeasured, UNMEASURED_COUNT)] if unmeasured else [])
    return "%s. %s" % (joined(parts), plural(skipped + unmeasured, LISTED)) if parts else ""


def fix_on_page(problem, fix):
    """The page form of a problem's `fix`: the fix itself when it names no script and no flag, else the row of its rule in FIX_ON_PAGE, else None."""
    if not fix:
        return None
    if ".py" not in fix and " --" not in fix:
        return fix
    return FIX_ON_PAGE.get(problem[1:].split("]")[0]) if problem.startswith("[") else None


def says_of(result, missing):
    """The second line of a row, or None for a row that needs none: why a check did not run (its first `missing` input), or why one could not look."""
    if result["status"] == SKIPPED:
        return DID_NOT_RUN % SKIPPED_ON_PAGE[missing[0]]
    return COULD_NOT_LOOK % result["reason"] if result["status"] == COULD_NOT_RUN and result.get("reason") else None


def row_with_words(result, inputs):
    """A copy of one check's `result` with its page words: `what_on_page`, `says_on_page` when it has one, `fixes_on_page` for each
    problem and `unmeasured_on_page`: the lines the counts rest on (`check.unmeasured_in`'s rule: none for a check that could not look)."""
    needs = next(each.needs for each in check.CHECKS if each.name == result["check"])
    said = says_of(result, [need for need in needs if not inputs.get(need)])
    row = dict(result, what_on_page=WHAT_ON_PAGE[result["check"]], **({"says_on_page": said} if said else {}))
    if result.get("problems"):
        row["fixes_on_page"] = [fix_on_page(problem, fix) for problem, fix in zip(result["problems"], result.get("fixes") or [])]
    if result["status"] in (OK, PROBLEMS) and not result.get("unchecked") and result.get("unmeasured"):
        row["unmeasured_on_page"] = list(result["unmeasured"])
    return row


def with_page_words(said, inputs):
    """A copy of `said` (`check.every_check`'s answer, not a refusal) with the page's words: each result through `row_with_words`, and
    `verdict_on_page`, `counts_on_page` (not when there is nothing to count) and, after a problem, `firmware_button_on_page` for the run. `inputs` are the inputs the checks were given."""
    results = [row_with_words(result, inputs) for result in said["results"]]
    counts = {kind: sum(kind_of(result) == kind for result in results) for kind in ("clean", "blind", "skipped", PROBLEMS)}
    problems = sum(len(result.get("problems", [])) for result in results)
    line = counts_of(counts, problems, said["unmeasured"])
    return dict(said, results=results, verdict_on_page=verdict_of(counts), **({"counts_on_page": line} if line else {}),
                **({"firmware_button_on_page": FIRMWARE_ANYWAY} if counts[PROBLEMS] else {}))


def page_findings(findings, results):
    """`findings` (`check.findings_of`'s) each with its `on_page` pair: the check's name and its count with the one fix there is, and for
    a run that was asked nothing, its own pair. `results` are the answer's, for the counts."""
    problems = {result["check"]: len(result["problems"]) for result in results if result.get("problems")}
    made = []
    for found in findings:
        if found.code == check_codes.CHECK_FOUND_PROBLEMS:
            count = problems[found.subject]
            pair = (FOUND_FINDING[count != 1] % (WHAT_ON_PAGE[found.subject], count), RUN_AGAIN_FIX)
        elif found.code == check_codes.CHECK_COULD_NOT_LOOK:
            pair = (BLIND_FINDING % WHAT_ON_PAGE[found.subject], RUN_AGAIN_FIX)
        else:
            pair = NOTHING_ASKED_FINDING
        made.append(found._replace(on_page=pair))
    return made
