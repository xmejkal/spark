"""
Every deterministic check, in one call, with one answer.

    check_all.py --circuit dist/board/circuit.json --rules .spark/rules.json

There were seven checks in this plugin and the review loop invoked one of them. That is the
predictable outcome of a skill listing commands: the list is written once and the scripts keep
arriving. So the list lives here, next to the scripts, and everything else asks this.

WHAT IT IS FOR
A caller that is not a person. One command, one JSON document, one exit code — so an agent can
run the whole deterministic half of a review without knowing what the deterministic half
contains, and so adding a check does not mean editing a skill.

THE DISTINCTION THAT MATTERS
Three outcomes, not two, and the third is the one that gets lost:

  ok             it ran and found nothing
  problems       it ran and found something
  could-not-run  it was given what it needs and still could not look

and separately `skipped`, for a check whose inputs were not offered at all. Those last two are
routinely conflated, and the conflation is dangerous in one direction only: a check that could
not look reports zero problems, which reads exactly like a clean board. An eval on this project
once scored zero on every run because its fixtures were outside the sandbox, and the obvious
reading was that the reviewer did not work.

So `skipped` is silent about the board and does not by itself fail the run, because you chose not
to run it. `could-not-run` exits non-zero, because you asked and got no answer.

**With one exception, and it overturns the simpler rule above.** If EVERY check was skipped, the
run exits non-zero as well. "I asked for nothing and was told everything is fine" is the cleanest
form of the failure this file exists to prevent, and it is exactly what an agent gets when it
builds its command wrong — which is not hypothetical: an earlier `spark-review` skill named two
inputs by hand and left two of the checks permanently unasked. The skill now runs
`check_all.py --project .`, which discovers all of them. Five checks running clean will and should exit
0; only the all-skipped case is caught here.
"""

import json
from pathlib import Path

from spark.records import board_records, records_codes
from spark.build import build_record
from spark.design import built_circuit, fab, loader, power_rails
from spark.checks import check_codes
from spark.checks.checked_folder import FOLDER, PROJECT, CheckedFolder
from spark.core.outcomes import OK, PROBLEMS, COULD_NOT_RUN, SKIPPED, answer
from spark.core.result import Finding, Refusal


class Check:
    """
    One deterministic check, and what it needs to run.

    `needs` names the inputs; a check whose inputs were not supplied is SKIPPED rather than
    passed, and says so, because "I was not asked" and "I found nothing" are different.
    """

    def __init__(self, name, needs, what):
        self.name, self.needs, self.what = name, needs, what

    def run(self, inputs, ambiguous=None):
        ambiguous = ambiguous or {}
        unchosen = [need for need in self.needs if need in ambiguous]
        if unchosen:
            # NOT skipped. The input exists — twice — and nothing decided between them, so this
            # check did not look. Saying "not asked" would be a check that could not look reading
            # as one that was never wanted.
            return {"check": self.name, "status": COULD_NOT_RUN, "what": self.what,
                    "reason": Refusal("; ".join("%s is ambiguous: %s — %s" % (need, ", ".join(ambiguous[need]),
                                                                               how_to_choose(need, ambiguous[need]))
                                                for need in unchosen), check_codes.INPUT_AMBIGUOUS)}
        missing = [need for need in self.needs if not inputs.get(need)]
        if missing:
            return {"check": self.name, "status": SKIPPED, "what": self.what,
                    "reason": "not given %s" % ", ".join(missing)}
        try:
            return dict({"check": self.name, "what": self.what}, **self.call(inputs))
        except fab.RulesError as refused:  # --- MVP --- (P455): one refusal of a rules file for every check that reads it
            return {"check": self.name, "status": COULD_NOT_RUN, "what": self.what,
                    "problems": [], "unchecked": [Refusal(str(refused), check_codes.RULES_REFUSED)]}
        except (Exception, SystemExit) as broken:  # noqa: BLE001
            # SystemExit is a BaseException, so `except Exception` let it straight past: one
            # check's missing file killed the other six and exited 1, which reads as "problems
            # found" — the opposite of what happened.
            return {"check": self.name, "status": COULD_NOT_RUN, "what": self.what,
                    "problems": [], "unchecked": [Refusal("%s: %s" % (type(broken).__name__, broken), check_codes.CHECK_CRASHED)]}


