"""The MCP server's RunPolicy, with no SDK (P1302 review): what the server asks of every call and sets itself. It is the
one place of both rules, through the core's seams: `values_for` expands a leading `~` of each path (P1465, P1534), the form that
the paths' mask writes; `why_not` refuses a call with no absolute path before any run, so the core masks the refusal: every path
an Operation takes (`Operation.path_arguments`) must be absolute, and the arguments that hold the project are required;
the fix of a `project` names the checkout's folder of that name when there is one; `hidden` leaves the server's own `svg` and the App's `seen` (P1579) out of the
listed schema, on every Operation, because a model never sets them; `preset` holds the values the server sets on a preview
runner (`dry_run`); `listed_schema` lists each required path with no default."""

import os
from pathlib import Path
from typing import Optional

from spark import operation_catalogue
from spark.core import codes, outcomes
from spark.core.catalogue_runner import RunPolicy
from spark.core.result import Finding

#: The paths MCP requires of a call, by `dest`, in the order they are asked: the argument that holds the project (an Operation
#: has one or two). There is no default project, and the server's working folder is never read. It repeats what
#: `Operation.written_project` knows, because the schema needs it without values (P1534).
REQUIRED_PATHS = ("project", "project_and_picks", "project_and_items", "requirements", "keep")
#: What only this server asks of an Operation's call, by its name (P1534). build-board builds in the flow's own form
#: (`offer_steps`): `requirements` is `<keep>/requirements.json`, and `sim_dir` stays the build's own (`<keep>/sim`).
BUILD_BOARD = "build-board"
REQUIREMENTS_FILE = "requirements.json"
HIDDEN_OF = {BUILD_BOARD: {"sim_dir"}}
#: The argument the server sets itself on the Operations that an App draws: the picture, which only the App reads. It is
#: also the data key of an answer's picture (make-picture's), which stays in Claude's text up to SVG_TEXT_MAX_BYTES.
SVG_KEY = "svg"
#: The most of a picture's UTF-8 bytes that an answer's text carries for Claude (the largest picture spark draws today is 21,104).
SVG_TEXT_MAX_BYTES = 65536
#: The argument only the App sends (P1579): the fingerprint of the scene it holds, so a model never fills it.
SEEN_KEY = "seen"
NO_PROJECT_SENTENCE = "%s: the call names no project, or one that is not an absolute path, and this server never reads its own working folder"
#: The sentence of a path, other than the project, that is missing or is not absolute: the op and the argument.
NOT_ABSOLUTE_SENTENCE = "%s: `%s` is missing or is not an absolute path, and this server never reads its own working folder"
NOT_ABSOLUTE_FIX = "call again with `%s` as an absolute path (a path that starts with `~` works)"
#: The sentences of build-board's form: the op, then the folder it keeps into.
BUILD_FORM_SENTENCE = "%s: over this server it builds in the flow's form, with `requirements` the file `requirements.json` of the folder `keep` names"
BUILD_FORM_FIX = "call again with `requirements` %s and `keep` %s"
NO_SIM_DIR_SENTENCE = "%s: `sim_dir` is not served; the simulation project goes to `sim` in the folder `keep` names"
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

    @staticmethod
    def required_of(operation):
        """The dests of `REQUIRED_PATHS` that `operation` takes as a path, in their order."""
        held = {dest for dest, _ in operation.path_arguments()}
        return [dest for dest in REQUIRED_PATHS if dest in held]

    def _refusal(self, operation, dest, value):
        """The could-not-run Finding of a path `dest` that is missing or not absolute: the project's own words for `project`."""
        if dest == REQUIRED_PATHS[0]:
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NO_PROJECT_SENTENCE % operation.name, self._fix_for(value))
        return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NOT_ABSOLUTE_SENTENCE % (operation.name, dest), NOT_ABSOLUTE_FIX % dest)

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        found = {(dest, index): value for dest, index, value in operation.paths_of(given)}
        for dest in self.required_of(operation):  # each token of a required path must hold a value
            if any(held == dest and (dest, index) not in found for held, index in operation.path_arguments()):
                return self._refusal(operation, dest, given.get(dest))
        for (dest, _), value in found.items():
            if not os.path.isabs(value):
                return self._refusal(operation, dest, value)
        return self._build_form(operation, given)

    @staticmethod
    def _build_form(operation, given):
        """The refusal of build-board's call that is not in the flow's form, or None: no `sim_dir`, and `requirements` the file of `keep`."""
        if operation.name != BUILD_BOARD:
            return None
        if given.get("sim_dir") is not None:
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NO_SIM_DIR_SENTENCE % operation.name)
        wanted = os.path.join(str(given["keep"]), REQUIREMENTS_FILE)
        if os.path.normpath(str(given["requirements"])) != os.path.normpath(wanted):
            return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, BUILD_FORM_SENTENCE % operation.name,
                              BUILD_FORM_FIX % (wanted, given["keep"]))
        return None

    def hidden(self, operation):
        return super().hidden(operation) | {SVG_KEY, SEEN_KEY} | HIDDEN_OF.get(operation.name, set())

    def values_for(self, name, given):
        """`given` with the server's own values for the Operation `name`: `svg` true on an App's Operation, whatever the call
        said, and no `svg` on any other, and each path of the Operation with its leading `~` expanded (a list's other items stay).
        Anything but a JSON object goes on as it is, for the runner to refuse."""
        if not isinstance(given, dict):
            return given
        values = dict(given)
        operation = operation_catalogue.CATALOGUE.get(name)
        for dest, index, value in operation.paths_of(values) if operation else ():
            held = values[dest]
            values[dest] = [self.expanded(item) if i == index else item for i, item in enumerate(held)] if isinstance(held, list) else self.expanded(value)
        if name in self.app_ops:
            values[SVG_KEY] = True
        else:
            values.pop(SVG_KEY, None)  # the picture is the server's to ask for, never a call's
        return values

    @staticmethod
    def listed_schema(arguments):
        """The listed `properties` of a row's `arguments`: each path that the call must give, with no default and no `(default: here)`."""
        listed = dict(arguments)
        for key in REQUIRED_PATHS:
            if key in listed:
                schema = {name: value for name, value in listed[key].items() if name != "default"}
                if isinstance(schema.get("description"), str):
                    schema["description"] = schema["description"].replace(HERE_WORDS, "") + TILDE_WORDS
                listed[key] = schema
        return listed
