# P1506 and P1503: the walled-in hole and both legs of R1 at one step: rows

Cards: [P1506 #2140](https://github.com/xmejkal/spark/issues/2140), [P1503 #2137](https://github.com/xmejkal/spark/issues/2137). This file holds the acted, raised and rejected rows of the PR.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | Every changed golden and test assertion is the new step numbering (option B) or the new wire | review | acted | the reviewer read each diff; no test changed to make it pass |
| 2 | The retargeted rows p826 and p945 still guard what they guarded | review | acted | their find strings occur once and guard the numbering |
| 3 | `LegsClear._under` uses the bare body box, not the router's 2.5 px leg clearance | review | raised | fixed: the docstring says the guard is approximate; it errs toward the old hole |
| 4 | `docs/guide/journey/recorded-run.md:256` shows the old step 9 | review | raised | dropped because the file records a past run |
| 5 | Some wires still have no free hole (12b, 17b.f-i, the j row) when every free hole of a row is under a body | build | raised | a card for "a join with no way" (the next filed card) |
| 6 | The GND label covers a wire on the sheet | the PO | raised | P1512 #2151 |
