"""
The `--help` page of one command (and what a wrong call says), drawn from the Operation, the one source of its help: what it does,
how to call it, each value with its meaning, whether it is needed and its form, an example, how to use it and what usually comes next.
argparse still reads the command line. Only the page is ours, because argparse has no place for a form, a meaning of each choice or an
example. A page is lines of (text, role) spans, which the run's painter paints, so a pipe gets plain text.
"""

import re
import shutil
import sys
import textwrap
from pathlib import Path

from platform_base.core.argument_tokens import PAYLOAD_TOKEN, argv_of
from platform_base.core.operation import JSON_DEST, is_needed, is_positional
from platform_base.core.operation_help import changes_said, summary_of
from platform_base.core.outcomes import AnsweringParser
from platform_base.core.renderers import PlainPainter, import_rich, paint_or_plain, painter_for, shell_word
from platform_base.core.replies import Terminal
from platform_base.core.text_style import put

# --- MVP ---
#: The widest page (columns), and the narrowest one: longer lines are hard to read, and shorter ones break words.
WIDEST, NARROWEST = 100, 40
#: The widest column of names. A longer name stands on a line of its own.
NAMES_MOST = 24
#: What an example writes for a value that is a JSON file on the command line.
EXAMPLE_FILE = "values.json"
#: How argparse names the arguments of a wrong call.
MISSING = "the following arguments are required: "
NAMED = re.compile(r"^argument (.+?): ")


def width_of():
    """The columns of a page on this terminal, or in a pipe (`COLUMNS`, else 80)."""
    return max(NARROWEST, min(WIDEST, shutil.get_terminal_size((80, 24)).columns))


def wrapped(text, width, indent=""):
    """`text` as lines of at most `width` columns behind `indent`: each paragraph wrapped, and a paragraph that has line breaks of its
    own kept as it is, because somebody laid it out."""
    lines = []
    for paragraph in (text or "").strip("\n").split("\n\n"):
        said = paragraph.split("\n") if "\n" in paragraph else textwrap.wrap(paragraph, width - len(indent), break_long_words=False, break_on_hyphens=False)
        lines += [""] * bool(lines) + [indent + line if line else "" for line in said]
    return lines


def rows(pairs, width, indent="  ", role="value"):
    """Two columns: each pair is (name, lines of text). The names stand in the first column, painted as `role`, and the text is wrapped
    in the second."""
    column = max((len(name) for name, _ in pairs if len(name) <= NAMES_MOST), default=2) + 2
    lines = []
    for name, said in pairs:
        text = [line for each in said for line in (wrapped(each, width - len(indent) - column) or [""])]
        if len(name) > column - 2:
            lines.append([(indent, "fact"), (name, role)])
        else:
            lines.append([(indent, "fact"), (name, role), (" " * (column - len(name)) + (text.pop(0) if text else ""), "fact")])
        lines += [[(indent + " " * column + line, "fact")] for line in text]
    return lines


def value_name(argument):
    """The word for the value of `argument`: its metavar, its choices when they are few, or its dest in capitals; "" for a switch."""
    if argument.kind is bool:
        return ""
    few = argument.choices and not argument.metavar and len("|".join(map(str, argument.choices))) <= NAMES_MOST
    word = "|".join(map(str, argument.choices)) if few else argument.metavar or argument.dest.upper()
    word = " ".join(word) if isinstance(word, tuple) else word
    if isinstance(argument.nargs, int) and not isinstance(argument.metavar, tuple):
        word = " ".join([word] * argument.nargs)
    return word + (" ..." if argument.nargs in ("+", "*") else "")


def form_of(argument):
    """The form of the value, in words, where its name and help do not show it: a number and its range, a path, a file, a list."""
    about = argument.about
    ends = [word % end for end, word in ((about.least, "from %s"), (about.most, "to %s")) if end is not None] if about else []
    kind = {int: " ".join(["A whole number"] + ends), Path: "A path"}.get(argument.kind, "")
    kind = "A JSON file, or - for the input" if argument.payload is not None and argument.nargs is None else kind
    many = "Give it once for each value" if argument.repeats else "One or more" if argument.nargs == "+" else ""
    return ". ".join(each for each in (kind, many) if each)


def shown_default(argument):
    """The value a left out argument has, as the page says it, or ""."""
    if argument.kind is bool or argument.default in (None, "", (), []) or str(argument.default) == ".":
        return ""
    return "%s" % (argument.default,)


