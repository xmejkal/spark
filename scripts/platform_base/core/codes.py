"""
The codes the core writes in an envelope item for every Operation (P442, W3-3), and `Code`, the value an area's table
holds a code as (P853). A leaf: it imports nothing. An area's own codes stay in its table (`spark/bench/board_codes.py`
for the bench); these are the ones `run_operation` and `run_cli` give whatever the Operation. `CODES` says each in one
sentence, as `board_codes.CODES` does, and `docs/guide/agents/json.md` names each. Each is a Code with its fix (P935):
a fix with `%` is a template its site fills, and a fix that differs in kind is a variant, another Code of the same word
and meaning, named after its parent. The variants here are the core's own contexts only; an area keeps its own.
"""

# --- MVP ---
class Code(str):
    """
    Value: a code, the word an agent decides on, with its `meaning` (what the code says in one sentence) and its `fix`
    (what to do), so a Finding and a SparkError take the fix from the code (P853). It is a str, so a key, a comparison
    and the JSON stay as they were. A Finding's `sentence` is the text of one case, never the code's meaning.
    """

    def __new__(cls, word, meaning, fix):
        code = super().__new__(cls, word)
        code.meaning, code.fix = meaning, fix
        return code

    def __getnewargs__(self):
        """The arguments copy, deepcopy and pickle make the Code again with."""
        return str(self), self.meaning, self.fix


def fix_of(code, fix=None):
    """`fix` when it is given, else the fix `code` holds: the one rule of `Finding.of` and `SparkError`. A TypeError that
    names the code when a plain str or a Code whose fix is a template (it holds `%`, P935) comes with no fix, so a raw
    `%s` never reaches the JSON."""
    if fix is not None:
        return fix
    if not isinstance(code, Code):
        raise TypeError("the code %r holds no fix: give fix=, or make it a Code" % (code,))
    if "%" in code.fix:
        raise TypeError("the fix of %r is a template: give fix=, filled with its values" % (code,))
    return code.fix


#: An argument the Operation cannot run with: `run_cli` answers it for every Operation (it was board_codes.BAD_ARGUMENT).
#: The fix is a template of the CLI's name.
BAD_ARGUMENT = Code("bad_argument", "an argument that the script cannot run with", "%s --help lists the arguments")
#: A variant of BAD_ARGUMENT: the replies file that --replies names cannot be read (`replies.RepliesStore`).
BAD_ARGUMENT_REPLIES_UNREADABLE = Code(BAD_ARGUMENT, BAD_ARGUMENT.meaning,
                                       "run once without --replies to write the template, then fill its values")
#: A variant of BAD_ARGUMENT: the replies file cannot be written, so a used reply is not marked (`replies.RepliesStore`).
BAD_ARGUMENT_REPLIES_UNWRITABLE = Code(BAD_ARGUMENT, BAD_ARGUMENT.meaning,
                                       "make the file writable, so that the app can mark the reply as used, then run again")
#: The Operation raised an exception it did not turn into a Finding: a defect in the app, never in the project.
CRASH = Code("crash", "the operation crashed, a defect in the app: the traceback is on stderr",
             "report this to the maintainers of the app with the stderr traceback")
#: The Operation reached an outside its `effects` do not declare (it ran a program without `runs`): a defect in the app.
UNDECLARED_EFFECT = Code("undeclared_effect", "the operation reached an outside that its effects do not declare, a defect in the app",
                         "a defect in the app: report it, with the command")
#: A question the Operation could not answer itself and nobody answered yet (P737): the run is unchecked until a reply comes.
#: The fix is a template of the replies file, the command and the replies file again.
NEEDS_REPLY = Code("needs_reply", "a question nobody answered yet: an agent's question is answered in the replies file with --replies, "
                   "and the person answers a question asked of the person themselves", "fill %s and run %s --replies %s")
#: A variant of NEEDS_REPLY (P1785): the question is asked of the person, and a replies file never answers it. The fix is a
#: template of what the person does, which each Operation words for its own run.
NEEDS_REPLY_PERSON = Code(NEEDS_REPLY, NEEDS_REPLY.meaning,
                          "the person answers this question themselves, never through a replies file: %s")
#: A reply to a key that no open question has, or to a fact the record already holds (P737).
UNKNOWN_REPLY = Code("unknown_reply", "a reply to a key that no open question has, or to a fact already filled",
                     "remove it, or take a key from the run's data.open")
