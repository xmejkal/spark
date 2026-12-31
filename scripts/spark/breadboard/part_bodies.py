"""
Which 3D body each breadboard part gets (P2037 #2894): an ordered list of exchangeable makers, the first that answers
giving the body, as the picture's makers give a picture (`picture_makers.PictureMakerChain`). The scene writes the answer
as `parts[].body` and the viewer draws the shape it names; a part that no maker answered lies flat, and `body_notes`
says why.

    body_of(part, record)  ->  {"made_by": "stored", "family" or None, "declines": [{maker, reason, missing}], and for "stored" its model, seat, not_verified}
    body_notes(parts)  ->  [{"words": FLAT_WORDS, "parts": [the flat ids]}, and a stored body's two notes]  ([] with no note)

A part is the scene's part dict (`JsonScene`): its `pins` and its `family` ({id, parameters, sizes, conventions, bands}); its
record is the placed part's. `StoredBodyMaker` answers for a record that keeps a model (`kept_model`): the facts and the seat, never the
file. `FamilyBodyMaker` answers for a part of a family in `FAMILY_BODIES` whose needed sizes are verified and fit together. It
writes no file.
"""

import collections

from spark.breadboard import part_captions, part_shape, picture_makers
from platform_base.core.result import Refusal
from spark.design import circuit_ends
from spark.sourcing import kept_model, part_families

#: Value: what a maker is asked: the scene's part dict and its record (the placed part's, None for a part with none).
BodyRequest = collections.namedtuple("BodyRequest", "part record")
#: Value: a maker's answer: its name, as the scene's `body.made_by`, and a stored body's `model`, `seat` and `not_verified`.
PartBody = collections.namedtuple("PartBody", "made_by model seat not_verified", defaults=(None, None, None))
#: A maker that does not answer, as the picture's makers say it: its name, why, and the fields it lacked.
Decline = picture_makers.Decline
#: Service: the makers asked in their order; `first(part)` gives the first answer and every Decline before it.
BodyMakerChain = picture_makers.PictureMakerChain
#: The bands of the 4-band code: the resistor needs a centre for each.
BANDS = 4
#: The lens colours an LED family names (`parameters.lens_color`) that the viewer has a lens for (`LENSES`, board_3d.ts).
LENS_COLORS = ("red", "green", "yellow", "blue", "white")
#: The words of the flat parts, with `{parts}` once: the viewer places the sheet's names of the parts shown at the step.
FLAT_WORDS = "Flat, as its shape or size is not known: {parts}."
#: The words for a part whose body the core made but this screen could not draw (its model is not shown: not loaded, or not yet drawn), `{parts}` once: the scene's `flat_note`.
FLAT_NOTE = "Flat on this screen, as its model is not shown: {parts}."
#: The words that a stored body adds, `{parts}` once each: what nobody verified (`%s` is the list), and why the model sits on the board's face.
NOT_VERIFIED_WORDS, HEADER_WORDS = "{parts}: %s not verified.", "On the board's face, as its header height is not known: {parts}."

#: Value: what a family's body needs: the names of its lengths (part_shapes_3d.ts builds it from them), the pair rule they
#: must hold and its reason, and `wrong(family)`, (reason, field) of a parameter that gives no body, else None.
FamilyBody = collections.namedtuple("FamilyBody", "needs fits misfit wrong")


def _lens_wrong(family):
    if (family.get("parameters") or {}).get("lens_color") not in LENS_COLORS:
        return "its lens colour is none that 3D draws", "family.parameters.lens_color"
    return None


def _bands_wrong(family):
    return None if family.get("bands") else ("its value is no resistance the 4-band code holds", "family.parameters.ohms")


FAMILY_BODIES = {
    "led-round-5mm": FamilyBody(
        ("lens_diameter_mm", "flange_diameter_mm", "flange_thickness_mm", "height_mm", "flat_from_center_mm"),
        lambda mm: mm["flat_from_center_mm"] <= mm["flange_diameter_mm"] / 2, "its flat lies outside its flange", _lens_wrong),
    "resistor-axial-quarter-watt": FamilyBody(
        ("body_length_mm", "body_diameter_mm", "lead_diameter_mm", "band_centers_mm", "band_width_mm"),
        lambda _mm: True, None, _bands_wrong),
    "tactile-button-6mm": FamilyBody(
        ("body_mm", "body_height_mm", "height_mm", "plunger_diameter_mm"),
        lambda mm: mm["height_mm"] > mm["body_height_mm"], "its plunger does not stand above its body", lambda _family: None),
}


def _fits_as(name, value):
    """A needed length is a number above 0; the band centres are a list of numbers, one for each band."""
    if name == "band_centers_mm":
        return isinstance(value, list) and part_families.is_length(value) and len(value) >= BANDS
    return not isinstance(value, list) and part_families.is_length(value) and value > 0


