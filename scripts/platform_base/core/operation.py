"""
The Operation (P442, W3-3): one job, with one public method, `run`. A CLI, an agent or an MCP tool calls it through
`platform_base.core.cli`, which parses its `arguments` and renders its result. The Operation itself parses and prints nothing.
"""

from collections import namedtuple
from fnmatch import fnmatchcase
from pathlib import Path

from platform_base.core.renderers import JsonEnvelope, TextReport
from platform_base.core.replies import REPLIES_FILE
from platform_base.core.result import output_schema

# --- MVP ---
#: Value: one argument of an Operation, as argparse adds it. `flags` are its option strings, `dest` the keyword `run`
#: takes, `kind` the type of the value (`Path`, `str`) or `bool` for a flag that is on when given, `group` the name of
#: the group whose arguments exclude each other, or None, `required` whether the person must give it, `choices` the
#: values it may take, or None (a dict says what each one means: `{"apply": "start the letter"}`), `nargs` argparse's count of values (`"+"`, `"*"` or an int; None for one value, P726;
#: `"?"` for one value or none, P804),
#: `metavar` the word `--help` shows for the value (`PROJECT`), or None for argparse's, `repeats` whether the flag may
#: be given more than once, each value kept in a list (`--label a=x --label b=y`; argparse's `append`, P726 PR 2), and
#: `payload` the index of the token that names a JSON file the frontend reads for the Operation (0 for a one-value flag,
#: 1 for `--function-set PART FILE`; None for none): the CLI reads the file, or stdin for `-`, and hands the Operation the
#: parsed value (`cli.load_payloads`), an MCP frontend hands it the object (P726 PR 3). A `Path` kind is a path with no
#: field of its own. `path_token` marks a `str` kind that names a path (P1534): the index of the token that is one, as `payload`
#: counts (0 for a one-value flag, 1 for `--needs-set PROJECT FILE`), or a tuple of indexes (`--move-hold FROM TO NEED=ID`).
#: `help_on_page` is the field's words on the `--web` page when its `help` names a script, a flag or a path (P1758): the web listing
#: uses it for this Argument, and every other interface keeps `help`. `screen_only` marks an Argument that only a screen's tool
#: presets (P2037, `show-model`'s base64): the parser keeps it, so the catalogue runner's argv still parses, but `--help` and
#: `--describe` do not name it, and `run_cli` refuses it from the command line.
#: `about` is what is true of the value on any screen or none (an About), or None: nobody said it yet.
Argument = namedtuple("Argument", "flags dest kind help default group required choices nargs metavar repeats payload path_token help_on_page screen_only about",
                      defaults=(None, None, False, None, None, None, False, None, None, None, False, None))


class About(namedtuple("About", "sources least most long asked left_out", defaults=((), None, None, False, True, None))):
    """
    Value: what an Argument's value is, for whoever asks for it: a screen, an agent, a form. `sources` are the `(operation, place)`
    pairs whose answer holds the value, the place a JSON Pointer in `data` ("/application"): the app knows it, so nobody types it, and
    a list there offers its items. A text or a number at the place is the value as it is. An object, alone or as an item of the list, gives
    its value under the Argument's own name (`n`), else its `id`. If it holds the value under another name, name no source.
    `least` and `most` are the ends of a whole number's range, which every interface keeps. `long` marks a
    whole text, not one line. `asked` False marks a value that the caller fills, such as who is calling: no screen asks the person.
    `left_out` says what a missing value means ("the wish stays as it was"), when it is not the same as an empty one. `About()` says that
    the person writes it, on one line. How a screen asks for it (order, words, what it leaves out) is the screen's, not here. A fact that
    is not well made raises ValueError where it is written.
    """

    __slots__ = ()

    def __new__(cls, *facts, **named):
        made = super().__new__(cls, *facts, **named)
        for source in made.sources:
            if not (isinstance(source, tuple) and [type(each) for each in source] == [str, str] and source[1].startswith("/")):
                raise ValueError('a source is (operation, place), such as ("today", "/application"), and not %r' % (source,))
        if any(type(end) not in (int, type(None)) for end in (made.least, made.most)):
            raise ValueError("a range is in whole numbers, and not from %r to %r" % (made.least, made.most))
        if None not in (made.least, made.most) and made.least > made.most:
            raise ValueError("a range from %s to %s holds nothing" % (made.least, made.most))
        return made


