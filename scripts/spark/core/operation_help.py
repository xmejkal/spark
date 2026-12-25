"""
The help of an Operation, from its own class attributes, for every interface (the one source): what it does (`summary`),
how to use it (`details`), its options (each Argument's help, type, choices and default) and what usually comes next
(`then`). Each frontend wraps it in its own form: the CLI's `--help`, an MCP tool's description and input schema, an A2A
skill. `help_problems` is the check that each Operation has all of it.
"""

import hashlib
import json

from spark.core.describe_operations import summary_of
from spark.core.operation import JSON_DEST

#: The longest `details` (characters) that every interface takes well: an MCP tool's description holds the summary,
#: the details and the next line, and a chat reads every tool's description on each turn.
DETAILS_MOST = 500
#: The heading of the line that names what usually comes next.
NEXT = "Next, usually: "


def help_text(operation, name_of=lambda op: op):
    """The prose of `operation`'s help: its summary, its details and the line of what usually comes next, each name through
    `name_of` (an MCP tool's name; the CLI says the names as they are), or "" when it has none of them. A name that
    `name_of` gives None for (an Operation that interface does not offer) is left out. The options are not in it: each
    interface lists them its own way."""
    parts = [summary_of(operation), operation.details, next_line(operation, name_of)]
    return "\n\n".join(part for part in parts if part)


def next_line(operation, name_of=lambda op: op):
    """"Next, usually: a, b." for an Operation that names its `then`, else None."""
    named = [name for name in map(name_of, operation.then) if name]
    return NEXT + ", ".join(named) + "." if named else None


def about_row(argument, name_of=lambda op: op):
    """What `argument` says of its value (`about`), as JSON with only the facts that it says, or None when it says nothing. A
    source that `name_of` gives None for (an Operation that this interface does not offer) is not named: `"from": []` still says that
    the app knows the value, so nobody asks the person for it."""
    about = argument.about
    if about is None:
        return None
    sources = [{"operation": name_of(op), "at": at} for op, at in about.sources if name_of(op)]
    said = (("from", sources if about.sources else None), ("least", about.least), ("most", about.most), ("long", about.long or None),
            ("asked", None if about.asked else False), ("left_out", about.left_out))
    return {key: value for key, value in said if value is not None}


def about_words(argument, name_of=lambda op: op):
    """The same facts in words, for an agent's guide, or ""."""
    return said_about(about_row(argument, name_of))


def said_about(row):
    """An `about_row` in words, or ""."""
    said = row or {}
    ends = [word + " %s" % said[key] for key, word in (("least", "from"), ("most", "to")) if key in said]
    words = ["It comes from %s." % " or ".join("`%s`, at `%s`" % (one["operation"], one["at"]) for one in said["from"])] if said.get("from") else []
    words += [" ".join(ends).capitalize() + "."] if ends else []
    words += ["A whole text."] if "long" in said else []
    words += ["The caller fills it and asks nobody."] if "asked" in said else []
    return " ".join(words + (["Left out: %s." % said["left_out"].rstrip(".")] if "left_out" in said else []))


def fingerprint(operation):
    """The version of `operation`'s contract, made, not written: 12 hex characters of the SHA-256 of its options (their
    flags, and the input schema without its help words), its effects and the keys of its answer. It changes by itself
    when one of these changes, and not when only a help text does. It does not see a change in what `run` does, nor in
    an answer with no `data_keys`. Choices are hashed in their order: give them as a tuple, not a set. A class or an
    instance."""
    cls = operation if isinstance(operation, type) else type(operation)
    schema = cls().input_schema()
    schema["properties"] = {dest: {key: value for key, value in each.items() if key != "description"}
                            for dest, each in schema["properties"].items()}
    contract = {"arguments": schema, "flags": [list(argument.flags) for argument in cls.arguments],
                "effects": sorted(cls.widest_effects()), "data": sorted(cls.data_keys)}
    return hashlib.sha256(json.dumps(contract, sort_keys=True, default=str).encode()).hexdigest()[:12]


def help_problems(catalogue, details=False, facts=()):
    """One sentence for each gap in the help of the Operations of `catalogue` ({op: class}): no summary, an option with no
    help, or a `then` that names itself or no Operation of the catalogue (a subclass inherits its parent's `then`: say
    `then = ()` to close it). The summary may come from the `--<name>` Argument, as `summary_of` reads it. Empty when all
    is said. Details that name another Operation whose name has a space (an MCP tool says it with `_`), or that are longer
    than `DETAILS_MOST`, are named too: say the other in `then`. With `details`, an Operation with no `details` is named
    too. A wrong fact of a value (`About`) is named, and for each Operation in `facts` (the app's own, not the platform's)
    also each value and answer that says nothing of itself: a screen and an agent would have to guess it. An app's tests call it."""
    said = []
    for op, cls in catalogue.items():
        if not summary_of(cls):
            said.append("%s has no summary: one sentence of what it does" % op)
        if details and not cls.details:
            said.append("%s has no details: a few sentences of how to use it" % op)
        said += ["%s: the option %s has no help" % (op, argument.flags[0])
                 for argument in cls.arguments if argument.dest != JSON_DEST and not argument.screen_only and not argument.help]
        said += ["%s: then names %s, which is not in the catalogue" % (op, other) for other in cls.then if other not in catalogue]
        said += ["%s: then names itself, maybe from its parent class: say then = ()" % op] if op in cls.then else []
        said += ["%s: its details name %s, which each interface calls by another name: put it in then" % (op, other)
                 for other in catalogue if other != op and " " in other and other in (cls.details or "")]
        said += ["%s: %s" % (op, problem) for argument in cls.arguments for problem in _wrong_facts(argument, catalogue)]
        said += ["%s: %s" % (op, gap) for gap in _missing_facts(cls)] if op in facts else []
        if len(cls.details or "") > DETAILS_MOST:
            said.append("%s: its details are %d characters; at most %d reach every interface well" % (op, len(cls.details), DETAILS_MOST))
    return said


def _wrong_facts(argument, catalogue):
    flag, about = argument.flags[0], argument.about
    if about is None:
        return []
    said = ["%s comes from %s, which is not in the catalogue" % (flag, op) for op, _ in about.sources if op not in catalogue]
    if (about.least, about.most) == (None, None):
        return said
    if argument.kind is not int:
        return said + ["%s has a range, and only a whole number takes one" % flag]
    defaults = argument.default if isinstance(argument.default, (list, tuple)) else [argument.default]
    said += ["%s has the default %s, which is outside its range" % (flag, one) for one in defaults if type(one) is int
             and ((about.least is not None and one < about.least) or (about.most is not None and one > about.most))]
    if (about.least is None or about.least < 0) and (not flag.startswith("-") or argument.nargs not in (None, "?")):
        said.append("%s can be less than 0, and only a flag with one value takes that from a chat" % flag)
    return said


def _missing_facts(cls):
    """A value with choices, a yes or no and a path say enough of themselves."""
    open_ones = [argument.flags[0] for argument in cls.arguments if argument.about is None and not argument.choices
                 and argument.kind in (str, int) and not argument.screen_only]
    said = ["say in about where %s comes from, or that the person writes it" % flag for flag in open_ones]
    return said + ([] if isinstance(cls.data_keys, dict) and cls.data_keys else ["say in data_keys what each value of the answer means"])