#: `answer` and `status_of` live in `outcomes` since P42, imported above: the rule they hold was
#: written out in six scripts and one copy was wrong. Every call site here is unchanged.


def circuit_of(inputs):
    """
    The built netlist, refusing one that is empty.

    A `tsci build` that failed part way leaves a file holding `[]`. Every check downstream then
    examines nothing, finds nothing, and reports `ok` — a clean bill of health for a board that
    was never built. The file existing is not the same as the board existing.
    """
    elements = json.loads(Path(inputs["circuit"]).read_text())
    if not elements:
        raise ValueError("%s holds no circuit elements — the build produced nothing, so there is "
                         "nothing to check" % Path(inputs["circuit"]).name)
    return elements


# Check siblings are IMPORTED inside the check that needs them (the design modules at the top, P1898). They
# were loaded by file path with `importlib`, which registers nothing in `sys.modules`: in one
# process this file's `parts` was not `emit_board`'s `parts`, and their `PartError` classes
# were different objects, so an `except` for one could not catch the other. Audit A7.
class RulesCheck(Check):
    def call(self, inputs):
        from spark.checks import rules_check
        circuit = circuit_of(inputs)  # refuse an empty netlist before comparing anything against it
        supplies = power_rails.supply_nets(matched_design_in(inputs.get("project"), circuit)[0])  # P1898: the nets the records say supply
        result = rules_check.compare(inputs["circuit"], inputs["rules"], supplies)
        if result["status"] == "could-not-run":
            return answer(unchecked=[result.get("reason") or "no reason given"])
        # The subject is the finding: "connects to nothing" four times over named nothing a
        # person could act on (irrigation diary I10).
        # P204: a pin the board's internal pull-up holds is the firmware's to set, and no netlist shows it.
        rules = fab.read_rules(inputs["rules"])  # --- MVP --- (P455): unreachable on a bad file, compare ran first
        return dict(answer(problems=["[%s] %s: %s" % (p["rule"], p["subject"], p["detail"]) for p in result.get("problems", [])],
                           unmeasured=["%s: held up by the board's internal pull-up, which the firmware sets and no netlist "
                                       "shows" % ".".join(pin) for pin in rules.get("pulled_by_firmware") or []],
                           unchecked=["[%s] %s: %s" % (p.rule, p.subject, p.detail) for p in rules_check.unread_supply_voltages(circuit, rules, supplies)]),
                    fixes=[p.get("fix") for p in result.get("problems", [])],  # P1790: each problem's own fix, in the order of `problems`
                    parts=[p["subject"].split(".")[0] if p["rule"] == "floating-input" else None for p in result.get("problems", [])])  # P1795: its component


class PhysicsCheck(Check):
    def call(self, inputs):
        from spark.checks import physics_check
        from spark.checks.physics_check import PROBLEM, NEEDS_MEASUREMENT, NOT_EXAMINED
        circuit = circuit_of(inputs)
        design, notes = matched_design_in(inputs.get("project"), circuit)
        loads = power_rails.rail_loads(design.parts, design.board) if design else None
        findings = physics_check.run(circuit, fab.read_rules(inputs["rules"]), loads, design.signals if design else None, power_rails.supply_nets(design))  # --- MVP --- (P455)

        def of(severity):
            return ["%s: %s" % (f.subject, f.detail)
                    for f in findings if f.severity == severity]

        # `could-not-run` findings were dropped on the floor here — an unknown I2C bus speed made
        # the rise-time rule unanswerable and the check still printed a tick with no note at all.
        # A rail the records could not be summed for is unchecked, and says why (P52).
        return dict(answer(problems=of(PROBLEM), unchecked=of(COULD_NOT_RUN) + ([] if loads is not None else notes),
                           unmeasured=of(NEEDS_MEASUREMENT) + of(NOT_EXAMINED)), fixes=[f.fix for f in findings if f.severity == PROBLEM])


