"""The errors of the programs an app depends on. The message is the whole sentence, its values are flattened to one line each, and its `code` is one
the app raises with (`AppPrograms(codes=...)`)."""
from platform_base.core.errors import CodedMessageError


class ProgramError(CodedMessageError):
    """Error: a program the app cannot use: missing, refused, turned off, or a list it cannot read."""


class ProgramMissingError(ProgramError):
    """Error: a program that is not installed. Its sentence says what installs it."""
