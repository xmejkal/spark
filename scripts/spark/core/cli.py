"""
The frontends of the core (P442, W3-3). `run_operation` runs one Operation for any frontend, masks it with the
Operation's `privacy_for` (P1263), and turns a SparkError or a crash into a result. `run_cli` is the CLI frontend: it
parses, runs, renders with one of the two Renderers and prints. A script's `main` calls `run_cli` and nothing else, so an
agent or an MCP tool can call the core without it.
"""

import argparse
import contextlib
import json
from pathlib import Path
import sys
import traceback
from collections import namedtuple

from spark.core import codes, outcomes
from spark.core.clock import SystemClock
from spark.core.errors import CodedMessageError, SparkError, permission_denied, refusal_line, refused_by_system
from spark.core.events import Reporter, TerminalReporter
from spark.core.operation import JSON_DEST, JSON_FLAG, TERMINAL_DEST, WRITES, own_argument, takes_many
from spark.core.operation_help import next_line
from spark.core.privacy import MaskingReporter, Privacy
from spark.core.project_lock import ProjectWriteLock
from spark.core.renderers import NoScriptTableError, PlainPainter, TextReport, import_rich, painter_for  # noqa: F401  (test_core reads TextReport here)
from spark.core.replies import Terminal
from spark.core.result import Finding, OperationResult
from spark.core.spinner import NO_SPINNER, TerminalSpinner, ThreadTicker
from spark.core.text_guards import guard_lines, printable
from spark.core.text_style import PLAIN
from spark.core.view_reporter import TextViewReporter

# --- MVP ---
#: Value: what a CLI says and adds to its answer: in `--help` its file name, one sentence, and the CLI's own text after the
#: arguments. A None `description` takes the Operation's `summary`, and the Operation's `details` stand before the `epilog` (P481).
#: `tool` is the envelope's `tool`, the script that answered (P707): a CLI with several Operations gives its own name
#: (`parts`), and None means the Operation's name, as the one-Operation CLIs print it. `bad_argument_fix` is the fix
#: sentence of a bad argument when the CLI has a better one than `codes.BAD_ARGUMENT`'s (parts.py's describe route, P726
#: PR 3); None takes the default, filled with `prog`. `follow_up` is the `follow_up.FollowUp` the CLI hands to each run
#: (P1035), or None. `table` is the app's `renderers.ScriptTable`, which the text view writes each step's command from
#: (#92): None for a CLI whose answers name no step. A text view with a step and no table ends in NO_TABLE_CRASH.
HelpText = namedtuple("HelpText", "prog description epilog tool bad_argument_fix follow_up table", defaults=(None,) * 6)
#: The sentence of a crash's Finding holds the class only, because the message can carry a home path.
CRASH_MESSAGE = "%s: the traceback is on stderr"
#: The first diagnostics line of a crash: the op and the class, then the fix, then the traceback under Python's heading.
CRASHED_MESSAGE = "%s: crashed, %s"
#: How Python starts a frame's chunk of a traceback; the other chunks are one sentence each.
FRAME_START = '  File "'
#: The stderr line of a text view that has a step to print and no ScriptTable (#92): the run is over, and what it wrote
#: stands, so the CLI says it in one line, never a traceback.
NO_TABLE_CRASH = CRASHED_MESSAGE % ("%s", "the app handed its CLI no ScriptTable (HelpText.table), so the text view names no script")
#: The diagnostics line of a trace that raised: the class only, as a crash's sentence.
TRACE_FAILED_MESSAGE = "trace: %s raised, the result stands"
#: The diagnostics line of a follow-up that raised (P1035): the class only, as a crash's sentence.
FOLLOW_FAILED_MESSAGE = "follow-up: %s raised, the result stands"
#: The diagnostics line of a refresh that raised (P1035 PR 2): the class, as a crash's sentence, and the file not written.
REFRESH_FAILED_MESSAGE = "refresh: %s raised, %s not written again, the result stands"
#: The line of a refresh that wrote its file again (P1035 PR 2): its sentence, which is also its note's.
REFRESHED_LINE = "  %s"
#: Value: how one run is done (P605, a parameter object). `privacy` masks the result and the values of an Operation with
#: no `privacy_for` (the Operation's own wins, P1263), `trace` is called
#: once per run with the name, the masked values, the masked result and the seconds, or None, `clock` times the run,
#: `follow_up` (a `follow_up.FollowUp`, or None) adds its steps after an ok run that writes to a project (P1035), then
#: its closing line (P1292), and `reporter` (or None: the base Reporter) gets the run's Events (P1263).
RunOptions = namedtuple("RunOptions", "privacy trace clock follow_up reporter", defaults=(None, None))
#: The token `_argv_of` writes where a payload goes (P1263): the frontend hands the object, so it names no file. Never "-",
#: which `load_payloads` reads as stdin, and an MCP server's stdin is its channel.
PAYLOAD_TOKEN = "<payload>"
#: The run of any frontend: the Privacy step (pass-through unless the Operation has a `privacy_for`) and no trace.
DEFAULT_RUN = RunOptions(Privacy(), None, SystemClock())