def placeholder_components_in(project):
    """
    Components in this project whose footprint is a stand-in, by emitted name.

    Derived from the project's part records and requirements files with the GENERATOR's own
    functions — `requested_parts` for instance names, `placeholder_components` for the naming —
    so the checker is keyed by exactly the string that reached the netlist. Deriving the name a
    second time here would be one more copy of a rule to drift.

    Every requirements file is read, not one: `check_all` is handed one circuit and cannot know
    which requirements produced it. A name from another board simply matches nothing in this
    netlist, so the union is safe.

    Returns (names, notes). Each file is read on its own, through `loader` — the one the
    generator itself uses — and a file that cannot be read is a NOTE, not a reason to empty the
    list: before, one unreadable file made this return `()` under `except Exception`, and the
    check then measured every placeholder as if it were real without a word. A stand-in the
    check did not learn about is something the reader has to be told.
    """
    if not project:
        return (), []
    from spark.design import loader
    from spark.design import board_components
    names, notes = set(), []
    for requirements in sorted(Path(project).glob(board_records.REQUIREMENTS_GLOB)):
        try:
            # the file's own project, the one the build reads (P319)
            part_list = loader.parts_of(loader.read(requirements), loader.project_for(requirements))
            names |= set(board_components.placeholder_components(part_list))
        except loader.DesignError as broken:
            notes.append("%s could not be read, so any stand-in footprint it names was "
                         "measured as if real: %s" % (requirements.name, broken))
    return tuple(sorted(names)), notes


def matched_design_in(project, circuit):
    """
    The design behind THIS circuit, whose records give its rail loads (P52) and signals (P141), and why not.

    A project can hold several requirements files — the car and its remote — and `check_all` is
    handed one circuit. The design is the one every one of whose components is in this
    netlist; none or several is said, not guessed between. Returns (Design or None, notes). With
    no project at all nothing was asked of the records, the way `check_physics` alone asks nothing.
    """
    if not project:
        return None, []
    from spark.design import board_components
    present = {e.get("name") for e in circuit if e.get("type") == "source_component"}
    matched, notes = [], []
    for requirements in sorted(Path(project).glob(board_records.REQUIREMENTS_GLOB)):
        try:
            made = loader.load(requirements)  # the file's own project, the one the build reads (P319)
        except loader.DesignError as broken:
            notes.append("%s could not be read: %s" % (requirements.name, broken))
            continue
        names = {board_components.component_name(part) for part in made.parts}
        if names and names <= present:
            matched.append(made)
    if len(matched) != 1:
        return None, notes + ["%d requirements files describe this circuit, so no rail was "
                              "summed from the part records" % len(matched)]
    return matched[0], notes


class BuildCheck(Check):
    def call(self, inputs):
        from spark.checks import build_check
        from spark.checks.build_check import PROBLEM, ADVISORY
        placeholders, notes = placeholder_components_in(inputs.get("project"))
        # The project's own process, so a board house that can do less than this plugin's
        # default judges by ITS numbers rather than by these (P46).
        # Opportunistic, never required: without a rules file this judges by the plugin's own
        # defaults, which is the right answer and not a skip. Declaring `rules` among this
        # check's inputs made a project that has none skip buildability altogether.
        stated = inputs.get("rules")
        rules = fab.read_rules(stated) if stated else None  # --- MVP --- (P434): refused, naming the file, by `Check.run` (P455)
        findings = build_check.run(circuit_of(inputs), placeholders, rules=rules)

        def of(severity):
            return ["%s: %s" % (f.subject, f.detail)
                    for f in findings if f.severity == severity]

        # Split, for the same reason physics does: a rule that could not read an element has not
        # approved it, and folding the two together is what let 10 of 70 holes go unexamined
        # under a tick. An advisory — made as drawn, under what the board house recommends — is
        # said and does not fail (P57).
        return dict(answer(problems=of(PROBLEM), unchecked=of(COULD_NOT_RUN) + notes, unmeasured=of(ADVISORY)),
                    fixes=[f.fix for f in findings if f.severity == PROBLEM])


class VendorPinsCheck(Check):
    def call(self, inputs):
        from spark.checks import vendor_pins_check
        problems, unchecked, parts, unchecked_parts, looks = [], [], [], [], []
        for path in inputs["boards"]:
            result = vendor_pins_check.check_board(Path(path), offline=True, repo="")
            if result["status"] == "could-not-run":
                unchecked.append(Refusal("%s: %s" % (result["board"], result["reason"]), result["reason"].code))
                unchecked_parts.append(result["board"])  # P1827: the part of each unchecked item, in the order of `unchecked`
            else:
                problems += ["%s: %s" % (result["board"], p) for p in result.get("problems", [])]
                parts += [result["board"]] * len(result.get("problems", []))  # P1795: the part of each problem, in the order of `problems`
                looks += ["%s: %s" % (result["board"], note) for note in vendor_pins_check.notes({"by_number": result.get("by_number")})]  # P744: ask for a look
        # These went into `unmeasured` and the status stayed `ok`. In any project whose board
        # files are not this repo's, every board lands here — so the one check that looks outside
        # the project could never run there and always said it was fine.
        return dict(answer(problems=problems, unchecked=unchecked, unmeasured=looks), parts=parts, unchecked_parts=unchecked_parts)


