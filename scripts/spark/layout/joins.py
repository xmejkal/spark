"""The joins of a layout: what connects holes of one surface (P1355)."""

import collections

JUMPER, BARE_WIRE, BRIDGE = "jumper", "bare-wire", "bridge"
KINDS = (JUMPER, BARE_WIRE, BRIDGE)

#: Value: one join, its kind (one of KINDS), the holes it touches, each once, in its order, and `ends`, the names of one
#: or two ends, or the rail, it joins, in no order to `holes`. The check reads every hole as joined with the others. A kind's member
#: can give its own Value with these three names, such as `breadboard.drawing.Jumper`, and the library reads a join
#: through them only. A wanted join can be a point: all of its ends' pads, with an optional `contacts` (default empty), the
#: holes of the pins joined inside a part, each a tuple, such as `perfboard.trail_router.PointPads`. A join of the answer can
#: carry an optional `tight` (P1523), the pairs (its hole, the hole of another net's trail beside it), which the scene lists.
Join = collections.namedtuple("Join", "kind holes ends", defaults=((),))


class JoinRouter:
    """
    Strategy: gives a plan's joins and the holes each takes, once its kind has placed the parts and each join.
    `wanted` is the plan's joins as its kind first placed them, each read through `kind`, `holes` and `ends`. `ledger`
    holds the holes the parts take, and a member can claim in it and use its kind's methods. The answer is the plan's
    joins: each one's kind is in KINDS and the groups of each wanted join are connected in it (`ConnectedGroups(answer,
    contacts of wanted)`), unless the member has no way for one connection: it leaves that connection apart, and the
    kind's check names it. The answer joins no two groups that the wanted joins do not (its `joined_to_other` pairs are a
    subset of theirs). A join of the answer serves the wanted join whose `ends` hold all of its own, and each hole it
    takes that `ledger` held is a hole or a contact pad of that wanted join. A member can take other holes, pick another
    kind, or give more or fewer joins. The breadboard's members keep more: one join per wanted one, in its order, with its
    kind and ends, no hole in two joins and none a hole `ledger` held before the call.
    """

    def route(self, wanted, ledger):
        raise NotImplementedError
