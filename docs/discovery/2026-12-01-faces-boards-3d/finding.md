# Two faces, several boards and 3D: a spike finding

Card: [P1497 #2128](https://github.com/xmejkal/spark/issues/2128), an Idea until a card in flight finishes. This is research only. It
builds nothing and decides nothing. Each "proposed" line is the PO's to accept or change. E marks a fact read in the
code or at a source. H marks a judgement that nobody tested.

## The short version

Two-sided routing on a perfboard is real practice, but on a board with plated-through holes it adds less room than it
seems. A plated hole is one electrical point on both faces, so two bare trails that cross on the grid still meet in one
hole. The room that a second face really adds is for bodies and for wires that lie over holes without touching them.
Parts on both faces, and stacked parts such as the console's display above the FireBeetle, use that room.

So the one seam to make ready now is the address of a placed part: its surface id (exists), its face (new), its hole
and turn (exist) and its height band above the face (new). The hole ledger then keeps two sorts of claim (on a perfboard it holds pin pads only today, section 2). A hole claim
is shared by both faces. A cover claim belongs to one face and one height band. Everything else (the second router, the
screens, the setting) can wait until a project needs it.

On 3D: one 3D scene with a camera from above can draw the same top view as today. The reason is that the top of a
box with the part's true-scale top picture on it is that picture. But a 3D-only renderer costs crisp labels, the byte tests, the
paper sheet and a small App, and no record holds a body height yet. Proposed: make the scene 3D-ready (mm, face, height)
and keep SVG for the top and back views. A three.js renderer becomes a second Strategy over the same scene, not a
replacement.

```mermaid
flowchart LR
  subgraph ADDR["a placed part's address (proposed)"]
    S["surface id<br/>breadboard, perfboard, perfboard-2"] --> F["face<br/>front or back"]
    F --> H["hole and turn<br/>(exist)"]
    H --> Z["height band<br/>z from, z to, in mm"]
  end
  ADDR --> L["HoleLedger:<br/>hole claims (both faces)<br/>cover claims (one face, one band)"]
  ADDR --> SC["scene, schema 1:<br/>parts[].face, joins[].face, z"]
  SC --> SVG["SVG top and back views (now)"]
  SC -.-> GL["3D renderer (later Strategy)"]
```

## The PO's words

The PO, 2026-12-01, about 10:05 CET, on the project page: "And the perf board can theoretically have the solder lines
from both sides, although I'm not sure it's a good practice. Research that a bit, but then let's be ready for such a
situation. Maybe in the MVP we only allow the simpler version, but then, especially if it doesn't fit on the perf board
that I have, I would like the router to have another router. As always, it should be in some settings to enable
both-sides routing, and theoretically, even also both-sides component. [...] probably for all the placed parts to tell
which side. Also, if you connect it, research what we do when there are multiple boards. [...] For now, let's just
research it and see how it influences the architecture so that we maybe can be ready for it while not really having it
implemented fully yet."

The same session, a few minutes later: "how would the system be affected if we were to also display 3D only? All the
top-view pictures and screens would basically just be: it's still 3D, but we're looking at it from the top. What would
it actually change, and isn't it even better, maybe? What do you think?"

## 1. Is two-sided wiring good practice?

What practitioners say (no standard exists, so these are accounts, not rules):

- When a hole is plated through, it joins the two faces. On a board that is only "double-sided", a wire must
  be soldered on both faces to join them. E [Elektor Labs: designing on perfboard as on a double-sided PCB](https://www.elektormagazine.com/labs/designing-on-perfboard-as-on-double-sided-pcb), [Wikipedia: Perfboard](https://en.wikipedia.org/wiki/Perfboard).
- The Elektor method puts straight tracks with 90 degree bends on the solder face. On the part face, tracks stay
  straight and stay out from under parts, and a module such as an ESP32 sits a little raised to leave room under it. E
  (the Elektor page above).
- Heat on one face of a plated hole can open a solder joint on the other face. E [Hackaday: evaluating the perf protoboard](https://hackaday.com/2016/06/16/evaluating-the-unusual-and-innovative-perf-protoboard).
- Opinions differ on worth. Some find two faces of trails more trouble than help. Others use one face for connectors
  and the other for parts. E (the two Hackaday pages, [Ask Hackaday: advances in perfboard](https://hackaday.com/2015/04/05/ask-hackaday-the-latest-advances-in-perfboard)).
- Layout tools do it: VeroRoute plans perfboard, stripboard and 1- or 2-layer boards, and Fritzing has a two-sided mode
  whose autorouter uses both faces. E [VeroRoute on SourceForge](https://sourceforge.net/projects/veroroute/), [Fritzing: double-sided boards](https://blog.fritzing.org/2010/07/06/double-sided-boards) (2010, not read for the current release).

The PO's boards: DigiKey lists the FIT0193 "ProtoBoard Pro - Double Sided" as plated through, 2.54 mm. E
[DigiKey FIT0193](https://www.digikey.co.uk/en/products/detail/dfrobot/FIT0193/6588427). Whether his blue 3 x 7 and
5 x 7 cm boards are plated is not read (H: most boards of that look are).

What it means for spark (H, from the geometry): on a plated board, a hole is one point on both faces. Two trails that
run hole to hole along the grid and cross must share a hole, so they short on either face. P1352's council keeps
trails on the grid, "never diagonally" (E `docs/discovery/2026-11-28-perfboard-step/council/tech-lead.md:29`). Two
diagonal trails, one on each face, can cross without a shared hole, but spark draws none. So a second face of bare
trails gives no crossing that spark's `jumper` kind does not already give. The real gain of a second face is:

- Room for bodies: a part on the back can lie under a part on the front, where no pin needs the hole.
- Room for wires that lie over holes without touching them, such as an insulated jumper on the back, under the board.
- Room in height: a part on taller headers above another part (the console's display. That is the PO's Q13 answer of
  2026-11-29, about 15:49 CET, which spark-main recorded. It is not in the tree).

On a board that is not plated, the two pads of one hole are two points until a leg or a wire joins them. That is a
different model, and the proposed MVP of two faces refuses it.

## 2. What spark holds today

- A placed part has a surface id, a hole and a turn, and no face. E `layout_edits.PartEdit = (part, pin, hole, turn)`
  (`scripts/spark/layout/layout_edits.py:30`). The scene's `parts[]` holds `id`, `step`, `turn`, `pins`
  (`scripts/spark/layout/surface_kind.py`, the `_PART` schema at `:84`).
- Two ledgers of one class, with two uses. The breadboard's `HoleLedger` holds a pin's hole and every hole under a
  body, claimed alike (`placement.claim_place`, `scripts/spark/layout/placement.py:69`, the check `_taken` at `:85`,
  `HoleLedger` at `scripts/spark/layout/surface.py:44`). The perfboard's ledger holds pin pads only: "A trail may run
  under a body, as the ledger holds pin pads only" (`scripts/spark/perfboard/perfboard_planner.py:138`, and `:123`).
  So on a perfboard a body claims no hole in the ledger. The planner finds the body a trail passes under afterwards:
  `Trail.under`, "the ids of the parts whose body one of its middle pads lies under"
  (`scripts/spark/perfboard/trail_router.py:25`), from `spacing.covered_px`. E (all read at 424ddd3e.)
- A footprint has four turns and no mirror. E `footprint.TURNS = (0, 90, 180, 270)`
  (`scripts/spark/layout/footprint.py:11`). A part on the back is a mirror image, so it needs the mirror.
- A join has a kind (`jumper`, `bare-wire`, `bridge`), its holes and its ends, and no face. E
  `scripts/spark/layout/joins.py:5` to `:15`. The face is implied by the kind today: P1359's legend says "Solder trail, on
  the back".
- `JoinRouter` is a Strategy, and a member "can take other holes, pick another kind, or give more or fewer joins". E
  `scripts/spark/layout/joins.py:26`. So a second router is a new member, not a new seam.
- When a key is added, the scene's schema keeps its number. E `surface_kind.SCHEMA` comment
  (`scripts/spark/layout/surface_kind.py:13`, `SCHEMA = 1` at `:14`). The layout record reader refuses an unknown key (design decision 22),
  so an older spark refuses a record with `face` and says to update.
- "face" is already a spark word twice: the sides of a perfboard in the picture ("face (of a perfboard)" in
  `docs/guide/words.md`), and a module's header on its front or back. E
  `OneRowHeaderPlacer.FRONT`, `.BACK` (`scripts/spark/breadboard/part_shape.py:249`). KiCad uses front and
  back too (`F.Cu`, `B.Cu`, a footprint flipped to the back). So `face: front | back` is one word for one thing, from
  perfboard to PCB.
- Several boards: P1367 [#1960](https://github.com/xmejkal/spark/issues/1960) answered most of it (delegated, the PO's
  to change). A surface id is apart from its kind (`perfboard-2`). One entry is one board that holds the whole
  circuit. When a project needs it, one circuit is split over two surfaces (P1373 #1967). Two controllers are two
  project folders (P318). E [the P1367 summary](../2026-11-28-p1367-more-boards/README.md).
- No record holds a 3D body, and 3 of 40 records hold a body height as a field. E
  [P1197 brief, C1](../2026-11-26-p1197-3d/brief.md). The viewer draws SVG and uses no WebGL. E `screens/src`
  (no `three`, no `WebGL`), `screens/app/viewer.html` is 17,458 bytes.

## 3. The proposed model

A placed part's address grows from (surface, hole, turn) to (surface, face, hole, turn, height band):

| Field | Today | Proposed | Default, so nothing changes |
| --- | --- | --- | --- |
| surface id | `breadboard`, later `perfboard`, `perfboard-2` | unchanged | the one surface |
| face | none | `front` or `back` | `front` for a part, and a join's face from its kind |
| hole, turn | exist | the turn reads the face: a back part is mirrored, so 8 shapes, not 4 | turn as today |
| height band | none | `z_min_mm`, `z_max_mm`, the names P1197 chose (its Q14): z is 0 at the face, up is positive, and a socket height is its own fact | flat on the face, the record's height or "not known" |

The ledger keeps two sorts of claim (proposed):

- A hole claim: a pin, or a soldered end of a join. On a plated board it holds the hole on both faces.
- A cover claim: a body, or a wire that lies over holes without touching them. It holds a cell on one face and in one
  height band. When two cover claims have the same face and their bands overlap, they meet.
- A hole claim and a cover claim on the same hole meet on both faces, because a pin's leg comes out on both. The one
  exception is a band that starts above what stands in the hole, such as the display on taller headers above the
  FireBeetle.

The baseline differs by kind. With one face and no heights, every cover claim is on the front and flat. On the
breadboard the ledger then refuses what `_taken` refuses today: a pin's hole or a hole under a body (`placement.py:85`),
and the goldens can stay byte for byte (H, to prove in the build). On the perfboard it does not: the ledger holds pin
pads only, and a trail may run under a body, so a cover claim there would refuse a trail that the planner lets
through today (`Trail.under` records it, and `PerfboardPlanner.plan` keeps it). Proposed: on the perfboard a body is a
cover claim that a trail does not meet while the trail is on the back and the body on the front, and `Trail.under`
is read as that claim (the trail's face is the back today, and a trail under a back body is the case that two faces
would refuse). The perfboard's goldens are the baseline to keep, and the claim that they stay byte for byte holds
only until a back part exists (H, to prove in the build).

Two words, two jobs, with the finding of P1551 ([P1551 #2209](../2026-12-03-p1551-goals-and-space/finding.md)). A
**height band** is a placed part's `z_min_mm` to `z_max_mm` above its face (this finding, P1197's names), and a
**cover claim** is the ledger's entry for a body or a lying wire in one face and one band. A **height zone** is a
`Space`'s ceiling over an area (P1551), and a `SurfaceLimits` cell with a ceiling is where it lands, derived on every
plan and never stored. The two meet in the one ledger seam that P1551 gives the placement and the router, the
`SurfaceLimitsMaker`: a cover claim whose `z_max_mm` is above a cell's ceiling is a refusal that says by how much
(P1372). So a band belongs to a part, a zone to a space, and neither word stands for the other. `words.md` has a row
for none of the three yet: to add with the first PR that writes one.

The scene's `holes[].taken_by` holds one object per hole (`surface_kind.py:83`). A hole under a front body and a back
body needs two. So `taken_by` keeps today's meaning (the hole claim, or the front body), and a new key
`holes[].covers` lists each cover claim with its part, face and band. A key added keeps schema 1. Giving `taken_by` a
second meaning instead raises the schema (`surface_kind.py:13`).

The connected-groups check needs no change on a plated board: a hole is one point. A board that is not plated says so
with `plated: false` on its record. Until a project needs it, the two-face router refuses that board with a code.

## 4. What changes where

| Part of spark | One face (today, MVP) | Two faces (later, by a setting) | Several boards (P1367) |
| --- | --- | --- | --- |
| board record | pitch, holes | `plated` (true for FIT0193, by DigiKey) | one record per surface |
| `Footprint` | 4 turns | a mirror for the back: `holes_of(turn, pin, face)` | unchanged |
| `HoleLedger` | one sort of claim | hole claims and cover claims (face, band) | one ledger per surface |
| `PartEdit`, layout record | `part pin hole turn` | `+ face`, a key the reader learns | a surface id, exists |
| `Join` | `kind holes ends` | `+ face`, which the kind no longer implies | per surface. Whether the connector between two surfaces is a part is open (P1367) |
| `JoinRouter` | the one-face member | a second member, chosen by the setting | per surface |
| placer | front only | the front first, then the back | splits with the fewest wires across (P1373) |
| scene, schema 1 | `parts[]`, `joins[]`, `holes[].taken_by` | `+ face`, `+ z_min_mm`, `z_max_mm`, `+ holes[].covers` | `surface.id`, exists |
| sheet | one solder side | the order changes: back parts are soldered from the front, so they go first, and a step says "turn the board over" | a section per surface |
| checks | same pins | heat note for plated joints (H), height clearance in the case | across surfaces, its keys qualified (P1367 D5) |
| PCB (later) | front copper | `face` maps to `F.Cu` and `B.Cu`, and a part to the back layer | one board per folder |

The settings (proposed names with hyphens, as P1352's design writes them, each on the settings layer of P1194 #1740):

- `perfboard-join-faces`: `back` (default, the MVP) or `both`. With `both`, the second router can put a jumper or a
  trail on the front.
- `perfboard-part-faces`: `front` (default) or `both`. With `both`, the placer can put a part on the back.
- `perfboard-board-mount` is designed (P1352 D8, design.md:385, written with hyphens there) and becomes the first
  source of a part's socket height, a fact apart from its body's band.

## 5. What we would miss: screens and steps

- The editors (LayoutEditor, the perfboard editor): a face switch for the view, a "move to the back" action on a part,
  and a back part drawn faintly from the front.
- The viewer: Turn over is built (P1385, P1524). `BoardFace` in `scripts/spark/perfboard/svg_perfboard.py:81` draws the
  back face turned over like a page, mirrored left to right, as `g[data-face]`. `docs/guide/words.md` has the rows
  "face (of a perfboard)", "face box" and "chosen face", and the App's faces control is `screens/src/faces.ts`. What a
  placed part's `face` adds is content for the back face: its parts and its pins, at full strength, where today only
  trails and jumpers are on the back.
- The refusal that says by how much (P1372 #1966) gains one offer: "route on both faces" or "parts on both faces", with
  the setting it turns on.
- The settings screen shows the two settings with their defaults.
- The sheet: a step that turns the board over, and the build order for back parts.
- Several boards: a surface picker on every screen that shows one surface (P1367, not drawn yet).

## 6. 3D only: what it would change

The idea: one 3D scene, and every view is a camera on it. The top view is an orthographic camera from above. Turn over
is the camera from below.

What gets better (H):

- One renderer for the top view, the back view, the 3D view (P1475 #2104), the PCB and the case. That is P1450's goal,
  one drawing code, taken one step further.
- Faces, stacked parts and heights are natural in 3D. In 2D each needs its own drawing rule (faint back parts, a part
  above a part).
- A part's true-scale top picture (P1450, P1469) becomes the top texture of its box. Seen from above, the textured box
  is the same picture as today, so the pictures stay. P1197's C17 already proposes "a box with the photo as its top
  face".

What gets worse or costs (E where cited, else H):

- No record holds a body height as a field except 3 of 40 (P1197 C1). A 3D-only view needs a height for every part.
  Spark does not guess one: it refuses and asks for an unknown z fact (D13, `docs/guide/3d-and-space.md`), and the
  fit answer says "height not checked" and names each part (the P1551 finding).
- Labels: SVG text is crisp, selectable and readable by a screen reader. Text in WebGL is a texture or an overlay.
- Tests: the breadboard's golden files compare bytes (9 of 9). A WebGL picture needs screenshot comparison with a
  tolerance, and headless WebGL needs a software renderer.
- Size: the viewer App is 17,458 bytes today. three.js adds several hundred KB (H, not measured), in every MCP App load.
- The paper sheet and the Wokwi diagram stay 2D whatever the screen draws.
- Claude reads the scene JSON, not the picture, so 3D changes nothing for Claude as long as the scene stays the
  contract.
- Editing on a top view works the same in 3D: a pointer ray meets the board's plane. So the drag does not get worse.

What I think: 3D-only is better for the later steps (two faces, stacking, the PCB, the case), and no better for the MVP
(one face on a breadboard). The step that serves both is to make the scene 3D-ready now: mm positions, `face` and a
height band in `show-layout`'s JSON. Then the SVG top and back views stay as they are. A three.js view is a second
renderer over the same scene, chosen by a setting. The guide already has the place for it: `export-forms` can hold `viewer`, off by default, in the
person's layer, and the viewer's 3D tool is three.js (decision 13, both in `docs/guide/3d-and-space.md`). If the 3D renderer proves itself
(P1475, P1197's T1 and T2), the top view can move to it later, judged on labels, tests and size. Nothing written now
is redone.

## 7. What to build now, and what to leave

Proposed, smallest first:

1. Nothing in code before a project needs two faces, except the words: a words.md row for `height band` and `cover
   claim` (`face` has its rows already), and this finding linked from P1367 and P1352.
2. The layout record is built (P1237 L3, P1352's PR 11), and its reader refuses an unknown key. The perfboard refuses
   every part edit today (`scripts/spark/perfboard/perfboard_kind.py:121`). The first PR that writes a perfboard entry
   is P1527 [#2172](https://github.com/xmejkal/spark/issues/2172) slice 1 (PR [#2229](https://github.com/xmejkal/spark/pull/2229),
   open on 2026-12-03). The optional `face`, default `front`, goes there or in the next PR after it. A later record
   with `face` is then no schema change.
3. P1352's PR 19, "The perfboard's two faces, with each hole's point in the scene", is the stage where `face`, the
   band and `holes[].covers` enter the scene. The scene still gives `at` in px today (`docs/guide/agents/layout.md:25`).
4. Later, on a project that does not fit (P1372's offer): the cover claims in the ledger, the mirror in `Footprint`,
   the second `JoinRouter` member and the two settings. Card to file.
5. Later: the three.js renderer as a second Strategy (P1475, exists).

Follow-up cards, each to file (spark-main files them after the merge, with the label `3d-and-space`):

- To file: the optional `face` in the layout record's reader, with P1527's first PR or after it (step 2).
- To file: words.md rows for `height band` and `cover claim` (step 1).
- To file: the scene's `face`, band and `holes[].covers`, in P1352's PR 19 stage (step 3).
- To file: the cover claims, the mirror, the second router member and the two settings (step 4).

Cost of leaving the seam out (H): later, the layout record and the scene need a new key on three Operations. Also,
the ledger's one sort of claim must then be split while P1352's placer depends on it.

## 8. Open questions

- Are the PO's blue 3 x 7 and 5 x 7 cm boards plated through? A look at a hole wall answers it.
- Does the PO want the back for parts (`part_faces`) more than for wires (`join_faces`)? The geometry in section 1 says
  parts gain more room.
- Is the display above the FireBeetle (Q13) a part with a height band on the same surface, or a second surface joined
  by headers? Proposed: a part with a band, because its pins go into the same holes.
- 3D: which parts get a z fact first, and by which route (a record's field, a drawing's sizes, or the person's reply
  to `needs_reply`)? A default height is not an option: D13 refuses and asks.

## Sources

- [Elektor Labs: designing on perfboard as on a double-sided PCB](https://www.elektormagazine.com/labs/designing-on-perfboard-as-on-double-sided-pcb), read 2026-12-01.
- [Wikipedia: Perfboard](https://en.wikipedia.org/wiki/Perfboard), read 2026-12-01.
- [Hackaday: evaluating the unusual and innovative perf protoboard](https://hackaday.com/2016/06/16/evaluating-the-unusual-and-innovative-perf-protoboard), 2016-06-16.
- [Ask Hackaday: the latest advances in perfboard](https://hackaday.com/2015/04/05/ask-hackaday-the-latest-advances-in-perfboard), 2015-04-05.
- [VeroRoute on SourceForge](https://sourceforge.net/projects/veroroute/), read 2026-12-01.
- [Fritzing blog: double-sided boards](https://blog.fritzing.org/2010/07/06/double-sided-boards), 2010-07-06.
- [DigiKey: DFRobot FIT0193](https://www.digikey.co.uk/en/products/detail/dfrobot/FIT0193/6588427), read 2026-12-01.
- The search results above were read as search summaries, not as whole pages. No printed version or sha256 is kept,
  because no fact here enters a record.
