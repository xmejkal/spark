# P1450 L2: gradients in part pictures: rows

Card: [P1450 #2075](https://github.com/xmejkal/spark/issues/2075). The plan (Opus) had round 1 of the everyday lens (Sonnet)
and the refuter (Opus), 2026-12-02. This file holds the acted, raised and rejected findings of that council and of the
build. The mutation table is `tests/mutations/p1450-p1467.json` (14 new rows, "P1450 L2: ...").

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | (lens 1) the renderer seam moved: the perfboard draws through `SvgPartPicture.draw` too, so a raw id would clash there | lens | acted | `GradientDefinitions` in `svg_part.py`, a required argument of `draw`; each diagram's `text()` makes one on its own root |
| 2 | (lens 2) the renderer rows target `svg_part.py`, and a perfboard row is new | lens | acted | rows 7 to 9 and 11 of the plan, in the table |
| 3 | (lens 3) line numbers drifted | lens | acted | the build re-grepped each cited line and edited by its text |
| 4 | (lens 4) `test_svg_part` and `test_svg_perfboard` join the story run | lens | acted | a perfboard test that two pictures with one gradient id never clash (`TheGradientsTest`) |
| 5 | (lens 5) the perfboard's import rules | lens | acted | `GradientDefinitions` is in `svg_part`, a breadboard module the perfboard already imports; `ThePerfboardAreaTest`'s docstring names it |
| 6 | (lens 6) names: `GRADIENT_ELEMENTS`, drawn id, own id | lens | acted | in the code, and one `words.md` table for the two terms |
| 7 | (lens 7) `is_gradient_id` takes the form, no default | lens | acted | rows 5 and 12 pin each caller's form |
| 8 | (lens 8) the tail of `picture_check.py`'s element line stays | lens | acted | only the head of the line changed; `p946-part-pictures.json` row 10 still anchors |
| 9 | (R-1) the page's gradient branch goes after the duplicate-name check | refuter | acted | `SvgInliner._plain`: the branch follows `repeated_names`; the guard "a gradient with a repeated id" stays an `<img>` |
| 10 | (R-2) a `url(#id)` on an `image`, a `defs`, a gradient or a `stop` is refused as the page refuses it | refuter | acted | `PictureCheck` requires `tag not in GRADIENT_ELEMENTS` and the name in the tag's allowed list; one test for each case; mutation row 14 |
| 11 | (R-3) one surface test gives the LED and the button one picture, and a row pins the sheet reusing one `GradientDefinitions` | refuter | acted | `test_breadboard_svg.TheGradientsTest.test_one_picture_for_the_led_and_the_button_...`, row 13 |
| 12 | (R-4) row 6's find is the plain path's full line | refuter | acted | the find is `return element.tag in part_pictures.PLAIN_SHAPES and names and _plain_values(element.attrib, ids)` |
| 13 | (R-5) the look asserts A's x is greater than C's x | refuter | acted | in the look's scratch check (the PR body) |
| 14 | the p946 row for `self._plain(element)` anchors on a line L2 rewrites | plan | acted | its find and replace hold `self._plain(element, ids)` |
| 15 | an existing test changes: `test_each_element_that_is_not_a_plain_shape...` drops `defs` and gains `clipPath`, `mask`, `pattern`, `filter` | plan (delegated choice 1) | acted | the old tuple: `script, foreignObject, style, use, defs, a`; the new: `script, foreignObject, style, use, clipPath, mask, pattern, filter, a`. No assertion is weaker: `defs` is allowed by the spec change and the four refused elements are added |
| 16 | `docs/guide/map.md`'s `svg_part.py` row cannot name `GradientDefinitions`: the map is generated and cuts the first sentence | build | raised | dropped because: `tools/map.py` writes the row from the docstring's first sentence; the module docstring and `words.md` name the class |
| 17 | the first hook run failed `test_self_confirmation`: five reads of `part_pictures.OWN_ID` and `DRAWN_ID` in `test_picture_check.py` | build (the hook) | acted | the two forms are the argument of `is_gradient_id` under test, not an expectation; each result is a literal. Two `MAY_READ` entries with that reason in `tests/test_self_confirmation.py` (an exception list: no assertion is weaker, no test changed) |
