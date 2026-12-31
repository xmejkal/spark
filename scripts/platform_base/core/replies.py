"""
The questions an Operation cannot answer itself, and who answers them (P737). A `Question` is typed, so Claude or a person
reads what is asked, how to answer it and where the answer is. A `ReplyStrategy` answers it: from replies given ahead
(scripted), live in a terminal (step R2), or not now. `RepliesStore` keeps the project's replies file, the one scripted
channel: it answers AGENT and EITHER questions, never one asked of the PERSON (P1785). An unanswered question is unchecked: the run's status is `could-not-run`, and `data.open` holds the questions.
`OutsideWorld.replies` is the strategy's `reply`, given to an Operation that declares ASKS. `ConsentStrategy`
(`spark.bench.deploy_gate`) is the member that answers a yes or no: the deploy's yes. The first Operation that asks is
`ResearchPart` (step 4).
"""

import abc
import difflib
import getpass
import json
import math
import os
import sys
from collections import namedtuple
from pathlib import Path

from platform_base.core import outcomes
from platform_base.core.part_name import write_file
from platform_base.core.codes import (BAD_ARGUMENT_REPLIES_UNREADABLE, BAD_ARGUMENT_VALUES, BAD_ARGUMENT_REPLIES_UNWRITABLE, BAD_REPLY, BAD_REPLY_AS_ASKED, NEEDS_REPLY,
                              NEEDS_REPLY_PERSON, UNKNOWN_REPLY, UNKNOWN_REPLY_NEAR)
from platform_base.core.errors import SparkError
from platform_base.core.result import Finding
from platform_base.core.text_guards import guard_lines
from platform_base.core.text_style import is_terminal, text_style_of

# --- MVP ---
#: The kinds of a Question: a yes or no, a value in `answer_form` and `unit`, or one of `choices`.
YES_NO, VALUE, CHOICE = "yes_no", "value", "choice"
KINDS = (YES_NO, VALUE, CHOICE)
#: Who a Question is asked of. An AGENT question is never shown to a person in a terminal; a PERSON question needs
#: the person's hands or eyes (a revision, a soldered header); EITHER goes to whoever is there.
PERSON, AGENT, EITHER = "person", "agent", "either"
ASKED_OF = (PERSON, AGENT, EITHER)
#: The replies file of a project: run 1 writes it as a template, Claude or the person fills it, run 2 reads it.
REPLIES_FILE = Path(".spark") / "research-replies.json"
#: The top key of the replies file.
REPLIES_KEY = "replies"
#: `Reply.answered_by` of a reply read from a file.
FROM_FILE = "replies file %s"
#: `Reply.answered_by` of a reply typed in a terminal. The deploy's yes says it too.
TYPED_BY = "typed in a terminal by %s"
#: The words of a question asked live: the hint after the text, what a yes or no takes, the cited page, what closed the input,
#: and what a typed line lacks when the question names a unit. A citation's `at` says the page itself ("page 1").
LATER_HINT = "(%s, Enter = later)"
YES_OR_NO = "yes or no"
SEE_PAGE = "see %s, %s"
LEFT_LINE = "input closed (Ctrl-C or Ctrl-D): the rest stays open"
NOT_IN_FORM = "the reply is %r, and the question takes a number or JSON in %s: %s"
YES_WORDS, NO_WORDS = ("yes", "y"), ("no", "n")
#: The sentence of an open question's Finding.
WAITING = "waiting on a reply: %s"
#: What a reply lacks, by kind.
NOT_YES_NO = "the reply is %r, and a %s question takes yes or no (true or false)"
NOT_A_CHOICE = "the reply is %r, and the choices are %s"
EMPTY = "the reply is empty"
NOT_FINITE = "the reply is %r, not a finite number"
#: The sentences of `reply_problems`.
UNKNOWN_KEY = "no open question has the key %s"
NOT_OPEN = "the key %s is a fact already filled, not open; a reply to it would overwrite the fact"
#: What a kind takes, for a question with no `answer_form` and no `example`.
KIND_FORMS = {YES_NO: "true or false", VALUE: "a value that is not empty", CHOICE: "one of the choices"}
WRONG_SHAPE = 'a replies file is {"replies": {"<key>": {"value": ..., "note": "...", "cites": {...}}}}, or a bare "<key>": value'


