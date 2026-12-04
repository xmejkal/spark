# Words that the code and the docs share

Rule 1 of [One responsibility, one name](patterns-and-names.md#one-responsibility-one-name) gives one word one meaning.
Each table here holds the words of one area. The [glossary](../../GLOSSARY.md) says why each word exists.

Words for a rules file (P454, #615): a *rule* is one `fabrication` entry of a project's `.spark/rules.json`.

| Word | Means | Where |
|---|---|---|
| `lowest` | the table of limits, one per process key | `data/fabrication.json`, `fab.DATA["lowest"]` |
| `above`, `at_least` | the two kinds of limit: the value must be greater, or may equal it | the entries of `lowest` |
| `TOO_LOW`, `NOT_A_NUMBER`, `NOT_AN_OBJECT` | the reason `fab.fabrication_problem` returns beside the field | `scripts/spark/design/fab.py` |

Words for the project timeline ([P1157](https://github.com/xmejkal/spark/issues/1693)). A council of three on Fable chose
them on 2026-11-25, delegated by the PO and his to change. The discovery `docs/discovery/2026-11-25-spark-and-git/`
(`brief.md` and `items.md`) wrote "the project-history strategy" for the first word. No code holds these names
yet. The epic [P1152](https://github.com/xmejkal/spark/issues/1688) builds them under the planned names.

| Word | Means | It is not | Planned names |
|---|---|---|---|
| project timeline | the exchangeable Strategy that makes a project's folder and repository, keeps each kept step, lists the kept steps and runs a take-back. Git fills it first, and a person by hand or a server can fill it another way (D5). It is handed in, never built inside an Operation | the store's history, `history.jsonl` ("your history", read by `store.events()`), and LangGraph's history of a graph's state | `ProjectTimeline` (its docstring starts Strategy), `GitProjectTimeline` (reuses `ProjectCommit`), `HumanProjectTimeline`, `FakeProjectTimeline` |
| kept step | the records of one decision of the person, kept as one unit with their stamps, for example `needs.json` with `needs-basis.json` (D8, P1160 change 3). Always the two words. Its JSON is `kept_step`, and `kept_step.id` holds git's commit id (D11) | a spine step (`parts.py --step`, the history's `step` event), a wiring step, a `NextStep` or a build stage. It is no file that the build's `--keep` writes (`kept_files`) and no kept document (`parts.py --keep`, `--kept`) | `KeptStep` (a Value), `--kept-step` |
| take-back | the return of kept step records to their earlier content. It takes back one kept step, or a kept step and the kept steps after it. It runs after a preview and the person's yes through the core (D7, D14) | git's `revert`, a word only the git Adapter says. It is not the brief's printed `git revert` line, which "the way back" names until P1152. "Undo that" stays the person's phrase (D11) | `TakeBackKeptStep` (op `take-back-kept-step`), `TakeBackPreview` (a Value) |
| preview | the read of a write before the person's yes. Over MCP it is the read-only tool of an Operation's dry run, `<op>-preview`: the same run with `dry_run` true, which the server presets (P1491). Its `op` stays the Operation's, and its `next` is the write | the CLI's flag word, `--dry-run`, which is the same run on the command line; and take-back's `TakeBackPreview`, a Value of the same sense (a read before the yes) for a different Operation | `edit-layout-preview` (a tool of the MCP server, no Operation of its own) |

A kept step's files are "the kept step's records", never "kept files". The P1160 finding's "kept files" (`finding.md:194`)
means those records. "The way back" also names `Answer.from_result` (`record_kind.py:89`).

Four words stay out of these names, because each has a meaning already. "History" is the store's event log. "Commit"
is git's word and a method of `ProjectCommit`, `PreviousVersionFiles`, `StagedFile` and `WiringLogStore`. "Revision"
is a board's hardware revision (`replies.py:34`, `physics_check.py:404`). "Change" has `ChangeList`, the bench's changes to a wiring
(`breadboard/bench_changes.py`).

"Spark's section" is the block between spark's two marker lines in a person's file, `AGENTS.md` or `.gitignore` (the Value
`SparkSection`, P1150). "Your ignore list" is the person's whole `.gitignore`, and spark's section is a part of it.

Words for a check's kept answer ([P1209](https://github.com/xmejkal/spark/issues/1758)).

| Word | Means | It is not | Where |
|---|---|---|---|
| check record | the file `.spark/<op>.json` that a check Operation keeps of its last answer (`check-firmware` and `check-design`), written and read through `CheckRecordStore` | "kept check": *kept* is `--keep`'s, the kept step's and the kept document's | `scripts/spark/records/check_record.py` |
| free checks | the import check and the own tests together, the line's label "Free checks" | the paid scenario run | `flow/checks_reading.FREE_CHECKS_LABEL` |
| Design checks | the line of check-design's record (P1255), which the build phase says, and NOW, in full as "the design checks", while no record is current (P1341); the journey step is "Checks", and the page names the build phase "Board files" | "Free checks", check-firmware's | `flow/checks_reading.DESIGN_CHECKS_LABEL` |
| root input | an input that a check record names as `spark:<path>` (in spark's folder) or `store:<path>` (in the store), never a whole path | an input in the project | `check_record.ROOTS`, `input_name` |
| current, older | the record's inputs hash to its kept sha256, or they do not | "stale", a phase status word | `CheckRecord.current` |
| passage | one field of one record (a fact at its dotted path, a `documents` entry, or another top-level key), cited by its record, field, file and sha256 | a page, a chunk | `sourcing/passages.Passage` |
| passage index | the one derived SQLite file `<store>/index/passages.sqlite`, rebuilt by `--index-passages`; current when every source file still hashes to what it held, else older ([P1415](https://github.com/xmejkal/spark/issues/2032)). "Index" stands bare only in `index-passages`: git has the word | the records, which stay the truth; "stale" | `sourcing/passage_index.PassageIndexStore` |
| retriever | one way to search the passage index, by the name `--retriever` takes: `keywords` today, embeddings later | a matcher, which ranks a need's offers | `sourcing/retriever.RETRIEVERS` |
| pin map, use | the pin map is `firmware/pins.py`; a use is one pin name at one file and line, compared by `PinMapUses` (`pin_map_uses.py`), whose kept data `checks_reading.missing_pin_line` reads | "pin name" (a part's pin), "unseen" | `PinMapUses`, `data.pin_map` |
| grey | the page's `muted` style of the simulation line, `guide.simulation.grey` | a status | `checks_reading.simulation_of` |

Git's two words for a file differ (P1150). "Held" is `ProjectCommit.held_as_is`: in HEAD and the same on disk. "Tracked" is git's
word for a file in the index (`tracks`, `tracked_files`, `IgnoreList.already_tracked`), committed or not.

Words for finding a tool ([P1264](https://github.com/xmejkal/spark/issues/1823)).

| Word | Means | Where |
|---|---|---|
| the running Python | the Python that runs spark. A Python tool whose module it holds is run with it | `sys.executable`, `tool_finder.locate` |
| the PATH | the PATH that spark runs with, which is the person's shell's | `shutil.which` |
| the tool's Python | the Python that holds a Python tool's module. It is the running Python first, else the one that the entry's `exe` on the PATH runs | `tool_python.ToolPython.python` |
| `exe` | the executable that spark looks for on the PATH. Required for a `path` or `npm` entry, optional for a `python` one. An empty `exe` means no PATH lookup | `data/tools.json`, `KIND_NEEDS` |

Words for a built circuit ([P1380](https://github.com/xmejkal/spark/issues/1984)), in `spark.design`.

| Word | Means | It is not | Where |
|---|---|---|---|
| built circuit | `BuiltCircuit(design, circuit, resistors)`, which `read_built` gives: one finished build of a design. `design` is the loaded requirements, `circuit` the elements of circuit.json, `resistors` their tags | the build's run or a build stage. `planned_layout.Read`, which adds the breadboard's steps | `design/built_circuit.py` |
| point | `Point(members, nets)`: the ports that the traces and nets of the circuit join (`circuit_ends.points`). The PO's "net" is a point, and his "net order" is the point order, the order the perfboard's router tries the points in (P1501). A point of n ends has n-1 connections | a connected group or a hole. `StepPoint`, the breadboard's point with its named ends, its supply and its rail flag | `design/circuit_ends.py` |
| end | `End`: one end of a point as a person finds it on the bench. Its kind is `board`, `part` or `resistor`. A join's `ends` hold its `name` | a hole, or a jumper's `one` and `other`. Its kind is no surface kind and no join's kind (`jumper`, `bare-wire`, `bridge`) | `design/circuit_ends.py` |

Words for the layout of a board of holes ([P1236](https://github.com/xmejkal/spark/issues/1789)). The design of
[P1352](https://github.com/xmejkal/spark/issues/1939) (`docs/discovery/2026-11-28-perfboard-step/design.md`) chose them.
Only `BreadboardLayout`, `PillLayout`, `PadLabelLayout`, `Jumper`, `TrackWeights`, `LayoutError`, `HoleLedger`, `Surface`, `Hole`, `Join`, `JoinRouter` and `ConnectedGroups` in `spark.layout`, `DisjointSets` in `spark.core` (P1380), `BreadboardSurface` in `drawing.py`, and since P1237 `SurfaceKind`, `BreadboardSurfaceKind` and the top's `kind_for`, `show_layout` and `layout_operations`, since P1499 `JsonScene` and `SceneLayout` in `spark.layout`, and since P1529 `find_runs` and `fewest_runs` in `spark.layout.hole_runs`, and since P1523 `GridSearch`, `SearchRules` and `Setting` in `spark.layout` and, in `spark.perfboard`, `JoinWeights`, `TrailSpacing`, `PadLatticeRules`, `TrailSearch` (`BreadthFirstTrailSearch`, `WeightedTrailSearch`) and `TightPads`, and since P1559 `TrackRules` in `spark.breadboard.wire_routing`, are in the code today.
Each other word is planned, and its row says so. "Cost" is not one of them, because cost means money.

| Word | Means | It is not | Where |
|---|---|---|---|
| layout (the plan) | `BreadboardLayout` (`drawing.py`), the Value that `BreadboardPlanner.plan` gives: the breadboard, the parts, the jumpers, the geometry and the `crowded` names | a label's arrangement; the core's `layout(cls, result, style, tool)` or a result's printed lines (`core/renderers.py:234`, `:288`); the PCB's first-draft layout (`design/board_components.py:3`, `:13`, `board_emitter.py:17`). Planned: the design's `Layout` value | `breadboard/drawing.py` |
| layout (a label's) | where a label goes. `PillLayout` is the Service that places each jumper's pill, and `PadLabelLayout` the Strategy that places a pad's label | the plan, `BreadboardLayout`; the core's `layout(...)`; a result's printed lines; the PCB's first-draft layout | `breadboard/wire_pills.py`, `breadboard/breadboard_scene.py` |
| surface | one physical board of holes: its holes and their groups. `Surface` is in `spark.layout.surface` (P1378). The breadboard's `BreadboardSurface` keeps its pitch in px (9.6), and the mm come with the design's PR 8 | "surface-mount" (`checks/build_check.py:298`) | `layout/surface.py` |
| cell | `Hole.cell`, a hole's place on its surface's lattice, as (column, row) in whole pitches from the least x and y | `TrackGrid.cell(x, y)`, the router's half-pitch cell (`wire_routing.py:133`); `TrackWeights.cell` either, the weight of one step into a free cell (`wire_routing.py:286`, `:331`, `:339`); `Hole.column` (from 1, 0 for a rail); the breadboard's row (a group) | `layout/surface.py`, `Hole.cell` |
| surface id | the name of one surface in a project, for example `perfboard-2`, apart from its kind: `--surface ID` of `show-layout`, and `surface.id` in its scene | the surface kind | `layout.kind_for.surface_of` reads the `SurfaceRef` (id, kind, record) of an id from the layout record; an id with no entry is its own kind, with no record |
| add a surface | put a board of holes in the layout record as one more surface, from its part record's id: `layout.py add`, op `add-surface`. The record `.spark/layout-edits.json` then names the surface, and `show --surface ID` draws it | install, place | `AddSurface` |
| run (of holes) | a line of neighbouring holes or pads, `find_runs` in `layout/hole_runs.py`: the same column and the next row, or the same row and the next column. A gap cuts it and it never turns. A step names one as "a1 to n1" when it holds three or more | an execution, a run of tests, a rectangle of holes | `layout/hole_runs.py`, `PerfboardSteps`'s `name_pads` |
| pad | one hole of a perfboard that a part's pin may take, named by its row letter and column, `a1` to `z36`, each its own group. A rail hole (`+1`, `-1`) is a hole and no pad: it takes no pin | the breadboard's row, a pin | `PerfboardSurface` |
| place (on a perfboard) | to put a part on pads: `PerfboardFirstFitPartPlacement` takes the first turn and pads, row by row, where `perfboard_check` passes, and a part with a kept edit stays where it is kept. A step says "Put R1 on the perfboard"; "the board" alone is the dev board | a join (a trail, S3a); the breadboard's place | `perfboard/perfboard_planner.py` |
| part placement | `PartPlacement`, the Strategy of where one part goes: `reserve_first(ledger)` once, then `place(...)` for each part. The breadboard's and the perfboard's first fit are members | the place check (`legal_places`), which says only whether one place is legal | `layout/placement.py` |
| part edit rules | `PartEditRules`, what a kind adds to keeping part edits: its `footprints`, a `refusal`, the `check` of a part and `placed`. `EditKeepingPartPlacement`, a Decorator, asks it | the place rules (`PlaceRules`) | `layout/layout_edits.py` |
| surface kind | the sort of board: breadboard or perfboard. `SurfaceKind`, a Strategy, one member per kind (`BreadboardSurfaceKind`, `PerfboardSurfaceKind`), kept in `kind_for.SURFACE_KINDS`, the one map of kind names to kinds, and `surface.kind` in the scene | the surface id, a join's kind | `spark.layout.surface_kind` |
| scene | everything a view of one board draws. Its forms are `BreadboardScene` (px, `breadboard_scene`) and the JSON of `show-layout`, schema 1 (`JsonScene` in `spark.layout`, handed a kind's layout as a `SceneLayout`; `BreadboardJsonScene` is the breadboard's caller) | the layout, which is the plan | `breadboard_scene`, `json_scene`, `breadboard_json_scene`, `surface_kind.SCENE_SCHEMA` |
| layout record | the file `.spark/layout-edits.json`, which holds each surface's kind, its board's record and its layout edits. One word for the file, and the design dropped "edits record". Planned (`LayoutEdits`, `LayoutEditsStore`) | `.spark/<op>.json`, the check record | built in L3: `layout_edits.read_layout_edits` reads it, `edit_layout.save` writes it through `store.write_file`; row 13 replaces `breadboard/kept_moves.py` |
| pin (of a part) | the name a person reads on the sheet: the printed word when the record has one (`D/C`), else the record's key (`K`, `A`). Show-layout, edit-layout and `data-pin` say it (P1482); Wokwi's `C` is the diagram's | "pin name" of a Wokwi part | `DrawnPart.pins`, `PlacedPart.name_of`, `Footprint.surface_pin` |
| layout edit | one change of the person to a plan, in hole names: a `PartEdit` (built in L3) or a `JoinEdit` (built in L4) | a kept step, a take-back | `edit-layout` |
| join edit | a `JoinEdit(ends, holes)`: one join kept through `holes` (a jumper's two), keyed by its `ends` as a set, never by its step. In the record an entry's `joins`, in the scene `join_edits` | a part edit, a wire the person drew in Wokwi (a move not kept) | `layout/layout_edits.py` |
| join edit rules | `JoinEditRules`, what a kind adds to keeping join edits: `matches`, `hold` (the join through the edit's holes, or a refusal) and `reroute` (a join that ends in a held hole, moved to a free hole of its row). `EditKeepingJoinRouter`, a Decorator, asks it. The breadboard's is `BreadboardJoinEditRules` | part edit rules | `layout/layout_edits.py`, `breadboard/kept_edits.py` |
| the layout's tell | `edit-layout`'s `tell`: one sentence that states a kept fact, ids only ("I kept TactileButton, pin A, in hole 50t.e on breadboard, turned 90."). The flow's tell names a job | the flow's tell | `layout_codes.KEEP_TELL` and the rest |
| back to spark's place | what `--clear` does: the edit goes, and spark places the part | undo, reset | `edit-layout --clear` |
| join | one connection between holes on a surface, of the kind `jumper`, `bare-wire` or `bridge`. `Join(kind, holes, ends)` is in `spark.layout.joins` (P1355), read as every hole it touches. `ends` are the names of one or two ends, or the rail, never holes. A `JoinRouter` gives a plan's joins (P1379) | a string join; a net; pads joined inside a board (`JoinedPads`, `records/board_pads.py:40`; `JoinedPins`, `design/pin_assigner.py:177`; a surface's group). `bridge` is no USB-serial chip (`bench/known_board.py:47`), no H-bridge (`design/netlist.py:18`). | `layout/joins.py`; the breadboard's `drawing.Jumper` (a Join's three names) and its routers `StepJumperJoinRouter` and `kept_moves.KeepMovesJoinRouter` |
| join (on a perfboard) | a trail or a jumper: `Trail` or `JumperWire(kind, holes, ends, step, tight, under)`, one for each connection. A **joint** is the solder on the pad of one pin, not a join | the breadboard's wire; a trail alone | `perfboard/trail_router.py` |
| face (of a perfboard) | one of the two sides of the board in the picture (P1385): the front face, and the back face turned over like a page, mirrored left to right. `BoardFace(name, left, width)`, whose `x` places a front-face x on its face; `g[data-face]` in the SVG | the breadboard's side; "top" and "bottom"; "solder side" | `perfboard/svg_perfboard.py` |
| face box | one face's own `(left, top, width, height)` in the SVG's px: its body with the margin round it and the row of labels above, written as `data-box` on its `g[data-face]` (P1524). `view_box` stays the whole picture's box | "view box" of a face; "crop" | `perfboard/svg_perfboard.py` `face_box` |
| chosen face | the face that the App's faces control shows alone, or none, which means both faces side by side. The control reads "Both faces", "Front face" and "Back face", never a bare "Front" or "Back", because Back is the step button | "side"; "view"; "page" | `screens/src/faces.ts` |
| board_colour | a perfboard record's fact (`facts.board_colour`, P1522): the mask's colour in words, for example "black solder mask", with its source. A fact, not a drawing colour. `PerfboardSurface.board_colour` holds its words. Spark's library FIT0193 (`parts/dfrobot-fit0193.json`, P1528) sets it | `physical.colour`, a module's measured hex (`record_kind.py`, drawn by `features_picture.py`); a look | `perfboard/perfboard_surface.py` |
| look | spark's palette for one colour of mask (P1522): `BoardLook(board, edge, hole, outline)` in `LOOKS` (`green`, the default, and `black`). `look_name(colour)` reads a `board_colour`'s first word and gives (look, assumed); no colour or no look is green, and `show-layout` says so | a hex colour; `board_colour`, the fact that picks it | `perfboard/svg_perfboard.py` |
| trail | one join of solder along neighbouring pads of a perfboard, on its back face: `Trail(kind, holes, ends, step, tight, under)`, a `bridge` of up to four pads (solder only) or a `bare-wire` (a tinned wire under it). Its **middle pads** are those between its end pads | a wire from hole to hole on a breadboard; a PCB's trace or copper track | `perfboard/trail_router.py` |
| bead | the solder on each pad of a trail, on the back face (P1530): a small domed disc, one in each pad of `Trail.holes`, so no copper shows along the trail. A **joint** (the solder on the pad of a pin) lies over the bead when a pad has both | a joint; a resistor's colour band | `perfboard/svg_perfboard.py` |
| jumper (on a perfboard) | what joins a connection that the trails cannot make (P1502): an insulated wire on the back face between two **joints** (the solder on the pad of one pin), `JumperWire(kind, holes, ends, step, tight, under)`, from `JumperFallback`. Its bared end, drawn silver on the back face, is its **tip** (P1385) | the breadboard's `drawing.Jumper` (a wire from hole to hole on the sheet), a trail | `perfboard/trail_router.py` |
| bend | a middle pad where a trail changes direction (`TrackWeights.bend`, `JoinWeights.bend`), and a corner of a drawn breadboard wire (`JumperPath.bends`). The step's words say "turning at pads" | "turn", which is a part's quarter turn (`PartEdit.turn`) and the viewer's "Turn over" | `perfboard/trail_search.py`, `breadboard/wire_routing.py` |
| trail gap | the distance in pitches between a middle pad and a pad of another net, 1 for neighbours and 2 for one free pad between | the setting, which is trail spacing | `tests/perfboard_numbers.py` |
| tight pad | a middle pad one pitch, in a straight line, from a middle pad of another net's trail (P1523): both pads of such a pair are tight, and a step names each tight pad it makes (`Join.tight`, `TightPads`) | a pad beside a pin, which weighs (`JoinWeights.beside_pin`) but is not tight; a joint | `perfboard/tight_pads.py` |
| trail spacing | the setting `perfboard-trail-spacing` (P1523, `TRAIL_SPACINGS`): `close`, `one-free-pad` (the default) or `strict`, which never lets a pad lie beside another net's trail or pin and may leave an insulated wire. `--trail-spacing` gives it for one run | the trail gap, which is a number; "cost", which means money | `perfboard/join_weights.py` |
| trail search | the Strategy `TrailSearch` that finds one trail from the pads of one end to the pads a point holds: `find(node, held, run, bound)` gives the path and its weight (P1523). `BreadthFirstTrailSearch` always gives the weight 0, which the order search's stop rests on | the order search, which keeps the order of the lowest score | `perfboard/trail_search.py` |
| grid search | `GridSearch.best_path(starts, rules, bound, budget)`: the best path under `bound` by the `SearchRules`, counting `expanded` and `cut_short` (P1523). `TrackRouting` runs on it under `TrackRules` (P1559), the perfboard's trails under `PadLatticeRules`; the instance is `grid_search` | the router's order search; "cheapest" | `layout/grid_search.py` |
| track routing | the setting `breadboard-track-routing` (P1559, `planned_layout.TRACK_ROUTINGS`): `rail-crossing` (the default, the PO 2026-12-03) or `one-pass`, the way back. `--track-routing` gives it for one run; `TrackJumperRouter`'s `rail_crossing` and `planned_layout.scene_maker_for` carry it | the weights (`TrackWeights`, `breadboard-track-weights`), which are numbers; "routing" of a perfboard's trails | `breadboard/wire_routing.py`, `breadboard/planned_layout.py` |
| rail-crossing | a drawn wire's run along its rail hole's column over the other rail's hole, which the wire does not end in (no mark is drawn on it; the member `rail-crossing`). Say "rail-crossing", never "crossing" alone | a crossing of two wires (`TrackWeights.cross`); a wire's end in a rail hole | `breadboard/wire_routing.py` |
| setting (of a kind) | `Setting(name, members, default, means)`: what a `SurfaceKind` lists in `settings`, from which show-layout and edit-layout build their flags (P1523): the perfboard's `trail-spacing` and the breadboard's `track-routing` (P1559) | a layer of P1194 (#1740), which keeps where a setting is read | `layout/surface_kind.py` |
| join router | the Strategy `JoinRouter` that gives a plan's joins: `route(wanted, ledger)` (P1379). The perfboard's member is `PadLatticeJoinRouter` (P1501), which gives `Trail`s, each found by a `TrailSearch` (P1523: `WeightedTrailSearch` by default, `BreadthFirstTrailSearch` the spike's) | the picture's jumper router (`wire_routing.JumperRouter`, each jumper's drawn path in px); a jumper's `route`, Wokwi's bends | `layout/joins.py` |
| connected groups | the groups of one surface that its joins and its parts' contacts connect: `ConnectedGroups` in `spark.layout.connected` (P1355), over `DisjointSets`, the one union-find in scripts/spark | a surface's group (the holes joined inside the board); a point of the circuit (`circuit_ends.points`) | `layout/connected.py`; `DisjointSets` in `core/disjoint_sets.py` |
| footprint | a part's pins as whole-hole offsets for each turn and anchor pin, and the cells its body covers: `Footprint` (P1237 L2). The breadboard makes one from px (`BreadboardFootprints`) | the KiCad footprint of a board (`footprint_emitter.py`, the footprint stage) | `layout/footprint.py`, `breadboard/part_footprint.py` |
| place | one pin of a part in one hole, the part turned: `Place(pin, hole, turn)`. `why_not_here` says why a part may not go there, `legal_places` yields the places it passes (P1237 L2) | a seat (`wiring_steps.Seat`, where an end is wired); the PLACE step | `layout/placement.py` |
| place holes | the holes of one place: each pin's and the holes under the body, `PlaceHoles(place, pins, covered)` | a part's holes in a plan (`PlacedPart.holes`, the pins' only) | `layout/placement.py` |
| part family | one datasheet's cited facts about a kind of part, and the drawing that draws them: `PartFamily`, one entry of `data/part-families.json` (P1467). | a part record, which is one part's | `sourcing/part_families.py`, `breadboard/family_drawings.py` |
| family picture | a part drawn from its family: `FamilyPictureMaker` asks `FamilyChoice` (family, parameters, assumed) of the request `request_of` builds, and draws it by a `FamilyDrawing` (`AxialResistorDrawing`, `RoundLedDrawing`, `TactileButtonDrawing`). A record's `picture_pin_names` names each pin's Wokwi pin | a kept picture or a features picture | `breadboard/picture_makers.py` |
| make a picture | one part's picture from spark's picture makers, judged as the build judges it: `parts.py --make-picture`, op `make-picture` (`MakePicture`) and the MCP tool. By its record (`PART`) or a family (`--family`) | a kept picture (`--keep-picture` writes one), the frame (`--picture-frame`) | `sourcing/make_picture.py` |
| `pins_on_holes` | what `make-picture` says of the picture's pins. True: placed as the build does, they passed `MadePartPictures.misplaced`. False: they failed. Null: not checked, and no pass | `fit` | `sourcing/make_picture.py`, `breadboard/picture_makers.py` |
| convention | a drawing choice that the family file names with its reason and that no datasheet gives (the body colour, the places of the bands, the thin dark outline of a band) | a fact, which has a source in a document | `conventions` of a family |
| `PIN_TOLERANCE_MM` | how far from its hole a picture's pin may lie once the picture is placed by its pins, 1 mm: the holes lie 2.54 mm apart, so a pin 1 mm off belongs to another hole or to none (P1450 L1) | `VIEW_BOX_TOLERANCE_MM`, the picture check's | `breadboard/picture_makers.py` |
| picture's pins | where each pin of a part lies in its top-view picture, `Picture.pins`: {pin: (x, y)} in the picture's mm, keyed by the part's hole names. A kept picture takes its record's frame pins. A picture with pins is placed by them at true scale (`PictureTransform`, P1450) | `pin map` | `breadboard/picture_transform.py`, `breadboard/part_pictures.py` |
| weights | the numbers that tune a router's search (`TrackWeights` also holds clearances and a budget; `JoinWeights`: a pad, a bend, a pad beside another net's trail, a pad beside another net's pin). `TrackWeights` is in the code (P1356) and `JoinWeights` (P1523, `perfboard/join_weights.py`) | cost, which means money; a font weight (`PartCaption.WEIGHT`, `part_captions.py:37`); `matching.WEIGHTS`, the match's word shares, a different thing | `breadboard/wire_routing.py`, `perfboard/join_weights.py` |
| `show-layout`, `plan-layout`, `edit-layout`, `add-surface` | the Operations on a layout: read it, plan it, change it by a layout edit, add a board to it. `show-layout` (P1237, `layout.py show`), `edit-layout` (L3, `layout.py edit`) and `add-surface` (P1500, `layout.py add`) are in the catalogue; `plan-layout` is planned, for P1352's PRs | `show` (`parts.py --show`, a part record, `sourcing/show_part.py:23`), `show-bench`, `show-flow` | planned: `operation_catalogue` |

Words for the editors of the frontend epic ([P1393](https://github.com/xmejkal/spark/issues/1997)). They name screens that are planned.

| Word | Means | Card |
|---|---|---|
| layout editor | the screen that moves parts and joins on a breadboard or a perfboard | [P1397](https://github.com/xmejkal/spark/issues/2001) |
| record editor | the screen that edits one record in the person's store, through one write Operation | [P1407](https://github.com/xmejkal/spark/issues/2019) |
| code editor | the swappable text editor for JSON and code, a ready library behind spark's own wrapper | [P1409](https://github.com/xmejkal/spark/issues/2022) |

Words for a frontend's run ([P1402](https://github.com/xmejkal/spark/issues/2009)), in `spark.core`. A frontend that is not the CLI, the MCP
server or the local server, runs an Operation through them.

| Word | Means | It is not | Where |
|---|---|---|---|
| runner | `CatalogueRunner(registry, outside_for, reporter, policy, tool)`, the Service that runs one Operation from its name and its JSON values: `run(op, values, yes)` gives the full envelope and the diagnostics, and `describe()` the tool list, without what the policy hides | `run_cli`, which runs from an argv and prints; `ProgramRunner`, the Adapter that runs a program | `core/catalogue_runner.py` |
| policy | `RunPolicy`, the Strategy that says what a runner runs: `why_not` gives a refusal or None, `hidden` what `describe()` leaves out, and `make_consent` and `privacy_for` are None or the frontend's. The base refuses nothing. `LocalServerRunPolicy(project)` is the local server's | `Privacy`, which masks; a deploy grant; the App's `OperationRunner`, which runs nothing by policy | `core/catalogue_runner.py` |
| registry | the frontend's slice of the catalogue, op to class: its allow-list. An op off it is not served | `CATALOGUE`, the whole list of every area | the frontend; `operation_catalogue.CATALOGUE` |
| preset | the values a frontend sets itself, the local server's `project`. An Operation that takes no key of it is not served, `describe()` hides its keys, and a NextStep's `argv` and `env` are masked when the policy hands a `privacy_for` | a default, which the Operation's parser fills; a value of the request | `RunPolicy.preset` |
| `not_served` | the core code of a run the frontend does not serve: an op off its list or with no preset key, a path in the values, or a run beyond reads and writes | `refused_no_grant` or `refused_pin`, the bench's refusals; `bad_argument`, a value the Operation cannot take | `core/codes.py` |
| `needs_yes` | the core code of a write sent to the local server's policy with no yes (P1430): ask the person, then send it again with yes true | `not_served`, which no yes changes; a NextStep's `needs_yes`, a step that waits for the person's yes | `core/codes.py` |

Words for a part's gradients ([P1450](https://github.com/xmejkal/spark/issues/2075) L2), in `spark.breadboard`.

| Word | Means | It is not | Where |
|---|---|---|---|
| drawn id | a gradient's id as the renderer writes it in a drawing: `picture-<the first 12 hex of the sha256 of the picture's markup>-<its own id>`. The same markup gives the same id, and two different pictures never share one. The page lets an `id` stand only in this form | the own id | `part_pictures.drawn_id`, `DRAWN_ID` |
| own id | the id a gradient has in its picture's file (`lens`), which `PictureCheck` takes in the form `OWN_ID`. It never stands in a drawing | the drawn id | `part_pictures.OWN_ID` |

Words for a pick in the App ([P1483](https://github.com/xmejkal/spark/issues/2112)), in `screens/` and `spark.layout.json_scene`.

| Word | Means | It is not | Where |
|---|---|---|---|
| pick | the person chooses one part in the viewer, by a click, Space, Enter or an arrow. View state: it is never a record and writes nothing to `.spark/` | "select" or "choose"; a `PartsNeed`'s picked part (a part the person owns) | `screens/src/pick.ts`, `picker.ts` |
| words | `parts[].words` in the scene: the id, the record's whole name and each pin in its hole, written once by Python (`part_words`). The readout, the context message, Tell Claude and Copy all carry it | `steps[].words` is a step's own, the same key on another object | `spark.layout.json_scene` |
| readout | the polite live line under the picture: the shell's label `Picked`, then the part's `words`. Empty when nothing is picked | the step's words box | `shells/app.html`, `screen.ts` |
| Tell Claude | the button that sends the readout's line as `ui/message`; when the host refuses, the App says `Not sent, use Copy`. It needs no server tool, so it is the fallback of any button that would run an Operation on a host with no `serverTools` (P1575) | Copy, which writes the clipboard | `tell_copy.ts` |
| `ContextSink` | the App's seam for what Claude's context hears: `tell(text)`. `HostContextSink` sends `ui/update-model-context`; a test uses `FakeContextSink` | `OperationRunner`, which runs an Operation | `context_sink.ts` |
| `OperationRunner` | the App's seam for running one Operation by name: `run` gives Python's envelope or a refusal, `available()` is true when the host announced `serverTools`, `onChanged` is for a changed record (none fires it yet). `McpHostRunner` sends `tools/call`; a test uses `FakeOperationRunner` | `RunPolicy`; `ContextSink` | `operation_runner.ts` |
| `hostCan` | the bridge's yes or no for a capability the host announced at `ui/initialize` (`serverTools` for the runner) | a tool's `visibility`, which is the server's word on who may call it | `mcp_app_bridge.ts` |
