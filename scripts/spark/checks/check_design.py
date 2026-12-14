"""
check_all as an Operation on the core (P804): every deterministic check in one call, with one answer. check_all.py is its
CLI, and its `--json` is the document `check.every_check` gives, indented (`JsonDocument`), with `written` and
`not_written` (P1255). It writes its answer to the check record `.spark/check-design.json` (`records/check_record`), which
`flow.py show` and the page read. An MCP tool or an agent calls it with plain values.
"""

import re
from pathlib import Path

from spark.checks import check
from spark.checks import check_codes
from spark.checks.checked_folder import CheckedFolder
from spark.core.operation import COMMON_ARGUMENTS, READS, WRITES, Argument, Operation
from spark.core.outcomes import COULD_NOT_RUN, OK, PROBLEMS, SKIPPED
from spark.core.renderers import JsonDocument
from spark.core.result import Finding, OperationResult
from spark.core.text_guards import plural
from spark.core.zone_time import stamp
from spark.firmware.firmware_check import check_step
from spark.design import built_circuit, design_codes, loader
from spark.records.board_records import PROJECT_BOARDS_DIR, REQUIREMENTS_GLOB, REQUIREMENTS_NAME
from spark.records.check_record import (NOT_KEPT_SENTENCE, CheckRecordStore, answer_not_saved, answer_saved, input_name,
                                        record_file)

# --- MVP ---
#: Why a run writes no check record, as a note and a line (P1255). A run with no project, or a folder in no project, says nothing.
SUB_FOLDER = NOT_KEPT_SENTENCE % "a sub-folder of a project writes none"
OUTSIDE = NOT_KEPT_SENTENCE % "an input is outside the project, spark and the store"
#: The lines a check record holds (`record_lines`): a check with problems, the checks that could not look, the count
#: of the checks that found nothing and what it rests on, and the checks not asked for.
FOUND_LINE, BLIND_LINE = "%s found %s", "%s could not look"
CLEAN_LINE, RESTING_PART, NOT_ASKED_LINE = "%d check(s) found nothing", "resting on %d open line(s)", "not asked for: %s"
#: The characters that make a CONVENTIONS pattern a glob, which names no default input.
GLOB = frozenset("*?[")
#: The rule id that starts a problem, "[floating-input] ".
RULE_ID = re.compile(r"^\[[^\]]*\] ")

# The design checks page's words (P1790, #2555), in the words of the `--web` page: the board ViewerWebCheckDesignP1790Proposed that the PO approved on
# 2026-12-09. `with_page_words` gives a copy of the answer with each sentence of the screen as an `_on_page` sibling (`core/host_words`):
# `what_on_page` and `says_on_page` per check, `verdict_on_page` and `counts_on_page` for the run, and the lists that the page draws under a row
# (`fixes_on_page`, `unmeasured_on_page`). The page holds no sentence, no count and no verdict: it draws these.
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
#: The reason for an input that SKIPPED_ON_PAGE has no row for, so a new input never breaks the page.
GIVEN_NOT_YET = "%s is not given yet."
#: A fix that names a script or a flag is the chat's: the page has none of them. Its page form is here, by the rule of the problem.
FIX_ON_PAGE = {"floating-input": "it has no defined level at reset or whenever its driver lets go; add a pull-up or pull-down, or remove "
                                 "the rule if the part pulls it itself."}
