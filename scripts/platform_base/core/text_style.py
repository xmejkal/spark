"""
The style of the text view (P1032): whether this run's stdout may show colour, a line that redraws itself, and the
marks' symbols. It is decided once per run from the stream and the environment, never from CLAUDECODE, which an IDE's
terminal sets too. It imports nothing of spark. `replies.Terminal`, the one class that reads a tty, asks it.
"""

import os
import unicodedata
from collections import namedtuple

# --- MVP ---
#: Value: how the text view may look on this run's stream, decided once per run (P1032). `colour`: SGR codes.
#: `motion`: a line that redraws itself (the spinner card reads it). `symbols`: the stream can encode the marks.
TextStyle = namedtuple("TextStyle", "colour motion symbols")
#: The style of a pipe, a file and Claude's shell: no codes, no motion, and the marks' symbols.
PLAIN = TextStyle(False, False, True)
#: The TERM values that cannot show colour or motion. "" is an unset TERM (D9).
DUMB_TERMS = ("", "dumb", "unknown")
#: The marks' symbols, which the stream's encoding must encode (D8).
SYMBOLS = "✓✗!"


def bar(value, most, wide, marks="━─"):
    """(the full part, the rest) of a bar of `wide` columns that shows `value` of `most`."""
    full = max(0, min(wide, round(wide * value / most) if most > 0 else 0))
    return marks[0] * full, marks[1] * (wide - full)


def columns_of(text):
    """How many columns `text` takes on a terminal: a wide character, such as a Japanese one or an emoji, takes two."""
    return sum(2 if unicodedata.east_asian_width(each) in "WF" else 1 for each in text)


def put(text, stream):
    """Print `text` on `stream` at once, and nowhere when the program started without it (None). A reader that left (`| head`) is no fault: the run goes on, and nobody hears the rest."""
    if stream is None:
        return  # `print` would take stdout instead, and an event would stand in its JSON
    try:
        print(text, file=stream, flush=True)
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())  # Python flushes the rest once more when it ends


def is_terminal(stream):
    """Whether `stream` is a terminal. A stream that raises in isatty(), such as a closed one, is no terminal,
    and neither is None, which a program started without that stream has."""
    try:
        return stream is not None and bool(stream.isatty())
    except (ValueError, OSError):
        return False


def can_encode_marks(stream):
    """Whether `stream`'s encoding encodes SYMBOLS. A stream with no encoding (a StringIO) holds any character."""
    encoding = getattr(stream, "encoding", None)
    if not encoding:
        return True
    try:
        SYMBOLS.encode(encoding)
    except (UnicodeEncodeError, LookupError):
        return False
    return True


def text_style_of(stream, environ):
    """The TextStyle for `stream` and `environ` (a mapping). NO_COLOR set and not empty removes colour and wins.
    FORCE_COLOR set and not empty adds colour, never motion. Else colour and motion come only with a terminal whose TERM
    is not in DUMB_TERMS. `symbols` is False when the stream's encoding cannot encode SYMBOLS. CLAUDECODE decides nothing."""
    motion = is_terminal(stream) and environ.get("TERM", "") not in DUMB_TERMS
    colour = (motion or bool(environ.get("FORCE_COLOR"))) and not environ.get("NO_COLOR")
    return TextStyle(colour, motion, can_encode_marks(stream))
# --- end MVP ---
