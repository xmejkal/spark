# P1873: boards, modules and parts in 3D

The finding of spike [P1873](https://github.com/xmejkal/spark/issues/2687), 2026-12-11, a sub-issue of the 3D epic
P1197 #1745. Fable 5.2 wrote the synthesis and the architecture section. The research is in [research/](research/)
(files A to E). The living page is [3D and space](../../guide/3d-and-space.md). "(belief)" marks a claim that no run
and no read source backs.

> **TL;DR**
> - Spark's pinned tools already make a STEP and a GLB, but no spark command does it. The XIAO has no body in them.
> - Do not redraw the ESP32 boards. Seeed's own KiCad project gave a XIAO C6 in 1.2 s. DFRobot has STEP for 13 of your items.
> - A breadboard and a perfboard in 3D are not hard. The layout data already holds every hole, wire and trail.
> - build123d stays the tool for spark's own shapes. three.js showed every file.
> - Maker files carry no license. So spark fetches them for one person, and shares pointers, own shapes and open files.
> - Eight small spikes follow. Run "the XIAO body in spark's own export" first.

## Summary

The answer is a chain of strategies per job, not one tool: a maker's model first, then a shape from record facts,
then a question. `kicad-cli` turns a maker's KiCad project into a body, so KiCad is also a body source and not only a
board engine. The records do not hold enough for a true body: the heights, the board thickness and the USB-C place
are missing.

## Your questions

- Can spark make all parts, modules and boards in 3D? Yes, by the chain below. For most boards it fetches a model.
  [A](research/a-maker-files.md), [D](research/d-libraries.md)
- Does build123d ("123build") work? Yes. The first run took 98 s with downloads, and it takes about 1.0 GB on disk.
  A model with its export then takes 0.47 s. Its STEP keeps one name per part. ([trial script](trial/xiao_build123d.py))
- Can three.js show it? Yes, in a plain page, with 0.59 MB of script. Inside Claude Desktop it is not tested.
  [C](research/c-viewer.md)
- Is there an export and a case around the whole shape? Both tools made a case. tscircuit gave a closed box of
  53 x 39 x 15.6 mm with no cut-outs. build123d gave a 2 mm tray with a USB cut-out.
- Are there faster or better modeling tools? None is clearly better for exact shapes on this Mac (belief). CadQuery
  has the same kernel and takes 1.3 GB. OpenSCAD and Manifold write meshes only. [B](research/b-tools.md)
- What does KiCad give? Spark's own KiCad export gives a bare board. A maker's KiCad project gives a full board:
  Seeed's XIAO C6 project became a STEP of 1.5 MB with the USB-C in place.
- Can spark get 3D out of what it has? Yes, by a hand run. No spark command writes STEP or GLB yet. The button and LED
  test fixture gave a STEP of 3.6 MB in 5 s and a GLB of 554 KB through the pinned tscircuit (CLI 0.1.2113). Each time
  was measured once. The XIAO has no body, and the LED is drawn as a pin header.
- Are the ESP32 sizes in the datasheet? Partly. The XIAO record has the outline and 14 holes. It has no thickness,
  no heights and no USB-C place. The FireBeetle drawing V1.3 gives no height and no connector place.
- Does Fusion work? It was not run in this spike, because its MCP server did not start. The test of 2026-11-27 stands:
  STEP opens at exact sizes, and a name needs one STEP product per part.
- Which resources exist already? DFRobot's STEP files, Seeed's KiCad project, KiCad's own library, the FreeCAD parts
  library, Adafruit and jscad-electronics. No open set covers your modules. [D](research/d-libraries.md)
- What about atopile and the MCP servers? atopile adds no 3D of its own, because it calls `kicad-cli`. A KiCad MCP
  server adds nothing that matters over `kicad-cli` (belief). [B](research/b-tools.md)
- What do the DFRobot items offer? The wiki pages of 106 items were read. 64 have a page, 13 have a STEP file and
  20 more have a drawing only. DFRobot states no license on the pages read. [E](research/e-dfrobot.md)
- Are there models for wires, breadboards and solder? Headers, sockets and Dupont housings exist as open files.
  Wires and solder are shapes that code makes along a path. One young project, KeckuJp/perfwire (Apache-2.0), draws a
  soldered perfboard in 3D. [D](research/d-libraries.md)

## The way: a chain of strategies per job

Each row is tried from left to right. All of it fits the seams that the guide names.

| Job | Try first | Then | Then | When all fail |
|---|---|---|---|---|
| An ESP32 board | the maker's STEP, fetched at use (FireBeetle) | the maker's KiCad project through `kicad-cli` (XIAO C6) | build123d from record facts | spark asks for the fact, and the export names the part with no body |
| A module | the maker's STEP (13 DFRobot items, Pololu's VL6180X) | sizes from the kept drawing, then build123d or a box | calipers, then the same | the same |
| A generic part (LED, button, header) | tscircuit's own body | a file of KiCad's library (CC-BY-SA 4.0) | a box from facts | the same |
| The board with its parts | tscircuit's export with a writer that names each part (0.0.68 or later) | a build123d assembly | `kicad-cli`, when KiCad is installed | a STEP with no names |
| A case | tscircuit's case element | build123d | Claude's CAD hand (build123d-mcp, or Fusion) | none |
| The viewer | boxes from the layout data | a GLB file of real bodies | none | the flat drawing stays |
| Sharing | a pointer with a sha256 | an own shape, as numbers | an open file with its license | none |