class PartBodyMaker:
    """Strategy: one way to give a part its body. `make(request)` gives a PartBody or a Decline (whose reason None says the part is not
    this maker's: `body_of` leaves it out), and never raises."""

    NAME = None

    def make(self, _request):
        raise NotImplementedError


class StoredBodyMaker(PartBodyMaker):
    """Strategy: the kept 3D model of the part's record (P2037 PR 2): its facts (never the file) and its seat, the turn being the part's, the
    frame's (`part_shape.frame_turn`) and the model's USB end's (`kept_model.MODEL_TURN`). A record with no `models` block is not its part;
    one whose model the check refuses declines with the check's reason, and the next maker is asked."""

    NAME = "stored"

    def make(self, request):
        if not kept_model.has_block(request.record):
            return Decline(self.NAME, None, ())
        found = kept_model.model_of(request.record)
        if isinstance(found, Refusal):
            return Decline(self.NAME, str(found), ())
        facts = found[0]
        seat = facts["seat"]
        turn = (request.part["turn"] + part_shape.frame_turn(request.record) + kept_model.MODEL_TURN[seat["usb_end"]]) % 360
        model = {"part_id": request.record["id"], "sha256": facts["sha256"], "bytes": facts["bytes"], "triangles": facts["triangles"], "box_mm": seat["box_mm"]}
        return PartBody(self.NAME, model, {"turn_deg": turn, "lift_mm": 0}, facts["not_verified"])


class FamilyBodyMaker(PartBodyMaker):
    """Strategy: the body of a part's family, built from its verified sizes and its drawing conventions (a size wins over a
    convention of the same name). It declines a part on fewer than two pins, one with no family or a family it has no body
    for, a needed size that is null, absent or of the wrong form, a pair no part can have, and a parameter it cannot show."""

    NAME = "family"

    def make(self, request):
        part = request.part
        family = part.get("family") or {}
        if len(part.get("pins") or ()) < 2:
            return Decline(self.NAME, "it stands on fewer than two pins", ())
        body = FAMILY_BODIES.get(family.get("id") or "")
        if body is None:
            return Decline(self.NAME, "the family %s has no body" % family.get("id") if family else "the part names no family", ())
        merged = {**(family.get("conventions") or {}), **(family.get("sizes") or {})}
        mm = {name: value for name, value in merged.items() if value is not None}
        missing = tuple(name for name in body.needs if not _fits_as(name, mm.get(name)))
        if missing:
            return Decline(self.NAME, "its family gives no verified %s" % ", ".join(missing), missing)
        if not body.fits(mm):
            return Decline(self.NAME, body.misfit, ())
        wrong = body.wrong(family)
        return Decline(self.NAME, wrong[0], (wrong[1],)) if wrong else PartBody(self.NAME)


#: The order the scene asks the makers in: a kept model, then the family's shape.
BODY_MAKERS = (StoredBodyMaker, FamilyBodyMaker)


def default_chain():
    """The makers of BODY_MAKERS in a chain: what `BreadboardJsonScene` asks, and `body_of` when it is given no other."""
    return BodyMakerChain([maker() for maker in BODY_MAKERS])


def body_of(part, record=None, chain=None):
    """The scene's `body` of one part: the maker that answered (None for none, so the part lies flat), every decline before it, each
    {maker, reason, missing} (a maker that said the part is not its own, with no reason, is left out), and for a stored body its
    `model`, `seat` and `not_verified`. `record` is the placed part's; `chain` is the makers asked (`default_chain`)."""
    made = (chain or default_chain()).first(BodyRequest(part, record))
    candidate = made.candidate
    body = {"made_by": candidate.made_by if candidate else None,
            "declines": [{"maker": each.maker, "reason": each.reason, "missing": list(each.missing)} for each in made.declines if each.reason is not None]}
    if candidate and candidate.model:
        body.update(model=candidate.model, seat=candidate.seat, not_verified=candidate.not_verified)
    return body


def body_notes(parts):
    """The scene's `body_notes`: the flat note with the ids of the parts no maker answered, the board left out (it is the plate, and its
    own caption says when it lies flat); then, for the stored parts, what nobody verified of each (one note for the parts that share the
    words) and where they sit; [] with none of these."""
    flat = [part["id"] for part in parts
            if part.get("body", {}).get("made_by") is None and part["id"] != circuit_ends.THE_BOARD]
    notes = [{"words": FLAT_WORDS, "parts": flat}] if flat else []
    stored = [part for part in parts if part.get("body", {}).get("made_by") == StoredBodyMaker.NAME]
    unsaid = {}
    for part in stored:
        names = [item["words"] for item in part["body"].get("not_verified") or []]
        if names:
            unsaid.setdefault(NOT_VERIFIED_WORDS % part_captions.listed(names), []).append(part["id"])
    notes += [{"words": words, "parts": ids} for words, ids in unsaid.items()]
    return notes + ([{"words": HEADER_WORDS, "parts": [part["id"] for part in stored]}] if stored else [])
