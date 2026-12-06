# Batch 3C: labels clear of everything (P1537, P1591 tags half)

Cards: [P1537 #2192](https://github.com/xmejkal/spark/issues/2192), [P1591 #2264](https://github.com/xmejkal/spark/issues/2264) (the tags half). 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | one helper, "the first try that is clear", in the layout area | plan check 5 | acted | `spark.layout.label_placer` (`Box`, `Label`, `LabelPlacer`); `PartCaption.place` goes through it, `BodyBox` is a `Box` and `Caption` is the layout's `Label`, so no old form is left; the breadboard's sheet goldens did not move |
| 2 | the wire pills' `_clear` also moves into the helper | plan | rejected | dropped because the pills half of P1591 is its own card (choice F): `_clear` tests dots and pieces, not boxes, and 3C does not touch `wire_pills.py` |
| 3 | the label is inside `g.part[data-part]` | plan | rejected | dropped because the part group is turned about its centre and moved by a drag, so a label inside it would turn and move with it; the label is `text.label[data-label]` on the front face, over the parts, and `data-label` is in the SVG vocabulary (never `data-part`, which a viewer picks, shows and drags) |
| 4 | choice E: the label becomes the part's accessible name and the source moves to `<desc>` | plan | rejected | dropped because `desc` is not in the viewer's SVG vocabulary and the label is plain text a reader reads; the breadboard's caption has its own card (P1510) |
| 5 | the fallback lane "outside the board" | plan | acted | a lane under the board, `PartLabels.LANE_PX` (9 px) tall, so every perfboard face's box and `view_box` is 9 px taller (330.465, was 321.465): `test_with_svg_the_picture_holds_the_board_its_parts_and_a_dot_on_each_pin` names the new height |
| 6 | the plan's test: "the button's label has a leader" | plan | rejected | on button-light's perfboard no label needs one (each has free pads within 3 pitches: a Chrome-free picture render showed it), so the scene test asserts no leader and `test_part_labels` pins the lane with a crowded board |
| 7 | the label's box is a bare scene key | build | acted | `parts[].label` `{words, named, box, leader}`, optional, with `--svg` only; schema 1 stays |
| 8 | the preview's tag size was 9 in the App | plan check 6 | acted | `data.preview.tag_size` (`PreviewTags.SIZE`); the App has no 9 and refuses a preview with none; `tag_at` is optional on each mark, and with none the App keeps its own place |
| 9 | a tag is placed against the parts' bodies | plan | acted, with a limit | Python knows a part's holes box (padded 4 px for its drawing), not its measured body, so a tag may stand nearer a big part's body than its clear; the App's measured box is not read back (Python writes the place once) |
| 10 | the existing tests whose assertion the change names | build | acted | the perfboard view box height 321.465 to 330.465; `test_mcp_server` lists `tag_size` among the preview's keys; the App tests' hand-made previews and the hand-written `edit-layout-move-preview.answer.json` gain `tag_size: 9`; no assertion is weaker |
| 11 | a look in Chrome against a real project | plan | raised | not done by the builder (no browser session in this run); the labels were looked at in a rendered picture of button-light's perfboard, the tags by numbers; destination: the PO's look check of the PR |
| 12 | P1655 pin labels reuse the placer | plan | raised | its own card after 3C (choice G); `PartLabels._near` and `LabelPlacer` are what it takes |