class OrderCheck(Check):
    def call(self, inputs):
        from spark.checks import order_check
        try:
            rows = order_check.read_bom(Path(inputs["package"]))
        except order_check.PackageError as unreadable:  # --- MVP --- (P693): a package with no order is unchecked, not a crash
            return answer(unchecked=[Refusal(str(unreadable), unreadable.code)])
        problems = (order_check.check_duplicate_parts(rows)
                    + order_check.check_missing_parts(rows))
        unchecked = []
        if inputs.get("circuit"):
            circuit = Path(inputs["circuit"])
            # A typo'd --circuit used to drop the fatal-at-fab warnings in silence, because the
            # reader returned [] for a file it never opened.
            if circuit.is_file():
                circuit_of(inputs)
                problems += order_check.check_design_warnings(circuit)
            else:
                unchecked.append("no circuit at %s, so the design's own fab warnings were never "
                                 "read" % circuit)
        return answer(problems=problems, unchecked=unchecked)


#: Ordered by how much a miss costs, so the first thing a reader sees is the most expensive.
CHECKS = [
    VendorPinsCheck("vendor-truth", ["boards"],
                    "the board definition matches the vendor's own pin header"),
    BuildCheck("buildability", ["circuit"],
               "holes take their pins, packages hold their values"),
    OrderCheck("the-order", ["package"],
               "the fab package orders the parts the schematic specifies"),
    PhysicsCheck("physics", ["circuit", "rules"],
                 "the board obeys physics, not just itself"),
    RulesCheck("rules-vs-netlist", ["circuit", "rules"],
               "written rules hold in the design that was built"),
]


#: Where each input lives in a project laid out the usual way. Globs, first list wins.
#:
#: This exists so the caller has ONE argument. The command a skill documented named five paths,
#: and got two of them wrong: it globbed `boards/*.json`, which matches the selection file rather
#: than a board definition, and it never passed `--design` or `--firmware` at all — so the
#: flagship check was permanently unasked and the review still called itself complete.
CONVENTIONS = {
    "circuit": (FOLDER, list(loader.CIRCUIT_PATHS)),
    "rules": (PROJECT, [str(loader.RULES_PATH)]),
    "package": (FOLDER, ["*-gerbers.zip", "fab/*.zip"]),
}


#: {input: the sentence that says how to choose between its matches}. An input not here gets "name one with --<it>".
#: Two circuits are two boards, and spark handles one board per project today (P223, P318).
CHOOSING = {"circuit": loader.one_board_message}


def how_to_choose(need, matches):
    """What a person does when `need` has several matches (absolute paths)."""
    chooser = CHOOSING.get(need)
    return chooser(matches) if chooser else "name one with --%s" % need


def discover(checked):
    """
    Find each input by convention, and say what was found and what was looked for.

    Two rules keep auto-discovery from being worse than the explicit paths it replaces:

      * every resolved path is PRINTED. Silently picking up a stale artifact is the one way this
        makes things worse rather than better, and the BOM check has already been bitten by it.
      * a glob matching more than one file is AMBIGUOUS, not a coin toss. Two fab packages in a
        directory is exactly when checking the wrong one costs money.
    """
    found, notes, ambiguous = {}, [], {}
    project = checked.project
    if loader.is_library(project):
        notes.append("%-12s none up from here, so the parts and boards come from the plugin's library and there are "
                     "no rules" % PROJECT)
    elif checked.elsewhere():
        notes.append("%-12s %s (the project up from here, the one the build reads)" % (PROJECT, project))
    for name, (where, patterns) in CONVENTIONS.items():
        root = checked.root(where)
        matches = first_matches(root, patterns)
        if len(matches) == 1:
            found[name] = str(matches[0])
            notes.append("%-12s %s" % (name, matches[0].relative_to(checked.folder) if root == checked.folder else matches[0]))
        elif matches:
            # Recorded, not dropped. Leaving the input unset made every check that needed it report SKIPPED — "I was not
            # asked" — when the truth is "there were two of these and I refused to choose". On a two-board project that
            # turned six of seven checks off and still exited 0 with a top-level status of "ok", which is this tool's own
            # founding rule broken at the top level.
            # absolute, so the path a reason names works as the flag from any folder (P223); the note stays relative
            ambiguous[name] = [str(m.resolve()) for m in matches]
            notes.append("%-12s AMBIGUOUS, %d matches: %s — %s"
                         % (name, len(matches), ", ".join(str(m.relative_to(root)) for m in matches),
                            how_to_choose(name, ambiguous[name])))
        else:
            notes.append("%-12s not found (looked for %s)" % (name, ", ".join(patterns)))
    discover_boards(checked, found, notes)
    notes += ["%-12s %s" % ("circuit", e) for e in [build_record.earlier_dist(checked.folder)] if e and "circuit" in found]  # P816
    return found, notes, ambiguous


