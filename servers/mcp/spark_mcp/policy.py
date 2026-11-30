"""The MCP server's RunPolicy, with no SDK (P1302 review): what the server asks of every call and sets itself. It is the
one place of both rules, through the core's seams: `why_not` refuses a call with no absolute `project` before any run, so
the core masks the refusal; `hidden` leaves the server's own `svg` out of the listed schema; `listed_schema` lists
`project` with no default."""

import os
from typing import Optional

from spark.core import codes, outcomes
from spark.core.catalogue_runner import RunPolicy
from spark.core.result import Finding

#: The argument a call must give: there is no default project, and the server's working folder is never read.
REQUIRED = ("project",)
#: The argument the server sets itself on the Operations that an App draws: the picture, which only the App reads.
SVG_KEY = "svg"
NO_PROJECT_SENTENCE = "%s: the call names no project, or one that is not an absolute path, and this server never reads its own working folder"
NO_PROJECT_FIX = ("call again with `project`: the absolute path of the project folder, the one that holds requirements.json "
                  "(a relative path or `.` is refused)")
#: What the core's help puts after a default of the working folder; the listed description leaves it out.
HERE_WORDS = " (default: here)"


class McpRunPolicy(RunPolicy):
    """Strategy: the MCP server's rules over the base's. Every served Operation needs an absolute `project`. The Operations
    in `app_ops` get `svg` true from the server (`values_for`), which `hidden` keeps out of the listed schema."""

    def __init__(self, privacy_for=None, app_ops=()):
        super().__init__(privacy_for=privacy_for)
        self.app_ops = tuple(app_ops)

    def why_not(self, operation, given, effects, yes) -> Optional[Finding]:
        for key in REQUIRED:
            value = given.get(key)
            if not isinstance(value, str) or not os.path.isabs(value):
                return Finding.of(outcomes.COULD_NOT_RUN, None, codes.BAD_ARGUMENT_VALUES, NO_PROJECT_SENTENCE % operation.name, NO_PROJECT_FIX)
        return None

    def hidden(self, operation):
        return super().hidden(operation) | ({SVG_KEY} if operation.name in self.app_ops else set())

    def values_for(self, name, given):
        """`given` with the server's own values for the Operation `name`: `svg` true on an App's Operation, whatever the call
        said. Anything but a JSON object goes on as it is, for the runner to refuse."""
        if not isinstance(given, dict) or name not in self.app_ops:
            return given
        return dict(given, **{SVG_KEY: True})

    @staticmethod
    def listed_schema(arguments):
        """The listed `properties` of a row's `arguments`: each required one with no default and no `(default: here)`."""
        listed = dict(arguments)
        for key in REQUIRED:
            if key in listed:
                schema = {name: value for name, value in listed[key].items() if name != "default"}
                if isinstance(schema.get("description"), str):
                    schema["description"] = schema["description"].replace(HERE_WORDS, "")
                listed[key] = schema
        return listed