class Question(namedtuple("Question", "key text kind asked_of why unit answer_form example choices cites page_yes", defaults=(None,) * 6 + (False,))):
    """
    Value: one thing an Operation cannot answer itself. `key` is the fact path it fills (`physical.mounting_holes`) or a
    decision's name. `text` is one sentence. `kind` is YES_NO, VALUE or CHOICE, `asked_of` PERSON, AGENT or EITHER.
    `answer_form` says the shape in words, `example` holds placeholders only, never a number Claude can copy, and `cites`
    is `{document, at}`: the kept document and the page, so the question is answerable from the store with no other reading.
    `page_yes` is True only where the person's Yes on a page may answer it (P1727: the look's read question); it is data of the question, never an
    item of `data.open`, and `page_yes_answers` is the one predicate that reads it.
    """

    def __new__(cls, *values, **named):
        question = super().__new__(cls, *values, **named)
        if question.kind not in KINDS or question.asked_of not in ASKED_OF or (question.kind == CHOICE and not question.choices):
            raise ValueError("a Question has a kind of %s and an asked_of of %s, and a choice has choices; got %r" % (KINDS, ASKED_OF, question))
        return question

    def to_dict(self):
        """The envelope's item in `data.open`: every field but `page_yes`."""
        return {key: value for key, value in self._asdict().items() if key != "page_yes"}

    def misfit(self, value):
        """What `value` lacks as an answer to this question, or None when it fits its kind: a yes or no is a bool, a choice
        is one of `choices`, a value is not empty and, as a number, finite. The record's own rules check the fact itself."""
        if self.kind == YES_NO:
            return None if isinstance(value, bool) else NOT_YES_NO % (value, YES_NO)
        if self.kind == CHOICE:
            return None if value in self.choices else NOT_A_CHOICE % (value, ", ".join(self.choices))
        if isinstance(value, float) and not math.isfinite(value):
            return NOT_FINITE % (value,)
        return EMPTY if value in ("", [], {}, None) else None


#: Value: one answer. `answered_by` is spark's: "replies file <name>", "typed in a terminal by …", a consent's `who`. `at`
#: is the time when the answerer gave it, or None when the channel carries no time (a file). `cites` is `{document, at}` or None.
Reply = namedtuple("Reply", "key value answered_by at note cites", defaults=(None, None, None))


class ReplyStrategy(abc.ABC):
    """Strategy: how a Question gets its Reply. `reply(question)` gives a Reply, or None for "not now": the Operation puts
    the question on the run's open list."""

    @abc.abstractmethod
    def reply(self, question):
        """The Reply to `question`, or None."""


class GivenReplyStrategy(ReplyStrategy):
    """Strategy: replies the agent gave ahead, a dict of key to Reply (a RepliesStore's `load`). Scripted, and never a PERSON
    answer (P1785): what the agent wrote cannot show that the person said it, so a question asked of the PERSON stays open."""

    def __init__(self, replies):
        self.replies = dict(replies)

    def reply(self, question):
        if question.asked_of == PERSON:
            return None  # P1785: a file cannot show that the person said it
        return self.replies.get(question.key)


class DeferringReplyStrategy(ReplyStrategy):
    """Strategy: nothing is answered now. A null object with no state: every question stays open."""

    def reply(self, question):
        return None