def first_matches(root, patterns):
    """Value: the files under `root` that the first pattern matching anything finds, sorted, or [] for none."""
    for pattern in patterns:
        matches = sorted(root.glob(pattern))
        if matches:
            return matches
    return []


def folder_boards(checked):
    """
    The ids of the folder's boards (P1325), as a list: each `*requirements.json` of the folder names one in its `board`
    (a folder can hold several, the car and its remote, as `matched_design_in` reads them), and a file that names none takes
    the project's board (D35, P988). The build of the folder reads the folder's own file (loader.py:466), so a
    sub-folder's board wins over its project's. Empty when no file and no project names a board. A requirements file
    that cannot be read, or the build refuses (signals, parts), or whose `board` is no text, is a DesignError with its
    own sentence.
    """
    marked = board_records.marked_board(checked.project)[0]
    boards = []
    for requirements in sorted(Path(checked.folder).glob(board_records.REQUIREMENTS_GLOB)):
        named = loader.read(requirements).get("board")
        if named is not None and not isinstance(named, str):
            raise loader.DesignError("%s holds %r where one board id belongs", requirements, named,
                                     code=records_codes.RECORD_FILE_BROKEN)
        boards.append(named or marked)
    return list(dict.fromkeys(board for board in boards or [marked] if board))


def boards_to_verify(checked, boards):
    """
    The ids of the boards vendor-truth verifies without `--boards` (P1325): those of `boards` (the folder's boards)
    that have a record, else every board available (the project's, the shelf's and the library's), as before. A shelf
    board the build never uses is no input.
    """
    every = board_records.available(checked.project)
    return sorted(board for board in boards if board in every) or every


def discover_boards(checked, found, notes):
    """
    Add the boards to verify for `checked` to `found` and say them in `notes`, both in place: the folder's boards that
    have a record, else every board of its project: the project's, the shelf's and the library's (P1325). The board library knows where board definitions are; a glob
    does not, and guessing is how the selection file ended up being checked against a vendor header it does not have.
    The folder's boards are read once. When every board was taken, or one of the folder's boards has no record, a second
    `boards` line gives the reason (`not resolved (...)`).
    """
    project = checked.project
    try:
        reason = None
        try:
            boards = folder_boards(checked)
        except (loader.DesignError, board_records.BoardError) as broken:  # the folder's own file says why
            boards, reason = [], broken
        ids = boards_to_verify(checked, boards)
        definitions = [str(board_records.definition_path(project, board_id)) for board_id in ids]
        if definitions:
            found["boards"] = definitions
            notes.append("%-12s %d definition(s): %s" % ("boards", len(definitions), ", ".join(ids)))
        if reason:
            raise reason
        for board in boards or [None]:
            board_records.definition_path(project, board)
    except Exception as broken:  # noqa: BLE001 - a project with no board chosen is a normal state
        notes.append("%-12s not resolved (%s)" % ("boards", broken))


def inputs_for(values, checked=None):
    """
    What each check will be given for `values` (the five `INPUTS` by name, plain values), and where each came from.

    An explicit flag always beats a convention, so `--project` is a starting point rather than a
    straitjacket: discover the usual layout, then let the caller correct any one of them. `checked` is the
    `CheckedFolder` of `--project`, found here when the caller has not found it.
    """
    explicit = {key: values[key] for key in INPUTS if values.get(key)}
    if not values.get("project"):
        return dict(values), [], {}
    discovered, resolved, ambiguous = discover(checked or CheckedFolder.at(values["project"]))
    # An explicit flag settles an ambiguity: that is what naming one is for.
    ambiguous = {name: matches for name, matches in ambiguous.items() if name not in explicit}
    return dict(discovered, **explicit), given_notes(resolved, explicit), ambiguous