class CommandHelp:
    """Renderer: the page of `operation` as the command `text.prog` (a `cli.HelpText`). `text.command_of` writes the command of another
    Operation by its name (`job-hunter ad decide`), or None: the name as it is."""

    def __init__(self, text, operation):
        self.text, self.operation = text, operation
        self.command_of = text.command_of or (lambda op: op)

    def page(self, width):
        """The whole page, as lines of spans."""
        operation, text = self.operation, self.text
        summary = summary_of(operation) if text.description is None else text.description
        shown = [argument for argument in operation.arguments if not argument.screen_only]
        values = [argument for argument in shown if argument.dest != JSON_DEST]
        also = [("--json", [argument.help]) for argument in shown if argument.dest == JSON_DEST] + [("-h, --help", ["show this page"])]
        lines = [[(line, "heading")] for line in wrapped(summary, width)] + [[(line, "quiet")] for line in wrapped(changes_said(operation), width)]
        lines += self.section("Use", [[(line, "command")] for line in self.use(values, width)])
        lines += self.section("Values", rows([self.row(argument) for argument in values], width) + self.one_of(values)) if values else []
        lines += self.section("Example", [[("  " + line, "command")] for line in self.examples()])
        lines += self.section("How to use it", [[(line, "fact")] for line in wrapped(operation.details, width, "  ")] if operation.details else [])
        lines += self.section("Next, usually", [[("  " + self.command_of(op), "command")] for op in operation.then if self.command_of(op)])
        lines += self.section("Also", rows(also, width))
        return lines + ([[]] + [[(line, "fact")] for line in wrapped(text.epilog, width)] if text.epilog else [])

    @staticmethod
    def section(heading, lines):
        """A blank line, the heading and `lines`, or nothing when there are none."""
        return [[], [(heading, "heading")]] + lines if lines else []

    def use(self, values, width):
        """How to call it: the needed values by name, and one word for all the others."""
        words = [value_name(each) if is_positional(each) else " ".join(filter(None, [each.flags[0], value_name(each)])) for each in values if is_needed(each)]
        words += ["[%s]" % value_name(each) for each in values if is_positional(each) and not is_needed(each)]
        words += ["[options]"] if any(not is_needed(each) and not is_positional(each) for each in values) else []
        lines, line = [], "  " + self.text.prog
        for word in words:
            if len(line) + 1 + len(word) > width - 2:
                lines, line = lines + [line + " \\"], "     "
            line += " " + word
        return lines + [line]

    def row(self, argument):
        """(the name with the word for its value, the lines that say what it is) of one argument."""
        name = value_name(argument) if is_positional(argument) else " ".join(filter(None, [", ".join(argument.flags), value_name(argument)]))
        about, default = argument.about, shown_default(argument)
        known = [self.command_of(op) for op, _ in about.sources if self.command_of(op)] if about else []
        facts = [form_of(argument), "Find it with: " + " or ".join(dict.fromkeys(known)) if known else "", "Without it: " + default if default else
                 "Without it: " + about.left_out if about and about.left_out else ""]
        said = [("needed: " if is_needed(argument) else "") + (argument.help or "")] + [each for each in facts if each]
        if isinstance(argument.choices, dict):
            wide = max(len(str(choice)) for choice in argument.choices)
            said += ["%s  %s" % (str(choice).ljust(wide), means) for choice, means in argument.choices.items()]
        elif argument.choices and "|" not in name:
            said += ["One of: %s" % ", ".join(map(str, argument.choices))]
        return name, said

    @staticmethod
    def one_of(values):
        """A line for each group of arguments that exclude each other."""
        groups = {}
        for argument in values:
            groups.setdefault(argument.group, []).append(argument.flags[0])
        return [[("  Give only one of %s." % ", ".join(flags), "fact")] for group, flags in groups.items() if group and len(flags) > 1]

    def examples(self):
        """Each example of the Operation as a line that a shell runs."""
        return [example_line(self.text.prog, self.operation, values) for values in self.operation.examples]

    def after_a_wrong_call(self, message, width):
        """What helps after argparse's `message`: the arguments that it names, an example, and where the whole page is."""
        named = NAMED.match(message)
        names = message[len(MISSING):].split(", ") if message.startswith(MISSING) else named.group(1).split("/") if named else []
        wrong = [argument for argument in self.operation.arguments if not argument.screen_only
                 and {*argument.flags, argument.dest, argument.metavar if isinstance(argument.metavar, str) else None} & set(names)]
        lines = [[]] + rows([self.row(argument) for argument in wrong], width) if wrong else []
        lines += self.section("Example", [[("  " + line, "command")] for line in self.examples()[:1]])
        return lines + [[], [("Everything about it: ", "fact"), (self.text.prog + " --help", "command")]]


def example_line(prog, operation, values):
    """The command line of `values`, as a person types it: `--as apply`, and not `--as=apply`, unless the value starts with a dash."""
    words = []
    for token in argv_of(operation, values):
        flag, equals, value = token.partition("=")
        apart = equals and "--" not in words and flag.startswith("--") and not value.startswith("-") and value
        words += [flag, value] if apart else [token]
    return " ".join([prog] + [EXAMPLE_FILE if word == PAYLOAD_TOKEN else shell_word(word) for word in words])


class CommandParser(AnsweringParser):
    """Facade: argparse for one command, whose help page and wrong call are `help_page`'s (a CommandHelp). argparse says its own usage line."""

    help_page = None

    def format_help(self):
        return PlainPainter.paint(self.help_page.page(width_of())) + "\n"

    def print_help(self, file=None):
        painted(self.help_page.page(width_of()), sys.stdout if file is None else file)

    def exit_with_usage(self, message):
        try:
            super().exit_with_usage(message)
        finally:  # it prints its two lines and exits: the help comes after them
            painted(self.help_page.after_a_wrong_call(message, width_of()), sys.stderr)


def painted(lines, stream):
    """Print `lines` of spans on `stream`: in color on a terminal, else plain."""
    put(paint_or_plain(painter_for(Terminal(stdout=stream).text_style(), import_rich), lines), stream)
# --- end MVP ---