![What the trial made](pictures/trial.png)

Panel 1 is a hand run of the pinned tscircuit on a test fixture.

- Seeed's project is not complete. The chip has no model, so the 4.91 mm top is the top of the USB-C.
- The outline from Seeed's file is 20.96 x 17.78 mm. The record says 21 x 17.8 mm.
- If `boardRef` is missing, the tscircuit case element writes no case. The export still says "Exported" and exits 0.
- build123d-mcp 0.3.91 needs a build123d below 0.14, and build123d is at 0.14.0. [B](research/b-tools.md)

## Breadboard and perfboard in 3D

A script drew both boards from `show-layout`'s data of a real project, with no Python change
([script](trial/breadboard3d.js), [sizes, sources and gaps](research/f-realism.md)). The first rough version took
about 20 minutes. The second one uses sizes from maker drawings, the wire routes of the breadboard sheet, real hole
shapes, soldered joints and light. Some sizes are still assumed, and file F lists them.

![The breadboard in 3D](pictures/breadboard-3d.jpg)

![The perfboard in 3D, front and underside](pictures/perfboard-3d.jpg)

The work found that spark's flat breadboard drawing is not true to size, against Pololu's drawing of a 400 point
board. The outline is 83.8 x 58.8 mm and the real one is 82.1 x 53 mm. The power rails sit about 1 mm too far out
and 0.85 mm too far along. The owner's board can be another make, so a measurement decides.

A true version is one medium story for the viewer, plus the facts (estimate, belief). The facts are the long part:
part shapes with heights, a record of the breadboard itself, and wire routes as data. It is the idea card
P1889 #2703.

### Basic parts

