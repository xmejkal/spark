"""
The links inside the parts of a perfboard (P1540): `PartLinks` finds each pair of pins that a part joins inside itself (a button's
`joined_pins`, from `drawing_match.contacts_of`) when the solder trails use it, so a person who sees two trails that end on a part's two
pads is told that the part carries the current between them, and that the part must stay where it is. A link is used when a trail
has a pad on each of its pads (a jumper is no trail). Nothing is routed here: the router already takes such a pin as joined.
"""

import collections

from spark.layout.joins import JUMPER

# --- MVP ---
#: Value: one link: the `part` (its id), its `holes` (the Holes of the joined pins, the pad of the trail that is shown at `step` first), its `ends`
#: (each "part pin" name, the pin the record names, as the part's own step says it), the `step` at which it shows (the later of the two trails that reach it), `via` (the earlier trail, which the link
#: carries this one to) and the `source` of the fact, the key that the drawing's record states it by.
PartLink = collections.namedtuple("PartLink", "part holes ends step via source")
#: The key of the drawing's record (data/wokwi-geometry.json) that holds the pins joined inside a part.
SOURCE = "joined_pins"


def link_data(link):
    """One link as the scene's `parts[].links` item: its pads' names, its ends, its step and its source."""
    return {"holes": [hole.name for hole in link.holes], "ends": list(link.ends), "step": link.step, "source": link.source}


class PartLinks:
    """Service: the links of `contacts` ([(placed part, joined pins)], `drawing_match.contacts_of`) that the trails among `joins` use."""

    def __init__(self, contacts, joins):
        self.contacts = contacts
        self.trails = [join for join in joins if join.kind != JUMPER]

    def found(self):
        """[PartLink], in the order of `contacts`: a group of two pins or more, each in a pad of the part, with a distinct trail on every pad."""
        links = []
        for part, pins in self.contacts:
            pins = [pin for pin in pins if pin in part.holes]
            holes = [part.holes[pin] for pin in pins]
            first = [next((trail for trail in self.trails if hole in trail.holes), None) for hole in holes]
            if None in first or len({id(trail) for trail in first}) < 2:
                continue
            last = max(range(len(holes)), key=lambda index: first[index].step)  # the pad whose trail is soldered last, so the link shows with it
            others = [index for index in range(len(holes)) if index != last]
            via = min((first[index] for index in others), key=lambda trail: trail.step)
            ordered = [last] + others
            label = next((pin for pin in pins if pin in dict(part.names)), pins[0])  # the one pin the record names, as the part's step says it
            links.append(PartLink(part.id, tuple(holes[index] for index in ordered),
                                  tuple("%s %s" % (part.id, part.name_of(label)) for _ in ordered), first[last].step, via, SOURCE))
        return links
# --- end MVP ---
