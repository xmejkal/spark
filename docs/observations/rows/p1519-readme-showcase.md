# P1519: the README as the front page: rows

Card: [P1519 #2158](https://github.com/xmejkal/spark/issues/2158). This file holds the acted, raised and rejected rows of the PR.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | The layout editor's caption says it counts 10 steps, but the PNG shows 9 steps and "4 of 9 change at Keep" | review | acted | the caption in `docs/guide/how-spark-is-made.md` now says what the picture shows |
| 2 | The README lost the honest-limits sentence (spark refuses or names its stand-in; a check unable to look never reads as a pass) and the line on research and the circuit board | review | acted | an Honest limits bullet with the link to `docs/guide/agents/never-assume.md`, and one line after the opening; the README stays at 180 lines |
| 3 | The issue counts must be measured again with `gh issue list --state all --limit 5000` | review | acted | 1,454 issues, 746 open, 2026-12-01 15:48 CET, in the README and the count table |
| 4 | The Miro captions give the board state of 2026-11-17, but the pictures were captured again after the update of 2026-12-01 | review | acted | the two PNGs copied again; the captions say 2026-12-01 |
| 5 | The Miro board is private, so its URL leads a reader to a sign-in | review | acted | no `miro.com` URL in the README or the page; both name the board, and the pictures stay |
| 6 | The PO: "also mention the testing, the mutations, thats also interesting I think" | the PO | acted | a section "How spark is tested" in `docs/guide/how-spark-is-made.md`: the layers, a mermaid diagram, one real row (p1001), the ledger's counts and the rules; the README gives it one line |
| 7 | The PO said yes to one README line with three small pictures near the top, each linked to the page | the PO | acted | the story map, the viewer and the perfboard viewer, 260 px wide, above The vision; the README stays at 180 lines, and the Miro line under What works today goes |
| 8 | Two more Miro pictures: the architecture frame and the roadmap, both of 2026-12-01 | spark-main | acted | `miro-architecture.png` is on the page above the board section; `miro-roadmap.png` is not committed, because its LangGraph box holds words that must not be public; spark-main has the reason |
