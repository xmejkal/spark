# Batch 3B: the perfboard's steps and preview (P1631, P1642, P1540)

Cards: [P1631 #2316](https://github.com/xmejkal/spark/issues/2316), [P1642 #2339](https://github.com/xmejkal/spark/issues/2339), [P1540 #2195](https://github.com/xmejkal/spark/issues/2195). 2026-12-06.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | P1540's gate: a link is written only from a verified fact | plan | rejected | the plan check's decision 3: every link a trail uses is marked, with no gate; the family fact's pins (1-4) are not the geometry's (1.l/1.r) and no code reads it, so `source` is `joined_pins`, the key of the drawing's record that `contacts_of` reads |
| 2 | choice D: a top-level optional `links` key | plan | acted | the key is on the part (`parts[].links`), not at the top: the contract test asks every fixture to hold every top-level key of schema 1, and a link belongs to its part as `moves_with` does; still a separate key from `joins` |
| 3 | the plan's step for a link: the trail that uses it | plan | acted | the link shows at the step of the later of the two trails that reach its pads, and that trail's words say it; a link with a pad no trail reaches, or both pads on one trail, or only a jumper, is not used and is not written |
| 4 | the preview's pitch "from the scene or the preview" | plan | acted | each preview join holds `pitch` (`pitch_of(after)`, the gap that the part boxes already use); `kind` and `pitch` are optional in the App's type, so a preview with none keeps the amber look |
| 5 | Q3's "0.15-pitch teal edge" | look check | acted | the artboard's edge is a casing: teal 0.98 pitch wide under the new solder, so about 0.18 pitch shows each side. The marks lie over the picture, so the solder's edge and body are drawn again over the casing |
| 6 | P1631: the veil is one rect over the box of each face, the ring of the back face from `circle[data-hole]` | plan | acted | `drawVeil` has a place for each face; `padsIn` is the one function that `drag_view` and the veil share; each face's child order is stored (`Mounted.faceOrder`), tested with Next then Back |
| 7 | the existing tests whose assertion the change names | build | acted | `test_a_connection_with_no_way_is_a_jumper_and_the_check_passes` now holds the step's `spotlight`; `test_with_svg_the_picture_holds_...` counts 11 `data-step` (the part link is one); `viewer.test.ts` counts 3 groups at step 7 and one `part-link`; `step_veil.test.ts`'s plain `mounted` gains `faces` and `faceOrder`. No assertion is weaker |
| 8 | the look in Chrome against the artboards | build | raised | not done by the builder (no browser session in this run); destination: the PO's look check of the PR's three pictures |
| 9 | the LED's "C" versus "K" in the words | plan | rejected | dropped because P1482 #2111 is its card, and it is out of scope here |
| 10 | the layout area knew the links (`getattr(steps, "links")` in `JsonScene`) | architecture | acted | `perfboard_kind.scene` adds `parts[].links` after `render`, as it adds `picture` |
| 11 | the preview's pitch was guessed from the holes, per join | architecture | acted | `SurfaceKind.pitch(plan)`, the surface's own; one `pitch` at the top of the preview, left out when a kind gives none |
| 12 | `faces.ts` imported the `Pad` type from `drag.ts` | architecture | acted | `Pad` and `Pt` live in `faces.ts`; `drag.ts` re-exports them |
| 13 | a link's ends named the raw Wokwi pin | refuter | acted | the pin the record names, as the part's step says it: "TactileButton B" |
| 14 | `faceOrder` could be an empty Map and pass every test | refuter | acted | `faceOrderOf` is exported and `viewer.test.ts` pins it, with a mutation row |
| 15 | the dead `len(holes) < 2` in `PartLinks.found` | refuter | acted | removed: the distinct-trail test covers it |
| 16 | the Pyright `.step` warning on `first[last]` | refuter | rejected | it cannot fire: every entry is a trail once `None in first` is false |
