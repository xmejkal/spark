"""The words of the perfboard area (P1500): a leaf, which imports nothing of spark but the core's leaf `codes`."""

from spark.core.codes import Code

# --- MVP ---
#: The record of a perfboard holds no hole pitch or no hole grid, so spark cannot lay its pads (could-not-run). The fix is a
#: template with the record's id.
NO_HOLE_FACTS = Code("no_hole_facts", "the perfboard's record holds no hole pitch or hole grid, so its pads cannot be laid",
                     "write the facts hole_pitch_mm and holes (a grid of columns, rows and first_mm) into the record: "
                     "parts.py --fact-set %s FILE")
#: show-layout's refusal of a perfboard surface that holds no record (a surface id the project never added).
NO_BOARD_RECORD_FIX = "add the perfboard with layout.py add --record ID --surface %s (ID is the part record of the board)"

#: A pad's name: its row letter and its column, a1 to z36.
PAD_NAME = "%s%d"
#: A rail hole's name: the rail's name and the hole's number, +1 to +34.
RAIL_HOLE_NAME = "%s%d"

#: The first step: lay the perfboard on the bench. "Board" alone is the dev board, so this says perfboard.
STEP_ONE = "Lay the perfboard %s (%s) on the bench, front face up: rows a to %s from the top, columns 1 to %d from the left."
#: The step of one part: its id and its pads, by row and then by column.
PART_STEP = "Put %s on the perfboard, its pins on the pads %s."

#: The note of a perfboard (a code and its sentence): no join is planned, so no same-pins check ran (S3a adds joins).
NOT_JOINED_YET = "not_joined_yet"
NOT_JOINED_YET_SENTENCE = "no join is planned on a perfboard yet, so no same-pins check ran on this layout"
#: What the answer rests on that nobody has checked.
ASSUMPTIONS = (
    "the pads are plain holes: the record does not say whether each is a solder pad or a bare hole",
    "the rails are drawn but not used: whether the copper of a rail joins its holes is not stated, so each rail hole is its own group",
    "a resistor's legs are bent to Wokwi's span of 6 pitches, so it lies on pads 6 apart",
    "a body's size is its drawing's box in Wokwi, not measured on the part",
)
#: A part edit on a perfboard is not kept (a problem): spark places each part itself, as the plan stops short of edits.
EDIT_NOT_KEPT = Code("edit_not_kept", "a perfboard keeps no part edit: spark places each part by first fit",
                     "leave the part where spark placed it: a part edit on a perfboard comes later")
#: The fix of a plan that stopped on a code that holds none: the circuit's steps stand without a perfboard layout.
PLAN_STOPPED_FIX = "wire from the steps in breadboard.md: spark places no part on this perfboard"
#: A part has no place on the perfboard (the plan stops, a problem): no turn and no pads put its pins on pads and its body on the
#: board, a pitch from every part placed before it.
PART_DOES_NOT_FIT = Code("part_does_not_fit", "a part has no place on the perfboard: its pins on pads, its body on the board and a pitch from the other parts",
                         "use a perfboard with more room: layout.py add --record ID --surface NAME adds another board")
# --- end MVP ---