class ChainedReplyStrategy(ReplyStrategy):
    """Strategy: the strategies in order, and the first Reply wins. None when none answers. The frontend chains the replies
    file before the terminal, so a person is asked only what the file left open."""

    def __init__(self, strategies):
        self.strategies = list(strategies)

    def reply(self, question):
        for strategy in self.strategies:
            reply = strategy.reply(question)
            if reply is not None:
                return reply
        return None


class OneQuestionReplyStrategy(ReplyStrategy):
    """Strategy: `strategy` answers the one question whose key is `key`, and every other question gets None (P1727). A frontend whose
    person said yes to a question that the page showed hands this to one call, so the yes never answers another question. The question of that
    key must be one that `page_yes_answers` allows: any other (a question of another touch, one asked of an agent) is a SparkError
    `bad_argument`, and nothing is answered."""

    def __init__(self, key, strategy):
        self.key, self.strategy = key, strategy

    def reply(self, question):
        if question.key != self.key:
            return None
        if not page_yes_answers(question):
            raise SparkError("the key %s names a question that the person's Yes on a page does not answer", self.key, code=BAD_ARGUMENT_VALUES)
        return self.strategy.reply(question)


def _in_the_foreground(stream):
    """Whether this process may read the tty `stream` now. A stream with no file behind it, as in a test, always gives its lines."""
    try:
        descriptor = stream.fileno()
    except (AttributeError, ValueError):
        return True
    try:
        return os.tcgetpgrp(descriptor) == os.getpgrp()
    except AttributeError:  # Windows has no process groups
        return True
    except OSError:  # not the terminal that controls this process
        return False


class Terminal:
    """Adapter: the person's terminal, stdin and stdout, behind spark's interface. The streams are bound when it is built, so a
    stream redirected before that is the one used. `live` says whether both are a tty
    that this run may read: a job in the background would stop there. `say` shows masked, guarded text. `ask` shows a
    prompt and reads one line, stripped. It gives None when the input closed: Ctrl-C, or Ctrl-D (the end of the input). The caller
    keeps what it has. The one class that reads a tty (rule X2): `TerminalConsentStrategy` and `TerminalReplyStrategy` go through it, and
    `text_style` gives the text view's TextStyle of its stdout (P1032).
    `mask` is the run's Privacy where the caller has one (the deploy), so a line shows no home path. Research gives none yet."""

    def __init__(self, stdin=None, stdout=None, mask=None):
        self.stdin, self.stdout = stdin or sys.stdin, stdout or sys.stdout
        self.mask = mask or (lambda text: text)

    @property
    def live(self):
        return is_terminal(self.stdin) and is_terminal(self.stdout) and _in_the_foreground(self.stdin)

    def text_style(self, environ=None):
        """The TextStyle of this terminal's stdout in `environ`, or in this process's environment when None (P1032, P478)."""
        return text_style_of(self.stdout, os.environ if environ is None else environ)

    def say(self, text):
        self.stdout.write(guard_lines(self.mask(text)) + "\n")
        self.stdout.flush()

    def ask(self, prompt):
        self.stdout.write(guard_lines(self.mask(prompt)))
        self.stdout.flush()
        try:
            line = self.stdin.readline()
        except KeyboardInterrupt:
            return None
        return None if line == "" else line.strip()  # "" with no newline is the end of the input; Enter is "\n"


