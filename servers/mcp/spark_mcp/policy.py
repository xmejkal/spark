"""The MCP server's RunPolicy, with no SDK (P1302 review): what the server asks of every call and sets itself. It is the
one place of both rules, through the core's seams: `values_for` expands a leading `~` of `project` (P1465), the form that
the paths' mask writes; `why_not` refuses a call with no absolute `project` before any run, so the core masks the refusal,
and its fix names the checkout's folder of that name when there is one; `hidden` leaves the server's own `svg` and the App's `seen` (P1579) out of the
listed schema, on every Operation, because a model never sets them; `preset` holds the values the server sets on a preview
runner (`dry_run`); `listed_schema` lists `project` with no default."""

import os
from pathlib import Path
from typing import Optional

from spark.core import codes, outcomes
from spark.core.catalogue_runner import RunPolicy
from spark.core.result import Finding

#: The argument a call must give: there is no default project, and the server's working folder is never read.
REQUIRED = ("project",)
#: The argument the server sets itself on the Operations that an App draws: the picture, which only the App reads. It is
#: also the data key of an answer's picture (make-picture's), which stays in Claude's text up to SVG_TEXT_MAX_BYTES.
SVG_KEY = "svg"
#: The most of a picture's UTF-8 bytes that an answer's text carries for Claude (the largest picture spark draws today is 21,104).
SVG_TEXT_MAX_BYTES = 65536
#: The argument only the App sends (P1579): the fingerprint of the scene it holds, so a model never fills it.
SEEN_KEY = "seen"
NO_PROJECT_SENTENCE = "%s: the call names no project, or one that is not an absolute path, and this server never reads its own working folder"
NO_PROJECT_FIX = ("call again with `project`: the absolute path of the project folder, the one that holds requirements.json "
                  "(a relative path or `.` is refused; a path that starts with `~` works)")
#: The fix when the checkout holds a folder of the relative name: the absolute path it names, as a checked fact.
NAMED_FIX = ("call again with `project` %s, the folder of that name in the checkout this server runs from "
             "(a path that starts with `~` works)")
#: What the core's help puts after a default of the working folder; the listed description leaves it out.
HERE_WORDS = " (default: here)"
#: What only this server adds to `project`'s description: it expands `~`, which the CLI's help does not say.
TILDE_WORDS = " (an absolute path, or one that starts with ~)"


class McpRunPolicy(RunPolicy):
    """Strategy: the MCP server's rules over the base's. Every served Operation needs an absolute `project`. The Operations
    in `app_ops` (by `operation.name`) get `svg` true from the server (`values_for`), and `hidden` keeps `svg` out of every
    listed schema. `preset` is the base's: a preview runner's `dry_run`, which `hidden` also leaves out."""

    def __init__(self, privacy_for=None, app_ops=(), checkout=None, preset=None):
        super().__init__(preset=preset, privacy_for=privacy_for)
        self.app_ops = tuple(app_ops)
        self.checkout = None if checkout is None else Path(checkout)

    @staticmethod
    def expanded(value):
        """A string with its leading `~` expanded (`~user` too); anything else as it is."""
        return os.path.expanduser(value) if isinstance(value, str) else value

    def _fix_for(self, value):
        """The fix of a refusal: the absolute path of the checkout's folder named `value` when it holds requirements.json
        (a fact checked here; the checkout holds no requirements.json itself, so an empty value gets none), else the general fix."""
        if self.checkout is not None and isinstance(value, str):
            named = self.checkout / value
            if (named / "requirements.json").is_file():
                return NAMED_FIX % named
        return NO_PROJECT_FIX

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        for key in REQUIRED:
            value = given.get(key)
            if not isinstance(value, str) or not os.path.isabs(value):
                return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NO_PROJECT_SENTENCE % operation.name, self._fix_for(value))
        return None

    def hidden(self, operation):
        return super().hidden(operation) | {SVG_KEY, SEEN_KEY}

    def values_for(self, name, given):
        """`given` with the server's own values for the Operation `name`: `svg` true on an App's Operation, whatever the call
        said, and no `svg` on any other, and `project` with its leading `~` expanded on every Operation. Anything but a JSON object goes on as it is, for
        the runner to refuse."""
        if not isinstance(given, dict):
            return given
        values = dict(given)
        for key in REQUIRED:
            if key in values:
                values[key] = self.expanded(values[key])
        if name in self.app_ops:
            values[SVG_KEY] = True
        else:
            values.pop(SVG_KEY, None)  # the picture is the server's to ask for, never a call's
        return values

    @staticmethod
    def listed_schema(arguments):
        """The listed `properties` of a row's `arguments`: each required one with no default and no `(default: here)`."""
        listed = dict(arguments)
        for key in REQUIRED:
            if key in listed:
                schema = {name: value for name, value in listed[key].items() if name != "default"}
                if isinstance(schema.get("description"), str):
                    schema["description"] = schema["description"].replace(HERE_WORDS, "") + TILDE_WORDS
                listed[key] = schema
        return listed
