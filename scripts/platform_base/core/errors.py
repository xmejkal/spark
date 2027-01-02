"""The errors that carry a code: CodedMessageError, a refusal with its code (P716), and SparkError, the error an Operation
raises to answer instead of crashing (P442, W3-3), which `run_operation` turns into one Finding."""

import errno
import os
from pathlib import Path

from platform_base.core import outcomes
from platform_base.core.codes import PERMISSION_DENIED, fix_of
from platform_base.core.language import t
from platform_base.core.text_guards import ValueMessageError, printable


# --- MVP ---
class CodedMessageError(ValueMessageError):
    """Error: a ValueMessageError that names its `code`, the word an agent decides on, never the sentence (P716). Every
    raise must give it: `raise ToolError("%s: no tool called %r", name, tool, code=records_codes.UNKNOWN_TOOL)`."""

    def __init__(self, template, *values, code):
        super().__init__(template, *values)
        self.code = code


class SparkError(CodedMessageError):
    """
    Error: an Operation's answer that is no result, with its `code`, its `fix` (the one a Code holds unless `fix` is given,
    `codes.fix_of`, P853) and its `status` (`outcomes.COULD_NOT_RUN` unless `outcomes.PROBLEMS` is given). A
    ValueMessageError: the template is a constant and the values follow it, each put on one line. `run_operation` turns
    it into one Finding of that severity, so an envelope carries it as any item. A TypeError when a plain-str code comes
    with no fix. The template and the fix are translated here, so no raise asks for it.
    """

    def __init__(self, template, *values, code, fix=None, status=outcomes.COULD_NOT_RUN):
        super().__init__(t(template), *values, code=code)
        self.fix, self.status = t(fix_of(code, fix)), status


#: The same under a name that names no app: what an app raises when it refuses inside an Operation.
Refusal = SparkError


def denied_path(filename, access=os.access):
    """The path the system refused (P1802): the first folder of `filename`'s path, from the top, that `access` will not let spark open, else
    the path itself, or its folder when it is not there yet (a write into a folder that refuses)."""
    path = Path(os.path.abspath(filename))
    for folder in reversed(path.parents):
        if not access(folder, os.X_OK):
            return folder
    return path if path.exists() else path.parent


def refused_by_system(error):
    """True for the PermissionError that is the file system's refusal: EACCES with a path. EPERM (macOS's Privacy & Security) is none."""
    return isinstance(error, PermissionError) and error.errno == errno.EACCES and bool(error.filename)


def permission_denied(error):
    """The SparkError of a PermissionError that names a path (P1802), the code `permission_denied`: it names the folder the system refused."""
    path = denied_path(error.filename)
    return SparkError("the app has no permission to open %s", path, code=PERMISSION_DENIED, fix=PERMISSION_DENIED.fix % printable(str(path)))
# --- end MVP ---


def refusal_line(refused):
    """The diagnostics line of a refusal that a view prints no finding for: the sentence, the code and the fix, masked as
    any line (P913, P671)."""
    return "%s (%s); fix: %s" % (printable(str(refused)), refused.code, printable(refused.fix))