def run_operation(operation, values, outside=None, build_outside=None, options=DEFAULT_RUN):
    """The OperationResult of `operation.run(**values, outside=outside)` (see `_guarded_result`), with the steps of
    `options.follow_up` after its own (`_followed`, P1035), masked by the run's Privacy (P605): the Operation's
    `privacy_for(project)` when it has one, which also masks each Event and the consent question through the Reporter
    `build_outside` gets (`_privacy_and_reporter`, P1263), else `options.privacy`. With `outside` given, the core builds
    no world, so the run's Privacy masks the result and not the events, which go to the caller's `report`
    (run_request.py:209, test_deploy_gate.py:582-583). A nested run of an Operation with a `privacy_for` answers masked.
    Then `options.trace`, when given, sees the run once: the name, the masked values, the masked result and the seconds
    of `options.clock`, the run's with its follow-up. A trace that raises adds one diagnostics line, and the result stands. A
    `privacy_for` that raises fails closed: the crash's result (`_crash_result`) at once, with no run and no trace, masked
    by `options.privacy`; its traceback lines keep their raw paths, as stderr shows them. An `effects_of` that raises fails
    closed too: the crash's result, or a SparkError's refusal with its `refusal_line`, before any lock, world or run. A run that writes the project it names holds
    its `ProjectWriteLock` while it runs, and a second writer is refused `write_running` before any world is built (P1724). The follow-up runs under the lock, so a refused run gets none (P1909)."""
    try:
        privacy, reporter = _privacy_and_reporter(operation, values, options)
    except Exception as crashed:  # noqa: BLE001  fail closed: no run, and no trace of values nothing masked
        return options.privacy.mask_result(_crash_result(operation, crashed))
    options = options._replace(privacy=privacy, reporter=reporter)
    started = options.clock.monotonic()
    try:
        effects = operation.effects_of(values)  # asked once per run, and fail closed: what it raises is the answer before any lock or run
        written = _written_project(operation, values) if WRITES in effects else (None, None)
        with ProjectWriteLock(written[0]).held(operation.name) if written[0] else contextlib.nullcontext():  # P1724: one writer at a time
            result = _guarded_result(operation, values, lambda: outside or build_outside(effects, options.reporter))
            result = _followed(operation, values, result, options.follow_up, written)  # P1909: inside the lock, a refused run never gets here
    except SparkError as refused:  # the lock's refusal or effects_of's: the build's views print no finding, so stderr says it (P1724)
        result = _refused_result(refused)._replace(diagnostics=[refusal_line(refused)])
    except Exception as crashed:  # noqa: BLE001  effects_of or taking the lock failed (EPERM, a PermissionError with no path): a crash in the envelope, never a traceback alone (P1829)
        result = _crash_result(operation, crashed)
    seconds = options.clock.monotonic() - started
    masked = options.privacy.mask_result(result)
    if options.trace is None:
        return masked
    try:
        options.trace(operation.name, options.privacy.mask_values(values), masked, seconds)
    except Exception as failed:  # noqa: BLE001  a tracer never changes the answer
        return masked._replace(diagnostics=list(masked.diagnostics) + [TRACE_FAILED_MESSAGE % printable(type(failed).__name__)])
    return masked