#: The inputs whose `discover` note an explicit flag replaces: the conventions and the boards, never `project` or `json`.
GIVEN = tuple(CONVENTIONS) + ("boards",)
#: The five inputs of check_all, by name: the folder, then each input a flag can name. `json` is the frontend's.
INPUTS = ("project",) + GIVEN


def given_notes(notes, explicit):
    """`discover`'s notes with the line of each input an explicit flag names replaced in place, so the order stays, by
    the value as typed and `(given)`: the file checked, not the convention's (P783). A list is joined with ", ". A later
    note of that name is dropped (`discover_boards` can write two `boards` notes).
    """
    shown, done = [], set()
    for note in notes:
        name = note.split(" ", 1)[0]
        if name not in GIVEN or name not in explicit:
            shown.append(note)
        elif name not in done:
            value = explicit[name]
            shown.append("%-12s %s (given)" % (name, ", ".join(map(str, value)) if isinstance(value, list) else value))
            done.add(name)
    return shown


def run(inputs, ambiguous=None):
    return [check.run(inputs, ambiguous) for check in CHECKS]


def every_check(project=None, boards=(), circuit=None, rules=None, package=None):
    """(the dict `check_all.py --json` prints, the inputs after the flags' merge, the CheckedFolder) for the five inputs (P804,
    P1255): a refusal (`tool`, `status` could-not-run, `reason`) for no folder ({}, None), a folder with nothing to check (P117) or
    a stale build (P2120), else `tool`, `status`, `unmeasured`, `resolved`, `results` and `project` for a folder. Writes nothing."""
    checked, refusal = CheckedFolder.named(project)
    if refusal:
        return {"tool": "check_all", "status": COULD_NOT_RUN, "reason": refusal}, {}, None
    values = {"project": project, "boards": [boards] if isinstance(boards, str) else list(boards or ()), "circuit": circuit, "rules": rules, "package": package}
    inputs, resolved, ambiguous = inputs_for(values, checked)
    if checked and (empty := checked.nothing_to_check(dict(ambiguous, **inputs), any(values[name] for name in GIVEN))):
        return {"tool": "check_all", "status": COULD_NOT_RUN, "reason": empty}, inputs, checked
    circuit = inputs.get("circuit")  # an ambiguous circuit is no input, so it is refused by its own check
    if circuit and (stale := built_circuit.build_refusal(circuit)):  # shortcut: the four lone checks ask build_refusal themselves, so fold their calls in here when P2064 #2927 makes them Operations
        return {"tool": "check_all", "status": COULD_NOT_RUN, "reason": stale}, inputs, checked
    results = run(inputs, ambiguous)
    result = {"tool": "check_all", "status": verdict(results), "unmeasured": unmeasured_in(results),
              "resolved": resolved, "results": results}
    if checked:
        # the project the build reads (P319), as `loader.project_for` resolves it; null for none, never the plugin's own folder
        result["project"] = None if loader.is_library(checked.project) else str(checked.project.resolve())
    return result, inputs, checked


def render_every_check(result, project):
    """
    Renderer: the text `check_all.py` prints for `every_check`'s dict: the `[????] check_all` line for a refusal, else
    the inputs resolved from the folder `project`, when any, and `render` of the results.
    """
    if "reason" in result:
        return "  [????] check_all          %s" % result["reason"]
    # Printed every time, not on a flag. Silently picking up a stale artifact is the one
    # way discovery is worse than the five paths it replaces.
    resolved = ["  resolved from %s:" % project] + ["    %s" % note for note in result["resolved"]] + [""] if result["resolved"] else []
    return "\n".join(resolved + [render(result["results"])])


