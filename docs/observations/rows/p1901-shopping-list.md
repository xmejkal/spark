# P1901 #2725: one shopping list of the parts you do not own yet, to print, with a search link per seller and no price: rows

The plan, its council, its refuter and its UX lens are in the PO's plans folder; the PO approved the frame
ViewerWebShoppingListP1901Proposed on 2026-12-11 ("Yes, build from it"). This file holds the acted, raised and rejected
findings only. Rows 1 to 9 are the builder's; the PR's review adds the rest.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | DigiKey's search could not be read: its address answered a bot check | build, step 1 (the seller pages read 2026-12-12) | acted | fixed: DigiKey stays out of `data/sellers.json`, and its `//` note says why; a person can add the row after reading the page. GME's `/v3/Search` and Botland's `/vyhledavani` gave a 404, so the rows hold the addresses their search forms open |
| 2 | the refuter's no-sellers `next` step cannot go into the envelope's `next`: `Answer.text_lines` prints every step as `parts.py …`, and the step is `init_project.py`'s | build, step 2 | acted | fixed: the step is the data key `sellers_step` (`{op: "init-project", argv: […, "--dry-run"]}`), and the text line names `init_project.py` with the same argv |
| 3 | the screen would have had to write sentences of its own for the unlinked sellers, the no-sellers fix, the name search and the arrival | build, step 4 (V1) | acted | fixed: Python gives them as `remarks`, `by_name_says` and `arrival`; the view draws only Python's sentences and the shell's labels |
| 4 | the C-2 row of tests/mutations/p97-council.json anchored on the tally's own unpicked line, which moved into `to_get.unpicked` | build, `mutate.py --anchors` | acted | fixed: re-anchored on `unpicked = to_get.unpicked(listed)`, the same mutant (`unpicked = []`) |
| 5 | the plan's `ShoppingRow` namedtuple | plan, step 2 | rejected | dropped because each row is the JSON dict it prints; a namedtuple would be one conversion more |
| 6 | the UX lens's "Shopping list (print)" in the same row as the to-get line | UX lens fix 5 | raised | built as a button under the line, inside the tally box; the look in the browser shows it under the line, not beside it. For the review to keep or move |
| 7 | the UX lens's short meaning per number (DFR0975: N16R8 …) | UX lens fix 7 | rejected | dropped because the record holds one `//sku` sentence for both numbers; the row prints it whole under the row (the refuter's should 5: cut only at a sentence end, or not at all) |
| 8 | the screen shows no "Needs > Shopping list" path and no Print in the bar at the top | the look in the browser against the frame | raised | the page has the journey's Home toolbar, its title "Parts to get: PROJECT", and Print and Back to Needs at the foot; for the review to keep or move |
| 9 | the print view was looked at by copying the `@media print` rules into the page, not in the browser's print preview | the look in the browser | raised | for the review: the bar, the buttons and the links go, the short hosts and the date show; a real print preview is not checked |