![Basic parts as spark's own shapes](pictures/parts-3d.jpg)

The trial drew 20 basic parts with its own code ([script](trial/parts-own.js)) and compared two libraries under one
light. spark's own shapes covered 20 of 20 and look best, in the judgement of the agent that drew them. They carry
color bands, markings and a see-through LED. KiCad's library covered 19 and has true shapes with a flat finish. Its
license is CC-BY-SA 4.0, so spark does not commit converted copies. The jscad-electronics package covered 9 and looks
plain. The sizes of spark's shapes are partly assumed ([file F](research/f-realism.md)).

The chain for a basic part: spark's own shape, driven by the record's sizes and value, then a maker's file that the
person fetched, then the person's own KiCad, then the flat drawing marked as unknown.

## How it fits the system

The one rule: Python computes every number once, and the layout data carries it. The viewer turns numbers into
shapes. The viewer and the export then read the same numbers, so the picture and the case cannot disagree.

| Piece | Where it lives | Today |
|---|---|---|
| Facts: sizes, heights, board thickness, wire diameter | records in `boards/`, `parts/` and the store | outlines and holes, few heights |
| `PartBody`, one neutral shape of a part | a value made by the `PartBodyMaker` chain | proposed in the guide |
| The layout data (the scene) | `show-layout`, written by `JsonScene` | exists, flat |
| The viewer | `screens/`, a second renderer behind the same `mount` and `show` calls | the flat one exists |
| `export-board` | an Operation. For a board of holes, Python writes the solids from the scene and the bodies | proposed |
| `make-case` | an Operation behind `CaseMaker` | proposed |
| The shared store | a separate repository | none |

| What varies | Seam | State | Members |
|---|---|---|---|
| The board kind | `SurfaceKind` | exists | breadboard, perfboard. A stripboard is a third |
| A wire's route | `JumperRouter` and `JoinRouter` | exists | the routers that exist |
| The solder style of a trail | the join kind in the layout data | exists | `jumper`, `bare-wire`, `bridge` |
| The wire kind on a breadboard | a fact on the join, drawn per kind | new | solid-core staple, Dupont jumper. Setting `breadboard-wire-kind` (proposed name) |
| Socket or soldered | the mount choice of P1547 #2204 | its card is closed | headers, soldered |
| A part's body | `PartBodyMaker`, a chain | proposed | a box, a kept file, build123d. Setting `body-makers` |
| The renderer | `mount` and `show` | one exists | flat SVG, three.js |
| The shape of a solder joint | one function in the viewer | new | one look, so no seam |

```mermaid
flowchart LR
  REC["records: sizes, heights, wire and board facts"] --> PBM{{"PartBodyMaker chain (proposed)"}} --> PB["PartBody (proposed)"]
  REC --> SK{{"SurfaceKind"}} --> JR{{"JoinRouter, JumperRouter"}} --> LAY["the planned layout"]
  LAY & PB --> JS["the scene, plus height, face, route and wire kind"]
  JS --> V2["SVG viewer (today)"]
  JS --> V3["three.js viewer (new)"]
  LAY & PB --> BM["BoardMechanics (proposed)"]
  BM --> EXP["export-board: STEP and GLB"] & MC["make-case"]
  EXP -. "a GLB of real bodies" .-> V3
  REC & PB -. "numbers, pointers, open files" .-> SH["the shared store"]
```

- The scene needs new keys: each part's height band, face and footprint, the board's thickness and outline, each
  breadboard wire's route points and its wire kind. P1497 #2128 already proposes height and face.
- A new board kind is a record and one `SurfaceKind` member. If the scene carries the board's numbers, the 3D view
  needs no new code (belief). The trial script still picks thickness and color by the board kind.
- TypeScript keeps the meshes, materials, camera, picking and the look of a wire or a joint. It computes no number
  that a check or a case reads.
- Python keeps every position, height, route and body, and every file (STEP, GLB, STL). All of it sits behind
  Operations, so the CLI and the MCP server get it with no extra code.

## Sharing

A shared store is a new, separate repository that takes named records only. It is never a copy of the store folder,
which holds private things: board files named by MAC address, photos and the drawer. [D](research/d-libraries.md)

| Form | The shared repository holds | Allowed for |
|---|---|---|
| A. Own shape | the record's numbers, and spark generates the body | any part that was measured or cited |
| B. Pointer | URL, sha256, placement, a license note | any source, because nothing is copied |
| C. Open copy | the file, its license text, its author, its URL | KiCad, Espressif and SparkFun (CC-BY-SA 4.0), FreeCAD library (CC-BY 3.0), Adafruit and jscad-electronics (MIT) |

- Pointer only: DFRobot, Pololu, GrabCAD, Printables and Seeed's XIAO project zip, unless a file states a license
  that allows more. Seeed's own KiCad library is CC-BY-SA 4.0.
- Not at all: EasyEDA and LCSC models, SnapMagic and the tscircuit registry. GPL code stays out of spark's code.
- A STEP made from Seeed's KiCad project comes from a file with no license. So it stays with one person.
- Every entry has a license field from the first day. Form C never enters spark's own repository.
- This is our reading and not legal advice.

## Decided, changed, not checked

These stand: build123d as the first shape tool. A maker's model first, then facts, then a question. tscircuit as the
default engine, with KiCad optional. Spark's own viewer with three.js. Fusion never the default. No vendor file in
the repository. An unknown height is asked and never guessed. 3D comes after the MVP.

The same PR makes these edits in the guide's page:

1. Add the source "a maker's KiCad project through `kicad-cli`" to job 1.
2. Job 3: the belief that build123d's labels become STEP product names is now run, and true. Add 1.0 GB and 0.47 s.
3. Job 4: name the `boardRef` trap.
4. Job 7: name the version trap of build123d-mcp, and pin the version.
5. Add P1873 and its spikes to the card table. 18 cards in it were closed as not planned on 2026-12-10.

Not checked:

- No model was held against a real board. Fusion was not run. No DFRobot file was opened in this spike.
- A GLB and WebGL inside Claude Desktop. The peak memory of build123d.
- The site terms of DFRobot, Seeed and Pololu. The GrabCAD model. The 42 items whose wiki page gave 404.
- Whether Fusion names the parts of a `kicad-cli` STEP. Its products carry footprint names.

## The smaller spikes

Each one is a single question. All are for the Idea stage, for you to order. Two spikes of 2026-11-27 already
answered parts of this. [S1](../2026-11-26-p1197-3d/spikes/s1-writer.md) got one named product per part from writer
0.0.68. [S2](../2026-11-26-p1197-3d/spikes/s2-vendor-models.md) placed DFRobot's FireBeetle and amplifier models on a
board by a hand edit. 29 of 32 FireBeetle pins were within 0.2 mm.

| # | Title | The question | Done when | Needs first | Size |
|---|---|---|---|---|---|
| 1, P1881 #2695 | The XIAO has no body in spark's export → its body sits on its pads | Can spark's generated board carry the body made from Seeed's file, with no hand edit of the export input? | The fixture exports with the XIAO pads within 0.2 mm of the body, in STEP and GLB | nothing | M |
| 2, P1882 #2696 | The LED is a pin header → a list of wrong bodies | With writer 0.0.68 or later, which parts of spark's records get a wrong body or none? | A table names each part record with a right, wrong or missing body | nothing | S |
| 3, P1883 #2697 | Seeed's board file has no chip model → a complete XIAO with a trusted top height | Which footprints lack a model, and what closes each gap? | Each part taller than 0.5 mm has a body, or is named as a fact to measure | nothing | S |
| 4, P1884 #2698 | No model was held against a real board → a verdict per source | How far are Seeed's XIAO and DFRobot's FireBeetle models from your boards? | A table holds your caliper values beside both models, with a verdict per source | your calipers, ten minutes | S |
| 5, P1885 #2699 | 11 of DFRobot's 13 STEP files were never opened → a size and a light form for each | Does each file open, how big is it, and does it shrink to a GLB for the viewer? | A table holds file size, outline beside the record, convert time and GLB size per item | nothing | M |
| 6, P1886 #2700 | A module with no maker model has only a guess → a body from named facts | Which facts make a body from a record good enough for a case cut-out (DFR0534, L9110S)? | Both bodies are built with no guessed value, and the fact keys are listed | your calipers | S |
| 7, P1887 #2701 | A 3D view ran only in a plain page → spark's scene turns in 3D inside Claude Desktop | Does three.js run under the App's security rules, with boxes first and then one GLB? | The scene turns in the App and the web page, and a size limit is written | nothing | S |
| 8, P1888 #2702 | No shared store holds a model → three sample entries that an empty folder rebuilds | What is the smallest entry from which another machine gets the same body? | One own shape, one pointer and one open copy are rebuilt with equal outlines | question 1 | S |

Run spike 1 first. Every strategy ends at the same joint: a body file must reach the board that spark exports. S2
showed the joint with a hand edit, and spike 1 makes spark's own board carry it. It needs nothing from you.

The case trial goes to P1333 #1911 and a Fusion run of a named STEP goes to P203 #163, as comments. The four scene
keys go to P1497 #2128 as a comment.

Questions for you:

1. Which license do the shared store's records and own shapes get? Recommended: CC-BY 4.0, with share-alike files in
   their own folder. Spark's PolyForm Noncommercial stops others from commercial reuse of the data.
2. Does spark ask DFRobot and Seeed in writing to share their STEP and KiCad files? Recommended: yes, after spike 4.
3. Do you want the 3D breadboard and perfboard built as a story, with good basic parts? The idea card is
   P1889 #2703.