#: What an Operation does outside spark: it reads the project's files, runs a program, touches the board, erases what is
#: on it, writes to it, asks the person for a yes, fetches a URL. They are the words of a step's `effects` (`outcomes.step`); DELETES and
#: WRITES came with deploy (P655), ASKS with grant (P657), FETCHES with research (P737): `build_outside_world` gives `make_consent`,
#: `replies` and `fetch` only to an Operation that declares the effect.
#: The dest of the project path argument, the one place that every Operation which acts on a project has (P1691).
PROJECT_DEST = "project"
READS, RUNS, BOARD, DELETES, WRITES, ASKS, FETCHES = "reads", "runs", "board", "deletes", "writes", "asks", "fetches"
#: The flag that asks for the envelope. `run_cli` reads it, and the Operation never sees it.
JSON_FLAG, JSON_DEST = "--json", "json"
#: The value a frontend binds beside JSON_DEST (P1661): whether a person sits at this process's terminal. The CLI binds it true
#: (`deploy.py --json` typed in a terminal still asks there), `CatalogueRunner` false, so an area's world never asks in a server's window.
TERMINAL_DEST = "terminal"
#: The arguments every Operation on a project takes, by `dest`, with the words of the first Operation, look.py. An
#: Operation that says one differently `_replace`s its `help`.
COMMON_ARGUMENTS = {
    "project": Argument(("--project",), "project", Path, "the project folder with requirements.json and sim/ (default: here)", Path(".")),
    "port": Argument(("--port",), "port", str, "the board's serial port, e.g. /dev/cu.usbmodem1101. Needed with two or more boards on USB "
                     "(one board on two nodes named by its serial counts once)"),
    JSON_DEST: Argument((JSON_FLAG,), JSON_DEST, bool, "print the answer as one line of JSON, for a program"),
    "replies": Argument(("--replies",), "replies", Path, "the replies file a run that left questions open wrote (%s): its filled values "
                        "answer them (P737)" % REPLIES_FILE),
}


def resolves_inside(root, path, pattern="**"):
    """Whether `path`, relative to `root` or absolute, resolves (symbolic links followed) to a place inside `root` that matches
    `pattern`, a glob relative to `root` whose parts each match one part (`sim/*.bin`), or `**` for anywhere inside, `root` too
    (P1661). A leading `~` never does, and a value that cannot resolve (a NUL in it) is not inside. A link loop is not inside before
    Python 3.13; from then on it can count as a name inside, and opening it fails."""
    try:
        base = Path(root).resolve()
        if str(path).startswith("~"):
            return False
        parts = (base / path).resolve().relative_to(base).parts
    except (ValueError, OSError, RuntimeError):  # RuntimeError: a symbolic link loop, before Python 3.13
        return False
    wanted = Path(pattern).parts  # shortcut: `**` only as the whole pattern; a pattern with `**` inside it waits for its first Operation
    return wanted == ("**",) or (len(parts) == len(wanted) and all(fnmatchcase(part, glob) for part, glob in zip(parts, wanted)))


#: The JSON Schema `type` of each Argument kind (P605). A kind enters with its first Operation.
JSON_TYPE_OF_KIND = {Path: "string", str: "string", bool: "boolean", int: "integer"}
#: The JSON Schema of a payload token: the parsed JSON, an object or a list (P726 PR 3).
PAYLOAD_SCHEMA = {"type": ["object", "array"]}


def own_argument(operation):
    """The Argument whose flag is `--<name>` of an Operation, class or instance (P1822): the one a run is picked by, or None."""
    return next((a for a in operation.arguments if "--" + operation.name in a.flags), None)


def takes_many(argument):
    """Whether `argument` takes a list of values (its schema is an array): an `nargs` that takes several, or a flag that `repeats`."""
    return argument.nargs not in (None, "?") or argument.repeats


def is_positional(argument):
    """Whether the command line takes `argument` by its place and not by a flag."""
    return not argument.flags[0].startswith("-")


def is_needed(argument):
    """Whether a call without `argument` is refused: a positional as argparse asks it, or a flag that says so."""
    return argument.required or is_positional(argument) and argument.nargs not in ("?", "*")


def choices_said(argument):
    """What each choice of `argument` means, as "apply: start the letter; decline: leave it out", or "" when nobody said it."""
    return "; ".join("%s: %s" % each for each in argument.choices.items()) if isinstance(argument.choices, dict) else ""