class TerminalReplyStrategy(ReplyStrategy):
    """Strategy: the questions asked live, one at a time, in a `Terminal`, one strategy per run. It never shows an AGENT question.
    Enter leaves a question open. An answer that does not fit its kind, or a line that is not a number or JSON for a question with a
    unit, is said and leaves the question open, with no second try. A closed input (Ctrl-C, Ctrl-D) says LEFT_LINE once and leaves
    this and every later question open, so what was answered before is kept. `who` is the login of the person at the terminal."""

    def __init__(self, terminal, user_name=getpass.getuser):
        self.terminal, self.user_name, self.left = terminal, user_name, False

    @property
    def who(self):
        return TYPED_BY % self.user_name()

    def reply(self, question):
        if question.asked_of == AGENT or self.left:
            return None
        typed = self.terminal.ask(self._prompt(question))
        if typed is None:
            self.left = True
            self.terminal.say(LEFT_LINE)
            return None
        if typed == "":
            return None
        value = self._value(question, typed)
        lacks = question.misfit(value)
        if not lacks and question.kind == VALUE and question.unit and isinstance(value, str):
            lacks = NOT_IN_FORM % (typed, question.unit, question.answer_form or KIND_FORMS[VALUE])
        if lacks:
            self.terminal.say(lacks)
            return None
        return Reply(question.key, value, self.who, None, None, question.cites)

    @staticmethod
    def _prompt(question):
        """The question as the person reads it: the text and the hint, `why`, the cited page, the numbered choices, then `> `."""
        hint = YES_OR_NO if question.kind == YES_NO else question.unit or question.answer_form or KIND_FORMS[question.kind]
        lines = ["%s %s" % (question.text, LATER_HINT % hint)]
        lines += [question.why] if question.why else []
        lines += [SEE_PAGE % (question.cites.get("document"), question.cites.get("at"))] if isinstance(question.cites, dict) else []
        lines += ["  %d %s" % (number, choice) for number, choice in enumerate(question.choices or (), 1)]
        return "\n".join(lines) + "\n> "

    @staticmethod
    def _value(question, typed):
        """What the typed line means for the question's kind: yes or no as a bool, a choice by number or by its text, a value as JSON
        when it parses (a number, a list, an object as `answer_form` asks) and the text itself when it does not."""
        if question.kind == YES_NO:
            return True if typed.lower() in YES_WORDS else False if typed.lower() in NO_WORDS else typed
        if question.kind == CHOICE:
            numbers = [str(number) for number in range(1, len(question.choices) + 1)]
            return question.choices[numbers.index(typed)] if typed in numbers else typed
        try:
            return json.loads(typed)
        except ValueError:
            return typed


class TextFileWriter:
    """Adapter: `write(path, text)` writes a text file, making its folder first; the one place in the core that may (rule T1).
    `RepliesStore` writes through it. It is not an OutsideWorld field yet: `write` enters there with its first Operation."""

    def __init__(self, replace=None):
        self.replace = replace  # the rename step (`write_file`'s own), swapped in a test to cut a write halfway

    def write(self, path, text):
        """The whole text through `part_name.write_file` (P1635): a write cut halfway leaves the old file whole, and equal text writes
        nothing. A file its owner made read-only is refused before any write. The new file gets the umask's mode and replaces a link
        at `path`; a private file goes through `write_file(..., private=True)`."""
        path = Path(path)
        if path.exists() and not os.access(path, os.W_OK):  # a rename would replace a file its owner made read-only
            raise PermissionError("%s is not writable" % path)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_file(path, text, replace=self.replace)