#: The verdict's words: each (singular, plural). A form with `%d` is filled in with the count by `plural`.
COUNT_CHECKS = ("%d check", "%d checks")
FOUND_PROBLEM = ("%s found a problem.", "%s found problems.")
COULD_NOT_LOOK_VERDICT = ("%s could not look.", "%s could not look.")
RAN_CLEAN = ("The check that ran found no problem.", "The %d checks that ran found no problem.")
NO_CHECK_RAN = "No check ran, so nothing is known about the design."
TAIL_AFTER_PROBLEM = {"clean": "%d found none", "blind": "%d could not look", "skipped": "%d did not run"}
TAIL_AFTER_BLIND = dict(TAIL_AFTER_PROBLEM, clean="%d found no problem")
READ_PROBLEMS = ("Read the problem below, fix it, and run the checks again.", "Read the problems below, fix them, and run the checks again.")
SKIPPED_COUNT = ("%d check did not run", "%d checks did not run")
UNMEASURED_COUNT = ("%d thing is left open", "%d things are left open")
LISTED = ("It is listed below.", "They are listed below.")
#: The words of the screen's firmware button (P1790): the step's `why` for Claude, and the button's label after a problem, which `with_page_words`
#: gives as `firmware_button_on_page`. With no problem the label is the flow's (`STEP_LABEL`).
FIRMWARE_STEP_WHY = "Claude can run the free checks of the firmware next: the imports, the own tests and the pin names."
FIRMWARE_ANYWAY = "Check the firmware anyway"
#: The Findings' page words (`page_findings`): the check's name and its count, and the one fix there is on the page.
FOUND_FINDING = ('"%s" found %d problem.', '"%s" found %d problems.')
BLIND_FINDING = '"%s" could not look.'
RUN_AGAIN_FIX = "Read what the page says under it, then press Run the checks again."
STALE_BUILD_FIX = "Build the board again, then press Run the checks again."
NOTHING_ASKED_FINDING = ("No check had anything to look at, so nothing is known about the design.",
                         "Build the board first, then press Run the checks again.")


def kind_of(result):
    """What a result is, for the counts: `skipped`, `problems`, `blind` (it could not look) or `clean`. An `ok` check that left an item unchecked keeps
    its tick, and its `unmeasured` lines are listed under it (P1790, the board's words)."""
    if result["status"] == SKIPPED:
        return SKIPPED
    if result.get("problems"):
        return PROBLEMS
    return "blind" if result["status"] == COULD_NOT_RUN else "clean"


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
        return plural(counts[PROBLEMS], FOUND_PROBLEM) % plural(counts[PROBLEMS], COUNT_CHECKS) + tail_of(counts, TAIL_AFTER_PROBLEM)
    if counts["blind"]:
        return plural(counts["blind"], COULD_NOT_LOOK_VERDICT) % plural(counts["blind"], COUNT_CHECKS) + tail_of(dict(counts, blind=0), TAIL_AFTER_BLIND)
    return plural(counts["clean"], RAN_CLEAN) if counts["clean"] else NO_CHECK_RAN


def counts_of(counts, problems, unmeasured):
    """The second line: how to go on after a problem, else the checks that did not run (the verdict says them after a check that could
    not look) and the things left open, and that they are listed below. "" when there is nothing to say."""
    if counts[PROBLEMS]:
        return plural(problems, READ_PROBLEMS)
    skipped = counts["skipped"] if not counts["blind"] else 0
    parts = ([plural(skipped, SKIPPED_COUNT)] if skipped else []) + ([plural(unmeasured, UNMEASURED_COUNT)] if unmeasured else [])
    return "%s. %s" % (joined(parts), plural(skipped + unmeasured, LISTED)) if parts else ""


