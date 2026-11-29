"""The joins of a layout: what connects holes of one surface (P1355)."""

import collections

JUMPER, BARE_WIRE, BRIDGE = "jumper", "bare-wire", "bridge"
KINDS = (JUMPER, BARE_WIRE, BRIDGE)

#: Value: one join, its kind (one of KINDS), the holes it touches, each once, in its order, and `ends`, the names of one
#: or two ends it joins, in no order to `holes`. The check reads every hole as joined with the others. A kind's member
#: can give its own Value with these three names, such as `breadboard.drawing.Jumper`, and the library reads a join
#: through them only.
Join = collections.namedtuple("Join", "kind holes ends", defaults=((),))