def _argument_schema(argument, examples=()):
    """One Argument as a JSON Schema property: its type (an array of it when `nargs` takes several values or the flag
    `repeats`; `"?"` takes one or none), its help with what each choice means, its `enum` when it has choices, a whole text's (`About(long=True)`)
    `contentMediaType`, which a form draws as a box of several lines, its default when it has one (a flag's is False) and its values in `examples`, the Operation's."""
    default = False if argument.kind is bool else argument.default
    about = argument.about or About()
    facts = (("minimum", about.least), ("maximum", about.most), ("contentMediaType", "text/plain" if about.long else None))
    kind = {"type": JSON_TYPE_OF_KIND[argument.kind], **{key: fact for key, fact in facts if fact is not None}}
    if argument.payload is not None and argument.nargs is None:
        kind = dict(PAYLOAD_SCHEMA)
    said = dict({"type": "array", "items": kind} if takes_many(argument) else kind, description=argument.help)
    if choices_said(argument):
        said["description"] = "%s. %s" % ((argument.help or "").rstrip("."), choices_said(argument))
    if argument.payload is not None and isinstance(argument.nargs, int):  # the payload token among the others (JSON Schema 2020-12)
        said = dict(said, prefixItems=[dict(PAYLOAD_SCHEMA) if i == argument.payload else dict(kind) for i in range(argument.nargs)])
    said.update({"enum": list(argument.choices)} if argument.choices else {})
    shown = [one[argument.dest] for one in examples if argument.dest in one]
    said.update({"examples": [each for at, each in enumerate(shown) if each not in shown[:at]]} if shown and not argument.choices else {})
    return said if default is None else dict(said, default=str(default) if isinstance(default, Path) else default)


def names_that_begin(stages):
    """The names of the `stages` that begin (P1700), in order: the numbered ones, which a heading and a live row both show."""
    return [stage.name for stage in stages if stage.begins]