#: What marks a line that names a command: a script, a flag or a slash command. The page never shows one (P1790, P1854).
COMMAND_MARKS = (".py", " --", "/spark:")
#: How physics_check's line starts when no rail is described; another line about the rails keeps its own words.
NO_RAIL_LINE = "physics.rails: no rail is described"
#: The page form of a reason or an unchecked line, by its refusal's code, else by NO_RAIL_LINE (P1854). A line with
#: no row that names a command says COMMAND_IN_LINE_ON_PAGE.
UNCHECKED_ON_PAGE = {
    check_codes.NO_RULE_STATED: "no rule about your parts is written yet. In Claude Code, Claude writes the project's rules with you.",
    check_codes.NO_CACHED_HEADER: "spark has no copy of this board's pin list yet. In Claude Code, Claude fetches it with you.",
    design_codes.NOT_BUILT: "nothing is built yet. In Claude Code, Claude builds the board with you.",
    design_codes.BUILT_FROM_OTHER_REQUIREMENTS: "the board was built from other requirements than the project has now. In Claude Code, Claude builds it again with you.",
    design_codes.BUILT_FROM_OTHER_RECORDS: "a part or board record is not the one the board was built with. In Claude Code, Claude builds it again with you.",
    design_codes.BUILT_FROM_UNKNOWN_RECORDS: "the build kept no fingerprint of its part and board records, so they cannot be compared. In Claude Code, Claude builds it again with you.",
    design_codes.BUILD_FAILED: "the last build failed. In Claude Code, Claude fixes what failed and builds again with you.",
    design_codes.BUILD_UNREADABLE: "the build is damaged. In Claude Code, Claude builds it again with you.",
    NO_RAIL_LINE: "no power line has its voltage and current stated, so wire current, capacitor ratings and resistor power were not "
                     "checked. In Claude Code, Claude fills them in with you.",
}
#: One input and its files in `Check`'s reason for an ambiguous input; what follows the dash is how the CLI chooses.
AMBIGUOUS_FILES = re.compile(r"\w+ is ambiguous: [^—]+?(?= — )")
#: After the files of an ambiguous input, in the place of the flag that chooses one.
PICKS_ONE_ON_PAGE = ". In Claude Code, Claude picks one with you."
COMMAND_IN_LINE_ON_PAGE = "a part of this check needs a step in Claude Code. Ask Claude about it."


def fix_on_page(problem, fix):
    """The page form of a problem's `fix`: the fix itself when it names no script and no flag, else the row of its rule in FIX_ON_PAGE, else None."""
    if not fix:
        return None
    if not any(mark in fix for mark in COMMAND_MARKS):
        return fix
    return FIX_ON_PAGE.get(problem[1:].split("]")[0]) if problem.startswith("[") else None


def line_on_page(line):
    """The page form of a check's own `line` (a reason or an unchecked item): its row in UNCHECKED_ON_PAGE, else the line itself when it
    names no command."""
    code = getattr(line, "code", None)
    if code == check_codes.INPUT_AMBIGUOUS:
        named = AMBIGUOUS_FILES.findall(line)
        if named:
            return "; ".join(named) + PICKS_ONE_ON_PAGE
    row = UNCHECKED_ON_PAGE.get(NO_RAIL_LINE if line.startswith(NO_RAIL_LINE) else code)
    if row:
        board, named, _ = line.partition(": --offline")  # a board's own line names it first, and the page keeps the name
        return "%s: %s" % (board, row) if named else row
    return COMMAND_IN_LINE_ON_PAGE if any(mark in line for mark in COMMAND_MARKS) else line


def says_of(result, missing):
    """The second line of a row, or None for a row that needs none: why a check did not run (its first `missing` input), or why one could not look."""
    if result["status"] == SKIPPED:
        return DID_NOT_RUN % SKIPPED_ON_PAGE.get(missing[0], GIVEN_NOT_YET % missing[0])
    return COULD_NOT_LOOK % line_on_page(result["reason"]) if result["status"] == COULD_NOT_RUN and result.get("reason") else None


def row_with_words(result, inputs):
    """A copy of one check's `result` with its page words: `what_on_page`, `says_on_page` when it has one, `unchecked_on_page` when a line
    has a page form, `problems_on_page` and
    `fixes_on_page` for each problem and `unmeasured_on_page`: the lines the page counts and lists (none for a check that did not run or could not look)."""
    needs = next(each.needs for each in check.CHECKS if each.name == result["check"])
    said = says_of(result, [need for need in needs if not inputs.get(need)])
    row = dict(result, what_on_page=WHAT_ON_PAGE[result["check"]], **({"says_on_page": said} if said else {}))
    if result.get("problems"):
        row["problems_on_page"] = [RULE_ID.sub("", problem) for problem in result["problems"]]  # the page form leaves the rule's id out
        row["fixes_on_page"] = [fix_on_page(problem, fix) for problem, fix in zip(result["problems"], result.get("fixes") or [])]
    unchecked = [line_on_page(line) for line in result.get("unchecked") or []]
    if unchecked != (result.get("unchecked") or []):
        row["unchecked_on_page"] = unchecked
    if result["status"] in (OK, PROBLEMS) and result.get("unmeasured"):
        row["unmeasured_on_page"] = list(result["unmeasured"])
    return row


