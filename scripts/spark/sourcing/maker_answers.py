"""The two values that a maker of a part's picture (`breadboard/picture_makers`) and a finder of its documents (`vendor_documents`) share."""

import collections

#: Value: what a maker uses to run: the tools.json entries it calls, the inputs it reads (words), the cost of one run
#: (None, or a sentence with the price) and whether it runs only on the person's yes.
MakerUses = collections.namedtuple("MakerUses", "tools inputs cost asks")
#: Value: a maker that does not answer: its name, why, and each input it lacked, as the field or the command that gives it.
Decline = collections.namedtuple("Decline", "maker reason missing")
