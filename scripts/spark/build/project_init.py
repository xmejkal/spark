"""
`init-project` as an Operation on the core (P1419 #2036): everything a project needs before any check can run, with
nothing guessed. The library is `project_setup` (P705), `ai_files`, `ignore_list` and `record_home`; this holds the run
in today's order, and `init_project.py` is its CLI. `init_step` is the flow's brief step, which names this op.

    InitProject().run(outside=..., project=..., board=..., circuit=..., force=..., answers=...)
        ->  data: project, board, rails, unanswered, written
"""

from collections import namedtuple
from pathlib import Path

from spark.build import ai_files, build_codes, ignore_list
from spark.build.project_setup import (NOTHING_TO_DO, PROJECT_TEMPLATE, answers_in, board_differs, boards_offered, design_in,
                                       find_circuit, nets_in, package_file, rules_for, unanswered_fields, why_board_refused,
                                       why_project_refused, write, write_brief)
from spark.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, RUNS, WRITES, Argument, Operation
from spark.core.outcomes import COULD_NOT_RUN, PROBLEMS
from spark.core.privacy import PastedLine
from spark.core.result import Finding, NextStep, OperationResult, Refusal
from spark.design import footprint_emitter
from spark.records import store
from spark.records.paths_privacy import paths_privacy
from spark.sourcing import record_home

# --- MVP ---
#: init's sentence and its details (P1099): the refusal is init's with or without --board (the PR review's RF3).
SUMMARY = "Create the files every check and reviewer needs, with nothing guessed."
DETAILS = ("It is refused, with nothing written, when boards/active.json cannot be opened, is a folder or is a dangling link "
           "(P1099).")
#: The --board help (P988 review): init writes the selection, and requirements.json's board wins when it names one (D35).
BOARD_HELP = ("board id to write in boards/active.json, the selection. When requirements.json names a board, that board "
              "wins (D35), and init says so. Omit it to see what is available")
#: The --answers help. The commit and its way back are P1027's, slice 2.
ANSWERS_HELP = ("a JSON object with the brief's answers in the person's words — goal, must, prefer, sellers, decided — merged "
                "into project.json: what it states wins (a list replaces the list, so give the whole list; an empty list is a "
                "statement), what it leaves out or states as null is kept; when project.json already says it, exit 0. When git "
                "holds project.json with no other change, on a branch, the write is one commit, and git revert --no-edit <sha> "
                "takes it back (newest first)")
FORCE_HELP = ("work on files that exist too: merge what is derived into rules.json (answers stay), rewrite project.json only "
              "if it has no answers, set boards/active.json when --board names one; package.json is never rewritten")
#: The lines of the text view, today's prints (init_project.py before P1419).
HEADING_LINE, NOTE_LINE = "spark init in %s", "  %s"
RAILS_LINE = "  named %d rail(s) from %s"
NO_RAILS_LINE = "  no built design found, so the rails are empty — build, then re-run with --force"
NO_BOARD_LINE = "  no board chosen. Available: %s"
UNANSWERED_LINE = ("\n%d field(s) nobody has answered. Nothing here is guessed, and a check reading a null\nreports it as "
                   "unverifiable rather than passing it:\n")
FIELD_LINE = "  %s  %s"
#: Value: what the writes of one run said: the notes, the brief's paths written (`written`), every file under the project
#: the run wrote (`would`, in the project's own form), the circuit and its nets, the two designs' Refusal or None, whether
#: the AI files and the ignore list changed, and the fields nobody answered.
InitFiles = namedtuple("InitFiles", "notes written would circuit nets ambiguous ai_did ignore_did unanswered")


def refused_answer(refusal):
    """The answer of a refusal: one could-not-run Finding with its code, and its raw sentence on stderr (privacy.py: a
    line the person opens keeps its path)."""
    return OperationResult(None, [Finding.of(COULD_NOT_RUN, None, refusal.code, str(refusal))], diagnostics=[PastedLine(refusal)])


def note_line(note):
    """A note as its line of the text view: a PastedLine stays one, so its path stays real."""
    return PastedLine(NOTE_LINE % note) if isinstance(note, PastedLine) else NOTE_LINE % note


def init_step(project, answers, why, env):
    """The flow's brief step (phase_steps.brief_step): init-project with `--answers`, on the person's yes."""
    argv = ["--project", str(project), "--answers", answers]
    return NextStep(InitProject.name, argv, why, (READS, RUNS, WRITES), True, None, env)


