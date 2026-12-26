"""
The help of an Operation, from its own class attributes, for every interface (the one source): what it does (`summary`),
how to use it (`details`), its options (each Argument's help, type, choices and default) and what usually comes next
(`then`). Each frontend wraps it in its own form: the CLI's `--help`, an MCP tool's description and input schema, an A2A
skill. `help_problems` is the check that each Operation has all of it.
"""

import hashlib
import json

from platform_base.core.describe_operations import APPLY_DEST, summary_of
from platform_base.core.operation import JSON_DEST, Operation
from platform_base.core.outcomes import BadArgumentError
from platform_base.core.text_guards import named, only_seen

#: The longest `details` (characters) that every interface takes well: an MCP tool's description holds the summary,
#: the details and the next line, and a chat reads every tool's description on each turn.
DETAILS_MOST = 500
#: The heading of the line that names what usually comes next.
NEXT = "Next, usually: "
#: What each effect means to a reader, in the order the pages say them; `reads` is not said, because every one reads.
EFFECTS = (("writes", "writes the app's data"), ("deletes", "deletes data"),
           ("fetches", "reaches another service or app over the network"), ("runs", "runs a program"),
           ("board", "acts on a board that is plugged in"), ("asks", "asks the person a question itself"))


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


def changes_said(operation, applied=False):
    """What a run of `operation` may do beyond reading, as a sentence, and whether it waits for `--apply` (`applied`: it was given)."""
    said = [means for effect, means in EFFECTS if effect in operation.widest_effects()]
    if not said:
        return "It only reads."
    waits = not applied and any(argument.dest == APPLY_DEST and argument.kind is bool for argument in operation.arguments)
    return "It " + "; it ".join(said) + "." + (" It changes nothing until you add --apply." if waits else "")


def names_its_thing(operation):
    """Whether `operation`, a class or an instance, can say what a run of it changes (`changes_what`)."""
    return (operation if isinstance(operation, type) else type(operation)).changes_what is not Operation.changes_what


def thing_said(operation, values, privacy_for=None):
    """What a run of `operation` with `values` changes, by its name and in quotes, or "". A thing that cannot be named, such as one that is gone,
    stops no question: the person then reads the values alone. The Operation's own mask and `privacy_for` (a project's Privacy) both hold, as in a run.
    They mask each whole text, before the cut, and once more without its unseen characters: a secret in pieces would not be found."""
    try:
        texts = operation.changes_what(values)
        texts = [str(text or "") for text in ([texts] if isinstance(texts, str) else texts or ())]
        project = operation.written_project(values) or values.get("project")
        masks = [privacy.mask_text for privacy in (each(project) for each in (operation.privacy_for, privacy_for) if each) if privacy]
        for change in [*masks, only_seen, *masks]:
            texts = [change(text) for text in texts]
        return named(texts)
    except Exception:  # noqa: BLE001  the run itself says what is wrong with its values
        return ""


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
    flags, and the input schema without its help words and the hint that a text is long), its effects and the keys of its answer. It changes by itself
    when one of these changes, and not when only a help text does. It does not see a change in what `run` does, nor in
    an answer with no `data_keys`. Choices are hashed in their order: give them as a tuple, not a set. A class or an
    instance."""
    cls = operation if isinstance(operation, type) else type(operation)
    schema = cls().input_schema()
    schema["properties"] = {dest: {key: value for key, value in each.items() if key not in ("description", "examples", "contentMediaType")}
                            for dest, each in schema["properties"].items()}
    contract = {"arguments": schema, "flags": [list(argument.flags) for argument in cls.arguments],
                "effects": sorted(cls.widest_effects()), "data": sorted(cls.data_keys)}
    return hashlib.sha256(json.dumps(contract, sort_keys=True, default=str).encode()).hexdigest()[:12]


def help_problems(catalogue, details=False, facts=(), examples=()):
    """One sentence for each gap in the help of the Operations of `catalogue` ({op: class}): no summary, an option with no
    help, or a `then` that names itself or no Operation of the catalogue (a subclass inherits its parent's `then`: say
    `then = ()` to close it). The summary may come from the `--<name>` Argument, as `summary_of` reads it. Empty when all
    is said. Details that name another Operation whose name has a space (an MCP tool says it with `_`), or that are longer
    than `DETAILS_MOST`, are named too: say the other in `then`. With `details`, an Operation with no `details` is named
    too. A wrong fact of a value (`About`) is named, and for each Operation in `facts` (the app's own, not the platform's)
    also each value and answer that says nothing of itself: a screen and an agent would have to guess it. An example that a call would refuse is named, and
    each Operation of `examples` that needs a value and shows no call. An app's tests call it."""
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
        said += ["%s: %s" % (op, problem) for problem in _wrong_examples(cls, op in examples)]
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


def _wrong_examples(cls, wanted):
    """The examples that a call would refuse, and with `wanted` the lack of one where a value is needed."""
    from platform_base.core.cli import checked_values  # here, because the CLI writes its help with this module

    operation, said = cls(), []
    for values in cls.examples:
        try:
            checked_values(operation, json.loads(json.dumps(values)))  # as a chat sends it
        except (BadArgumentError, TypeError) as wrong:
            said.append("its example %s is refused: %s" % (values, wrong))
    if wanted and not cls.examples and operation.input_schema().get("required"):
        said.append("say in examples one call that works, because it needs a value")
    return said


def _missing_facts(cls):
    """A value with choices, a yes or no and a path say enough of themselves."""
    open_ones = [argument.flags[0] for argument in cls.arguments if argument.about is None and not argument.choices
                 and argument.kind in (str, int) and not argument.screen_only]
    said = ["say in about where %s comes from, or that the person writes it" % flag for flag in open_ones]
    return said + ([] if isinstance(cls.data_keys, dict) and cls.data_keys else ["say in data_keys what each value of the answer means"])
