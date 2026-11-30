# P1466: the tool's text says that the viewer shows the layout: rows

Card: [P1466 #2092](https://github.com/xmejkal/spark/issues/2092). Claude read only the tool's description and the text
of the result, and neither said that the viewer already shows the layout, so it drew a second picture. This file holds
the acted, raised and rejected findings of the review. 2026-11-30.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the round-trip test read `content[0]` as the JSON, which is now the sentence | build | acted | the test reads the sentence at `content[0]` and the JSON at `content[1]`; no assertion was weakened |
