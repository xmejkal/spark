"""
The values of a run written back as the words of a command line (P1263): `argv_of` is the inverse of `cli.values_of`. A frontend that
is not the command line checks its values through it, and the help writes an example with it, so an example is always a line that parses.
"""

from platform_base.core.operation import JSON_DEST, takes_many
from platform_base.core.outcomes import BadArgumentError

# --- MVP ---
#: The token `argv_of` writes where a payload goes (P1263): the frontend hands the object, so it names no file. Never "-",
#: which `cli.load_payloads` reads as stdin, and an MCP server's stdin is its channel.
PAYLOAD_TOKEN = "<payload>"


def argv_of(operation, values):
    """The argv that `values_of` parses back to `values` (P1263), the inverse of `values_of`. A key that no Argument takes,
    `json` too, is refused. A value None, or the Argument's own default object, is left out. The positionals come first,
    so a counted flag cannot take them; when one of them starts with a dash, such as a text that begins with a bullet, they come last, after `--`,
    which ends the flags. A positional that can be left out is refused after one that was: argparse would give its value to the
    first. Each Argument's tokens are `_tokens_of`'s."""
    taken = {argument.dest: argument for argument in operation.arguments if argument.dest != JSON_DEST}
    unknown = sorted(str(key) for key in set(values) - set(taken))
    if unknown:
        raise BadArgumentError("no argument takes %s", ", ".join(unknown))
    leading, flags, left_out = [], [], None
    for argument in taken.values():
        value, positional = values.get(argument.dest), not argument.flags[0].startswith("-")
        if value is None or value is argument.default:
            left_out = left_out or (argument.flags[0] if positional else None)
            continue
        tokens = _tokens_of(argument, value, positional)
        if positional and left_out and tokens and argument.nargs in ("?", "*", "+"):
            raise BadArgumentError("argument %s: give %s too", argument.flags[0], left_out)
        (leading if positional else flags).extend(tokens)
    return flags + ["--"] + leading if any(token.startswith("-") for token in leading) else leading + flags


def _tokens_of(argument, value, positional):
    """The tokens of one Argument's `value`: a bool flag alone for True and none for False; a counted flag, then one token
    per item; a repeated flag as `--flag=item` per item; a one-value flag as `--flag=value`, so a value that starts with a
    dash parses; a positional as its bare tokens (`argv_of` says where they stand), of which `--` alone is refused. An item of a counted flag
    that starts with a dash is refused, which Python 3.9 and 3.13 parse apart."""
    flag = argument.flags[0]
    if argument.kind is bool:
        if not isinstance(value, bool):
            raise BadArgumentError("argument %s: takes true or false", flag)
        return [flag] if value else []
    if takes_many(argument):
        if not isinstance(value, (list, tuple)):
            raise BadArgumentError("argument %s: takes a list", flag)
        items = [_token_of(argument, item, index) for index, item in enumerate(value)]
        if argument.repeats:
            return ["%s=%s" % (flag, item) for item in items]
        return ([] if positional else [flag]) + [_bare(flag, item, positional) for item in items]
    token = _token_of(argument, value, 0)
    return [_bare(flag, token, positional)] if positional else ["%s=%s" % (flag, token)]


def _token_of(argument, item, index):
    """The token of the item at `index`: PAYLOAD_TOKEN at the Argument's `payload` index, for an object or a list alone,
    else the item's text, never a list, an object or a bool, which a JSON client sends for a flag that is no bool."""
    if index == argument.payload:
        if not isinstance(item, (dict, list)):
            raise BadArgumentError("argument %s: takes a JSON object or a list", argument.flags[0])
        return PAYLOAD_TOKEN
    if isinstance(item, (dict, list, tuple)):
        raise BadArgumentError("argument %s: takes one value, not a list or an object", argument.flags[0])
    if isinstance(item, bool):
        raise BadArgumentError("argument %s: takes a value, not true or false", argument.flags[0])
    return str(item)


def _bare(flag, token, positional):
    """`token` as a bare word of the argv. Refused: `--` alone, and an item of a counted flag that starts with a dash."""
    if token == "--" or (token.startswith("-") and not positional):
        raise BadArgumentError("argument %s: a value may not be '--'" if positional else "argument %s: a value may not start with '-'", flag)
    return token
# --- end MVP ---
