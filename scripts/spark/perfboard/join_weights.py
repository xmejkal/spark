"""
The numbers of the perfboard's weighted trail search (P1523): `JoinWeights`, what each thing weighs, and `TRAIL_SPACINGS`, the
three members of the setting `perfboard-trail-spacing`, each a `TrailSpacing` of weights and one hard rule. One module, so the
numbers and the table are one place. It imports nothing.
"""

import collections

# --- MVP ---
class JoinWeights(collections.namedtuple("JoinWeights", "pad bend beside_trail beside_pin", defaults=(10, 8, 40, 15))):
    """
    Value: what the weighted search of a trail adds for each thing. They stay a code default until P1194 (#1740) gives the
    layers, with the setting `perfboard-join-weights`; a person sets none of them.

    - `pad`: each pad a trail enters, the unit. It makes a shorter trail weigh less.
    - `bend`: each middle pad where a trail changes direction. 8: the spike P1544's sweep of it on button-light; at 25 no order of
      the four points joins all five connections.
    - `beside_trail`: a pad one pitch, in a straight line, from a pad of another net's trail. 40: the spike's runs, 25 tight
      pads with 0 and 4 with 40 on button-light.
    - `beside_pin`: a pad one pitch, in a straight line, from a pin pad of another net, used or not. 15: the spike's runs, 2
      such pads with it and 5 without on its run B.
    """
    __slots__ = ()


#: Value: one member of the setting `perfboard-trail-spacing`: its `name`, its `weights` and `keeps_apart`, True when a pad
#: beside another net's trail or pin is never entered (a hard rule), False when it only weighs.
TrailSpacing = collections.namedtuple("TrailSpacing", "name weights keeps_apart")

#: The members of `perfboard-trail-spacing`: `close` weighs nothing beside another net, `one-free-pad` weighs it (the default,
#: the PO's words of 2026-12-03: trails of different nets keep one free pad between them, where they can) and `strict` forbids it.
TRAIL_SPACINGS = {spacing.name: spacing for spacing in (
    TrailSpacing("close", JoinWeights(beside_trail=0, beside_pin=0), False),
    TrailSpacing("one-free-pad", JoinWeights(), False),
    TrailSpacing("strict", JoinWeights(), True))}
#: The member that a run uses when none is chosen.
DEFAULT_TRAIL_SPACING = "one-free-pad"
# --- end MVP ---