def bound_builder(outside_builder, values, as_json, terminal=False):
    """The two-argument builder `run_operation` takes, from a frontend's four-argument one: the run's project and its
    values with `json` and `terminal` bound (P737, P1402, P1661). `as_json` true keeps every live question but the yes out of the
    world; `terminal` false (the default, the safe side) keeps the yes out too, for a frontend whose person is not at this process's
    terminal (TERMINAL_DEST); only `run_cli` binds it true."""
    return lambda effects, reporter: outside_builder(values.get("project"), effects, reporter,
                                                     dict(values, **{JSON_DEST: as_json, TERMINAL_DEST: terminal}))


def _privacy_and_reporter(operation, values, options):
    """The run's Privacy and Reporter (P677, P1263): the Operation's `privacy_for(project)` masks the result and, through
    a MaskingReporter around `options.reporter` (None: the base Reporter), each Event. It always wins over
    `options.privacy`, so a frontend cannot switch the mask off. An Operation with none keeps both as they are given."""
    privacy, reporter = options.privacy, options.reporter or Reporter()
    if operation.privacy_for:
        privacy = operation.privacy_for(values.get("project"))
        reporter = MaskingReporter(reporter, privacy)
    return privacy, reporter


def runs_again(operation, values, step):
    """Whether `step` runs `operation` again with the same `values` (P1035 review): a follow-up never names the run itself,
    which would loop. A step whose argv the Operation's parser refuses is another run."""
    if step.op != operation.name:
        return False
    try:
        return values_of(operation, step.argv)[0] == values
    except outcomes.BadArgumentError:
        return False


def _written_project(operation, values):
    """(the run's written project, or None, and the class of what raised, or None): asked once per run (P1035 PR 2)."""
    try:
        return operation.written_project(values), None
    except Exception as failed:  # noqa: BLE001  a follow-up never changes the answer
        return None, printable(type(failed).__name__)


def _added_steps(operation, values, follow_up, project):
    """(the follow-up's steps for the run's written project but one that runs the same again, or [], and the class of what
    raised, or None)."""
    try:
        steps = list(follow_up.steps(project)) if project is not None else []
        return [step for step in steps if not runs_again(operation, values, step)], None
    except Exception as failed:  # noqa: BLE001  a follow-up never changes the answer
        return [], printable(type(failed).__name__)


def _step_lines(follow_up, added):
    """(the line of each added step, and the class of each line that raised): a line that fails drops only itself."""
    lines, broken = [], []
    for step in added:
        try:
            lines.append(follow_up.line(step))
        except Exception as failed:  # noqa: BLE001  a line that fails keeps its step and the other lines
            broken.append(printable(type(failed).__name__))
    return lines, broken


def refreshes(result):
    """Whether the follow-up writes its file again after `result` (P1035 PR 2): story 0c of P793 (P1069) widened it from
    an ok run to a run at any status, so a run that wrote before it stopped is refreshed too, and never after a crash,
    which this function names."""
    return not any(found.code == codes.CRASH for found in result.findings)


def _refreshed(follow_up, project, result):
    """`result` with the sentence of the follow-up's refresh as a line and a note (P1035 PR 2), or with one diagnostics
    line when the refresh raised: its status, findings, next, data and lines stand."""
    try:
        sentence = follow_up.refresh(project, result)
    except Exception as failed:  # noqa: BLE001  a refresh never changes the answer
        said = REFRESH_FAILED_MESSAGE % (printable(type(failed).__name__), follow_up.refreshes)
        return result._replace(diagnostics=list(result.diagnostics) + [said])
    if sentence is None:
        return result
    return result._replace(lines=list(result.lines) + [REFRESHED_LINE % sentence],
                           notes=list(result.notes or []) + [{"subject": follow_up.refreshes, "sentence": sentence}])


def _closing_line(follow_up, project):
    """([the follow-up's closing line], or none when it gives None, and the class of what raised, or None) (P1292)."""
    try:
        line = follow_up.closing_line(project)
    except Exception as failed:  # noqa: BLE001  a follow-up never changes the answer
        return (), printable(type(failed).__name__)
    return ([] if line is None else [line]), None