#: A variant of UNKNOWN_REPLY: an open key is near the reply's; the fix is a template of that key.
UNKNOWN_REPLY_NEAR = Code(UNKNOWN_REPLY, UNKNOWN_REPLY.meaning, "did you mean %s? Keys are in the run's data.open")
#: A reply whose value does not fit its question's kind: not a yes or no, not one of the choices, empty, or not a finite number (P737).
#: The fix is a template of the question's example, as JSON.
BAD_REPLY = Code("bad_reply", "a reply whose value does not fit its question's kind",
                 "answer as the question's answer_form says, for example %s")
#: A variant of BAD_REPLY: the question has no example; the fix is a template of its answer_form, or of what its kind takes.
BAD_REPLY_AS_ASKED = Code(BAD_REPLY, BAD_REPLY.meaning, "answer as the question asks: %s")
#: The JSON a payload Argument names, a file or stdin, cannot be read or is not JSON (P726 PR 3; it was sourcing_codes' since P717).
INPUT_UNREADABLE = Code("input_unreadable", "the JSON a write reads, from a file or from stdin, cannot be read or is not JSON",
                        "make the file or the stdin that the sentence names hold JSON, then run again")
#: A variant of BAD_ARGUMENT: a frontend that is not the CLI gave values that are no JSON object or that no Argument takes
#: (P1402, `catalogue_runner.CatalogueRunner`). BAD_ARGUMENT's own fix names a CLI.
BAD_ARGUMENT_VALUES = Code(BAD_ARGUMENT, BAD_ARGUMENT.meaning, "give the values as the operation's input schema lists them")
#: A run that the frontend does not serve (P1402): an operation off its list, or one that takes no value the frontend sets
#: itself, or a run its policy refuses. A core fix is every frontend's, so it names no command and no route.
NOT_SERVED = Code("not_served", "a run that this frontend does not serve", "pick one of the operations this frontend lists")
#: A variant of NOT_SERVED: a path in the values leads outside the one project of a frontend that takes paths.
NOT_SERVED_PATH = Code(NOT_SERVED, NOT_SERVED.meaning, "leave the path out, or give one inside the project")
#: A variant of NOT_SERVED: the values hold a path, and this frontend sets the project and takes no path at all (P1402).
NOT_SERVED_ANY_PATH = Code(NOT_SERVED, NOT_SERVED.meaning, "leave the path out: this frontend sets the project itself")
#: A run that writes, sent with no yes (P1402). Only the local server's policy gives it. Its own word (P1430), so a
#: frontend tells it from the other refusals by the code and never by the fix's prose.
NEEDS_YES = Code("needs_yes", "a run that writes, which this frontend runs only with the person's yes",
                 "ask the person, then send the run again with yes set to true")
#: A variant of NOT_SERVED: the operation is listed, but it takes no value the frontend sets itself, the project (P1402).
NOT_SERVED_NO_PRESET = Code(NOT_SERVED, NOT_SERVED.meaning, "run the operation where you name its folder yourself: this frontend "
                            "sets the project, and the operation takes none")
#: A variant of NOT_SERVED: the operation is listed, but this run reaches beyond reads and writes (P1402). Only the local
#: server's policy gives it.
NOT_SERVED_BEYOND_WRITES = Code(NOT_SERVED, NOT_SERVED.meaning, "run the operation where it may run programs, touch a board or "
                                "fetch: this frontend serves reads and writes only")
#: A run that writes, sent while another run that is not read-only is still running on the project. The core run gives it for a run that names its
#: project and writes it (build with `--keep`, pick, move-hold's target, deploy, firmware check and scenario, check-design), and the local server's web
#: policy for any run that is not read-only. It is refused after a short wait (`project_lock.WAIT`); `busy` is the page's word for a run that is out, so this one has its own.
WRITE_RUNNING = Code("write_running", "a run that is not read-only, sent while another one is still running on this project",
                     "wait for the running one to end, then send the run again")

#: The file system refused the app a file or folder that a run reads or writes (P1802): EACCES only. The fix is a template of the path.
PERMISSION_DENIED = Code("permission_denied", "the file system's permissions refused the app a file or folder that the run reads or writes",
                         "check the permissions of %s: the user who runs the app needs access to it, then run again")

#: Each code and the one sentence that says what it means.
CODES = {code: code.meaning for code in (BAD_ARGUMENT, CRASH, UNDECLARED_EFFECT, NEEDS_REPLY, UNKNOWN_REPLY, BAD_REPLY, INPUT_UNREADABLE,
                                         NOT_SERVED, NEEDS_YES, WRITE_RUNNING, PERMISSION_DENIED)}
# --- end MVP ---
