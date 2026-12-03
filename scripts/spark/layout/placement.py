"""
The one place check (P1237 L2, design row 8): may a part go at one place on a board of holes, and if not, why.
`why_not_here(footprint, place, ledger, check)` gives the first reason as a `NotHereResult`, or None, and
`legal_places(footprint, places, ledger, check)` yields the `PlaceHoles` of each place it passes, in the order given,
so first fit takes the first. `check_place` gives the holes of one place with its reason, and `claim_place` claims
them in a plan's ledger (P1237 L3): first fit and a layout edit check and claim in one way. The library asks its four codes (`layout_codes.PLACE_CODES`) in their order, then each
rule of the kind in `check.allowed`. It reads a hole's name, group and cell only, and holds no px.

    legal_places(footprint, places, ledger, check)  ->  PlaceHoles, ...   (first fit: the first)
    check_place(footprint, place, ledger, check)  ->  (PlaceHoles, None), then claim_place(ledger, part, holes)  (an edit)
    PartPlacement                                  the Strategy of where one part goes: `reserve_first`, then `place` for each part
"""

import collections

from spark.layout.layout_codes import BODY_CLAIM, GROUP_SHARED, HOLE_TAKEN, PIN_CLAIM, PIN_OFF_GROUP, PIN_OFF_HOLE

#: Value: pin `pin` of a part in hole `hole`, the part turned `turn` degrees.
Place = collections.namedtuple("Place", "pin hole turn")
#: Value: what a kind asks of a place besides the library's four: `allowed`, its rules in order, each with
#: `why_not(footprint, holes, ledger)` giving a NotHereResult or None, and `joins`, the group the place's own pin must
#: lie in, which may hold other pins (a resistor's leg in the row it joins), else None.
PlaceRules = collections.namedtuple("PlaceRules", "allowed joins", defaults=((), None))
#: Value: the holes of one place: {pin: Hole} and `covered`, the holes under the body, besides the pins'.
PlaceHoles = collections.namedtuple("PlaceHoles", "place pins covered")
#: Value: why a part may not go at a place: its Code and the facts its fix is filled with, {name: value}.
NotHereResult = collections.namedtuple("NotHereResult", "code facts")


def why_not_here(footprint, place, ledger, check):
    """The first reason the part may not go at `place`, a NotHereResult, or None when it may."""
    return check_place(footprint, place, ledger, check)[1]


def legal_places(footprint, places, ledger, check):
    """The PlaceHoles of each of `places` that `why_not_here` passes, in the order given, one at a time."""
    for place in places:
        holes, refused = check_place(footprint, place, ledger, check)
        if refused is None:
            yield holes


def find_place_holes(footprint, place, surface):
    """(PlaceHoles, None), or (None, pin_off_hole) for the first pin on no hole of `surface` that takes a pin."""
    offsets, covered = footprint.holes_of(place.turn, place.pin)
    column, row = place.hole.cell
    pins = {}
    for pin, offset in offsets.items():
        hole = surface.pin_hole_at((column + offset[0], row + offset[1])) if offset else None
        if hole is None:
            return None, NotHereResult(PIN_OFF_HOLE, {"pin": footprint.record_pin(pin)})
        pins[pin] = hole
    under = [surface.hole_at_cell((column + columns, row + rows)) for columns, rows in sorted(covered)]
    return PlaceHoles(place, pins, tuple(hole for hole in under if hole)), None


class PartPlacement:
    """
    Strategy: where one part goes, and how it is turned. `place(part_id, drawn, ledger, after, pinned)` gives the part's
    PlacedPart, and claims its holes in the plan's `ledger`. `drawn` is the kind's drawing of the part; `after` and `pinned`
    are the breadboard's (the column to keep right of, and a pin kept in a group), which another kind ignores.
    """

    def reserve_first(self, ledger):
        """Called once, with the plan's ledger, before the first part is placed. A strategy that keeps parts where an
        earlier plan or a person's edit put them claims their holes here. The default claims nothing."""

    def place(self, part_id, drawn, ledger, after=0, pinned=None):
        raise NotImplementedError


def check_place(footprint, place, ledger, check):
    """(PlaceHoles, None) when the part may go at `place`, else (its PlaceHoles, or None when a pin lies on no hole, and
    the first reason, a NotHereResult)."""
    holes, refused = find_place_holes(footprint, place, ledger.surface)
    if refused:
        return None, refused
    refused = _off_group(holes, check, footprint) or _taken(holes, ledger) or _shared(holes, ledger, check, footprint)
    if refused:
        return holes, refused
    refusals = (rule.why_not(footprint, holes, ledger) for rule in check.allowed)
    return holes, next((found for found in refusals if found), None)


def claim_place(ledger, part, holes, footprint=None):
    """Claim the holes of one place (a PlaceHoles) for `part` in a plan's ledger: each pin's, then each under the body. With `footprint`, a pin is
    worded as the record names it (P1482)."""
    for pin, hole in holes.pins.items():
        ledger.claim(hole, PIN_CLAIM % (part, footprint.record_pin(pin) if footprint else pin))
    for hole in holes.covered:
        ledger.claim(hole, BODY_CLAIM % part)


def _off_group(holes, check, footprint):
    """pin_off_group: the place's own pin lies outside the group it must join."""
    pin = holes.place.pin
    if check.joins is not None and holes.pins[pin].group != check.joins:
        return NotHereResult(PIN_OFF_GROUP, {"pin": footprint.record_pin(pin), "group": check.joins})
    return None


def _taken(holes, ledger):
    """hole_taken: a pin's hole or a hole under the body is taken."""
    for hole in list(holes.pins.values()) + list(holes.covered):
        if not ledger.is_free(hole):
            return NotHereResult(HOLE_TAKEN, {"hole": hole.name, "by": ledger.taken[hole.name]})
    return None


def _shared(holes, ledger, check, footprint):
    """group_shared: two pins in one group, or a pin's group holds something, besides the group the place's pin joins."""
    groups = set()
    for pin, hole in holes.pins.items():
        joins = check.joins is not None and pin == holes.place.pin
        if hole.group in groups:
            return NotHereResult(GROUP_SHARED, {"pin": footprint.record_pin(pin), "group": hole.group})
        if not joins and not ledger.group_is_free(hole.group):
            return NotHereResult(GROUP_SHARED, {"pin": footprint.record_pin(pin), "group": hole.group})
        groups.add(hole.group)
    return None
