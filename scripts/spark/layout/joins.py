"""The joins of a layout: what connects holes of one surface (P1355)."""

import collections

JUMPER, BARE_WIRE, BRIDGE = "jumper", "bare-wire", "bridge"
KINDS = (JUMPER, BARE_WIRE, BRIDGE)

#: Value: one join, its kind (one of KINDS), the holes it touches, each once, in its order, and `ends`, the names of the
#: two ends it joins as its router names them. The check reads every hole as joined with the others. `ends` is empty
#: from the breadboard's check, and fills from P1352's PR 6 (decision 1 of P1355).
Join = collections.namedtuple("Join", "kind holes ends", defaults=((),))
