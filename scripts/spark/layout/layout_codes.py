"""The words of the layout area: a leaf, which imports nothing of spark but the core's leaf `codes`, so that
every reader can use it."""

from spark.core.codes import Code

PLANNER_FAULT = "planner_fault"

#: The same-pins check's codes (P279; Codes since P1355, DC2): what a join plan connects differently from the points.
NOT_JOINED = Code("not_joined", "an end is not joined to the other ends of its point",
                  "wire from the sheet's steps, not from the drawing")
JOINED_TO_OTHER = Code("joined_to_other", "two points are joined, a short",
                       "wire from the sheet's steps, not from the drawing")
JOINED_TO_UNUSED = Code("joined_to_unused", "a point is joined to a pin that no point names, such as board 5V, a short",
                        "wire from the sheet's steps, not from the drawing")
#: The same-pins check's three Codes, which a DrawingDiffersResult and a DifferenceResult carry.
SAME_PINS_CODES = (NOT_JOINED, JOINED_TO_OTHER, JOINED_TO_UNUSED)
#: show-layout's refusal of a surface id the project has no surface of (P1237): `kind_for` gives it.
UNKNOWN_SURFACE = Code("unknown_surface", "the project has no surface of that id", "give --surface one of: %s")
#: Each Code of the layout area and the one sentence that says what it means (PLANNER_FAULT's is in drawing.CODES).
CODES = {code: code.meaning for code in SAME_PINS_CODES + (UNKNOWN_SURFACE,)}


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
