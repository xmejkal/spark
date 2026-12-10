# P1844: the home's station line is one line again: rows

Card: [P1844 #2638](https://github.com/xmejkal/spark/issues/2638). One lens (run by the lane) and the refuter (Opus)
read commit bc7ca6d60. This file holds their findings and what the build did with them.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `tests/golden-design/flow-ok-page.txt` still held the old mark style | lens 1 | acted | rewritten; `tests/test_golden_design.py` |
| 2 | the phone tap targets stay 28x36 px | lens 2 | rejected | measured at 375 px: each station button is 77x79 px, because the names show |
| 3 | the empty Perfboard card on a phone is not handled | lens 2 | acted | there is no card: a dashed circle, the name and "No perfboard yet." |
| 4 | no rows file | lens 3 | acted | this file |
| 5 | nothing stops a station button from outgrowing its cell again (P1808) | lens 4 | acted | `shell.test.ts`: no viewer rule gives `.station-step` a padding or border |
| 6 | the general button rule is pinned twice | lens 5 | acted | the Python pin is gone, `shell.test.ts` keeps it |
| 7 | `screens/README.md` does not describe the new layout | lens 6 | acted | one clause added |
| 8 | three new viewer rules have no test | refuter 1 | acted | three expectations and three mutation rows |
| 9 | the comment of the deleted P1808 rule stayed | refuter 2 | acted | deleted |
| 10 | two rules for the now mark | refuter 3 | acted | merged; the P1119 row follows |
| 11 | forced-colors mode was not rendered | refuter | rejected | the now mark keeps an outline ring there, by the CSS; no card asks for that mode |
