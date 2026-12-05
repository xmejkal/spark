# P1450 L4: no icon: a part with no top view draws a dashed "no top view" box: rows

Card: [P1450 #2075](https://github.com/xmejkal/spark/issues/2075), slice L4. The plan was written by the plan writer (Opus)
and reviewed by one Opus agent as lens and refuter (C-1 to C-8); the PO answered open choices 1 and 2 in the question dialog
of 2026-12-05 and delegated 3 and 4. This file holds the acted, raised and rejected findings only. 2026-12-05.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | on `NotDrawnError` the part's `missing` is the error's sentence, so the XIAO's line names `physical.header.doubtful_pads` | council C-1 | acted | `MadePartPictures.picture`; `test_show_layout` reads it on button-light-xiao |
| 2 | `p946` row 13 (and 12) lie inside `PictogramPartPictures` | council C-2 | acted | both rows retired, with `p268` row 4; the anchors prove every other row |
| 3 | new row 1 anchors on the no-candidate line's own text | council C-3 | acted | `p1450-p1467` row 1 of L4 |
| 4 | `test_import_firmware.py`'s `FALLBACK` is the firmware stand-in | council C-4 | acted | left alone; `test_picture_makers.py:674` adapted |
| 5 | `made_by` is a maker name for a family drawing and the record block's author for a kept picture | council C-5 | acted | `docs/guide/agents/layout.md`, no new key |
| 6 | the words stay upright on a turned part, and the dashes are the one `DASHES` | council C-6 | acted | `svg_part.DASHES` (moved from `svg_diagram`, which reads it); a mutation row on the turn |
| 7 | the base `PartPictures.picture` gives `NoPicture` and the scene maker uses `pictures or PartPictures()` | council C-7 | acted | no conditional at `_part` |
| 8 | the FireBeetle's credit carries the full provenance | council C-8 | acted | `boards/firebeetle2-esp32s3.json` `pictures.breadboard-top.credit`, `documents.top-view` (url: the public pixel-games repository) |
| 9 | the FireBeetle keeps its drawing in `data/sources/<sha256>/<file>`, read after the store | PO, open choice 2 | acted | `StoredPictureMaker.kept_bytes`: the first root that holds the file whole, else the first that holds one (so its bytes are refused) |
| 10 | the dashed box is the part's own box (`part_px["size"]`) | PO, open choice 3 (delegated) | acted | `SvgPartPicture.no_top_view` |
| 11 | the `picture` key comes only with `--svg`, from the scene the SVG draws | PO, open choice 4 (delegated) | acted | `BreadboardJsonScene.render`, `PerfboardKind.scene` |
| 12 | the reviewed sha256 pins change: `test_breadboard_scene` (the walk, default maker), `test_breadboard_svg` (the XIAO sheet and the record board) | plan step 5 | acted | new hashes `53dd6b3b...`, `9bda3a65...` and `ad342eb5...`; the look in Chrome was not done by this builder (see row 14) |
| 13 | six goldens change (c6, module, firebeetle, firebeetle-edit, rebuild, xiao) and three screens fixtures | plan step 5 | acted | `SPARK_ACCEPT=breadboard`, `tests/test_screens_contract.py --write`; the XIAO's view box grows by one note line (260.8 to 270.4), so `screens/tests/scene.test.ts` follows it |
| 14 | the look in Chrome of button-light-xiao, button-light and the perfboard, and of one of his real projects, before the merge | plan step 5, section 8 | acted | spark-main looked at the sheets (copies of the PO's button-light and button-light-s3) on 2026-12-05 and found L1 and L2 (rows 21 and 22); the pins follow those fixes (`test_breadboard_svg` XIAO `4a1bbd1e`, `test_breadboard_scene` walk `d53c12ea`). The PO's own look of a real project stays his |
| 15 | `edit-layout-preview.answer.json` and `edit-layout-move-preview.answer.json` hold recorded SVGs with the old pictograms | plan step 5, review | acted | a fresh `data.scene` from `layout.py edit --dry-run --svg --json` is spliced into each (a scratch store), as P1545 row 6 did; `test_screens_contract` passes |
| 16 | the XIAO shows the dashed box until its top view is drawn (#2312) | plan open choice 1, PO: "L4 now, dashed box" | raised | #2312 returns to Ready only on his order |
| 17 | `test_no_features_no_note` became `test_no_features_no_features_note`: a board with no features now has a "no top view" note, so it no longer has no note | plan U2 | acted | the new assertion: a `NoPicture` whose note does not say "measured features" |
| 18 | `TheNoteTest` (walk-c6) holds a new line for the e-paper: `e-paper: no top view (pictures.breadboard-top: parts.py --keep-picture ...)` | plan U3 | acted | the old three lines stay, the e-paper's line gains the new sentence |
| 19 | the record-board test and the sheet test drew `BreadboardSceneMaker()` with no pictures | plan section 5 | acted | `record_svg` and the same-bytes test pass `planned_layout.PART_PICTURES`; the XIAO's `xiao_svg()` keeps the default (no top view) |
| 20 | a fold of the many "no top view" lines into one | plan risk 1 | raised | a later card, if a project with many such parts reads long. The long line itself now wraps (row 21), so it is no longer cut |
| 21 | L1 (look check): the XIAO's note line ran past the right edge and began with the record id | spark-main | acted | `SvgBreadboardDiagram.note_lines` wraps each note at the extent's width (one place, used by the picture and its view box); the "no top view" line starts with `PartCaption.words(part)[0]`, the name the sheet shows; the technical sentence stays in `missing` |
| 22 | L2 (look check): the grey words sat on the holes and were hard to read | spark-main | acted | the box is filled with the page's colour at 0.85 opacity (`SvgPartPicture(page)`, the sheet's and the perfboard's own colour); the pin dots are drawn after it |
| 23 | review 1: row 8 of the L1 rows replaced with `return fallback`, a name that is gone | review | acted | it returns `part_pictures.NoPicture("", ())` |
| 24 | review 2: three rows named `..._gives_the_pictogram_...` tests | review | acted | renamed to `..._gives_no_picture_...` |
| 25 | review 3: "pictogram" in live comments of `part_pictures.py` | review | acted | reworded; `recorded-run.md` and `docs/discovery` stay as history |
| 26 | review 4: the `or ()` for a stopped plan had no mutation row | review | acted | a row that removes it, caught by `test_mcp_server.SparkSideTest.test_a_stopped_plan_has_no_picture_so_its_call_gets_no_sentence`; with rows for the wrap, the fill, the shown name and the reason in `missing`, all proved with `--anchors` |
| 27 | review 5: "picture not shown", "kept picture not shown" and "measured features not shown" gave `missing: []` | review | acted | the decline reason is in `missing` for each (tests in `test_picture_makers` and `test_features_picture`); `layout.md` says so |
| 28 | the old view-box row of P1237 and the L2 perfboard row anchored on lines this fix changed | fix pass | acted | re-anchored by their text |
