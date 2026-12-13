# P1897: a breadboard point that joins two power rails is refused: rows

Card: [P1897 #2716](https://github.com/xmejkal/spark/issues/2716). The plan and its council (the everyday lens on Sonnet, the refuter on Opus), then the build, reviewed by one lens on Sonnet and the refuter on Opus. This file holds the acted, raised and rejected findings only. 2026-12-13.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the refusal said "correct its record", which a hobbyist cannot act on | plan lens, plan refuter | acted | the sentence names `parts[].rails` in requirements.json (loader.py:241-266) |
| 2 | "supply" names StepPoint.supply, so the sentence says "two power rails" | plan lens | acted | the sentence and the code's meaning say "power rails" |
| 3 | a rail named `gnd` is ground to the generator but a power rail to the sheet, so a ground point was refused by mistake | plan refuter | acted | `is_ground` reads `net_name_for_rail(rail) in GROUND_NETS`, with a test |
| 4 | the CLI printed a "fix:" line that repeats the message | plan refuter | acted | the line is printed only when the message does not hold the fix, with a CLI test and a comment |
| 5 | a fresh build never joins two power rails in one point: the real gap is a record changed after the build | plan refuter | acted | filed as P2111 #2981 on v0.11.1, on spark-coordinator's word. The PO chose its walk: "LED board, stale record (Recommended)" |
| 6 | no single edit on the LED board reaches this refusal, so the release walk could not show it | plan lens, plan refuter | acted | the PO's walk moved to P2111 #2981, recorded on #2716 |
| 7 | the "fix:" rule tests a substring, so a chance match could hide a needed fix line | PR lens | rejected | every Code in breadboard_codes.py was checked and none loses a fix line. The rule has a comment that says why, and an explicit flag waits until a second code needs it |
| 8 | a new bullet in never-assume.md sat in the physics list, and the diff rewrapped an unrelated bullet | PR lens, PR refuter (D) | acted | never-assume.md is back as on main; breadboard-codes.md and words.md hold the fact |
| 9 | no test of an empty rail beside a power end, and no test with the ground end second (a planted `is_ground(ends[0])` survived) | PR lens, PR refuter (A) | acted | one test asserts both |
| 10 | the code's fix lacks "then build again", which breadboard-codes.md says | PR refuter (B) | acted | the fix ends "then build again" |
| 11 | words.md still said "the ground rail" | PR refuter (C) | acted | "a ground rail (`gnd` too)" |
| 12 | `net_of` was defined after its caller, and the help sentence had two "or"s | PR lens | acted | `net_of` moved up, the help says "ground to power, or one power rail to another" |
| 13 | the CLI line's new comment moved the anchor of p692's row 6 (a refusal exits 1, not 2) | the push hook (rows) | acted | the row is re-anchored and planted once: killed by test_breadboard |
