# 3D and space

The one living map of how spark handles 3D shapes and space ([P1562](https://github.com/xmejkal/spark/issues/2222)).
A name marked "proposed" is in no code yet. A claim marked "(belief)" rests on no read source.

## In short

- **Today, almost nothing is built.** No record holds a 3D body. No Operation exports a board in 3D or reads a space.
  The Case step is in `UNBUILT_STEPS` (`scripts/spark/flow/flow_codes.py`). What exists: outlines and holes in records,
  the layout record with its scene, files kept by sha256, and two Strategy families (`ShapeSource`, `PartPictureMaker`).
- **The direction has two halves.** Inside out (P1197 #1745): a body for every record, the board in 3D, an export that
  Fusion 360 and free tools open, and a simple printed case. Outside in (P1556 #2215): a space comes first, such as an
  outline, a box, or a cavity from a scan or a mesh. Some parts are held at fixed spots. Spark plans a board that fits.
- **The one rule: facts in, shapes out, every tool behind a seam.** Every shape is derived from facts in records, each
  with its origin. A missing number is asked through `needs_reply` and never guessed. Each tool, algorithm and number
  sits behind a seam that a setting picks, with a default and a layer (P1194 #1740). The build needs no 3D tool.
- **build123d is the first shape tool**, read from the PO's words on 2026-12-03 (P1562). Spark's code uses the library for
  shapes that a board engine does not give. Claude uses build123d-mcp as its CAD hand. Fusion 360 is never the default.

## The whole

```mermaid
flowchart LR
  subgraph SRC["Sources of shape and space"]
    F["record facts: outline, holes, body_mm, z facts"]
    D["a kept drawing or picture"]
    V["a library or vendor model, fetched at use"]
    C["calipers: an outline or a box"]
    M["a mesh: a scan, a CAD file, simple shapes"]
  end
  subgraph REC["Values, each fact with its origin"]
    PB["PartBody (proposed)"]
    LAY["layout record and scene (exists)"]
    BM["BoardMechanics (proposed)"]
    SP["Space (proposed)"]
  end
  D -- "the conversation reads sizes into facts" --> F
  F & V --> BMK{{"PartBodyMaker chain (FamilyBodyMaker in the core, P2037)"}} --> PB
  C & M --> SR{{"SpaceReader"}} --> SP
  PB --> ENG{{"BoardEngine"}}
  ENG --> TS["tscircuit (default)"]
  ENG -.-> KI["KiCad (optional)"]
  PB & LAY --> BM
  TS & KI & BM --> EXP{{"export-board"}}
  EXP --> STEP["STEP assembly"] & GLB["GLB"]
  BM --> CM{{"CaseMaker"}} --> CASE["the case: STEP, one STL per printed part, for the person's slicer"]
  BM & SP --> FIT{{"fit check and placement"}} --> ANS["it fits, or by how much it does not"]
  B3["build123d"] -.-> BMK & EXP & CM & FIT
  GLB & LAY & SP --> VW["the viewer (three.js)"]
  STEP & CASE & SP --> CAD{{"cad-tool role: Claude's CAD hand"}}
  CAD --> BMCP["build123d-mcp (default)"]
  CAD -.-> FU["Fusion 360 MCP"] & FC["FreeCAD MCP"]
```

## The jobs

Every seam and setting name here is proposed, from a discovery or a pre-analysis. In code today: `ShapeSource`,
`PartPictureMaker`, `PartBodyMaker` with `FamilyBodyMaker` (P2037), the role `board-engine` and the tools-list kind `mcp`. Notes follow the table.

| Job | Seam and Operation | Default tool (license, weight) | Other members | Setting · default · layer | Cards |
|---|---|---|---|---|---|
| 1. A part's 3D body | Strategy `PartBodyMaker` in a chain, Value `PartBody`. In the core since P2037, below. `StoredBodyMaker` (a kept glTF of the part's record) is built (PR 2b-1), and the `--web` page shows it (PR 2b-2) | `BoxBodyMaker`: boxes and a pin row from `body_mm` and the z facts, plain data, no tool | a source of `StoredBodyMaker` that is later: (a kept STEP, or one that kicad-cli makes from a maker's KiCad project, run 2026-12-11), `Build123dBodyMaker` (an outline with holes and feature boxes), later `PhotoBodyMaker` | `body-makers` · `stored` then `family` now, later `box` · spark's, yours, this project | P1185, P1405, P963, P210, P371, P446, P1406 |
| 2. The board in 3D | the board writer behind `BoardEngine` (P1184 #1728), in `build-board` | tscircuit (MIT, in the store's toolchain). It takes a `PartBody` as a JSCAD plan | KiCad through kicad-cli (GPL-3.0, a separate program, optional). The perfboard has no engine: its scene and the bodies | `board-engine` · `tscircuit` · the tools list's three layers | P1185, P1475, PR #2129, P203 |
| 3. The export | Operation `export-board` | tscircuit's STEP and GLB. For a CAD tool: a STEP assembly with one named product per part, written with build123d (its labels become the product names, run 2026-12-11. Apache-2.0, about 1.0 GB on disk, 0.47 s for a small model, Python 3.11 or newer) | kicad-cli's STEP assembly, a writer of spark's own for boxes only | `board-exporter` · `tscircuit`. `export-forms` · `step` · yours, this project | P1183, P1247, P277, P203 |
| 4. The case | Operation `make-case` behind Strategy `CaseMaker`, from Value `BoardMechanics` (`show-board-mechanics`) | tscircuit's case solver, called direct (create-fdm-enclosure 0.0.4, MIT, installed). Without `boardRef` it writes no case and still exits 0 | `Build123dCaseMaker`, TurboCase or YAPP_Box (MIT, each needs OpenSCAD), Claude with the CAD hand | `case-maker` · `tscircuit`. `case-wall-mm` 2, `case-clearance-mm` 1, `case-headroom-mm` 1, `case-fit-mm` 0.3 | P1250, P1249, P1333, P1247, P1547 |
| 5. The space and the fit | Value `Space` (an `outline` and `height_mm`, never "envelope", which the core's JSON envelope owns), Operation `add-space` (not `read-space`, because it writes), Strategy `SpaceReader`, Value `SurfaceLimits` and Strategy `SurfaceLimitsMaker` (both proposed), Check `BodyFitCheck` in `check-design` | calipers: numbers that the person gives. The first fit check is 2.5D arithmetic in the core, with no tool | `MeshSpaceReader` (trimesh MIT, shapely BSD, numpy, an optional tool), an outline from a kept drawing, build123d for a true 3D overlap | the reader follows the file kind. `scan-export-folder` · none · yours | P1556, P1551, P1557, P1199, P1389, P1527, P1372, P1367 |
| 6. The viewer | spark's own viewer in `screens/`, a second renderer over the scene of `show-layout` | three.js (MIT) | none: tscircuit's viewers were not taken. Later it shows the space with the boards inside (the PO on P1557) | `export-forms` can hold `viewer` · off · yours, this project | P1408, P1475, PR #2129. P1889: the board turns (2D / 3D switch), and the LED, the resistor and the button stand as shapes from `parts[].family`, at its cited sizes (P1893). P1953: hover and pick in 3D with the 2D words and buttons. P1891, P1892: below. |
| 7. Claude's CAD hand | the role `cad-tool`: a tools-list entry of kind `mcp`. No spark code runs it | build123d-mcp (Apache-2.0, `uv tool run --python 3.12 build123d-mcp@0.3.91`, which needs a build123d below 0.14) | Fusion 360's local MCP server (the PO's tool, run on his Personal license on 2026-11-27). FreeCAD MCP (MIT, with FreeCAD open, a 650 MB download) | `cad-tool` · `build123d-mcp` · the person's layer switches it | P1562, P1333, P203 |

- Job 1: the PO's order of sources (2026-12-03) is a library or vendor model fetched at use time, then a body made
  from facts, then a question. The conversation reads a drawing's sizes into the record (P963, P1405). A photo gives
  no height, so the height is asked.
- Job 1 in code (P2037): `breadboard/part_bodies.py` holds the chain of `StoredBodyMaker` (a kept model of the part's record: its facts and seat, PR 2b-1) and `FamilyBodyMaker`, the body of a
  part's family from its verified sizes. The scene writes its answer as `parts[].body` and the flat parts' words as
  `body_notes`; a screen that does not show a stored body lies it flat and `flat_note` names it. The `--web` page loads the model late (PR 2b-2, `show-model-base64`): the part lies flat in the plate until it arrives, and stays flat, named in `flat_note`, if it does not (Claude Desktop's host has no such tool and refuses the call). `box` comes in P2037's PR 6. v0.12 has no setting.
- A project that adds a `models` block to its board record builds again (`check_spine.py requirements.json --keep .`) before `show-layout` reads it: the record's fingerprint is part of the build, and the refusal says so.
- A kept model in code (P2037 PR 2a): `sourcing/kept_model.py` checks a board's `models.rough` (a binary glTF in the store, its seat against
  the record's outline) and `parts.py --show-model` prints its facts and, with `--write-model FILE`, writes the file. The scene does not use it yet.
- Job 6 in code (P2037): the viewer draws what `parts[].body` names, and its caption places `body_notes`. It draws at a
  pixel ratio of 2 at most, and of 1 while a drag turns the board.
- Job 2: a missing z fact never fails `build-board`. The part has no body, and the export names it (D13).
- Job 3: Fusion names an item by its STEP product, not by a solid or an instance (T1). So the export for a CAD tool is
  an assembly. build123d needs Python 3.11 or newer, so it runs in its own Python through `uv`.
- Job 4: spark sets the headroom from the tallest z fact. No case code is written before the test print fits (D8).
- Job 5: a `Space` holds an outline and height_mm, keep-outs, height zones and fixed spots, each with its origin: "measured by the
  person" or "slice of mesh <sha256> at height z". 2.5D comes first. A mesh is kept by sha256 and never committed.
- Job 6: with `surface.thickness_mm` `null` the board and the wires lie flat (P1891). Since P1892 Wokwi's half
  board stands for the record pololu-4000, and the 3D board has its outline, its 8.3 mm thickness, and since P2037 PR 7a-2 its channel and holes. The
  63-column board has no record and lies flat.
- Job 7: the CAD hand models, measures and checks a fit. Its numbers come from spark's Operations, never from a prompt.
  What it makes returns through one keep path with the tool as its source. A check that runs twice becomes an
  Operation. build123d-mcp runs model code with `exec()` under an import allowlist: your own files only.

Licenses: spark is all rights reserved ([LICENSE](../../LICENSE)). A GPL or AGPL tool (KiCad, OpenSCAD, PrusaSlicer, MeshLab) runs
only as a separate program that the person installed. No vendor file and no model file enters the repository.

## Decided

| What | Who and when | Where |
|---|---|---|
| The 3D epic comes after the MVP. Its order: tests T1 and T2, then a box body per module with a plain STEP export (before the catalogue editor), then the case. The epic writes only the height facts, P735 #1010 the rest | the PO, 2026-11-26 (D1, D5, D10, D11) | the P1197 brief |
| Both case paths. If the test print fits, spark builds its own `make-case` | the PO, 2026-11-26 (D8) | the P1197 brief |
| His Fusion license is Personal. His modules sit in sockets. He prints on a Prusa MK3S or MK3S+ | the PO, 2026-11-26 (D2, D7, D15) | the P1197 brief |
| Refuse and ask for an unknown z fact. One neutral body Value. `z_max_mm` and `z_min_mm`. Body files in the store's `sources/<sha256>/`. The tscircuit solver first. One STL per printed part. P1185 before P1184 | a delegated council, 2026-11-26 (D13), the PO's to change | the P1197 brief |
| Spark's own thin viewers, with three.js for 3D | the PO, 2026-11-29 (decision 13) | P1408 #2020 |
| T1: the files open on his license at exact sizes, and the names fail. A throwaway STEP assembly showed each part by name | a test, 2026-11-27 | P1247 #1804 |
| The frame of P1556 is right. The spike P1551 runs now, on the bin retrofit first, with calipers first and a scan later. Fable writes its ideas | the PO, 2026-12-03 (D1, D2, D3) | P1551 #2209 |
| A scan enters as a mesh file that he exports. Scans are tried on his Mac first | the PO, 2026-12-03 (D4 and his comment) | P1557 #2216 |
| No new epic: the label `3d-and-space` and this page connect the cards | spark-main, delegated, 2026-12-03 | P1562 #2222 |
| P1527 starts with the finding's cards 1 (the perfboard keeps a part edit) and 2 (`FitResult` and the smallest cut) | the PO, 2026-12-03 (D5 on P1527 #2172) | P1527 #2172 |
| build123d-mcp is the default CAD hand. Fusion 360 is one strategy and never the default, because it is free for him only as one hobbyist | the PO, 2026-12-03, through spark-main | P1562 #2222 |

## Open questions

- How do a goal and a `Space` enter the placement and the router, and do the names hold? The finding of P1551 #2209 answers on paper. P1527 #2172 builds its first two cards.
- Does a case sized from record facts fit on the first print (T2)? P1247 #1804.
- Does build123d write the STEP assembly that Fusion names by part, and does it run well on an 8 GB Mac? P1183 #1727.
- Which member makes a case that follows a `Space`, and which tool slices and prints? P1333 #1911.
- Where does research get a model, under which terms, and is a body from a drawing's sizes good enough? P1405 #2017.
- Do files of tens of MB fit the kept-file store, and how does a record point at one? P1406 #2018.
- What does spark ask of a mesh (its size, its formats, its datum), and how does the viewer show it? P1557 #2216.
- Which releases hold the outside-in slices? The PO decides the map on P1556 #2215.

## The order

The releases of 3D are in [the release plan of 2026-12-11](../discovery/2026-12-11-p1197-3d-releases/plan.md). Where it
differs from the steps below, it holds.

0. **Now, before the MVP walk ends:** this page, and the spike P1551 on the next free slot of the spark lane.
1. **With the viewers release (P1438 #2060):** the perfboard's goal, cut and fit answer, the mount choice, the
   perfboard that turns in 3D. These need no CAD tool.
2. **After the walk, the first 3D slice (D5):** T2, the z words (P1248 #1805), the box body, then `export-board`.
3. **The case:** `BoardMechanics`. If T2 passed, then `make-case`. Then the case and print discovery.
4. **Real bodies (proposed order from here):** the sources, the kept body file, an outline from a drawing.
5. **The layout core (P1199):** the smallest-board goal, the fit answer, a second surface.
6. **The space and the fit (P1556):** a `Space` from calipers, the 2.5D fit, then the mesh reader.
7. **Later:** the design in Fusion 360 as an electronics design, and a gadget taken off the breadboard.

| Card | What it is | Stage | Step |
|---|---|---|---|
| [P203](https://github.com/xmejkal/spark/issues/163) | epic: the design opens in Fusion 360 with its 3D model | Idea | 7 |
| [P210](https://github.com/xmejkal/spark/issues/180) | a simple 3D model per part from pictures and dimensions | Idea | 4 |
| [P277](https://github.com/xmejkal/spark/issues/313) | step 9: the export for Fusion 360 | Idea | 7 |
| [P371](https://github.com/xmejkal/spark/issues/473) | a 3D model of a registered part | Idea | 4 |
| [P446](https://github.com/xmejkal/spark/issues/597) | epic: a board's physical shape in a format other tools read | Idea | 4 |
| [P963](https://github.com/xmejkal/spark/issues/1381) | an outline and holes that cite a kept drawing | Idea | 4 |
| [P1074](https://github.com/xmejkal/spark/issues/1575) | spike: a gadget off the breadboard, toward a PCB and an enclosure | Idea | 7 |
| [P1183](https://github.com/xmejkal/spark/issues/1727) | the Operation `export-board`, with STEP and GLB | Idea | 2 |
| [P1184](https://github.com/xmejkal/spark/issues/1728) | the Strategy base `BoardEngine` behind the role `board-engine` | Idea | 2 |
| [P1185](https://github.com/xmejkal/spark/issues/1729) | a module's body box with a height fact | Idea | 2 |
| [P1197](https://github.com/xmejkal/spark/issues/1745) | epic: 3D shapes, the export and the case | Design | 2 to 4 |
| [P1199](https://github.com/xmejkal/spark/issues/1747) | epic: one layout core in mm, with goals | Design | 5 |
| [P1247](https://github.com/xmejkal/spark/issues/1804) | spike: T1 in Fusion (ran) and T2, a printed case (open) | Idea | 2 |
| [P1248](https://github.com/xmejkal/spark/issues/1805) | one meaning each for height and thickness, the z facts under one set of keys | Idea | 2 |
| [P1249](https://github.com/xmejkal/spark/issues/1806) | `BoardMechanics` and `show-board-mechanics` | Idea | 3 |
| [P1250](https://github.com/xmejkal/spark/issues/1807) | `make-case` behind `CaseMaker` | Idea | 3 |
| [P1333](https://github.com/xmejkal/spark/issues/1911) | epic: a discovery of case generators, a page step and a print step | Idea | 3 |
| [P1367](https://github.com/xmejkal/spark/issues/1960) | discovery: a second surface and two controller boards | Idea | 5 |
| [P1372](https://github.com/xmejkal/spark/issues/1966) | parts that do not fit: by how much and on which axis | Idea | 5 |
| [P1389](https://github.com/xmejkal/spark/issues/1993) | the smallest-board goal and a second routing pass | Idea | 5 |
| [P1405](https://github.com/xmejkal/spark/issues/2017) | where research gets a 3D shape, and a shape from a drawing's sizes | Idea | 4 |
| [P1406](https://github.com/xmejkal/spark/issues/2018) | typed pointers to pictures and 3D files, and a size test | Idea | 4 |
| [P1408](https://github.com/xmejkal/spark/issues/2020) | which viewers: spark's own, with three.js | Done | done |
| [P1427](https://github.com/xmejkal/spark/issues/2044) | a part's height, header height and pin height as record facts | Idea | 2 |
| [P1475](https://github.com/xmejkal/spark/issues/2104) | the perfboard turns in 3D in the viewer | Closed | 1 |
| [P1497](https://github.com/xmejkal/spark/issues/2128) | spike: trails and parts on both faces, several boards, and 3D ([its finding](../discovery/2026-12-01-faces-boards-3d/finding.md)) | Idea | 1 |
| [P1527](https://github.com/xmejkal/spark/issues/2172) | the perfboard plan's goal, cut and fit answer | Idea | 1 |
| [P1547](https://github.com/xmejkal/spark/issues/2204) | a mount choice per project: headers or soldered | Idea | 1 |
| [P1551](https://github.com/xmejkal/spark/issues/2209) | spike: how goals and space limits enter the core ([its finding](../discovery/2026-12-03-p1551-goals-and-space/finding.md)) | Done with this page's PR | 0 |
| [P1556](https://github.com/xmejkal/spark/issues/2215) | epic: from a goal and a space to a board that fits | Idea | 6 |
| [P1557](https://github.com/xmejkal/spark/issues/2216) | spike: from the Otter scanner to a `Space` | Idea | 6 |
| [P1562](https://github.com/xmejkal/spark/issues/2222) | this page | Done with this page's PR | 0 |
| [P1564](https://github.com/xmejkal/spark/issues/2224) | the Space record | Idea | 6 |
| [P1565](https://github.com/xmejkal/spark/issues/2225) | the bin retrofit walk | Idea | 6 |
| [P1873](https://github.com/xmejkal/spark/issues/2687) | spike: boards, modules and parts in 3D ([its finding](../discovery/2026-12-11-p1873-3d-parts/finding.md)) | Done | 0 |
| [P1881](https://github.com/xmejkal/spark/issues/2695) | spike: the XIAO body in spark's own STEP and GLB | Discovery | 2 |
| [P1882](https://github.com/xmejkal/spark/issues/2696) | spike: which part records export a wrong body or none | Idea | 2 |
| [P1883](https://github.com/xmejkal/spark/issues/2697) | spike: a complete XIAO from Seeed's board file | Idea | 4 |
| [P1884](https://github.com/xmejkal/spark/issues/2698) | spike: the maker models held against real boards | Idea | 4 |
| [P1885](https://github.com/xmejkal/spark/issues/2699) | spike: DFRobot's unopened STEP files | Idea | 4 |
| [P1886](https://github.com/xmejkal/spark/issues/2700) | spike: a module body from named facts | Idea | 4 |
| [P1887](https://github.com/xmejkal/spark/issues/2701) | spike: spark's scene in 3D inside Claude Desktop | Idea | 1 |
| [P1888](https://github.com/xmejkal/spark/issues/2702) | spike: three entries of a shared model store | Idea | 4 |
| [P1889](https://github.com/xmejkal/spark/issues/2703) | a realistic 3D view of the breadboard and the perfboard | Build: the breadboard turns, three basic parts as shapes | 1 |
| [P1890](https://github.com/xmejkal/spark/issues/2707) | spike: a case and a shaped shell from a project's layout | Idea | 3 |
| [P1891](https://github.com/xmejkal/spark/issues/2708) | the scene's keys for a 3D view | Idea | 1 |
| [P1892](https://github.com/xmejkal/spark/issues/2709) | one breadboard record for the sheet and the 3D view | Review | 1 |
| [P1893](https://github.com/xmejkal/spark/issues/2710) | true 3D shapes for basic parts | Build: the LED, the resistor and the button from their families' cited sizes | 1 |
| [P1894](https://github.com/xmejkal/spark/issues/2711) | 3D wires and solder | Idea | 1 |
| [PR #2129](https://github.com/xmejkal/spark/pull/2129) | P1497's finding: two faces, several boards, a scene ready for 3D | draft | 1 |

## Keep it current

A new card on 3D or space gets the label `3d-and-space` and one line in the table above, in the same change. A card
that changes a decided tool, a seam name or the order edits its row here in its own PR. The stages were read from the
board on 2026-12-03. The sources: the [P1197 discovery](../discovery/2026-11-26-p1197-3d/brief.md) and the cards.