class InitProject(Operation):
    """
    Operation: set a project up, as /spark:init does: the rules and the brief, the package file, the AI files, spark's
    section of the .gitignore, the projects list and, with --board, the selection. It asks git on every run, and with
    --answers commits the brief, so it runs a program. A refusal before any write writes nothing; a board nobody has is
    refused after the files, as before. Every value it cannot know stays null, and the unanswered fields are its data.
    """

    name = "init-project"
    summary = SUMMARY
    details = DETAILS
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project to set up (default: here)"),
                 Argument(("--board",), "board", str, BOARD_HELP),
                 Argument(("--circuit",), "circuit", Path, "a built netlist to name the rails from"),
                 Argument(("--force",), "force", bool, FORCE_HELP),
                 Argument(("--answers",), "answers", Path, ANSWERS_HELP, metavar="FILE"),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, RUNS, WRITES)
    data_keys = ("project", "board", "rails", "unanswered", "written")
    privacy_for = staticmethod(paths_privacy)

    def run(self, *, outside, **given):
        project = Path(given.get("project") or ".").resolve()
        refusal, answers = self._before(project, given)
        if refusal:
            return refused_answer(refusal)
        files = self._files(project, given, answers)
        refusal, board_notes, wrote = self._board(project, given)
        if refusal:
            return refused_answer(refusal)
        return self._answer(project, given, files._replace(would=files.would + wrote), board_notes)

    def _before(self, project, given):
        """(the Refusal, or None, and the parsed answers or None): the checks before anything is written."""
        if (refused := why_project_refused(project)):
            return refused, None
        answers = answers_in(Path(given["answers"]), project / ".spark" / "project.json") if given.get("answers") else None
        if isinstance(answers, Refusal):  # before the projects list, so a refused run changes nothing
            return answers, None
        return None, answers

    def _files(self, project, given, answers):
        """The InitFiles of the writes, in today's order: the projects list, the rules and the brief, the package file,
        the AI files and the ignore list."""
        try:
            listed = record_home.listing_notes(project)
        except store.StoreError as refused:
            listed = ["not on your projects list: %s" % refused]
        circuit = given.get("circuit")
        circuit, ambiguous = (circuit, None) if circuit else find_circuit(project)
        nets = nets_in(circuit)
        part_list, notes = design_in(project)
        notes += listed
        if ambiguous:
            notes.append(PastedLine(ambiguous))
        unstated, written = [], []
        for path, payload, brief, merge in ((project / ".spark" / "rules.json", rules_for(nets, part_list), False, True),
                                            (project / ".spark" / "project.json", PROJECT_TEMPLATE, True, False)):
            did, note = (write_brief(path, answers, Path(given["answers"]).name) if brief and answers is not None
                         else write(path, payload, given.get("force"), brief=brief, merge=merge, unstated=unstated))
            notes += [note] if isinstance(note, str) else note
            written += [path] if did else []
        package_did, package_note = write(project / "package.json", package_file(project), force=False)
        notes.append(package_note)
        notes.extend(unstated)
        unanswered, unread = unanswered_fields(project)
        notes.extend(unread)
        ai, ignore = ai_files.AiFiles(project), ignore_list.IgnoreList(project)
        (ai_did, ai_notes), (ignore_did, ignore_notes) = ai.write(), ignore.write()
        notes.extend(ai_notes + ignore_notes)
        would = [str(path.relative_to(project)) for path in written] + (["package.json"] if package_did else [])
        would += ai.changed + ([ignore_list.NAME] if ignore_did else [])
        return InitFiles(notes, written, would, circuit, nets, ambiguous, ai_did, ignore_did, unanswered)

    def _board(self, project, given):
        """(the Refusal, or None, the board's notes, the selection's path when it was written): after the files, as before."""
        board = given.get("board")
        if not board:
            return None, [], []
        if (refused := why_board_refused(board, project)):
            return refused, [], []
        did, note = write(project / "boards" / "active.json", {"schema": 1, "board": board}, given.get("force"))
        notes = []
        notes += [note] + board_differs(project)
        stop = footprint_emitter.footprint_stop(board, project)  # F12: said where a board is chosen, never refused
        notes += ["board %s: %s" % (board, stop)] if stop else []
        return None, notes, ["boards/active.json"] if did else []

    def _answer(self, project, given, files, board_notes):
        """The answer: today's lines, the notes for --json, nothing to do as a problem, two designs as could-not-run."""
        board, answers = given.get("board"), given.get("answers")
        notes = files.notes + board_notes
        lines = [HEADING_LINE % project] + [note_line(note) for note in notes]
        lines.append(RAILS_LINE % (len(files.nets), Path(files.circuit).name) if files.circuit else NO_RAILS_LINE)
        lines += [] if board else [NO_BOARD_LINE % boards_offered(project)]
        if files.unanswered:
            lines += [UNANSWERED_LINE % len(files.unanswered)] + [FIELD_LINE % pair for pair in files.unanswered]
        written, ai_did, ignore_did, ambiguous = files.written, files.ai_did, files.ignore_did, files.ambiguous
        data = {"project": str(project), "board": board, "rails": list(files.nets),
                "unanswered": [{"file": name, "field": field} for name, field in files.unanswered], "written": files.would}
        nothing = not written and not board and not ai_did and not ignore_did and answers is None
        if nothing:  # with --answers the brief says it: done
            lines.append(NOTHING_TO_DO)
            findings = [Finding.of(PROBLEMS, None, build_codes.NOTHING_TO_DO, NOTHING_TO_DO.strip())]
        else:  # W1: the rails are unseeded and the status says so, though everything else was written
            findings = [Finding.of(COULD_NOT_RUN, None, ambiguous.code, str(ambiguous).split("\n", 1)[0])] if ambiguous else []
        return OperationResult(data, findings, lines=lines, notes=[str(note) for note in notes])
# --- end MVP ---