def with_page_words(said, inputs):
    """A copy of `said` (`check.every_check`'s answer, not a refusal) with the page's words: each result through `row_with_words`, and
    `verdict_on_page`, `counts_on_page` (not when there is nothing to count) and, after a problem, `firmware_button_on_page` for the run. `inputs` are the inputs the checks were given."""
    results = [row_with_words(result, inputs) for result in said["results"]]
    counts = {kind: sum(kind_of(result) == kind for result in results) for kind in ("clean", "blind", "skipped", PROBLEMS)}
    problems = sum(len(result.get("problems", [])) for result in results)
    line = counts_of(counts, problems, sum(len(result.get("unmeasured_on_page", [])) for result in results))  # the count is the lines listed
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

#: What `--help` says after the arguments.
DETAILS = """It writes one file, .spark/check-design.json, the check record that `flow.py show` and the page read: the
status, the result lines (each check that found problems, the checks that could not look, how many found nothing and
the checks not asked for), the time and the sha256 of each input. The inputs are the circuit, the rules, the fab
package, the requirements files, boards/ and each board file checked, each named by its path in the project, or as
spark:<path> or store:<path> for a board of spark's library or of the store's shelf. No gate reads it. It is written only
for a project folder: a run with no --project, or on a folder in no project, writes none, and a sub-folder of a project
or an input outside the project, spark and the store writes none and says why. When the project has a page.html, it
writes that page again. A result with problems also holds `fixes`, each problem's own fix in the order of `problems` (null for one with none),
the vendor-truth and rules-vs-netlist results hold `parts`, the part of each problem (null for one with none), the vendor-truth result also holds `unchecked_parts`, the board of each item it did not check (P1827), and the record's `data` holds `problems` (the count), `first_part` and `first_check` after a problem (P1795), or `could_not_look` (the count of the checks that could not look), `first_part` and `first_check` after a run with no problem and a check that could not look (P1827),
and every answer holds the `--web` page's words beside the chat's, as `*_on_page` keys (P1790: `verdict_on_page`, `counts_on_page` when there is something to count, `firmware_button_on_page` after a problem, and in each result
`what_on_page`, `says_on_page`, `fixes_on_page`, `unchecked_on_page`); the MCP and page answer's next step is check-firmware (check_all's own `--json` and text show none).""" + " " + built_circuit.REFUSED_HELP + " A refused run is one `could-not-run` line, exit 2, with the build's code, and writes no record."


def record_project(checked):
    """(the project whose check record a run over the CheckedFolder `checked` writes, None), or (None, why) when it writes
    none: `why` is None for no folder and for a folder in no project, and SUB_FOLDER for a sub-folder, whose build reads
    its project's records. The library is tested first, because `CheckedFolder.at` gives spark's folder as the project of
    a folder in no project, which then reads as a sub-folder."""
    if checked is None or loader.is_library(checked.project):
        return None, None
    if checked.elsewhere():
        return None, SUB_FOLDER
    return checked.project, None


def record_inputs(checked, inputs):
    """The names of the inputs a record over `inputs` (`every_check`'s, after the flags' merge) hashes, by
    `check_record.input_name`, None for one outside the project and its roots: each CONVENTIONS input found or given, else
    its first pattern when it is no glob, so a later build makes the record older; then the circuit's built-from.json when it exists, so a rebuild makes the record older (P2121), the folder's
    requirements files and boards/, which choose the board; then each board file checked."""
    names = []
    for name, (_, patterns) in check.CONVENTIONS.items():
        if inputs.get(name):
            names.append(input_name(checked.project, inputs[name]))
        elif not GLOB & set(patterns[0]):
            names.append(patterns[0])
    kept = Path(inputs["circuit"]).with_name(built_circuit.BUILT_FROM.name) if inputs.get("circuit") else None
    names += [input_name(checked.project, kept)] if kept and kept.is_file() else []
    names += [input_name(checked.project, path)
              for path in sorted({Path(checked.folder) / REQUIREMENTS_NAME, *Path(checked.folder).glob(REQUIREMENTS_GLOB)})]
    names += [PROJECT_BOARDS_DIR + "/"] + [input_name(checked.project, board) for board in inputs.get("boards") or []]
    return list(dict.fromkeys(names))


