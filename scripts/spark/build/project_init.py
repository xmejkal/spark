"""
`init-project` as an Operation on the core (P1419 #2036): everything a project needs before any check can run, with
nothing guessed. The library is `project_setup` (P705), `ai_files`, `ignore_list` and `record_home`; this holds the run
in today's order, and `init_project.py` is its CLI. `project_setup.init_step` is the flow's brief step, which names this op.

    InitProject().run(outside=..., project=..., board=..., circuit=..., force=..., answers=..., dry_run=...)
        ->  data: project, board, rails, unanswered, written, would_write, dry_run

A dry run (P1143 #1678) writes nothing: no file, no link, no line in the repository's exclude file, no projects list and
no commit. Each writer has a dry mode that says what a run changes; `would_say` turns its past tense into `would`. Its
next is the same run without --dry-run, which needs the person's yes.
"""

import shlex
from collections import namedtuple
from pathlib import Path

from spark.build import ai_files, build_codes, ignore_list
from spark.build.project_refusals import NOTHING_TO_DO, board_differs, boards_offered, why_board_refused, why_project_refused
from spark.build.project_setup import GOAL_FLAG, INIT_PROJECT, PROJECT_TEMPLATE, answers_in, design_in, find_circuit, goal_in, nets_in, package_file, rules_for, stale_unseeded, unanswered_fields, write, write_brief
from platform_base.core.errors import SparkError, refusal_line
from platform_base.core.operation import COMMON_ARGUMENTS, JSON_DEST, READS, RUNS, WRITES, Argument, Operation
from platform_base.core.outcomes import COULD_NOT_RUN, PROBLEMS
from platform_base.core.replies import EITHER, VALUE, Question, RepliesStore, needs_reply_findings
from platform_base.core.privacy import PastedLine
from platform_base.core.result import Finding, NextStep, OperationResult, Refusal
from spark.design import built_circuit, footprint_emitter
from spark.records import store
from spark.records.brief import NAME_KEY, Brief
from spark.records import spark_store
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
ANSWERS_HELP = ("a JSON object with the brief's answers in the person's words — name, goal, must, prefer, sellers, decided — merged "
                "into project.json: what it states wins (a list replaces the list, so give the whole list; an empty list is a "
                "statement), what it leaves out or states as null is kept; when project.json already says it, exit 0. When git "
                "holds project.json with no other change, on a branch, the write is one commit, and git revert --no-edit <sha> "
                "takes it back (newest first)")
#: The --goal and --new helps (#3189): what a chat with no file and no terminal needs to start a project.
GOAL_HELP = ("the project's goal in the person's words, written as the brief's goal; it wins over a goal in --answers")
NEW_HELP = "make the project folder when it is missing; the folder it goes in must exist"
#: The project's name is asked once, never guessed (P1616): its question and its replies' help (the key is `brief.NAME_KEY`).
NAME_QUESTION = Question(NAME_KEY, "What do you call this project? Its name is the page's title, after Breadboard.", VALUE, EITHER,
                         answer_form="a short name in your words", example="<the project's name>")
ASK_NAME_HELP = ("ask for the project's name when the brief and --answers hold none: needs_reply, exit 2, and the question is in "
                 ".spark/research-replies.json. A plain run asks nothing; "
                 "init never guesses a name, and a dry run asks nothing")
REPLIES_HELP = ("the replies file that the --ask-name run wrote (.spark/research-replies.json): its filled `project.name` is written "
                "as the brief's name. Giving it asks for the name too")
FORCE_HELP = ("work on files that exist too: merge what is derived into rules.json (answers stay), rewrite project.json only "
              "if it has no answers, set boards/active.json when --board names one; package.json is never rewritten")
#: The lines of the text view, today's prints (init_project.py before P1419).
HEADING_LINE, NOTE_LINE = "spark init in %s", "  %s"
RAILS_LINE = "  named %d rail(s) from %s"
UNSEEDED_LINE = "  the rails were not named: see the line above"
NO_RAILS_LINE = "  no built design found, so the rails are empty: the build names them"
NO_BOARD_LINE = "  no board chosen. Available: %s"
UNANSWERED_LINE = ("\n%d field(s) nobody has answered. Nothing here is guessed, and a check reading a null\nreports it as "
                   "unverifiable rather than passing it:\n")
