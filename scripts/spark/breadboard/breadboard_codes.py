"""
The reasons `sheet.write` writes no sheet that are the sheet's own, each a code with one sentence (P692, W6-B2), and the rules
a part's picture breaks (P946, `PICTURE_CODES`), all in `CODES`. The four codes of a build that cannot be read are
`design_codes`' since P1380.

A leaf: it imports nothing of spark but the core's leaf `codes`. Each refusal names its code, so an agent decides on the
code and never on the English sentence (no magic strings, P260). A NotBuiltError carries its code, and
`planned_layout.refusal_code` gives the code of each error `main` catches. The three outside codes are Codes with their
fix since `show-layout` answers them in its JSON (P1237); breadboard.py has no `--json`. A drawing not written has its
own codes, in drawing.CODES.

STORE_PROBLEM is also board_codes', as an equal literal in two leaves, with the same meaning.
"""


from platform_base.core.codes import Code

# --- MVP ---
#: The errors from outside that main catches: each asks for another fix.
REQUIREMENTS_UNUSABLE = Code(
    "requirements_unusable", "the requirements file cannot be loaded as a design: a part, a board or a field is wrong",
    "fix the part, the board or the field that the sentence names in requirements.json, then run again")
STORE_PROBLEM = Code("store_problem", "spark's store cannot be read or written",
                     "check that spark's store (SPARK_HOME) can be read and written, then run again")
FILE_UNUSABLE = Code(
    "file_unusable", "a file the sheet reads or writes cannot be opened: its path, its folder or its permissions",
    "check the path that the sentence names, its folder and its permissions, then run again")

#: Each code and the one sentence that says what it means.
CODES = {code: code.meaning for code in (REQUIREMENTS_UNUSABLE, STORE_PROBLEM, FILE_UNUSABLE)}

#: The rules a part's picture breaks (P946, `picture_check.PictureCheck`): a picture that breaks one is not kept, and a
#: kept one that breaks one is not drawn.
PICTURE_NOT_SVG, PICTURE_VIEW_BOX, PICTURE_ELEMENT = "picture_not_svg", "picture_view_box", "picture_element"
PICTURE_ATTRIBUTE, PICTURE_LINK, PICTURE_JPEG = "picture_attribute", "picture_link", "picture_jpeg"
PICTURE_GUIDE_LEFT, PICTURE_PAD_LABEL, PICTURE_TOO_BIG = "picture_guide_left", "picture_pad_label", "picture_too_big"
#: Each picture rule's code and the one sentence that says what it means.
PICTURE_CODES = {
    PICTURE_NOT_SVG: "the picture is no SVG: its bytes are no UTF-8, do not parse, hold a DOCTYPE or an entity, or its root is no svg",
    PICTURE_VIEW_BOX: "the picture's viewBox is not 0 0 W H with W and H the part's frame size in mm, within 0.1 mm",
    PICTURE_ELEMENT: "an element is no plain shape and no image, or stands inside a title",
    PICTURE_ATTRIBUTE: "an attribute is not one a picture holds, or its value can load or run something (url(, http and the like)",
    PICTURE_LINK: "a link that is not a JPEG embedded as base64 on an image, or a text that holds a web address",
    PICTURE_JPEG: "an embedded JPEG is no whole JPEG, or holds an APP1 segment (EXIF, which can say where a photo was taken)",
    PICTURE_GUIDE_LEFT: "the frame's guide group (data-guide) is left in: the pads are spark's to draw",
    PICTURE_PAD_LABEL: "a text is a pad's printed label: spark draws the labels over the picture",
    PICTURE_TOO_BIG: "the picture is over 250000 bytes with no embedded JPEG, or over 400000 with one",
}
CODES.update(PICTURE_CODES)  # one table of the area's codes: the sheet's refusals and the picture rules

#: The rules a part's measured features break (P956, `feature_check.FeatureCheck`): features that break one are not
#: written, and written ones that break one are not drawn.
FEATURE_OUTSIDE, FEATURE_OVER_PAD, FEATURE_OFF_DRAWING = "feature_outside", "feature_over_pad", "feature_off_drawing"
FEATURE_NO_ANCHOR, FEATURE_PAD_LABEL, FEATURE_UNREADABLE = "feature_no_anchor", "feature_pad_label", "feature_unreadable"
#: Each feature rule's code and the one sentence that says what it means.
FEATURE_CODES = {
    FEATURE_OUTSIDE: "a feature's box lies more than 0.5 mm outside the part's outline (a USB socket may hang 2 mm past the USB edge)",
    FEATURE_OVER_PAD: "a feature's box covers part of a pad: spark draws the pads, and a part there would hide one",
    FEATURE_OFF_DRAWING: "an anchor or a mounting hole lies more than 0.5 mm from where the record's dimension drawing puts it, or a hole is not round or not the record's diameter",
    FEATURE_NO_ANCHOR: "fewer than two anchors at pads half the board apart, or an anchor that names no pad: nothing proves the turn and the scale",
    FEATURE_PAD_LABEL: "a label's text is a pad's printed label, which spark draws, or holds a web address (http or www.)",
    FEATURE_UNREADABLE: "the features file cannot be read: no JSON, a field missing, or a picture document the record does not hold",
}
CODES.update(FEATURE_CODES)  # the measured features' rules too (P956)