class RepliesStore:
    """
    Store: the one replies file of a project, `<project>/.spark/research-replies.json`, not the person's store. `dump`
    writes a template: every open key with `"value": null`, and keeps what is in the file, so a rerun adds nothing twice and
    Claude fills values and invents no key. `load` gives the dict of Reply for the keys with a value; a null is "not answered yet".
    """

    def __init__(self, path):
        self.path = Path(path)

    @classmethod
    def for_project(cls, project):
        return cls(Path(project) / REPLIES_FILE)

    def _read(self):
        """The file's `replies` object. A file that is missing, is not JSON or has another shape is a SparkError `bad_argument`,
        with the fix of `codes.BAD_ARGUMENT_REPLIES_UNREADABLE`."""
        try:
            given = json.loads(self.path.read_text(encoding="utf-8"))[REPLIES_KEY]
            if not isinstance(given, dict):
                raise TypeError(WRONG_SHAPE)
            return given
        except (OSError, ValueError, KeyError, TypeError) as why:
            raise SparkError("the replies file %s cannot be read: %s", self.path, why, code=BAD_ARGUMENT_REPLIES_UNREADABLE)

    def load(self):
        """The replies in the file, by key, each with `answered_by` set. A bare `"<key>": value` is read as `{"value": value}`, an
        object too unless it carries `value` (the template always writes one). A file that cannot be read is `_read`'s SparkError."""
        entries = {key: entry if isinstance(entry, dict) and "value" in entry else {"value": entry} for key, entry in self._read().items()}
        return {key: Reply(key, entry["value"], FROM_FILE % self.path.name, None, entry.get("note"), entry.get("cites"))
                for key, entry in entries.items() if entry.get("value") is not None}

    def unanswered_keys(self):
        """The keys the file holds with no value (a null), in the file's order: what `load` leaves out, by its rule, so the two never disagree
        (P1118). Not every one is a question a run still asks (a used answer is set back to null by `clear`): the reader that names a question
        filters. A missing file holds none; one that cannot be read is `_read`'s SparkError."""
        if not self.path.exists():
            return []
        answered = self.load()
        return [key for key in self._read() if key not in answered]

    def clear(self, prefix):
        """Set to null the value of every key that starts with `prefix`, so a reply given ahead answers one run only (P865).
        It writes only when a key had a value. Returns the keys it cleared. A file that cannot be read is `_read`'s SparkError,
        and one that cannot be written is a SparkError `bad_argument` too."""
        held = self._read()
        cleared = sorted(key for key, entry in held.items() if key.startswith(prefix)
                         and (entry.get("value") if isinstance(entry, dict) else entry) is not None)
        for key in cleared:
            held[key] = dict(held[key], value=None) if isinstance(held[key], dict) else None
        if cleared:
            try:
                TextFileWriter().write(self.path, json.dumps({REPLIES_KEY: held}, indent=1, ensure_ascii=False) + "\n")
            except OSError as why:
                raise SparkError("the replies file %s cannot be written: %s", self.path, why, code=BAD_ARGUMENT_REPLIES_UNWRITABLE)
        return cleared

    def dump(self, questions, answers=None):
        """Write the template: the file's entries as they are, plus `{"value": null, "note": "", "cites"}` per open key it lacks. With
        `answers` (key to Reply or None), a key answered this run gets that value instead of null, also instead of a null in the file, so
        a typed answer survives a run that wrote nothing."""
        held = self._read() if self.path.exists() else {}
        unanswered = [key for key, entry in held.items() if (entry.get("value", entry) if isinstance(entry, dict) else entry) is None]  # `load`'s rule
        for question in questions:
            reply = (answers or {}).get(question.key)
            entry = held.setdefault(question.key, {"value": reply.value if reply else None, "note": "", "cites": question.cites})
            if reply and question.key in unanswered:
                held[question.key] = {**(entry or {"note": "", "cites": question.cites}), "value": reply.value}
        TextFileWriter().write(self.path, json.dumps({REPLIES_KEY: held}, indent=1, ensure_ascii=False) + "\n")


#: The placeholder of the agent's replies file in a step's arguments (the requirements' step).
REPLIES_PLACEHOLDER = "<your replies file>"


def reply_strategy_for(path, terminal=None):
    """The replies given ahead in the file at `path`, then the person at `terminal` when it is live, chained in that order; with
    neither, nothing answered now. Research's frontend and the bench's build it (P737, P865)."""
    parts = [GivenReplyStrategy(RepliesStore(path).load())] if path else []
    parts += [TerminalReplyStrategy(terminal)] if terminal is not None and terminal.live else []
    return ChainedReplyStrategy(parts) if parts else DeferringReplyStrategy()


def order_open(questions):
    """The open list's order: a PERSON question first, the rest as asked."""
    return sorted(questions, key=lambda question: question.asked_of != PERSON)


