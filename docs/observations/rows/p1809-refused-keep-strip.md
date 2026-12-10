# P1809: a refused Keep's strip shows the refusal, not "ok": rows

Card: [P1809 #2580](https://github.com/xmejkal/spark/issues/2580). The PO approved the board
ViewerWebRefusedStripP1809Proposed on 2026-12-09: the strip carries the refusal, on all four pages, in red. Rows 1 to 5 are the plan refuter's
findings, rows 6 to 9 the test expectations that changed on purpose. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the strip replaces the outcome line only when the new preview is ok; a stale refusal whose new preview has problems has no Keep and keeps its red outcome line | plan refuter | acted | `paintScreen` drops the outcome line only for an ok answer; `requirements_view.test.ts` "a refused Keep whose new preview has problems" and a mutation row hold it |
| 2 | the P1809 assertions must run on the requirements page in the maker mode too, and the strip must come before the Preview button | plan refuter | acted | `requirements_view.test.ts` runs the refused-Keep test in both modes and checks the order; the maker's Preview goes after the strip (`requirements_view.ts`) |
| 3 | P1821's stale-refusal test reads `refused`, so step 3 must keep it passing | plan refuter | acted | the P1821 test reads the rendered text (`Not kept.`) and passes unchanged |
| 4 | add-surface gets the strip too, and needs its own stale-refusal test | plan refuter | acted | `add_surface_view.test.ts` "P1809: a stale Keep draws the strip" |
| 5 | `servers/mcp/README.md` cites "under that sentence" at a moved line | plan refuter | acted | grepped by the words, not the line; the sentence now names the red strip |
| 6 | `tool_screen.test.ts` expected `answer.refused` as one joined string | test change | acted | it is two lines now (the sentence and the fix), because the strip draws one line each; the behaviour change is the card's |
| 7 | `keep.test.ts` expected `withRefusal` with a string | test change | acted | it takes the lines; the findings and the null case are unchanged |
| 8 | `requirements_view.test.ts` expected one plain `refusal` line with the joined words | test change | acted | it expects the strip with the two lines, no green outcome line and no second refusal line, as the PO's answer says |
| 9 | `needs_view.test.ts` expected `refused` as a joined string and drew nothing for a refused pick | test change | acted | it expects the lines, and a new test holds the strip first in the pick card; the old line 247 drew nothing, since the `needs` screen is a read |
| 10 | in `?dev`, an edit-layout preview that the place check refuses shows its sentence twice (the journey's findings and the board's red line) | plan, open choice 4 | acted | fixed in the review round (row 15): a drawn refused move keeps its words off the journey's findings |
| 11 | the strip's class `refusal` is also the red page line's class, so the maker's Preview button could land under a page refusal (lens 1 and 2, refuter R2) | review | acted | the strip's class is `refusal-strip`; a requirements test with a page refusal and a mutation row hold it |
| 12 | a stale refusal whose new preview has problems printed "Press Keep to write it." though no Keep is drawn (refuter R1, a defect) | review | acted | `withRefusal` keeps the sentence only for a preview that is not ok, at all four places; a test with Python's real fix words and a mutation row hold it |
| 13 | `refusalLines` repeats `findingWords`' sentence and fix rule (refuter R3) | review | acted | `findingLines` in `envelope.ts` is the one rule; `findingWords` and `refusalLines` use it |
| 14 | the red strip has no space under it, so the Preview button touches it | Chrome look | acted | `#journey .refusal-strip { margin-bottom: 8px; }` |
| 15 | a drawn `?dev` preview with a refusal draws it once (lens 4) | review | acted | `tool_screen.test.ts` "a drawn ?dev preview that the place check refuses", and a mutation row |
| 16 | the board draws the fix line under the strip as a plain muted line, and the build drew it inside the box, red and bold | Chrome look | acted | `refusalParts` draws the strip with the sentence and the fix as its own `refusal-fix` line in the muted style, only for an ok preview (row 12) |
| 17 | the mutation row 5's anchor is shared with row 4 (lens 3) | review | rejected | each anchor is proven and the builder killed both rows by hand |
| 18 | in `?dev` needs-set, a stale refusal whose new preview has problems also draws the red "Preview. spark answers: problems" strip under the refusal, and the board draws no strip for the new preview | Chrome re-look | rejected | the plan's refuter finding 1 asks for both there: the refusal and the true state of the new preview, which has no Keep. Neither is green |