def result_lines(result):
    """Value: the lines a person reads for one check's result: its marker line, then its reason and items, unless skipped."""
    marker = {OK: "ok  ", PROBLEMS: "FAIL", COULD_NOT_RUN: "????",
              SKIPPED: "--  "}[result["status"]]
    lines = ["  [%s] %-18s %s" % (marker, result["check"], result["what"])]
    if result["status"] == SKIPPED:
        return lines
    if result.get("reason"):
        lines.append("           %s" % result["reason"])
    for problem in result.get("problems", []):
        lines.append("           - %s" % problem)
    for note in result.get("unchecked", []):
        lines.append("           ! %s" % note)
    for note in result.get("unmeasured", []):
        lines.append("           ? %s" % note)
    return lines


def render(results):
    lines = [line for result in results for line in result_lines(result)]

    problems = sum(len(r.get("problems", [])) for r in results)
    # A check that could not look is one whatever it carries: a could-not-run with only a reason
    # was counted as completed, and the RC car's three [????] read "4 completed, of 5" (B9).
    unchecked = [r["check"] for r in results if r["status"] == COULD_NOT_RUN or r.get("unchecked")]
    skipped = [r["check"] for r in results if r["status"] == SKIPPED]
    completed = [r for r in results if r["status"] != SKIPPED and r["check"] not in unchecked]

    lines.append("")
    if unchecked:
        lines.append("  %d check(s) could not look: %s" % (len(unchecked), ", ".join(unchecked)))
    if skipped:
        lines.append("  %d not asked for: %s" % (len(skipped), ", ".join(skipped)))

    # The last line is the one a hurried reader takes away, so it must never be able to say
    # less than happened. "Nothing found by the checks that ran" was true and useless when the
    # number of checks that ran was zero. An answer resting on `?` lines says how many (P108).
    unmeasured = unmeasured_in(results)
    resting = ", resting on %d ? line(s)" % unmeasured if unmeasured else ""
    if problems:
        lines.append("  %d problem(s)%s" % (problems, resting))
    elif not completed:
        lines.append("  nothing completed. This says nothing about the board.")
    elif unchecked or skipped:
        lines.append("  nothing found by the %d check(s) that completed, of %d%s"
                     % (len(completed), len(results), resting))
    else:
        lines.append("  nothing found by any of the %d checks%s" % (len(results), resting))
    return "\n".join(lines)


def unmeasured_in(results):
    """
    How many `?` lines the answer rests on (P108): values nobody has measured or verified,
    advisories, and what no physics rule examined (P141). The PO decided on 2026-10-05 that a null `max_current_a` stays a `?`, so an `ok`
    may rest on them, and the answer must then say how many. One line can name several figures,
    so this counts lines, and says so. A check that could not look rests nothing on its lines.
    """
    return sum(len(result.get("unmeasured", [])) for result in results
               if result["status"] in (OK, PROBLEMS) and not result.get("unchecked"))


def verdict(results):
    """The one answer, from the same rule the individual checks answer by."""
    if any(r.get("problems") for r in results):
        return PROBLEMS
    # Both, deliberately. Reading only the field trusts every call site to have filled it in, and
    # reading only the status trusts every call site to have set it — and the whole reason this
    # function exists is that one of them did not.
    if any(r.get("unchecked") or r["status"] == COULD_NOT_RUN for r in results):
        return COULD_NOT_RUN
    if all(r["status"] == SKIPPED for r in results):
        # Asking for nothing and being told "ok" is the cleanest version of the failure this
        # whole file exists to prevent.
        return COULD_NOT_RUN
    return OK


def findings_of(results):
    """The Findings by `verdict`'s rule (P804): problems for each check with problems, could-not-run for each that could not
    look or holds `unchecked`, whatever its own status, and could-not-run for the run when every check was skipped. The
    subject is the check's name, the sentence its reason or its first unchecked note."""
    findings = [Finding.of(PROBLEMS, r["check"], check_codes.CHECK_FOUND_PROBLEMS, "%d problem(s)" % len(r["problems"]))
                for r in results if r.get("problems")]
    findings += [Finding.of(COULD_NOT_RUN, r["check"], check_codes.CHECK_COULD_NOT_LOOK, str(r.get("reason") or (r.get("unchecked") or [r["what"]])[0]))
                 for r in results if r.get("unchecked") or r["status"] == COULD_NOT_RUN]
    nothing = [Finding.of(COULD_NOT_RUN, None, check_codes.NOTHING_ASKED, check_codes.NOTHING_ASKED.meaning)]
    return findings + (nothing if all(r["status"] == SKIPPED for r in results) else [])
