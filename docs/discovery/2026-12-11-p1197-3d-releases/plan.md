# P1197: how 3D enters spark's releases

The release plan of the 3D epic [P1197](https://github.com/xmejkal/spark/issues/1745), 2026-12-11. The architect agent
wrote it. The cover release comes from the PO's later words of the same night. The research is in
[the 3D spike's finding](../2026-12-11-p1873-3d-parts/finding.md).

> **TL;DR** Four steps of 3D and then the cover. The first step, "The board turns", is six cards. It touches only
> the scene and `screens/` and adds no Operation. The XIAO body spike runs now, by the PO's order. A refuter on Opus
> read this plan, and its points are fixed.

## The PO's words, 2026-12-11

> "lets really do it , let's add the 3d, prepare the cards, we can go on in this epic, separate into a few releases,
> but the basic things and the code and fitting the architecture and ours, testing how it all works, making the views"

> "And also making a cover for a spark project would be great [...] Don't go crazy yet, we need to make the releases
> we have and make spark actually useful for embedded and electronics diy, then having it propose and show the cover
> would be great, but thats the vision. You can already design and prototype parts of that"

## Releases

| Release | Done when | Place |
|---|---|---|
| 3D-1 The board turns | In the web page, his LED project has a "3D" switch. The breadboard turns with the parts and wires. The perfboard flips to its solder side. An unknown height shows flat and says so | the first two cards now, the rest after v0.11 and before v0.12 |
| 3D-2 A file a CAD tool opens | `export-board` writes a STEP with each part by name, and a GLB that the page shows | after v0.12 |
| 3D-3 A case that fits | `make-case` gives a file to print, and the print fits his board | after 3D-2 |
| 3D-4 Models shared, then PCBs | an empty folder rebuilds three shared entries | later |
| 3D-5 The cover | spark proposes a shaped shell around the case, such as a duck, and shows it | the vision. Design and prototypes run early (P1890 #2707), no release before the releases in flight |

The Mac runs one lane, so releases come one after another. Work on 3D now delays v0.11 by the time that it takes.
3D-1 before v0.11 delays the lit LED, which is the MVP bar. 3D-1 before v0.12 delays the layer rules by six cards. The
other choice is the XIAO spike and the first two cards now, and all else after v0.13.

## 3D-1, in priority order

| # | Card | Done when | Size | Needs |
|---|---|---|---|---|
| 1 | P1887 #2701, spike: the scene turns inside Claude Desktop | as carded, with a size limit for the bundle. One bundle serves the web page and the App, so this comes first | S | none |
| 2 | P1889 #2703, a thin slice: the breadboard turns in the web page | first a proposed canvas design shown to the PO. Then a "3D" switch, a three.js renderer from today's scene, true LED, button and resistor shapes, a "sizes assumed" caption | M | 1 |
| 3 | P1891 #2708: the scene gets height, thickness, outline and wire routes | optional scene keys, the viewer holds no size constant, a missing fact is `null` | M | 2 |
| 4 | P1892 #2709: one breadboard record for the sheet and the 3D view | both match the measured board | M | the PO's calipers, and not during the v0.11 walk |
| 5 | P1893 #2710: true shapes for basic parts | no cube in the PO's project | M | 3 and the calipers. It narrows the closed P1427 #2044 |
| 6 | P1894 #2711: true wires and solder | wires follow the sheet's routes, the perfboard shows trails and joints | M | 3 |

Card 2 is the first npm package of `screens/`. It adds `package.json` with a pinned three, fills `packages` in
`build_app.ts`, minifies the build and keeps the MIT notice in the bundle. The scene is in pixels and holds no wire
routes, so card 2 names its size constants as temporary, and card 3 removes them.

## Later steps

- 3D-2: P1881 #2695, the XIAO body in spark's export, runs now. Then reopen P1183 #1727 (`export-board`) and P1185
  #1729 (the box body). Spikes #2696 to #2700. The spike
  #2695 found that tscircuit's STEP drops solids of a maker's body, so `export-board` has to solve that.
- 3D-3: reopen #1806 and #1807 (`make-case`), the print test #1804, epic P1333 #1911.
- 3D-4: P1888 #2702, then the shared store, then the PCB in 3D (P203 #163).
- 3D-5: P1890 #2707.

## Architecture

```
records (heights, board sizes) -> JsonScene -> show-layout (exists) -> scene JSON
   scene -> viewer.ts (SVG, today) | viewer_3d.ts (three.js, new)        [3D-1]
   records -> PartBodyMaker -> PartBody -> export-board, make-case        [3D-2, 3D-3]
```

| Piece | Where | Rule |
|---|---|---|
| Numbers | Python: `JsonScene`, `BreadboardJsonScene`, `SCENE_SCHEMA` | each position, height and route is computed once |
| Look | `screens/src/viewer_3d.ts` and one file of part shapes | meshes, materials, camera, and no number that a check or a case reads |
| Facts | records: the two height facts, a breadboard record, the perfboard's thickness | a key enters with the card that reads it, and an unknown is asked |
| Bodies | the `PartBodyMaker` chain | not built in 3D-1 |

The swappable parts are the renderer (`mount` and `show`), `SurfaceKind`, `JumperRouter` and `JoinRouter`, which exist,
and later `PartBodyMaker` and `CaseMaker`.

Against v0.12: 3D-1 adds no Operation, no error class and nothing in `servers/mcp`. `export-board` and `make-case`
come after the error tree (P1864 #2672). build123d needs Python 3.11 and the core runs on 3.9, so it runs as a tool
and is never imported.

Tests: Python unit tests for the new keys with unknown as `null`, and their mutation rows. The golden scenes are made
again. A TypeScript test checks the function from scene to shapes without a graphics card. Each viewer pull request
gets a browser look at the PO's real project.

## Risks

- The facts are the long part. The XIAO record has no thickness.
- Card 4 changes the breadboard sheet, and v0.11 walks from that sheet.
- three.js adds about 0.95 MB to a viewer of 0.26 MB as the build works today, and 0.57 MB minified. The App's limit
  is unknown until card 1.
- "As realistic as possible" has no end. Each card is judged once against a photo of his board.

## Questions for the PO

1. Do cards 3 to 6 come between v0.11 and v0.12, or after v0.13? Recommended: between.
2. Do you give ten minutes with calipers before cards 4 and 5? Recommended: yes.
3. Which license for shared model data? It can wait for 3D-4. Recommended: CC-BY 4.0.
