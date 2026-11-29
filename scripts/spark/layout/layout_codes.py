"""The words of the layout area: a leaf, which imports nothing of spark, so that every reader can use it."""

PLANNER_FAULT = "planner_fault"


class LayoutError(Exception):
    """Error: the steps cannot be laid out: a fact the layout needs is missing, or the board has no room. `code` (one of
    the codes of the board's kind, required) and `subject` say which, so a caller never reads the message. `record` is
    the id of the part record that lacks the fact, None when no record is known. `drawing.NotDrawnError` is its old
    name, the same class, until N-K."""

    def __init__(self, message, code, subject=None, record=None):
        super().__init__(message)
        self.code = code
        self.subject = subject
        self.record = record