def record_target(checked, inputs):
    """(the project whose check record a run over `checked` and `inputs` writes, the names of its inputs, None), or (None,
    None, why) when it writes none: `record_project`'s why, or OUTSIDE when an input lies outside the project and its
    roots. The run and `written_project` both ask it, so a run that writes no record writes no page again."""
    project, why = record_project(checked)
    names = record_inputs(checked, inputs) if project else None
    if names and None in names:
        return None, None, OUTSIDE
    return project, names, why


def record_data(results):
    """The `data` of a check record (P1795, P1827): `{}` with nothing wrong. With a problem: the count of the problems, the part of the first
    (`parts`, None when the check names none) and the check of the first. With no problem and a check that could not look (`kind_of` says
    "blind"): `could_not_look` (their count), the part of the first (`unchecked_parts`) and its check. The home's NOW line names it by these,
    never by a sentence: a problem wins, as in `verdict_of`."""
    found = [result for result in results if result.get("problems")]
    if found:
        parts = found[0].get("parts") or []
        return {"problems": sum(len(result["problems"]) for result in found), "first_part": parts[0] if parts else None, "first_check": found[0]["check"]}
    blind = [result for result in results if kind_of(result) == "blind"]
    if not blind:
        return {}
    return {"could_not_look": len(blind), "first_part": (blind[0].get("unchecked_parts") or [None])[0], "first_check": blind[0]["check"]}


def record_lines(findings, results, unmeasured):
    """The lines a check record holds, from the Findings `CheckDesign.run` made and the `results`: one per check that
    found problems, one for the checks that could not look, the count of the other checks that ran, with the `unmeasured`
    lines it rests on, and the checks not asked for."""
    lines = [FOUND_LINE % (found.subject, found.sentence) for found in findings if found.code == check_codes.CHECK_FOUND_PROBLEMS]
    blind = [found.subject for found in findings if found.code == check_codes.CHECK_COULD_NOT_LOOK]
    lines += [BLIND_LINE % ", ".join(blind)] if blind else []
    named, skipped = {found.subject for found in findings}, [result["check"] for result in results if result["status"] == SKIPPED]
    clean = [result for result in results if result["check"] not in named and result["status"] != SKIPPED]
    count = ([CLEAN_LINE % len(clean)] if clean else []) + ([RESTING_PART % unmeasured] if unmeasured else [])
    return lines + ([", ".join(count)] if count else []) + ([NOT_ASKED_LINE % ", ".join(skipped)] if skipped else [])