def _followed(operation, values, result, follow_up, written):
    """`result` with the follow-up's steps after its own, then one line per step (P1035), after an ok run that writes to a
    project, then its closing line unless the steps raised (P1292), then its refresh when `refreshes(result)`: a run that
    writes, at any status but a crash or a refusal by the write lock (PR 2, P1069, P1909). `written` is
    `_written_project`'s answer for a run that writes, else (None, None): `run_operation` asks it once, the one guard for
    the lock and the follow-up. The steps are added
    first, so a line that fails never drops a step. Each failure adds one diagnostics line, and the result stands."""
    steps_due, refresh_due = result.status() == outcomes.OK, refreshes(result)
    project, failed = written
    if follow_up is None or not (steps_due or refresh_due) or (project is None and failed is None):
        return result
    added, raised = _added_steps(operation, values, follow_up, project) if steps_due else ([], None)
    lines, broken = _step_lines(follow_up, added)
    closing_due = steps_due and project is not None and raised is None
    closing, unclosed = _closing_line(follow_up, project) if closing_due else ((), None)
    lines += closing
    said = [FOLLOW_FAILED_MESSAGE % name for name in [failed, raised] + broken + [unclosed] if name]
    followed = result._replace(next=list(result.next) + added, lines=list(result.lines) + lines,
                               diagnostics=list(result.diagnostics) + said)
    return _refreshed(follow_up, project, followed) if refresh_due and project is not None else followed


def _guarded_result(operation, values, world_of):
    """The OperationResult of `operation.run(**values, outside=world_of())`: `world_of` gives the caller's outside, or
    builds one from the run's one answer of `effects_of` and its reporter. A
    SparkError is one Finding of its status. Any other exception, the builder's too, is a crash: one unchecked Finding with
    code `crash` and the class in its sentence, and in `diagnostics` the op and the class, the fix, and the traceback,
    never in the envelope (an exception's message can carry a home path, so it goes to stderr, on one line). A SparkError
    raised while the outside is built also says `refusal_line` in `diagnostics`, in text and `--json` (P913). The world's
    `add_diagnostics` is this run's list (P840): its lines lead the diagnostics, whatever the end, a crash too. A world
    the builder gives as None stays None."""
    added = []
    try:
        try:
            world = world_of()
        except SparkError as refused:  # P913: the build's views print no finding for it, so stderr says it, as for the lock
            return _refused_result(refused)._replace(diagnostics=[refusal_line(refused)])
        result = operation.run(**values, outside=world if world is None else world._replace(add_diagnostics=added.extend))
    except SparkError as refused:
        result = _refused_result(refused)
    except Exception as crashed:  # noqa: BLE001  the core's catch-all of a run: a crash is answered as could-not-run, never hidden
        if refused_by_system(crashed):  # P1802: the file system's refusal is answered, and its traceback stays on stderr
            refused = permission_denied(crashed)
            result = _refused_result(refused)._replace(diagnostics=[refusal_line(refused)] + traceback_lines(crashed))
        else:
            result = _crash_result(operation, crashed)
    return result._replace(diagnostics=added + list(result.diagnostics)) if added else result


def _refused_result(refused):
    """The OperationResult of a SparkError: one Finding of its status, code, sentence and fix."""
    return OperationResult(findings=[Finding.of(refused.status, None, refused.code, str(refused), refused.fix)])


def _crash_result(operation, crashed):
    """The OperationResult of a crash: one unchecked Finding with code `crash` and the class in its sentence, and in
    `diagnostics` the op and the class, the fix, and the traceback (P442, shared with `run_operation`'s fail-closed
    Privacy step, P1263)."""
    name = printable(type(crashed).__name__)
    return OperationResult(findings=[Finding.of(outcomes.COULD_NOT_RUN, None, codes.CRASH, CRASH_MESSAGE % name)],
                           diagnostics=[CRASHED_MESSAGE % (operation.name, name), codes.CRASH.fix] + traceback_lines(crashed))


