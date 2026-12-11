"""
The kept .tsx board left alone, compared with the board this build made (P660): what its traces join, so a person is told when a kept board joins pins the firmware does not.
"""

import re

from spark.design import board_sections

#: The `did` of a kept entry for a .tsx left alone whose traces join other pins than this build's board (P660).
TRACES_DIFFER = "traces differ"
#: The `did` of a kept entry for a .tsx left alone with a trace in a form spark does not read, so it was not compared.
TRACES_NOT_COMPARED = "traces not compared"
#: How many traces of each side the stderr line names; --json lists them all.
TRACES_SHOWN = 10
#: A comment in a board file: JSX's `{/* … */}` and a line's `// …`. A trace in one is not a trace.
_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
#: The tag that opens a trace, with any whitespace after it, and a trace as the board emitter writes it:
#: `<trace from="A" to="B"`, any attribute after.
_TRACE_TAG = re.compile(r"%s\s" % re.escape(board_sections.TRACE_TAG.strip()))
_TRACE = re.compile(_TRACE_TAG.pattern + r'\s*from="([^"]*)"\s+to="([^"]*)"')


def _traces(text):
    """The traces of a board file as (from, to) in the order written, and how many it holds in a form spark does not
    read: a `<trace ` that is not `from="…" to="…"`, as a hand-kept board's ``from={`.Mcu > .${MCU.GND}`}``."""
    text = _COMMENT.sub("", text)
    read = _TRACE.findall(text)
    return read, len(_TRACE_TAG.findall(text)) - len(read)


def _compare_traces(kept_file, built_file):
    """
    The kept entry for a .tsx left alone whose traces are not this build's (P660), none when they are the same. A
    pin map that changed after the file was kept leaves it joining the old pins, and a person who wires from it or
    builds it by hand uses pins the firmware does not. A trace is its two ends, either way round; placement, comments
    and other attributes are not compared.
    """
    if not kept_file.is_file():
        return []
    try:
        kept, unread = _traces(kept_file.read_text(encoding="utf-8", errors="replace"))
        why = "%d trace(s) in it are in a form spark does not read" % unread if unread else None
    except OSError as unreadable:  # the file is left alone either way; what this run copies must not hang on it
        why = "it cannot be read: %s" % unreadable
    if why:
        return [{"file": str(kept_file), "did": TRACES_NOT_COMPARED, "why": why,
                 "line": "%s: %s (%s)" % (TRACES_NOT_COMPARED, kept_file, why)}]
    built, _ = _traces(built_file.read_text(encoding="utf-8", errors="replace"))
    kept_ends, built_ends = {frozenset(trace) for trace in kept}, {frozenset(trace) for trace in built}
    only_in_kept = ["%s to %s" % trace for trace in kept if frozenset(trace) not in built_ends]
    only_in_build = ["%s to %s" % trace for trace in built if frozenset(trace) not in kept_ends]
    if not only_in_kept and not only_in_build:
        return []
    why = ("it joins pins differently from the board this build made from the requirements, so do not wire or build "
           "from it: if you did not edit it, delete it to have it regenerated; if you did, carry this build's pins into it")
    return [{"file": str(kept_file), "did": TRACES_DIFFER, "why": why, "only_in_kept": only_in_kept,
             "only_in_build": only_in_build, "line": "%s: %s (%s)%s%s" % (
                 TRACES_DIFFER, kept_file, why, _show_traces("only in yours", only_in_kept),
                 _show_traces("only in this build", only_in_build))}]


def _show_traces(side, traces):
    """The indented lines that name one side's traces, TRACES_SHOWN of them and how many more."""
    lines = "".join("\n  %s: %s" % (side, trace) for trace in traces[:TRACES_SHOWN])
    more = len(traces) - TRACES_SHOWN
    return lines + ("\n  %s: %d more not shown" % (side, more) if more > 0 else "")