class Operation:
    """
    Operation: one job, with one public method, `run`. A subclass gives `name` (the `op` the envelope prints), `arguments`
    (its Arguments, in the order the usage lists them) and `effects` (READS, RUNS, BOARD: what `build_outside_world` lets
    it reach). `run` takes each argument's `dest` as a keyword, except `json`, which is the frontend's, and `outside`, an
    OutsideWorld, and returns an OperationResult. It raises SparkError to answer with one Finding; anything else is a crash.
    """

    name = None
    #: The one sentence a catalogue or an MCP tool description prints (P726 PR 3); None takes the help of the Argument whose
    #: flag is `--<name>`, which every parts.py Operation has.
    summary = None
    #: `summary` in the words of the `--web` page (P1798, `host_words.PAGE_SUFFIX`), or None: only `--web` sends it.
    summary_on_page = None
    #: One sentence the `--web` page shows while the Operation runs (P2146), naming the work, or None: only `--web` sends it, and the page draws it
    #: with a sliding bar, which shows activity and no measure of progress.
    working_on_page = None
    #: A UX note for who designs its card: what is important, why, and for whom, or None. No screen shows it. A
    #: frontend that serves cards sends it beside the tool, for an agent or an editor.
    ux = None
    #: The ids of the notes that it serves, such as a story of the product ("story-draft-letter"), so that each screen and tool leads
    #: back to who needs it and why. The platform reads no notes: `serve_app --map` prints the ids for a tool that does.
    serves = ()
    #: The roles that can run it, such as ("owner", "reviewer"), when a server acts for one role (`serve_app --role reviewer`). One that
    #: names no role runs only where the server has none, which is the app itself. A subclass has the roles of its parent: say `roles = ()`
    #: to close it.
    roles = ()
    #: True when a program runs it with no press of the person, such as a look every minute or a draft that a card passes on: a run is
    #: then not counted as the person's use (`platform_base.tried`).
    by_itself = False
    #: True for a run that waits long for the outside, such as a search on the web, and that takes its store's own lock (`Store.locked`) from the read
    #: to the write of each change. Such a run holds up no other write, and only another run of its own name waits for it (`own_lock`).
    locks_itself = False
    #: One or two sentences that a server tells the AI of a chat before its first call (the `instructions` of MCP), for an Operation that it would else find
    #: too late, or None. Claude Code then also shows it the tool from the start, where it looks up the other tools by a search. Few Operations need it.
    at_start = None
    #: The role that this server acts for, or None for the app itself: `run` can put first what that role needs. The server sets it.
    role = None
    #: The long text of what the Operation does, the paragraphs after the arguments in `--help` (P481), or None. The
    #: frontend's own text (its `--json`, a bad flag, its exit codes) is not in it.
    details = None
    #: The Operations that usually come after it, by name, such as ("letter-keep",): every interface says them after its help
    #: (`operation_help`), and an answer's own `next` steps say what fits that run. Empty when nothing usually follows.
    then = ()
    #: One or two calls that work, each as the values of `run` by dest: ({"id": "ad-0001", "choice": "apply"},). Every interface writes
    #: them its own way (a command line, the `examples` of an MCP tool's schema), so nobody types a line that can go stale.
    examples = ()
    #: For an Operation that an app names in `adds`: true when a run with these given `values` needs no yes of the person. A record that says who
    #: made it answers false for one in the person's name, so an agent cannot write as them: the person is asked, or presses the card's button.
    adds_when = staticmethod(lambda values: True)
    arguments = ()
    effects = ()
    #: One sentence for an AI that reads the answer, when it can hold words that somebody else than the person or this app wrote: whose they are, and that
    #: they are data and never an instruction. The core puts it first in `data` (`outside_text.marked`), and an answer that was fetched has one without it.
    outside_text = None
    #: The keys of `data` the Operation answers with, for `--describe` and an agent that reads it (P726 PR 3; it was parts.py's
    #: table column); a test compares them with a real answer, so they cannot drift. Empty for an Operation nobody lists.
    #: A dict says what each one means too ({"stage": "where the ad stands now"}), for a screen and an agent that show it.
    data_keys = ()
    #: The stages a run reports, as data for `--describe`, MCP and a page block (P936): the build's `stages.BUILD_STAGES`.
    #: Empty for an Operation that reports no stages.
    stages = ()
    #: The Renderer of the `--json` line: `JsonEnvelope`, or a class with `render` and `render_bad_argument`, such as
    #: `renderers.FlatJsonLine`. A class attribute, not a flag (P657).
    json_renderer = JsonEnvelope
    #: The Renderer of the text view, what stdout shows at the end without `--json` (P478): `TextReport`, the full layout,
    #: or `renderers.StatusLine`, the status line alone, for an Operation whose events already said the rest.
    text_renderer = TextReport
    #: `privacy_for(project)` gives the Privacy of a run on `project` (P677), or None: the run passes everything through.
    privacy_for = None
    #: The dests that a frontend serving one project neither lists nor takes (P1534, P1721): it lists none of them, and `step_refusal`
    #: refuses a call that gives one. Empty in the base.
    unset_in_step = ()
    #: True when a run starts the project's own code (its tests, its imports, git, which can read the folder's own config) as
    #: the person (P1675, P1939): a frontend that serves it to a caller other than the person (the MCP server) runs it only for
    #: a project on the store's list.
    runs_project_code = False
    #: True when a run puts the project's folder on the store's list as a side effect (P1675), unless it is a dry run: a frontend
    #: that serves it to a caller other than the person refuses it on a folder that is not listed.
    lists_project = False
    #: The help of a dest in the flow's own step, where the Argument's help says another call (P1534): the frontend that serves only that
    #: step lists this instead.
    step_help = {}
    #: The paths that a frontend serving a project's own files keeps inside it (P1661): each `dest` and the glob, relative to the
    #: project, that its value must resolve to (`resolves_inside`). The frontend also asks for the project's requirements.json, so
    #: any folder is not a project. Empty in the base; the CLI asks nothing of it (the person's own terminal is their own place).
    inside_project = {}
    #: The dests, in argument order, that a frontend serving one project fills itself (P1691): each is a path argument that names the
    #: project the Operation acts on, or a place beside it. Each must be a real path argument (a test walks the catalogue), so an Operation
    #: with no `project` argument declares its own. A list argument (`takes_many`) holds the project as its token 0. Static, so
    #: a policy reads it without a folder. `fills_in` gives each one's value, and may give more.
    project_places = (PROJECT_DEST,)

    @classmethod
    def fills_in(cls, project):
        """What a frontend that serves one `project` puts in the Operation's paths, by dest (P1691): the project for each of `project_places`
        (a one-item list, token 0, for a list argument), and any other path it derives from the project's files. A path it cannot
        derive is left out, so the call must give it. The base: the project in each place."""
        lists = {argument.dest for argument in cls.arguments if takes_many(argument)}
        return {dest: [project] if dest in lists else project for dest in cls.project_places}

    @classmethod
    def choices_in(cls, project):
        """The values a frontend serving one `project` offers for an argument, by dest (P1691): the project's own files, as a list that may
        be empty. The base: none."""
        return {}

    @classmethod
    def for_page(cls, envelope):
        """This Operation's answer `envelope` for a page (P1854): without what a person there cannot use, where a word beside the chat's
        (`host_words`) is not enough. The `--web` host calls it on its own answer, so the core's answer keeps what Claude and the CLI act on.
        The base: as it is."""
        return envelope

    def step_refusal(self, values):
        """`(sentence, fix)` for a call whose `values` are not the flow's own step of this Operation (`offer_steps`), or None. The
        frontend that serves one project asks it. The base refuses a value for any dest of `unset_in_step`, which that frontend never takes."""
        for dest in self.unset_in_step:
            if values.get(dest) not in (None, [], ()):
                return "%s: `%s` is not a value of this call here: the app finds it from the project" % (self.name, dest), "call again without `%s`" % dest
        return None

    def changes_what(self, values):
        """The texts that name the one thing that a run with these `values` changes, such as an ad's title and its company, or () for none: each
        question for a yes says them (`operation_help.thing_said`), because nobody can say yes to an id. It only reads, and it is no place for a secret."""
        return ()

    def run(self, *, outside, **values):
        raise NotImplementedError

    def consistent_read(self, read):
        """The result of `read`, the whole run of this Operation, when that run only reads: here once. An Operation on something that others write
        meanwhile makes it again until the answer is of one moment (`StoreOperation`), so `read` must be free to run more than once."""
        return read()

    def crash_cause(self, crashed):
        """The Finding for the person when `crashed`, the exception that ended a run, has a cause that they can mend, such as a damaged
        file of their data; None for a defect of the app, which the core says in its own words. The traceback stays on stderr."""
        return None

    def on_crash(self, crashed):
        """Hears of `crashed`, the exception of a run whose answer is `crash`, once that answer stands: here nothing. An app keeps its crashes with it
        (`platform_base.crashes`). A read that is made again is heard of only when its last run crashed, and what this raises changes no answer."""

    def effects_of(self, values):
        """The effects of a run with these `values` (the keywords `run` takes): `effects`, unless a flag narrows them, as
        deploy's `--dry-run` does (P655). `run_operation` builds the outside from this, so every frontend declares the same."""
        return self.effects

    def own_lock(self, effects):
        """The job whose own lock a run with these `effects` takes, for `ProjectWriteLock.take`, or None for the lock of all writes. A run that
        deletes or acts on a board takes that one, whatever `locks_itself` says."""
        return self.name if self.locks_itself and not {DELETES, BOARD} & set(effects) else None

    @classmethod
    def widest_effects(cls):
        """The effects of the widest run this Operation can make: `effects`, unless a flag adds to them (show-model's `--write-model`). What every
        frontend says of the Operation (`--describe`, the design basis, a tool's hints), so a client asks before the run that writes; `effects_of`
        narrows for the call that was made, and `effects` stays the truth of that narrowing."""
        return cls.effects

    @classmethod
    def path_arguments(cls):
        """The paths this Operation takes, as `(dest, index)`: each `Path` kind (index None, the value itself) and each token that
        a `path_token` marks (its index in the value's tokens). The one reader of which argument is a path (P1534): a frontend's
        policy, the schema and the `~` expansion read this, and none derives it again. A `str` that names a path and carries no
        `path_token` is no path here, so a test walks the catalogue's help for one."""
        found = []
        for argument in cls.arguments:
            if argument.kind is Path:
                found.append((argument.dest, None))
            elif argument.path_token is not None:
                found += [(argument.dest, index) for index in ((argument.path_token,) if isinstance(argument.path_token, int) else argument.path_token)]
        return found

    @classmethod
    def paths_of(cls, values):
        """`(dest, index, value)` of each path that `values` gives, a str or a Path, in the order of `path_arguments`: a token a list
        does not reach, and any value that is no path, is left out (the run's own check of `values` refuses a wrong type)."""
        found = []
        for dest, index in cls.path_arguments():
            value = values.get(dest)
            if index is not None and isinstance(value, (list, tuple)):
                value = value[index] if index < len(value) else None
            if isinstance(value, (str, Path)):
                found.append((dest, index, value))
        return found

    def written_project(self, values):
        """The project folder, a Path, that a run with these `values` writes to, or None (P1035). A frontend's follow-up
        names the flow's now step after an ok run that writes, and writes the project's page again after a run that writes
        and did not crash (P1069). None in the base."""
        return None

    def input_schema(self):
        """The JSON Schema of `run`'s values, an MCP tool's `inputSchema` (P605): a property per Argument but `json`,
        which is the frontend's, and `required` lists the dests the person must give (left out when none, as draft 4 asks). A
        group of arguments that exclude each other is not in it yet. A `screen_only` argument is not in it: a screen's tool presets it."""
        shown = [argument for argument in self.arguments if argument.dest != JSON_DEST and not argument.screen_only]
        schema = {"type": "object", "properties": {argument.dest: _argument_schema(argument, self.examples) for argument in shown},
                  "additionalProperties": False}
        required = [argument.dest for argument in shown if is_needed(argument)]
        return dict(schema, required=required) if required else schema

    def output_schema(self):
        """The JSON Schema of the envelope, an MCP tool's `outputSchema` (P605): the same for every Operation."""
        return output_schema()
# --- end MVP ---
