"""The words of the perfboard area (P1500): a leaf, which imports nothing of spark but the core's leaf `codes`."""

from platform_base.core.codes import Code

# --- MVP ---
#: The record of a perfboard holds no hole pitch or no hole grid, so spark cannot lay its pads (could-not-run). The fix is a
#: template with the record's id.
NO_HOLE_FACTS = Code("no_hole_facts", "the perfboard's record holds no hole pitch or hole grid, so its pads cannot be laid",
                     "write the facts hole_pitch_mm and holes (a grid of columns, rows and first_mm), both under \"facts\" in the payload, into the record: "
                     "parts.py --fact-set %s FILE")
#: show-layout's refusal of a perfboard surface that holds no record (a surface id the project never added).
NO_BOARD_RECORD_FIX = "add the perfboard with layout.py add --record ID --surface %s (ID is the part record of the board)"

#: A pad's name: its row letter and its column, a1 to z36.
PAD_NAME = "%s%d"
#: A rail hole's name: the rail's name and the hole's number, +1 to +34.
RAIL_HOLE_NAME = "%s%d"

#: The first step: lay the perfboard on the bench. "Board" alone is the dev board, so this says perfboard.
STEP_ONE = "Lay the perfboard %s on the bench, front face up: rows a to %s from the top, columns 1 to %d from the left."
#: The step of one part (P1538): its id (or "the board"), its title, and each pin in its pads, as `name_pads` names them.
PART_STEP = "Put %s%s: %s."
#: The step of a module, a part with a run of SHORTEST_RUN pads or more: its pads, then the first pin of each run in its pad.
MODULE_STEP = "Put %s%s, in %s: %s."
#: A part's title after its id: the record's name up to its first comma, and a resistor's value.
TITLE = ", %s %s"
RESISTOR_NOUN, RESISTOR_BARE = "%s resistor", "resistor"
#: A mark of a part by the pad of its pin (P1538): "the flat of the rim by pad d18".
MARK_STEP = "%s by %s"
#: The assumption of a mark that nobody checked on the part: its words, the part and the pin.
MARK_UNCHECKED = "%s of %s is by its %s pin as its datasheet's drawing shows it, and nobody checked it on the part"
#: The words of a list of pads (P1529): one pad, several and a run of neighbouring pads; the list joins as `names_list` does.
PAD_ONE = "pad %s"
PADS = "pads %s"
PAD_RUN = "%s to %s"
#: The fewest pads that make a run in words: "a1 to a3". Two neighbours are "d18 and d19" (a count of pads).
SHORTEST_RUN = 3

#: The words above the two faces of the picture (P1385): the back face is the board turned over like a page.
FRONT_FACE = "Front face"
BACK_FACE = "Back face, turned over"
#: The step of one trail: the pad and the end it starts at, the pad and the end it meets, and the pads where it turns (`, turning at pad d21`, or nothing for a straight one).
TRAIL_STEP = "Solder a trail on the back face from pad %s (%s) to pad %s (%s)%s."
TRAIL_TURNS = ", turning at %s"
#: The step of one jumper (P1502): the pad and the end of its first joint, and of its second.
JUMPER_STEP = "Solder an insulated wire on the back face from the joint at pad %s (%s) to the joint at pad %s (%s)."
#: What a bare-wire trail adds to its step.
BARE_WIRE_STEP = " Lay a tinned wire under it."
#: What a trail adds to its step for each tight pad (P1523, the PO's words of 2026-12-03): the pad, the end the other trail
#: meets (its name) and the other trail's pad beside it.
TIGHT_PAD_STEP = " Pad %s sits next to the %s trail at %s: solder it small and check for a bridge."
#: What a trail adds to its step when it reaches a link that its part makes inside itself (P1540): the part, its two pads, the net of the earlier
#: trail that the link carries this one to and that trail's step, and the part again.
LINK_STEP = " %s joins %s inside it, so this trail reaches %s through step %d's trail. Keep %s in place."
#: What a trail under a part adds to its step (P1523): the part's id and the pad of the trail under it.
UNDER_PART_STEP = " It runs under %s."
#: The plan's note of the tight pads (code `tight_pads`): how many, and the steps that name them.
TIGHT_PADS_NOTE = "%d tight %s, in %s %s: each step names the pad to solder small and check for a bridge."
TIGHT_PADS_CODE = "tight_pads"
#: The setting `perfboard-trail-spacing` (P1523): what it means, for the flag's help, and the note of `strict` that leaves a jumper
#: (code `trail_spacing`): the connections left to an insulated wire, and the length of the solder trails, the insulated wires not counted.
TRAIL_SPACING_MEANS = ("How far the solder trails keep from another net's trail and pins: close lets them lie beside, "
                       "one-free-pad keeps a free pad between where it can, strict never lets one lie beside and may leave "
                       "an insulated wire.")
#: The fix of a spacing that is no member: the three names.
SPACING_FIX = "give --trail-spacing one of: %s"
STRICT_NOTE = "Strict spacing leaves %d %s to an insulated wire; the solder trails are %d pitches long, the insulated wires not counted."
TRAIL_SPACING_CODE = "trail_spacing"
CONNECTION_WORD, CONNECTIONS_WORD = "connection", "connections"
#: The words of a list of step numbers: "7", "7 and 9", "7, 8 and 9".
STEP_ONE_WORD, STEPS_WORD = "step", "steps"
PAD_WORD, PADS_WORD = "pad", "pads"
#: What the answer rests on that nobody has checked.
ASSUMPTIONS = (
    "the pads are plain holes: the record does not say whether each is a solder pad or a bare hole",
    "the rails are drawn but not used: whether the copper of a rail joins its holes is not stated, so each rail hole is its own group",
    "a resistor's legs are bent to Wokwi's span of 6 pitches, so it lies on pads 6 apart",
    "a body's size is its drawing's box in Wokwi, not measured on the part",
    "a trail keeps one free pad from another net's trail where it can, and a step names each tight pad that it cannot; that no blob of solder bridges two pads is not checked",
    "a trail of up to four pads, its two end pads counted, is a solder bridge; a longer trail, and every ground, power or unknown trail, is a bare wire",
)
#: The assumptions of a board drawn in the default look (P1522): its record states no `board_colour`, or states one that spark has no look for (filled with its words).
COLOUR_ASSUMED = "the board is drawn green: its record states no board_colour that spark can read"
COLOUR_UNKNOWN = "the board is drawn green: spark has no look for its record's board_colour '%s'"
#: The fix of a plan that stopped on a code that holds none: the circuit's steps stand without a perfboard layout.
PLAN_STOPPED_FIX = "wire from the steps in breadboard.md: spark places no part on this perfboard"
#: A part has no place on the perfboard (the plan stops, a problem): no turn and no pads put its pins on pads and its body on the
#: board, a pitch from every part placed before it.
PART_DOES_NOT_FIT = Code("part_does_not_fit", "a part has no place on the perfboard: its pins on pads, its body on the board and a pitch from the other parts",
                         "use a perfboard with more room: layout.py add --record ID --surface NAME adds another board")
#: What a plan that has no room adds to its fix when it keeps part edits, filled with the ids of the kept parts.
PUT_KEPT_BACK = ", or put one of the kept parts back in spark's place with layout.py edit --clear --part ID (kept: %s)"
# --- end MVP ---