#: The breadboard's rules of a place (P1237 L2, `place_rules`), asked after the layout library's four: the fix is a
#: named template, `code.fix % result.facts`, and says "row", the word a person reads on a breadboard.
LEFT_OF_BOUND = Code("left_of_bound", "a pin or a covered hole lies at or left of the column that the plan holds parts "
                     "right of", "pick a hole right of column %(column)s")
BODY_OFF_BOUNDS = Code("body_off_bounds", "the body comes too near a part placed before it, or hangs past the board's "
                       "edge", "move the part %(side)s: %(why)s")
TALL_ROW = Code("tall_row", "a tall module's pins are not in the outermost row that its body faces",
                "put its pins in row %(row)s")
NO_FREE_HOLE_IN_ROW = Code("no_free_hole_in_row", "a pin's row keeps no free hole for a jumper (P412)",
                           "move the part, so that each pin's row keeps a free hole for a jumper")
CODES.update({code: code.meaning for code in (LEFT_OF_BOUND, BODY_OFF_BOUNDS, TALL_ROW, NO_FREE_HOLE_IN_ROW)})
#: A layout edit of a resistor (P1237 L3): its id is its order in the circuit, and its pinned row is known only at its place.
RESISTOR_NOT_EDITABLE = Code("resistor_not_editable", "a resistor's place is not a layout edit: spark places it by the row "
                             "it joins", "move the part %(part)s joins: spark puts the resistor's leg in that row")
CODES[RESISTOR_NOT_EDITABLE] = RESISTOR_NOT_EDITABLE.meaning
#: A jumper edit that gives no two holes (P1237 L4, `kept_edits.BreadboardJoinEditRules`): a breadboard's join is a jumper.
JUMPER_HOLES = Code("jumper_holes", "a jumper edit holds one hole, or more than two: a jumper has two holes",
                    "give two holes, one in each of %(groups)s")
CODES[JUMPER_HOLES] = JUMPER_HOLES.meaning
#: A point that joins a ground pin and a pin on another rail (P1610): wired as one point it shorts that supply, so no sheet.
POWER_JOINED_TO_GROUND = Code(
    "power_joined_to_ground", "one point of the circuit joins a ground pin and a pin on another rail: wired as one point, "
    "it shorts that supply", "decide which of the two named pins is wrong: the ground pin, or the pin on the other rail. "
    "Correct that pin's rail in its record (power[].rail, power_pads), then build again")
CODES[POWER_JOINED_TO_GROUND] = POWER_JOINED_TO_GROUND.meaning
#: A point that joins pins on two power rails that name two nets (P1897): wired as one point it shorts them. The fix is the
#: last sentence of the refusal's message too, which the CLI then prints once.
POWER_RAILS_JOINED = Code(
    "power_rails_joined", "one point of the circuit joins pins on two power rails that name two nets: wired as one point, "
    "they short together", "set parts[].rails in requirements.json for the wrong pin, or give both pins one rail name if they "
    "are one supply, then build again")
CODES[POWER_RAILS_JOINED] = POWER_RAILS_JOINED.meaning
#: A jumper whose path the router finds none for (P1513, `wire_routing.NO_WAY`): the sheet does not draw it, so the plan says so
#: as a problem, and an edit that makes one is refused (P1617). The code's fix is the one for a jumper with no part named.
JOIN_NO_WAY = Code("join_no_way", "a jumper finds no way around the parts and is not drawn",
                   "put one of the jumper's pins in another row, so that its row has a free hole to start from")
CODES[JOIN_NO_WAY] = JOIN_NO_WAY.meaning
#: The sentence of one such jumper, what follows it when a part lies across its way, and the fix then (a tuple: no code).
NO_WAY_TEMPLATES = ("the jumper of step %(step)d (%(ends)s) finds no way around the parts and is not drawn", ", because of %(parts)s",
                    "move %(parts)s away from the jumper's row, or put one of the jumper's pins in another row")


def join_no_way_words(step, ends, parts):
    """(the sentence, the fix) of the jumper of `step` that joins `ends` (`join_subject`) and finds no way, with the ids of the `parts`
    that lie across its way named when there are any."""
    facts = {"step": step, "ends": ends, "parts": ", ".join(parts[:-1]) + " and " * (len(parts) > 1) + "".join(parts[-1:])}
    sentence, because, fix = NO_WAY_TEMPLATES
    if not parts:
        return sentence % facts, JOIN_NO_WAY.fix
    return (sentence + because) % facts, fix % facts
# --- end MVP ---