def traceback_lines(crashed):
    """The traceback of `crashed` as lines, its causes and contexts too, as Python prints them: a frame's chunk line by
    line, every other chunk (the heading, a cause sentence, the exception's own line) as one line through `printable`,
    so a message with a newline cannot fake a line of what the person reads."""
    lines = []
    for chunk in traceback.TracebackException.from_exception(crashed).format():
        text = chunk.strip("\n")
        lines += [printable(line) for line in text.split("\n")] if text.startswith(FRAME_START) else [printable(text)]
    return lines


def parser_for(text, operation):
    """The AnsweringParser of a CLI: each Argument as argparse takes it, and a `group` as one mutually exclusive group. An
    Argument whose first flag does not start with `-` is a positional (P804): argparse takes its dest from that flag and
    refuses both `dest` and `required` for it. The description is `text.description`, or the Operation's `summary` when
    it is None, and the epilog is the Operation's `details`, its `then` (`operation_help.next_line`) and `text.epilog`,
    a blank line apart, without whichever is None or empty, and None when all are (P481)."""
    description = operation.summary if text.description is None else text.description
    said = [part for part in (operation.details, next_line(operation), text.epilog) if part]
    parser = outcomes.AnsweringParser(prog=text.prog, description=description, epilog="\n\n".join(said) if said else None,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    groups = {}
    for argument in operation.arguments:
        if argument.group and argument.group not in groups:
            groups[argument.group] = parser.add_mutually_exclusive_group()
        target = groups[argument.group] if argument.group else parser
        shown = argparse.SUPPRESS if argument.screen_only else argument.help
        if argument.kind is bool:
            target.add_argument(*argument.flags, dest=argument.dest, action="store_true", help=shown, required=argument.required)
        else:
            counted = {key: value for key, value in (("nargs", argument.nargs), ("metavar", argument.metavar)) if value is not None}
            counted.update({"action": "append"} if argument.repeats else {})
            named = {} if not argument.flags[0].startswith("-") else {"dest": argument.dest, "required": argument.required}
            target.add_argument(*argument.flags, type=_read_in_range(argument), default=argument.default, help=shown,
                                choices=argument.choices, **named, **counted)
    return parser


def _read_in_range(argument):
    """What argparse reads one value of `argument` with: its kind, which also refuses a number outside the range of its `about`."""
    least, most = (argument.about.least, argument.about.most) if argument.about else (None, None)
    if least is None and most is None:
        return argument.kind

    def read(text):
        value = argument.kind(text)
        if (least is None or value >= least) and (most is None or value <= most):
            return value
        raise argparse.ArgumentTypeError("%s is more than %s" % (value, most) if least is None else "%s is less than %s" % (value, least)
                                         if most is None else "%s is not from %s to %s" % (value, least, most))
    read.__name__ = argument.kind.__name__  # argparse says it: "invalid int value"
    return read


def ambiguous_flags(argv, flags):
    """The `flags` that the first item of `argv` (its text before `=`) fits as a prefix when it fits more than one and is
    none of them (`--sh`: `--show` and `--shopping-list`), else []. A CLI that picks its Operation by a flag's prefix adds
    them to the parser that refuses, so argparse's own sentence names them (P1901)."""
    for item in argv:
        flag = item.split("=", 1)[0]
        fitting = [known for known in flags if known.startswith(flag)] if len(flag) > len("--") and flag not in flags else []
        if len(fitting) > 1:
            return fitting
    return []


def values_of(operation, argv, text=None):
    """(the values a CLI passes to `operation.run` for `argv`, and whether it asked for --json): the core's one parse, for
    the CLI and for a step spark runs itself (P1030). `text` is the CLI's HelpText (None: the Operation's name). An Argument
    left out keeps its own default object, and no payload is read. A bad argv raises BadArgumentError."""
    values = vars(parser_for(text or HelpText(operation.name), operation).parse_args(list(argv)))
    return values, values.pop(JSON_DEST, False)


def checked_values(operation, values):
    """The values `operation.run` takes for a frontend's `values` (P1263): the one public way from a frontend that is not
    the CLI to a run. It writes the argv (`_argv_of`), parses it with the Operation's own parser (`values_of`), so a
    value left out gets its default and a str gets the Argument's kind, then puts the payload objects back
    (`_put_payloads`). It reads no payload and no stdin. A value the parser or `_argv_of` refuses raises
    BadArgumentError, and so does an Operation's own argument (`own_argument`, the flag `--<name>`) that `values` leave out,
    unless it takes `nargs="?"` (P1822): a CLI run always has it, since it picks the Operation by it."""
    parsed = values_of(operation, _argv_of(operation, values))[0]
    own = own_argument(operation)
    if own is not None and own.nargs != "?" and parsed[own.dest] is None:
        raise outcomes.BadArgumentError("%s: needs `%s`: give it and run again%s", operation.name, own.dest, " (%s)" % own.help if own.help else "")
    return _put_payloads(operation, parsed, values)


def _argv_of(operation, values):
    """The argv that `values_of` parses back to `values` (P1263), the inverse of `values_of`. A key that no Argument takes,
    `json` too, is refused. A value None, or the Argument's own default object, is left out. The positionals come first,
    so a counted flag cannot take them. Each Argument's tokens are `_tokens_of`'s."""
    taken = {argument.dest: argument for argument in operation.arguments if argument.dest != JSON_DEST}
    unknown = sorted(str(key) for key in set(values) - set(taken))
    if unknown:
        raise outcomes.BadArgumentError("no argument takes %s", ", ".join(unknown))
    leading, flags = [], []
    for argument in taken.values():
        value = values.get(argument.dest)
        if value is None or value is argument.default:
            continue
        positional = not argument.flags[0].startswith("-")
        (leading if positional else flags).extend(_tokens_of(argument, value, positional))
    return leading + flags


def _tokens_of(argument, value, positional):
    """The tokens of one Argument's `value`: a bool flag alone for True and none for False; a counted flag, then one token
    per item; a repeated flag as `--flag=item` per item; a one-value flag as `--flag=value`, so a value that starts with a
    dash parses; a positional as its bare tokens. A bare token that starts with a dash is refused, which Python 3.9 and
    3.13 parse apart."""
    flag = argument.flags[0]
    if argument.kind is bool:
        if not isinstance(value, bool):
            raise outcomes.BadArgumentError("argument %s: takes true or false", flag)
        return [flag] if value else []
    if takes_many(argument):
        if not isinstance(value, (list, tuple)):
            raise outcomes.BadArgumentError("argument %s: takes a list", flag)
        items = [_token_of(argument, item, index) for index, item in enumerate(value)]
        if argument.repeats:
            return ["%s=%s" % (flag, item) for item in items]
        return ([] if positional else [flag]) + [_bare(flag, item) for item in items]
    token = _token_of(argument, value, 0)
    return [_bare(flag, token)] if positional else ["%s=%s" % (flag, token)]


def _token_of(argument, item, index):
    """The token of the item at `index`: PAYLOAD_TOKEN at the Argument's `payload` index, for an object or a list alone,
    else the item's text, never a list, an object or a bool, which a JSON client sends for a flag that is no bool."""
    if index == argument.payload:
        if not isinstance(item, (dict, list)):
            raise outcomes.BadArgumentError("argument %s: takes a JSON object or a list", argument.flags[0])
        return PAYLOAD_TOKEN
    if isinstance(item, (dict, list, tuple)):
        raise outcomes.BadArgumentError("argument %s: takes one value, not a list or an object", argument.flags[0])
    if isinstance(item, bool):
        raise outcomes.BadArgumentError("argument %s: takes a value, not true or false", argument.flags[0])
    return str(item)


def _bare(flag, token):
    """`token` as a bare word of the argv, refused when it starts with a dash."""
    if token.startswith("-"):
        raise outcomes.BadArgumentError("argument %s: a value may not start with '-'", flag)
    return token


def load_payloads(operation, values, stdin):
    """
    The parsed `values` with each payload token replaced by the JSON it names (P726 PR 3): for an Argument with `payload`,
    the file at that token, or `stdin` for `-`, read and parsed; a one-value flag (`nargs` None) holds the token itself, a
    counted flag holds a list and the token sits at the index. A None (the flag not given) stays. The frontend reads, the
    Operation takes a value: reading stdin is the interface's job (P721 row 6). A file that cannot be read or is not JSON
    raises `CodedMessageError` with `codes.INPUT_UNREADABLE`.
    """
    for _, (held, key) in _payload_slots(operation, values):
        token = held[key]
        try:
            loaded = json.loads(stdin.read() if token == "-" else Path(token).read_text())
        except (OSError, ValueError) as broken:
            raise CodedMessageError("%s is not readable JSON: %s", "stdin" if token == "-" else token, broken, code=codes.INPUT_UNREADABLE) from None
        held[key] = loaded
    return values


def _payload_slots(operation, values):
    """(the Argument, and (the container, the key) of its token) for each payload that `values` holds (P726 PR 3, P1263):
    a one-value flag (`nargs` None) holds the token itself, a counted flag a list with the token at the index `payload`.
    A None, or the Argument's own default object, is a flag not given, and has no slot."""
    for argument in operation.arguments:
        if argument.payload is None or values.get(argument.dest) is None or values[argument.dest] is argument.default:
            continue  # the flag was not given (None, or the Argument's own default object)
        yield argument, _slot(argument, values)


def _put_payloads(operation, parsed, values):
    """`parsed` with each PAYLOAD_TOKEN put back as the object `values` holds at the same place (P1263), the mirror of
    `load_payloads`: a token that is not PAYLOAD_TOKEN stays, so a wrong argv cannot hide."""
    for argument, (held, key) in _payload_slots(operation, parsed):
        if held[key] == PAYLOAD_TOKEN:
            given, at = _slot(argument, values)
            held[key] = given[at]
    return parsed


def _slot(argument, values):
    """(the container, the key) of the payload token of `argument` in `values`."""
    return (values, argument.dest) if argument.nargs is None else (values[argument.dest], argument.payload)


#: Value: how one CLI run shows itself (P478), made once by `view_for`: the `style` of its stdout, the `painter` chosen
#: once for it, the `reporter` of its events and `render(result, tool, table=None)`, the text printed on stdout at the end
#: (`table`: the app's ScriptTable).
View = namedtuple("View", "style painter reporter render")


def view_for(operation, as_json, streams, environ=None, importer=import_rich):
    """The View of one run of `operation` (P478): the one place that decides --json, a pipe or a terminal, from what it is
    given. `streams` is (stdout, stderr), `environ` the environment (None: the process's, which `Terminal` reads) and
    `importer` gives rich. With --json: PLAIN, the events on stderr through TerminalReporter, which prints no heading, and
    the Operation's `json_renderer`, so both streams keep their bytes. Without: the style of stdout, its painter chosen
    once, a TextViewReporter over the Operation's `stages` with a TerminalSpinner when the style has motion, else
    NO_SPINNER (slice 2), and its `text_renderer` with the same painter. `render(result, tool, table)` takes the app's `table`
    (`HelpText.table`, #92), which only the text view reads."""
    stdout, stderr = streams
    if as_json:
        return View(PLAIN, PlainPainter, TerminalReporter(stderr), lambda result, tool, table=None: operation.json_renderer.render(result, tool, operation.name))
    style = Terminal(stdout=stdout).text_style(environ)
    painter = painter_for(style, importer)
    spinner = TerminalSpinner(stdout, painter, style, SystemClock(), ThreadTicker()) if style.motion else NO_SPINNER
    return View(style, painter, TextViewReporter(stdout, painter, operation.stages, spinner),
                lambda result, tool, table=None: operation.text_renderer.render(result, style, tool, painter, table))


def _unreadable_payload(prog, unreadable):
    """The result of a payload the frontend could not read (P726 PR 3): one could-not-run Finding of
    `codes.INPUT_UNREADABLE`, the one code `load_payloads` raises, with its fix (P935), and the sentence as a diagnostics
    line (`<prog>: <sentence>`), never the usage: a broken file is not a wrong flag."""
    return OperationResult(findings=[Finding.of(outcomes.COULD_NOT_RUN, None, codes.INPUT_UNREADABLE, str(unreadable))],
                           diagnostics=["%s: %s" % (prog, unreadable)])


def _answered(run, prog, reporter):
    """The result of `run()`, or of a payload it could not read (`_unreadable_payload`), and `reporter.finish()` after it
    whatever the end, Ctrl-C too: the run is over (P478)."""
    try:
        return run()
    except CodedMessageError as unreadable:
        return _unreadable_payload(prog, unreadable)
    finally:
        reporter.finish()


def _cli_values(operation, argv, text):
    """`values_of` for the command line: a value of a screen's argument there is a BadArgumentError."""
    values, as_json = values_of(operation, argv, text)
    for argument in operation.arguments:
        if argument.screen_only and values.get(argument.dest):  # the parsed value, so an abbreviation is refused too
            raise outcomes.BadArgumentError("%s is for a screen's tool, never the command line", argument.flags[0])
    return values, as_json


def _unsaid_refusals(result):
    """The line of each Finding, as `refusal_line` writes one: what stderr says when the text view printed nothing and the result has no
    diagnostics, such as for a SparkError from the run of an Operation whose text is its lines. An ok result has no Finding."""
    return ["%s (%s)%s" % (printable(each.sentence), printable(each.code), "; fix: %s" % printable(each.fix) if each.fix else "")
            for each in result.findings]


def run_cli(text, operation, argv=None, *, outside_builder, outside=None):
    """
    The exit code of `operation` run as a CLI. It parses `argv` (sys.argv without the script when None) from the
    Operation's arguments and answers a bad flag with the Renderer's `render_bad_argument` under --json, or the usage on
    stderr (P433). The envelope's `tool` is `text.tool`, or the Operation's name (P707). `view_for` makes the run's View
    (P478). Unless a test gave `outside`, it builds it with `outside_builder(project, effects, reporter, values)`: the
    View's Reporter, which `run_operation` masks with the Operation's `privacy_for(project)` (P677, P1263), and the
    parsed values plus `json` (P737).
    It runs, finishes the Reporter, prints the View's rendering on stdout, flushed, then the diagnostics on stderr
    through `guard_lines`, and returns the exit code of the result's status. Silence gets `_unsaid_refusals`. A text view with a step and no
    `text.table` prints nothing on stdout, adds NO_TABLE_CRASH after the diagnostics and exits could-not-run: the run
    already wrote, so the CLI says it in one line and never in a traceback (#92). The one place in the core that prints (X2).
    """
    parser, renderer, tool = parser_for(text, operation), operation.json_renderer, text.tool or operation.name
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        values, as_json = _cli_values(operation, argv, text)
    except outcomes.BadArgumentError as bad:
        refused = OperationResult(findings=[Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT, str(bad), text.bad_argument_fix or codes.BAD_ARGUMENT.fix % text.prog)])
        line = renderer.render_bad_argument(refused, tool, operation.name) if JSON_FLAG in argv else None
        if line is None:
            parser.exit_with_usage(guard_lines(str(bad) + (" — " + text.bad_argument_fix if text.bad_argument_fix else "")))
        print(line)
        return outcomes.EXIT_COULD_NOT_RUN
    view = view_for(operation, as_json, (sys.stdout, sys.stderr))
    result = _answered(lambda: run_operation(operation, load_payloads(operation, values, sys.stdin), outside, bound_builder(outside_builder, values, as_json, terminal=True),
                                             DEFAULT_RUN._replace(reporter=view.reporter, follow_up=text.follow_up)), text.prog, view.reporter)
    code = outcomes.EXIT_FOR[result.status()]
    try:
        said = view.render(result, tool, text.table)
    except NoScriptTableError:  # after the run: its write stands, and the person reads one line
        said, code = "", outcomes.EXIT_COULD_NOT_RUN
        result = result._replace(diagnostics=list(result.diagnostics) + [NO_TABLE_CRASH % operation.name])
    if said:
        print(said, flush=True)  # P478: before the diagnostics, so a stop's lines come after the status line
    elif not as_json and not result.diagnostics:
        result = result._replace(diagnostics=_unsaid_refusals(result))
    if result.diagnostics:
        print(guard_lines("\n".join(result.diagnostics)), file=sys.stderr)
    return code
# --- end MVP ---