FIELD_LINE = "  %s  %s"
#: A dry run's heading and last line, the why of its next step (P1419, P1143), and each past tense a writer's note starts
#: with, as a dry run says it.
DRY_HEADING_LINE = "spark init in %s (a dry run: nothing is written)"
DRY_LAST_LINE = "to write: run the same command without --dry-run"
DRY_WHY = "write what the dry run named, on the person's yes"
WOULD = {"wrote": "would write", "rewrote": "would rewrite", "added": "would add", "linked": "would link",
         "merged": "would merge"}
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


def would_say(note):
    """`note` as a dry run says it: a first word of WOULD becomes `would` and the verb. A PastedLine stays one."""
    first, _, rest = note.partition(" ")
    if first not in WOULD:
        return note
    said = "%s %s" % (WOULD[first], rest)
    return PastedLine(said) if isinstance(note, PastedLine) else said


def yes_argv(project, given):
    """The argv of the run that a dry run names: its own values without --dry-run, each path made whole."""
    argv = ["--project", str(project)] + (["--board", given["board"]] if given.get("board") else [])
    argv += ["--circuit", str(Path(given["circuit"]).resolve())] if given.get("circuit") else []
    argv += ["--force"] if given.get("force") else []
    argv += ["--new"] if given.get("new") else []
    argv += ["%s=%s" % (GOAL_FLAG, given["goal"])] if given.get("goal") else []  # one token: a goal may start with a dash
    return argv + (["--answers", str(Path(given["answers"]).resolve())] if given.get("answers") else [])


