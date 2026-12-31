"""
The breadboard's relief (P2037 #2894, PR 7a-1): the sizes of its channel, its holes and its corners beyond the plain slab, which a
breadboard's part record holds in `facts`, each as one of three kinds: cited (verified, with `cites`), scaled (not verified, with
`cites`: scaled off the drawing, where no number is printed) or a guess (not verified, no `cites`).

    relief_problems(part, validation)  ->  the record's one rule, in `part_records.RULES`: [] or the sentences that refuse it
    BreadboardRelief.of(record)        ->  the sizes and the `not_verified` rows, or None for a record with no relief facts

It imports only `spark.records.provenance`, so `part_records` can import it with no cycle.
"""

import collections
import math

from spark.records import provenance

#: The relief facts of a breadboard record, in record order, with the words that name each one to a person.
RELIEF_FACTS = {"channel_width_mm": "channel width", "channel_depth_mm": "channel depth", "channel_mouth_mm": "channel mouth",
                "hole_mouth_mm": "hole mouth", "hole_inside_mm": "hole inside", "corner_radius_mm": "corners",
                "hole_depth_mm": "hole depth", "hole_funnel_mm": "funnel"}
#: A size may be 0 for these two (square corners, no funnel); the others are above 0.
MAY_BE_0 = ("corner_radius_mm", "hole_funnel_mm")
#: The holes' pitch in mm. The record holds none, so it is the standard 2.54 here, which note 3 of the half board's drawing prints too; a hole mouth must be narrower, or the wells overlap.
HOLE_PITCH_MM = 2.54
#: How far apart the middles of rows e and f are, across the channel: three pitches, as on every breadboard that a 0.3 inch chip spans (the half board's drawing prints 7.6).
ROWS_APART_MM = 3 * HOLE_PITCH_MM


def _size(value):
    """True for a finite number that is not a bool. A whole number that no float holds is one too, so it is compared and never converted (P434)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) < math.inf


def relief_problems(part, validation):
    """
    The record's relief rule (P2037 PR 7a-1), for `kind: breadboard` only. A record with none of the relief facts has no relief
    and passes. One with some names the rest; one with all refuses a size that is no number above 0 (0 for the corner and the
    funnel), a depth that is not less than the thickness, a channel mouth that is not less than the body's height or cuts into the holes beside it, a mouth narrower
    than the channel, a hole's inside wider than its mouth, a mouth not narrower than the pitch, a funnel deeper than the hole, and a corner over half the shorter side.
    """
    facts = part.get("facts") if isinstance(part.get("facts"), dict) else {}
    if part.get("kind") != "breadboard" or not any(name in facts for name in RELIEF_FACTS):
        return []
    missing = [name for name in RELIEF_FACTS if name not in facts]
    if missing:
        return ["facts has no %s: a board with some of its relief facts needs all of them" % ", ".join(missing)]
    size = {name: provenance.read_value(part, "facts", name) for name in RELIEF_FACTS}
    problems = ["facts.%s is %r, but it is a number %s" % (name, value, "of 0 or more" if name in MAY_BE_0 else "above 0")
                for name, value in size.items() if not _size(value) or (value <= 0 and name not in MAY_BE_0)]
    thickness = provenance.read_value(part, "physical", "thickness_mm")
    body = part.get("body_mm") if isinstance(part.get("body_mm"), dict) else {}
    if not (_size(thickness) and _size(body.get("width")) and _size(body.get("height"))):
        problems.append("the relief needs physical.thickness_mm and body_mm to hold numbers")
    if problems:
        return problems
    for name in ("channel_depth_mm", "hole_depth_mm"):
        if not size[name] < thickness:
            problems.append("facts.%s (%s) is not less than the thickness (%s)" % (name, size[name], thickness))
    if not size["channel_mouth_mm"] < body["height"]:
        problems.append("facts.channel_mouth_mm (%s) is not less than the body's height (%s)" % (size["channel_mouth_mm"], body["height"]))
    if size["channel_mouth_mm"] < size["channel_width_mm"]:
        problems.append("facts.channel_mouth_mm (%s) is narrower than channel_width_mm (%s)" % (size["channel_mouth_mm"], size["channel_width_mm"]))
    if not size["hole_mouth_mm"] < HOLE_PITCH_MM:
        problems.append("facts.hole_mouth_mm (%s) is not narrower than the holes' pitch (%s)" % (size["hole_mouth_mm"], HOLE_PITCH_MM))
    elif not size["channel_mouth_mm"] < ROWS_APART_MM - size["hole_mouth_mm"]:
        problems.append("facts.channel_mouth_mm (%s) cuts into the holes beside it, whose rows are %s apart" % (size["channel_mouth_mm"], ROWS_APART_MM))
    if size["hole_inside_mm"] > size["hole_mouth_mm"]:
        problems.append("facts.hole_inside_mm (%s) is wider than hole_mouth_mm (%s)" % (size["hole_inside_mm"], size["hole_mouth_mm"]))
    if not 0 <= size["hole_funnel_mm"] <= size["hole_depth_mm"]:
        problems.append("facts.hole_funnel_mm (%s) is below 0 or deeper than hole_depth_mm (%s)" % (size["hole_funnel_mm"], size["hole_depth_mm"]))
    if not 0 <= 2 * size["corner_radius_mm"] <= min(body["width"], body["height"]):
        problems.append("facts.corner_radius_mm (%s) is below 0 or over half the shorter side" % size["corner_radius_mm"])
    return problems


def not_verified_of(record, names):
    """
    One row {name, words, value, origin} for each fact of `names` that is not verified, in record order: `origin` is the fact's
    `source`. A scaled fact (it holds `cites`) adds its `cites`; a guess holds none. Other unverified facts of the record give no row.
    """
    rows = []
    for row in provenance.list_unverified_facts(record):
        name = row["write"][len("facts."):] if (row["write"] or "").startswith("facts.") else None
        if name in names:
            item = {"name": name, "words": names[name], "value": row["assumed"], "origin": row["source"]}
            if isinstance(record["facts"][name], dict) and record["facts"][name].get("cites"):
                item["cites"] = record["facts"][name]["cites"]
            rows.append(item)
    return rows


#: The words under the 3D board for the sizes that nobody verified: `%s` is their list.
NOT_VERIFIED_WORDS = "Breadboard: %s not verified."


class BreadboardRelief(collections.namedtuple("BreadboardRelief", "channel_width_mm channel_depth_mm channel_mouth_mm hole_mouth_mm "
                                              "hole_inside_mm corner_radius_mm hole_depth_mm hole_funnel_mm not_verified")):
    """Value: a breadboard's relief sizes in mm and `not_verified`, the rows of its scaled and guessed facts."""

    @classmethod
    def of(cls, record):
        """The relief of a loaded record, or None when it holds no relief fact. It does not run the rule again: the record's load did."""
        facts = record.get("facts") if isinstance(record.get("facts"), dict) else {}
        if not any(name in facts for name in RELIEF_FACTS):
            return None
        sizes = [provenance.read_value(record, "facts", name) for name in cls._fields[:-1]]
        return cls(*sizes, tuple(not_verified_of(record, RELIEF_FACTS)))