class CheckDesign(Operation):
    """
    Operation: every deterministic check, over the inputs given or found in the folder `project` (`check.every_check`).
    Its data is the dict check_all prints with --json, its lines the text, and its Findings `check.findings_of` the
    results, or one could-not-run Finding when `project` names no usable folder. It reads files, and writes one: the
    check record of its project (P1255).
    """

    name = "check-design"
    summary = "Run every deterministic check and answer once."
    details = DETAILS
    arguments = (Argument(("--project",), "project", str,
                          "the folder the requirements file and the kept build (--keep) are in; every input is "
                          "discovered by convention and each resolved path is printed. The rules, parts and boards "
                          "come from the project the build reads: the nearest one up from the folder. A folder with no build, fab package, "
                          "requirements file or chosen board, and no input flag, is refused: could-not-run, exit 2 (P117). So is a folder whose "
                          "requirements file, or its project's, cannot be read or is refused by the build, and a project "
                          "whose boards/active.json cannot be read when no requirements file names the board", path_token=0),
                 Argument(("--boards",), "boards", str, "board definitions to verify against their vendor headers. Without it: the board that each requirements.json of the folder names, else the project's board. When none names a board with a definition: every board of the project, the shelf and spark's library", [], nargs="*"),
                 Argument(("--circuit",), "circuit", str, "the built netlist. " + built_circuit.REFUSED_HELP, path_token=0),
                 Argument(("--rules",), "rules", str, "the project's rules file", path_token=0),
                 Argument(("--package",), "package", str, "the exported fab package", path_token=0),
                 COMMON_ARGUMENTS["json"]._replace(help="for a caller that is not a person: one JSON document with the status, "
                                                   "`unmeasured` (how many ? lines the answer rests on) and each check's result"))
    effects = (READS, WRITES)
    summary_on_page = "spark checks the built circuit against the facts of the board, its parts and your rules. It costs nothing."
    #: The dests that a frontend serving one project neither lists nor takes (P1721): the inputs are found from the project by convention, and a path of one's own reads any file.
    unset_in_step = ("boards", "circuit", "rules", "package")
    json_renderer = JsonDocument
    #: The keys of a normal answer; a refusal holds `tool`, `status` and `reason` only.
    #: `counts_on_page` (a run with nothing to count has none) and `firmware_button_on_page` (only after a problem) are keys of some answers, as DETAILS says.
    data_keys = ("tool", "status", "unmeasured", "resolved", "results", "project", "verdict_on_page", "written", "not_written")

    def effects_of(self, values):
        """With no `--project` a run writes no record, so it only reads."""
        return self.effects if values.get("project") else (READS,)

    def written_project(self, values):
        """The project whose check record a run writes (`record_target`), so the core writes its page again, or None."""
        checked = CheckedFolder.named(values.get("project"))[0]
        if record_project(checked)[0] is None:
            return None
        return record_target(checked, check.inputs_for(values, checked)[0])[0]

    def run(self, project=None, *, outside, **paths):
        """Every check over `project` and `paths` (boards, circuit, rules, package, each a plain value), its answer saved (`save_answer`)."""
        said, inputs, checked = check.every_check(project, **paths)
        if "reason" in said:
            findings = [Finding.of(COULD_NOT_RUN, None, said["reason"].code, str(said["reason"]))]
            if said["reason"].code in UNCHECKED_ON_PAGE:  # a stale build: the page draws its words, never the path or the command
                findings = [findings[0]._replace(on_page=(line_on_page(said["reason"]), STALE_BUILD_FIX))]
        else:
            findings = page_findings(check.findings_of(said["results"]), said["results"])  # P1790: the page's words beside the chat's
            said = with_page_words(said, inputs)
        steps = (check_step(project, FIRMWARE_STEP_WHY),) if project else ()  # P1790: the screen's next button
        result = OperationResult(said, findings, steps, lines=check.render_every_check(said, project).split("\n"))
        return result if "reason" in said else self.save_answer(result, checked, inputs, outside)

    def save_answer(self, result, checked, inputs, outside):
        """`result` with `data.written` and `data.not_written` (P1255): its status and `record_lines` saved in the check
        record of the project `record_project` names, over the inputs `record_inputs` names, at `outside.clock`'s time
        (`check_record.answer_saved`). With no record, `not_written` is the sentence that says why, a note and a line
        too, or None for a run that writes none and says nothing."""
        project, names, why = record_target(checked, inputs)
        if project is None:
            said = answer_not_saved(result, record_file(self.name), why)
            return said._replace(data=dict(said.data, not_written=why))
        answer = {"status": result.status(), "data": record_data(result.data["results"]), "lines": record_lines(result.findings, result.data["results"], result.data["unmeasured"])}
        saved, why = answer_saved(CheckRecordStore(project, self.name), result, names, stamp(outside.clock.now()), answer)
        return saved._replace(data=dict(saved.data, not_written=why))
# --- end MVP ---
