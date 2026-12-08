# P1725: the drawings and the pin map are written whole: rows

Card: [P1725 #2457](https://github.com/xmejkal/spark/issues/2457). The plan writer (Opus) wrote the plan, and the
refuter (Opus) checked it. Rows 1 to 8 are the plan refuter's six fixes and the plan's open choices. Rows 9 to 11 come
from the build. Rows 12 on come from the review of the branch before the push (a lens on Sonnet, the refuter on Opus).
All rows are from 2026-12-08. This file holds the acted, raised and rejected findings only (a dropped one is rejected, with its reason).

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `_written_or_not` removes an earlier breadboard.json that holds the person's moves | plan refuter | acted | `_remove_earlier` skips a breadboard.json that holds parts; a test with `breadboard.json.part` a folder, and a mutation row |
| 2 | `_texts` removes every drawing, a breadboard.json with moves too, when a renderer fails | plan refuter | acted | `_texts` uses `_remove_earlier`; a test with a real failing scene maker, and a row |
| 3 | an unlink that fails turns a written sheet into "not written" | plan refuter | acted | the unlink is in `contextlib.suppress(OSError)`; a test with a folder at breadboard.svg, and a row |
| 4 | the sheet's own `write_text` stays out of this PR | plan refuter | acted | reversed on spark-main's card comment: the sheet goes through `store.replace_file` in this PR; a test with a folder at `breadboard.md.part`, and a row |
| 5 | the baseline counts fall (sheet.py file-write 3 to 2, kept_files.py 2 to 1) | plan refuter | acted | `measure.py --rules --accept` lowered `tests/architecture_baseline.json` |
| 6 | the card says the OSError on pins.py is "not caught", but `_kept_pins` catches it | plan refuter | acted | the PR body says so; the real fault is the non-atomic write, fixed in `keep_pins` |
| 7 | open choice 1: a failing renderer removes a breadboard.json with moves | plan | acted | done in this PR (row 2), no follow-up card |
| 8 | open choice 2: correct the card's wording | plan | acted | the PR body corrects it (row 6) |
| 9 | `WriteOrderTest.test_the_record_is_written_right_after_the_sheet...` expected an OSError | builder | acted | its assertion is now "breadboard.svg is not written": legitimate, since the agreed fix 3 removed that raise; its record and sheet checks are unchanged |
| 10 | the p875 mutation row's find text held the sheet's old write line | builder | acted | the row follows the new line; `--anchors` proves it |
| 11 | a test with `mock.patch` breaks rule T2 | builder | acted | replaced by a small real class that calls `sheet._texts` |
| 12 | `write`'s loop over `not_written` removes a breadboard.json with moves when a plan stops, and a folder at breadboard.svg raises after the sheet | refuter | acted | the loop calls `_remove_earlier`; a test with the motor design over a moved breadboard.json, and a row |
| 13 | probes 2 to 7: other refusals, an earlier file left beside a new sheet, and a non-OSError in `replace_file` | refuter | rejected | dropped because each is the accepted risk in the plan or is pinned by an existing test; none loses data |
| 14 | the local `store` in `write` hides the module, so an alias was needed | lens | acted | the local is `log_store`; the alias is gone; the rows follow |
| 15 | `path.exists() and` is redundant in `_remove_earlier` | lens | acted | dropped; `holds_parts` reads None for a non-file |
| 16 | the row-2 test needs a note on the write order | lens | acted | a one-line comment: breadboard.json is written before breadboard.svg, the order of `DRAWING_RENDERERS` |
| 17 | the `file_unusable` doc row does not say that a kept breadboard.json may disagree with the new sheet | lens | acted | the clause is in the row, under 300 characters |
| 18 | the `_texts` docstring says "as `_remove_earlier` says" | lens | acted | it says "unless one holds parts" |
| 19 | the PR needs the proof of the mutation anchors | lens | acted | the `--anchors` output is quoted in the PR |
| 20 | a board Wokwi has no part for must still remove the earlier breadboard.json (P412), which the guarded loop kept | the push hook | acted | `AXiaoBuildOverAnOldDrawingTest` failed; the loop passes `keep_moves` false for `no_wokwi_part`, true for any other code; a row turns the exception off; the test is unchanged |
