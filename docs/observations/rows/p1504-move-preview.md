# P1504: the viewer shows a move before and after it is kept, on the finished board: rows

Card: [P1504 #2138](https://github.com/xmejkal/spark/issues/2138). The plan had a plan check (the refuter on Opus) and the small
council on the PO's night delegation (his to change). This file holds the acted, raised and rejected findings of that check and of the
build. 2026-12-04.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the PO's "on the finished board" covers a written edit too | council | acted | `edit-layout` is in `APP_FOR` and `APP_SAYS`, its `_meta.ui.visibility` stays `["model"]`; the written answer carries `data.preview` with its own strip words ("Kept: ...") |
| 2 | the ghost is lifted by Python from the picture before the edit, not cloned by the App | council | acted | `move_preview.lifted`: the group of class `part`, with `data-part`, `data-pin`, `data-step` and `<title>` taken out; no new SVG vocabulary |
| 3 | the marks show on the last step only | council | acted | `marksShown(n, last)` in `player.ts`, pinned by a bun test; the group's `display` follows it |
| 4 | `changed` holds several parts (a TactileButton move re-plans the LED and R1) | council | acted | the story test: 3 parts, 4 joins, the person's part tagged `moved`, the others `moved to fit`, a join `rewired` or `re-routed` |
| 5 | `preview` is its own argument of `open()`, not a host capability | council | acted | `open(scene, doc, host, preview)`; `Host` is unchanged |
| 6 | Claude's text drops `data.preview` | council | acted | `_without_svg`; a test in `test_mcp_server` |
| 7 | the preview runner sets `svg` already (the plan's unchecked note) | council | acted | read `calls.py`: `policy(preview)` sets it, and now a write's policy too |
| 8 | `join_keys` is needed by both `changed_between` and the preview | build | acted | it moved to `move_preview.py` and `edit_layout` imports it; two older mutation rows follow (J13 of p1237-join-edits, and P1575's APP_FOR row, whose `find` and test name changed); both re-run KILLED |
| 9 | the group of marks was refused by its own `style` attribute (pointer-events), found by the look check in Chrome | build | acted | the style is set after the vocabulary check; the first screenshot showed "Not drawn" |
| 10 | a guard `if svg else None` in `_answer` survived its mutation: `MovePreview.of` already returns None with no picture | build | acted | the guard was removed, its row dropped |
| 11 | no new SVG name was needed | build | acted | the marks use `g rect path text` and `class fill stroke stroke-width stroke-dasharray stroke-linecap stroke-linejoin fill-opacity opacity d x y width height rx font-size font-weight text-anchor paint-order`, all in `svg_vocabulary.ts`; a bun test runs `unsafeIn` over every mark |
| 12 | the strip, tags and marks look: a 2-column move on the PO's own button-light is crowded; the tags overlap parts and each other, and 4 wide amber on a 7 wide casing is bold on a 30-column board | build | raised | to the PO with the screenshots (`p1504-look`); a card for tag placement if he wants one: not filed by the builder |
| 13 | a perfboard has no `join_ways` (P1589), so its joins carry no way and draw no mark; its parts are boxed and ghosted | build | raised | card P1589 #2258 (already filed); stated in layout.md |
| 14 | Back from the last step hides the marks: pinned by `marksShown`, not looked at in a real Chrome click (the headless screenshots are of the opening step only) | build | raised | to be looked at at the PO's try |
| 15 | no Keep, Undo or Redo button | council | rejected | P1577 #2240 draws them once; Tell Claude and Copy stay |
| 16 | the built-board note (Built.dc.html) | plan | raised | the file lives in the PO's design editor, outside the repository: owed to the coordinator's daily batch |
| 17 | boxes were slivers on the real board (pitch took the smallest gap, 1.6) | review | acted | the App measures the part's own group (`getBBox`: the ghost for the old place, the live part for the new one); Python's box is the fallback, and its pitch is the gap most holes have; a bun test for measured over fallback, a python test on the golden xiao scene, rows for the pitch |
| 18 | a written `--clear` said "Kept: this move is in .spark/layout-edits.json." | review | acted | `PREVIEW_CLEARED`; the strip is a word, then the edit's own tell; no file path in the person's App; `data.preview.written` says kept |
| 19 | the step line and the strip did not follow the step | review | acted | `showPreview` (marks, strip, "Preview · step 9 of 9" only on the last step of a move not yet kept), a bun test with a fake doc for Back |
| 20 | the old way was 2.5 wide | review | acted | `OLD_WAY_WIDTH` 1.5 |
| 21 | docs left untrue after a write opens the viewer; the write's cost | review | acted | layout.md, servers/mcp/README.md, the `app.ts` header, words.md; the write costs about 5 s more on the e-paper board (P1573's timings) |
| 22 | mutation rows for the bun code | review | acted, differently | `tools/mutate.py` runs the Python suite, so a `.ts` row cannot be anchored there. Hand-run against `bun test`, all KILLED: `previewOf` (null preview, wrong op), `openingStep`, `marksShown`, `showPreview` (kept says Preview, strip after Back), `marksOf` (measured old and new box). The wrong-op row survived first, so a test was added |
