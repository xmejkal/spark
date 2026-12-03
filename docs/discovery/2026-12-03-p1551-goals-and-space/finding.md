# P1551 #2209 finding: how a layout goal and a space enter spark's core

Written by Fable (the architect agent) on 2026-12-03, code read at c6285b84. spark-main checked six claims. The perfboard refuses every part edit (scripts/spark/perfboard/perfboard_kind.py:121-124). The others: PlaceRules (scripts/spark/layout/placement.py:19-22), PartEdit (scripts/spark/layout/layout_edits.py:24-30), no `z_max_mm` in scripts or data, the bin project's "fit inside the original Sisuo SS-01 cavity", and no requirements.json in it. The cut experiment was Fable's run in a scratch folder and was not repeated.

## In short

A space is a hard limit. It enters as what the board is: one Value `SurfaceLimits` (proposed), in cells, that the surface kind applies before it plans. The placement reads it through the place check and the hole ledger, and the router reads it through the same ledger and pads. A layout goal is a soft wish and stays the one decided setting `layout-placement` (`--goal`). A use such as a handheld is no algorithm: it splits into a space, fixed spots and one goal member. A fixed spot and a drag and drop are the same thing, a part edit in the layout record, which the perfboard refuses today. The MVP is four steps on the perfboard. It keeps part edits. It reports the cut it needs and finds the smallest by planning again on smaller grids. It reads a `Space` from caliper numbers. It answers "fits, or short by N holes on this axis".

## The model

- `Space` (proposed): outline (a box first, in mm), height_mm, keep-outs (each with `through`: no trail either), height zones (each with a ceiling), spots (centre and opening diameter), datum (a named corner and the up face). Each fact has its origin: "measured by the person, date" or "slice of mesh sha256 at height z". It lives in the project, `.spark/space.json` (proposed), schema 1.
- The layout goal: one member of `layout-placement` (`first-fit`, `spread`, `smallest`). Decided in P1199 (D7).
- A fixed spot: the spot is a fact of the Space, and the part's binding to it is a `PartEdit` in the layout record. One mechanism for a held sensor, a person's drag and Claude's move.
- `SurfaceLimits` (proposed): allowed cells, blocked cells with names, a ceiling per cell, each spot's hole and offset. Derived on every plan, never stored.
- `FitResult` (proposed, the design's `Fit`): at_least, needed cut, allowed cut, short_by per axis in holes and mm, height.

Fable rejects the word "envelope" for the space's boundary, because the core's JSON envelope owns it. Say "outline" and "height_mm".

## The seams

- `SpaceReader` (proposed): `CalipersSpaceReader` first. Then `MeshSpaceReader` (P1557), an outline from a drawing (P963), a case from `BoardMechanics`. A missing number gives `needs_reply`.
- `SurfaceLimitsMaker` (proposed): the one seam that both the placement and the router read. An axis-aligned box first, the lattice shifted so that a spot lies on a hole. Setting `space-clearance-mm` with no default until the PO names one.
- `PartPlacement`: `FirstFitPartPlacement` lifted from the perfboard planner's inline loop, under `EditKeepingPartPlacement` moved to the layout library. Then `spread`, `smallest`, annealing or CP-SAT as optional tools.
- `JoinRouter` and `TrailSearch`: unchanged. The limits reach them as closed pads.
- `CutFinder` (proposed): `StaircaseCutFinder` plans again on smaller cuts by bisection. Its budget counts plans, never seconds.
- The chooser: no class. The person or Claude runs `plan-layout --dry-run --goal G` with several members and keeps one. Later an iterative Service over the same call.

Names: `add-space` follows `add-surface` (not `read-space`, because the Operation writes). "layout goal" is always two words, because `SearchRules.is_goal` means a search's end state. "height zone" is always two words. words.md needs rows for space, spot and layout goal.

## The smallest space

Spark gives three numbers and says which is which. `at_least` is arithmetic and proves only "cannot fit". `found` is the smallest cut on which spark's own planner places and joins everything, an upper bound. If a walk shows that the gap matters, `exact` (CP-SAT) comes later. Fable's run on c6285b84, button-light on the FIT0193 (36 x 26 pads): the whole board plans in 0.48 s with trail length 83 and no jumper. The smallest cut with no jumper is 15 x 21 holes (38.1 x 53.3 mm), trail length 61. The smallest of all is 31 x 10 with one jumper. at_least is 233 cells, and the found cut is 1.35 times that. The search took 95 plans and 13.9 s. A smaller board gave shorter trails, so a cut is the cheapest placement goal spark has. First fit is not steady (13 rows gave no jumper, 14 rows gave one), which is the case for an iterative chooser later.

"Does not fit" (P1372) compares the allowed cut with the nearest found cut per axis, for example: "the parts need 15 x 21 holes and the space allows 14 x 30: 1 column (2.54 mm) short across". Height is checked only where records hold heights. Otherwise it says "height not checked" and names each part, which is not a pass.

## The MVP, as cards in order

1. The perfboard keeps no part edit, so no part is held at a hole → the planner places through `PartPlacement`. `EditKeepingPartPlacement` moves to the layout library. Size M. A first slice of P1527 #2172.
2. A plan says nothing of the size it needs → `FitResult` in show-layout, and `CutFinder` with `plan-layout --dry-run`. Size M. With P1527: its cut and fit answer.
3. No record holds a space → the `Space` record, `add-space` with `CalipersSpaceReader`, and `SurfaceLimits` read in the perfboard kind. Size M. Waits for the MVP walk.
4. The layout goal has one member → `--goal` with `spread` and `smallest`. P1527 and P1389 hold this already, no new card.
5. The bin retrofit walk: the PO measures, spark plans a board for the lid cavity. Size S. Waits for the MVP walk and card 3.

What spark asks at the walk, never invents: the cavity's inner width, depth and height where the board goes, and whether the height is the same everywhere. Each thing that stands in the cavity, with its box and height. The centres of the two sensor holes from one named corner, and their diameter. Which face is the opening and which way is up. The height of each reused part. Sockets or soldered (P1547). The bin project has no requirements.json yet, so spark cannot plan it until it has one.

## Ruled out

A table of gadget types in spark (design knowledge belongs to the conversation). A second constraint path beside the place check. A true 3D overlap as the first fit. An area formula as the verdict. CP-SAT or annealing now (four parts plan in half a second, and a seed breaks "same input, same bytes"). The goal or the Space inside the layout record. A model call inside an Operation. A centre of mass (no record holds mass). A second setting for the search method before a second member exists.

## Open questions for the PO

1. Is the bin's sensor soldered on the board, or on wires? The project says the rangefinder and speaker live on ribbons. Fable recommends that the MVP builds the on-board case, with the on-wires case as a keep-out he types.
2. Does a Space live in the project or in the store? Fable recommends the project, `.spark/space.json`.
3. Do cards 1 and 2 go into P1527 as its first slices, before the MVP walk ends? Fable recommends yes: they need no Space and no 3D.

## Not checked

No web source (the packing and CP-SAT claims are beliefs). One fixture only, with no second circuit, no spread placement and no keep-out. No repo test was run. Non-box outlines, mesh slices, a second face, height facts, sockets and board thickness. Whether `Footprint` gives a shortfall per axis for a turned part. The bin's real sizes.