class InitProject(Operation):
    """
    Operation: set a project up, as /spark:init does: the rules and the brief, the package file, the AI files, spark's
    section of the .gitignore, the projects list and, with --board, the selection. It asks git on every run, and with
    --answers commits the brief, so it runs a program. A refusal before any write writes nothing; a board nobody has is
    refused after the files, as before, but with --new before the folder is made. Every value it cannot know stays null, and the unanswered fields are its data.
    A dry run only reads and asks git: its data names the files a run writes, and its next is that run.
    """

    name = INIT_PROJECT
    serves = ("story-install-and-start",)
    summary = SUMMARY
    details = DETAILS
    arguments = (COMMON_ARGUMENTS["project"]._replace(help="the project to set up (default: here)"),
                 Argument(("--board",), "board", str, BOARD_HELP),
                 Argument(("--circuit",), "circuit", Path, "a built netlist to name the rails from"),
                 Argument(("--force",), "force", bool, FORCE_HELP),
                 Argument(("--answers",), "answers", Path, ANSWERS_HELP, metavar="FILE"),
                 Argument((GOAL_FLAG,), "goal", str, GOAL_HELP, metavar="TEXT"),
                 Argument(("--new",), "new", bool, NEW_HELP),
                 Argument(("--dry-run",), "dry_run", bool, "say what init is going to write, and write nothing"),
                 Argument(("--ask-name",), "ask_name", bool, ASK_NAME_HELP),
                 COMMON_ARGUMENTS["replies"]._replace(help=REPLIES_HELP),
                 COMMON_ARGUMENTS[JSON_DEST])
    effects = (READS, RUNS, WRITES)
    # P1939: every run, a dry one too, asks git in the folder, and git can read the folder's own config.
    runs_project_code = True
    data_keys = ("project", "board", "rails", "unanswered", "written", "would_write", "dry_run", "open")
    privacy_for = staticmethod(spark_store.privacy_for)

    def effects_of(self, values):
        return (READS, RUNS) if values.get("dry_run") else self.effects

    def run(self, *, outside, **given):
        project = Path(given.get("project") or ".").resolve()
        refusal, answers = self._before(project, given)
        if refusal:
            return refused_answer(refusal)
        if given.get("new") and not given.get("dry_run"):
            try:
                project.mkdir(exist_ok=True)
            except OSError as why:
                return refused_answer(Refusal("%s cannot be made: %s" % (project, why.strerror or why), build_codes.NO_PROJECT_FOLDER))
        asked = self._name(project, given, answers)
        if isinstance(asked, OperationResult):
            return asked
        files = self._files(project, given, asked)
        refusal, board_notes, wrote = self._board(project, given)
        if refusal:
            return refused_answer(refusal)
        return self._answer(project, given, files._replace(would=files.would + wrote), board_notes)

    def _before(self, project, given):
        """(the Refusal, or None, and the parsed answers or None): the checks before anything is written."""
        if (refused := why_project_refused(project, new=given.get("new"))):
            return refused, None
        if given.get("new") and given.get("board") and (refused := why_board_refused(given["board"], project)):
            return refused, None  # before the folder is made, so a refused start leaves no project (#3189)
        answers = answers_in(Path(given["answers"]), project / ".spark" / "project.json") if given.get("answers") else None
        if isinstance(answers, Refusal):  # before the projects list, so a refused run changes nothing
            return answers, None
        if given.get("goal") is not None:
            answers = goal_in(given["goal"], answers, project / ".spark" / "project.json")
            if isinstance(answers, Refusal):
                return answers, None
        return None, answers

    def _name(self, project, given, answers):
        """The answers with the project's name in them, or the OperationResult of the open question (P1616). A name in the answers
        or in the brief asks nothing, a dry run asks nothing, and a plain run asks nothing, as before: only --ask-name or
        --replies ask. A filled reply is the name, written by `write_brief`. With none, nothing is written, the question is in
        the replies file, and the next step is this run with --replies. The terminal is not asked (a later card)."""
        if given.get("dry_run") or not (given.get("ask_name") or given.get("replies")) or (answers or {}).get("name") \
                or Brief.from_project(project).name:
            return answers
        try:
            reply = RepliesStore(given["replies"]).load().get(NAME_KEY) if given.get("replies") else None
        except SparkError as refusal:  # a replies file that cannot be read: its finding, and the core's refusal line with its fix (P913)
            return refused_answer(refusal)._replace(diagnostics=[refusal_line(refusal)])
        if reply is not None and isinstance(reply.value, str) and reply.value.strip():
            return dict(answers or {}, name=reply.value.strip())
        path = Path(given["replies"]) if given.get("replies") else RepliesStore.for_project(project).path
        RepliesStore(path).dump([NAME_QUESTION])
        argv = yes_argv(project, given) + ["--replies", str(path)]  # the next step keeps --answers, --board, --circuit and --force
        line = "init_project.py --project %s" % project
        line += " " + shlex.quote("%s=%s" % (GOAL_FLAG, given["goal"])) if given.get("goal") else ""
        data = {"project": str(project), "board": given.get("board"), "rails": [], "unanswered": [], "written": [], "would_write": [],
                "dry_run": False, "open": [NAME_QUESTION.to_dict()]}
        findings = needs_reply_findings([NAME_QUESTION], path, line)
        return OperationResult(data, findings,
                               [NextStep(INIT_PROJECT, argv, "init again with the name", (READS, RUNS, WRITES), True)],
                               lines=[text for each in findings for text in (each.sentence, "  " + each.fix)])

    def _files(self, project, given, answers):
        """The InitFiles of the writes, in today's order: the projects list, the rules and the brief, the package file,
        the AI files and the ignore list."""
        dry_run = given.get("dry_run")
        try:
            listed = record_home.listing_notes(project, dry_run=dry_run)
        except store.StoreError as refused:
            listed = ["not on your projects list: %s" % refused]
        circuit = given.get("circuit")
        circuit, ambiguous = (circuit, None) if circuit else find_circuit(project)
        # ambiguous: why the rails are unseeded: two designs, or a stale build (P2133)
        if circuit and given.get("circuit") and (stale := built_circuit.build_refusal(circuit)):
            circuit, ambiguous = None, stale_unseeded(stale)
        nets = nets_in(circuit)
        part_list, notes = design_in(project)
        notes += listed
        if ambiguous:
            notes.append(PastedLine(ambiguous))
        unstated, written = [], []
        source = given.get("answers") or given.get("replies")
        source = " and ".join(([Path(source).name] if source else []) + ([GOAL_FLAG] if given.get("goal") else []))
        for path, payload, brief, merge in ((project / ".spark" / "rules.json", rules_for(nets, part_list), False, unstated),
                                            (project / ".spark" / "project.json", PROJECT_TEMPLATE, True, None)):
            did, note = (write_brief(path, answers, source, dry_run) if brief and answers is not None
                         else write(path, payload, given.get("force"), brief=brief, merge=merge, dry_run=dry_run))
            notes += [note] if isinstance(note, str) else note
            written += [path] if did else []
        package_did, package_note = write(project / "package.json", package_file(project), force=False, dry_run=dry_run)
        notes.append(package_note)
        notes.extend(unstated)
        unanswered, unread = unanswered_fields(project)
        notes.extend(unread)
        ai, ignore = ai_files.AiFiles(project, dry_run=dry_run), ignore_list.IgnoreList(project, dry_run=dry_run)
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
        did, note = write(project / "boards" / "active.json", {"schema": 1, "board": board}, given.get("force"), dry_run=given.get("dry_run"))
        notes = []
        notes += [note] + board_differs(project)
        stop = footprint_emitter.footprint_stop(board, project)  # F12: said where a board is chosen, never refused
        notes += ["board %s: %s" % (board, stop)] if stop else []
        return None, notes, ["boards/active.json"] if did else []

    def _answer(self, project, given, files, board_notes):
        """The answer: today's lines, the notes for --json, nothing to do as a problem, two designs as could-not-run. A dry
        run says `would`, ends with the line that says how to write, and names that run as its next step."""
        board, answers, dry_run = given.get("board"), given.get("answers"), bool(given.get("dry_run"))
        notes = [would_say(note) for note in files.notes + board_notes] if dry_run else files.notes + board_notes
        lines = [(DRY_HEADING_LINE if dry_run else HEADING_LINE) % project] + [note_line(note) for note in notes]
        lines.append(RAILS_LINE % (len(files.nets), Path(files.circuit).name) if files.circuit else UNSEEDED_LINE if files.ambiguous else NO_RAILS_LINE)
        lines += [] if board else [NO_BOARD_LINE % boards_offered(project)]
        if files.unanswered:
            lines += [UNANSWERED_LINE % len(files.unanswered)] + [FIELD_LINE % pair for pair in files.unanswered]
        written, ai_did, ignore_did, ambiguous = files.written, files.ai_did, files.ignore_did, files.ambiguous
        data = {"project": str(project), "board": board, "rails": list(files.nets),
                "unanswered": [{"file": name, "field": field} for name, field in files.unanswered],
                "written": [] if dry_run else files.would, "would_write": files.would if dry_run else [], "dry_run": dry_run, "open": []}
        nothing = not written and not board and not ai_did and not ignore_did and answers is None and given.get("goal") is None
        steps = []
        # W1: the rails are unseeded and the status says so, though everything else was written; it stays first when nothing is new (P2133)
        findings = [Finding.of(COULD_NOT_RUN, None, ambiguous.code, str(ambiguous).split("\n", 1)[0])] if ambiguous else []
        if nothing:  # with --answers or --goal the brief says it: done
            lines.append(NOTHING_TO_DO)
            findings.append(Finding.of(PROBLEMS, None, build_codes.NOTHING_TO_DO, NOTHING_TO_DO.strip()))
        if dry_run and not nothing:
            lines.append(DRY_LAST_LINE)
            steps = [NextStep(INIT_PROJECT, yes_argv(project, given), DRY_WHY, (READS, RUNS, WRITES), True)]
        return OperationResult(data, findings, steps, lines=lines, notes=list(notes))
# --- end MVP ---
