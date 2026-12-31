"""
The text view of a run's events (P478): what a person reads on stdout while a CLI runs without --json. `TextViewReporter`
prints each LINE as `events.TerminalReporter` prints it, and a heading `[n/N] name` when a stage of the Operation's
`stages` begins (a row with `begins` True; N counts those), painted by the run's painter (P1032). A WAIT prints its line too, and its spinner draws under it until
the next event (slice 2). Under --json the events stay `TerminalReporter`'s, on stderr.
"""

import shutil

from platform_base.core.events import BEGIN, LINE, PROGRESS, WAIT, Reporter, event_lines
from platform_base.core.operation import names_that_begin
from platform_base.core.renderers import paint_or_plain
from platform_base.core.spinner import NO_SPINNER
from platform_base.core.text_guards import printable
from platform_base.core.text_style import bar, columns_of, put

# --- MVP ---
#: The heading of the nth of N stages: presentation, so the view makes it from the stage's name, never the Event.
HEADING = "[%d/%d] %s"
#: The columns of a count's bar, those of its indent, frame, spaces and seconds, and the fewest for its words: with less room the bar goes.
BAR, AROUND, WORDS_LEAST = 24, 15, 10


def count_spans(event, columns):
    """The row of a PROGRESS after its frame: its words, cut so that the row stays one row, its bar and its numbers."""
    said, numbers = printable(event.text), " %d of %d" % (event.done, event.of)
    room = columns - AROUND - len(numbers)
    wide = BAR if room - BAR >= WORDS_LEAST else 0
    if columns_of(said) > room - wide:
        while said and columns_of(said) > room - wide - 3:
            said = said[:-1]
        said += "..." if room - wide > 3 else ""
    full, rest = bar(event.done, event.of, wide)
    return [(" %s " % said, "fact"), (full, "value"), (rest, "quiet"), (numbers, "fact")]


def tenth_of(event):
    """What a pipe has a line for: each tenth of a count, so a count of a thousand is eleven lines, and each one of a count up to ten."""
    return event.code, event.of, event.done if event.of <= 10 else event.done * 10 // event.of


class TextViewReporter(Reporter):
    """Strategy: the text view's Reporter (P478). A BEGIN whose code is the name of the nth of the N `stages` prints the
    heading `[n/N] name` through `painter`, one blank line before it when a line was printed under the heading before, so
    headings that follow each other stand together (P1700). A stage whose `begins` is False is not numbered. A LINE or a WAIT prints at
    once as `event_lines` gives it, plain, and a WAIT then starts `spinner` (slice 2: NO_SPINNER draws nothing), which
    every next event and `finish` stop first. A PROGRESS redraws one row in place with a bar (`spinner.show`), and with NO_SPINNER it is a
    line for each tenth. Any other kind prints nothing. It decides on kind and code, never on text."""

    def __init__(self, stream, painter, stages=(), spinner=NO_SPINNER):
        self.stream, self.painter, self.spinner = stream, painter, spinner
        self.names = names_that_begin(stages)  # P1700: only a stage that begins is numbered
        self.tenth = None  # the last tenth of a count that has a line
        self.headed = self.lined = False  # a heading was printed, and a line since it: the next heading gets a blank line before it

    def report(self, event):
        if event.kind == PROGRESS and self.spinner is not NO_SPINNER:
            self.spinner.show(count_spans(event, shutil.get_terminal_size().columns))
            return
        self.spinner.stop()  # the row goes before anything else prints
        if event.kind == BEGIN and event.code in self.names:
            self._heading(self.names.index(event.code) + 1, event.code)
        elif event.kind in (LINE, WAIT) or (event.kind == PROGRESS and tenth_of(event) != self.tenth):
            put(event_lines(event), self.stream)
            self.lined = self.headed
        if event.kind in (BEGIN, PROGRESS):  # a line between two counts leaves it, so that a pipe is not flooded
            self.tenth = tenth_of(event) if event.kind == PROGRESS else None
        if event.kind == WAIT:
            self.spinner.start()

    def finish(self):
        self.spinner.stop()  # the run is over: no row and no hidden cursor stay

    def _heading(self, number, name):
        heading = paint_or_plain(self.painter, [[(printable(HEADING % (number, len(self.names), name)), "heading")]])
        put(("\n" if self.lined else "") + heading, self.stream)
        self.headed, self.lined = True, False
# --- end MVP ---