#: The page's fix of a person's yes or no question (P1727): the page shows a Yes below the question, and the line is the other way.
PAGE_YES_FIX = "press Yes below, or run the line below in your own terminal window"
#: The same fix on a page that has no line to paste (P1758): the Yes is the only way. Like PAGE_YES_FIX it ends with no full stop.
PAGE_YES_ONLY_FIX = "press Yes below"


def page_yes_answers(question):
    """Whether the person's Yes on a page answers `question` (P1727), the one predicate: the question says so (`page_yes`, set from its touch's
    data) and it is a yes or no asked of the PERSON, which a `ConsentStrategy` also answers. The page's words (`page_words`) and the run's reply
    (`OneQuestionReplyStrategy`) both ask it."""
    return question.page_yes and question.kind == YES_NO and question.asked_of == PERSON


def page_words(question):
    """The Finding's `on_page` of an open `question` (P1727): its text and `PAGE_YES_FIX` where the person's Yes on the page answers it, else
    None. A host puts it in place of the chat's words, and flags the item (`answerable_on_page`) by its presence."""
    return (question.text, PAGE_YES_FIX) if page_yes_answers(question) else None


def needs_reply_findings(questions, replies_path, line):
    """One unchecked Finding per open question, code `needs_reply`, the key as subject: the run is `could-not-run` until
    the replies come. `line` is the command that runs the Operation again; the fix adds `--replies`, except for a question
    asked of the PERSON, which a replies file never answers (P1785): its fix sends the person to `line`, and a yes or no also
    carries the page's words (`on_page`, P1727)."""
    return [Finding.of(outcomes.COULD_NOT_RUN, question.key, NEEDS_REPLY_PERSON, WAITING % question.text,
                       NEEDS_REPLY_PERSON.fix % ("ask the person to run %s in their own terminal" % line))
            ._replace(on_page=page_words(question))
            if question.asked_of == PERSON else
            Finding.of(outcomes.COULD_NOT_RUN, question.key, NEEDS_REPLY, WAITING % question.text,
                       NEEDS_REPLY.fix % (replies_path, line, replies_path)) for question in questions]


def _misfit(key, question, lacks):
    """The `bad_reply` of a value that does not fit `question`: its fix quotes the question's `example` when it has one,
    else its `answer_form`, else what its kind takes."""
    if question.example is not None:
        return Finding.of(outcomes.PROBLEMS, key, BAD_REPLY, lacks, BAD_REPLY.fix % (json.dumps(question.example),))
    return Finding.of(outcomes.PROBLEMS, key, BAD_REPLY_AS_ASKED, lacks, BAD_REPLY_AS_ASKED.fix % (question.answer_form or KIND_FORMS[question.kind]))


def reply_problems(replies, questions, filled=()):
    """The problems in `replies` (key to Reply) against the open `questions`: a key no question has is `unknown_reply`
    with the nearest open key, a key in `filled` (a fact the record holds) is `unknown_reply` too, because a stray reply
    would overwrite a fact, and a value that does not fit its question's kind is `bad_reply` (`_misfit`). Nothing here is
    silent."""
    open_by_key = {question.key: question for question in questions}
    found = []
    for key, reply in replies.items():
        if key in open_by_key:
            question = open_by_key[key]
            lacks = question.misfit(reply.value)
            if lacks:
                found.append(_misfit(key, question, lacks))
        elif key in filled:
            found.append(Finding.of(outcomes.PROBLEMS, key, UNKNOWN_REPLY, NOT_OPEN % key))
        else:
            nearest = difflib.get_close_matches(key, list(open_by_key), n=1)
            if nearest:
                found.append(Finding.of(outcomes.PROBLEMS, key, UNKNOWN_REPLY_NEAR, UNKNOWN_KEY % key, UNKNOWN_REPLY_NEAR.fix % nearest[0]))
            else:
                found.append(Finding.of(outcomes.PROBLEMS, key, UNKNOWN_REPLY, UNKNOWN_KEY % key))
    return found
# --- end MVP ---
