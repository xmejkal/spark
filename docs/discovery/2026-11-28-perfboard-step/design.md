# The perfboard step and the shared layout parts: architecture design

Card P1352 [#1939](https://github.com/xmejkal/spark/issues/1939), under the epic P1199 [#1747](https://github.com/xmejkal/spark/issues/1747). Written by the architect on 2026-11-28, read at 027ee94c. It builds on the discovery in this folder ([brief.md](brief.md), D1 to D24) and on P1199's [synthesis](../2026-11-26-p1199-layout-core/council/synthesis.md). Tags: E is a file and line read for this design, H is an inference with its source, D is a decision with who and when. Slice tags are faint, as D16 asks: <sub>refactor</sub>, <sub>skeleton</sub>, <sub>drag</sub>, <sub>later</sub>.

The PO's order, 2026-11-28 at 21:58 CET, verbatim: "yeah, go on fully automatically, make the perfboard and breadboard and dragging, the whoel discovery and implementation, refactoring, make it good, also lets disvover and maybe implement the multiple boards in one project topic, also multiple perfboards, etc." It supersedes D5 and D6 (the clock spike first). D24 (P1237 before the perfboard card) and D7 (the text plan is the first done result) stand.

## The short version

- One new area, `scripts/spark/layout`, holds what every hole surface shares. Its library modules import `spark.core` only. `spark.breadboard` keeps the breadboard's rules and pictures, and a new `spark.perfboard` holds the perfboard's.
- The unit is the whole hole: a hole has a name, a cell (column, row) and a group, and a surface has one pitch in mm. A position in mm is derived, never stored. Px stay in three breadboard edges (D, the PO, P1199 D12).
- Seven shared parts, each one small class with one job: `Surface`, `Footprint`, `PartPlacement` over one predicate, `GridSearch`, `JoinRouter` with `Join`, `ConnectedGroups`, and later `StepSheetService`. Three Operations reach them: `show-layout`, `plan-layout`, `edit-layout`.
- A drag is a list of layout edits in hole names. `edit-layout --dry-run` checks it and answers with one sentence for Claude. No Operation exists only for the drag, and the page holds no rule.
- A surface id goes into the layout record, the JSON and the Operations now, because a project already has two surfaces: its breadboard and its perfboard. A controller id goes on each `pins_kept` row. P1367 decides the rest.
- Twelve small PRs reach the first done result, the text and JSON perfboard plan (P1359). Five are byte-neutral, three build P1237, four build the perfboard skeleton.
- Three facts differ from the discovery: P1350 is merged, a perfboard record shape already exists in the store, and the surface kind is an argument, not a setting.

```mermaid
flowchart TB
  subgraph FE["frontends, thin"]
    CLI["layout.py show, plan, edit (--json)"]
    BLD["build-board --keep"]
    PG["page: run-request, dry run only"]
    MCP["MCP later, from input_schema"]
  end
  CAT["operation_catalogue: TABLES gains (layout, LAYOUT)"]
  subgraph OPS["spark.layout Operations, the top of the area"]
    SH["show-layout: reads"]
    PL["plan-layout: reads, writes"]
    ED["edit-layout: reads, writes"]
    SF["surface_for(project, surface id): handed in"]
  end
  subgraph LIB["spark.layout library: whole holes, pitch in mm, imports spark.core only"]
    SU["Surface, Hole, HoleLedger"]
    FP["Footprint"]
    WH["why_not_here and the candidates"]
    PP["PartPlacement: first-fit, spread"]
    GS["GridSearch"]
    JR["JoinRouter, Join"]
    CG["ConnectedGroups, DisjointSets"]
    LE["LayoutEdits, LayoutEditsStore, the two Decorators"]
  end
  subgraph KINDS["surface kinds"]
    BB["spark.breadboard: BreadboardSurface, step order, rails, step jumpers, TrackRouting and TrackWeights, scene, SVG, Wokwi"]
    PB["spark.perfboard: PerfboardSurfaceMaker, PerfboardPlanner, PadLatticeRules and JoinWeights"]
    PCB["PCB draft: a seam only, later"]
  end
  REC["records: board, part shapes in mm, the perfboard's facts.holes"]
  BC["the built circuit's points (one read for both kinds)"]
  CLI --> CAT --> OPS
  PG --> CAT
  MCP --> CAT
  BLD --> OPS
  OPS --> SF
  SF --> BB
  SF --> PB
  BB --> LIB
  PB --> LIB
  PCB -.-> LIB
  REC --> BB
  REC --> PB
  BC --> BB
  BC --> PB
  ED --> LE
```

## 1. The shared layout parts

### The unit

A surface is a lattice. A `Hole` has a name, a cell of two whole numbers and a group. A `Surface` has its holes and one `pitch_mm`. `Surface.at_mm(hole)` is the cell times the pitch plus the surface's first hole in mm. Nothing in `spark.layout` holds a px.

This is P1199's decision (D12, the PO: "a core on whole holes"), and the card's "in mm" is met by the pitch and the derived position. The evidence is P1199's: Wokwi's px are drawing facts (the resistor's legs are 58.8 px where six pitches are 57.6), and one footprint per part and turn explained 9,374 of 9,374 placements [E ../2026-11-26-p1199-layout-core/council/synthesis.md:84, measured there, not repeated here]. Px stay at three edges: the Wokwi geometry reader, the Wokwi diagram, and the scene with its picture router and SVG.

The PCB is a seam only: a tested perfboard's `at_mm` places can seed the PCB draft, which works in free mm from the centre [E scripts/spark/design/board_components.py:143-181, read by P1199; H the link].

### The parts

| Part | Role | Its one job | Module | From today's code | Slice |
| --- | --- | --- | --- | --- | --- |
| `Hole`, `Surface` | Value | the holes, their groups (the holes joined inside the board), the pitch in mm | `layout/surface.py` | `drawing.py:28`, `:106-148` | <sub>refactor</sub> |
| `HoleLedger` | Value with claims | the taken holes of one surface | `layout/surface.py` | `drawing.py:189-217` (`claim_free_group`, `:219-226`, stays breadboard) | <sub>refactor</sub> |
| `Footprint` | Value | a part's pins as whole-hole offsets per turn, the cells its body covers, its body in mm, the pins joined inside it (`contacts`) | `layout/footprint.py` | `spacing.py:10-45`, `drawing.py:319-325`, `part_shape.py:35` | <sub>refactor</sub> |
| `why_not_here(footprint, hole, turn, ledger, allowed)` | function | a code or None: the one rule of "does it fit here" | `layout/placement.py` | `drawing.py:299-317`, and the second copy in `kept_moves.py:186-215` | <sub>refactor</sub> |
| `PartPlacement` | Strategy | `place_all(parts, ledger, allowed)`: where every part goes | `layout/placement.py` | `drawing.py:229-297` | <sub>refactor</sub> |
| `GridSearch` | Service | A* with a budget over any `SearchRules`; counts `expanded` and `cut_short` | `layout/grid_search.py` | `wire_routing.py:252-279`, `:352-358`, `:390-391` | <sub>refactor</sub> |
| `SearchRules` | Strategy | `starts()`, `moves(state)`, `estimate(state)`, `is_goal(state)` | `layout/grid_search.py` | the breadboard's stay in `TrackRouting` | <sub>refactor</sub> |
| `Join(kind, holes, ends)` | Value | one join as the set of holes it touches; kinds `jumper`, `bare-wire`, `bridge` | `layout/joins.py` | `Jumper`, `drawing.py:38` (its `role` and `pill_words` stay a view's) | <sub>skeleton</sub> |
| `JoinRouter` | Strategy | `route(wanted, ledger) -> [Join]` | `layout/joins.py` | `JumperPlacement`, `drawing.py:240-246` | <sub>skeleton</sub> |
| `DisjointSets` | Value | the one union-find in `scripts/spark` | `layout/connected.py` | `drawing_match.py:53-62`, `wiring_steps.py:318-323` | <sub>skeleton</sub> |
| `ConnectedGroups` | Value | the groups that the joins and the contacts connect, and `differences(points)` | `layout/connected.py` | `DrawnNets`, `drawing_match.py:36-93` | <sub>skeleton</sub> |
| `LayoutEdits`, `LayoutEditsStore` | Value, Store | the edits of every surface in `.spark/layout-edits.json` | `layout/layout_edits.py` | none today; replaces `kept_moves.py` | <sub>skeleton</sub> |
| `EditKeepingPartPlacement`, `EditKeepingJoinRouter` | Decorator | claim each edit first through the predicate, then hand the rest on | `layout/layout_edits.py` | `kept_moves.py:158-230`, `:262-310` | <sub>skeleton</sub> |
| `StepSheetService`, `SurfaceSheet` | Service, Strategy | the sheet's shared steps, and one kind's words and drawings | `layout/step_sheet.py` | `sheet.py:119-260`, `:476-515` | <sub>later</sub> |

```mermaid
classDiagram
  class Surface {
    <<Value>>
    kind
    holes
    pitch_mm
    at_mm(hole)
    neighbours(hole)
  }
  class Footprint {
    <<Value>>
    pins per turn
    covered per turn
    body_mm
    contacts
  }
  class PartPlacement {
    <<Strategy>>
    place_all(parts, ledger, allowed)
  }
  class GridSearch {
    <<Service>>
    find(rules, budget)
    expanded
    cut_short
  }
  class SearchRules {
    <<Strategy>>
    starts()
    moves(state)
    estimate(state)
    is_goal(state)
  }
  class JoinRouter {
    <<Strategy>>
    route(wanted, ledger)
  }
  class Join {
    <<Value>>
    kind
    holes
    ends
  }
  class ConnectedGroups {
    <<Value>>
    net_of(group)
    differences(points)
  }
  PartPlacement <|-- FirstFitPartPlacement
  PartPlacement <|-- SpreadPartPlacement
  PartPlacement <|-- EditKeepingPartPlacement
  JoinRouter <|-- StepJumperJoinRouter
  JoinRouter <|-- PadLatticeJoinRouter
  JoinRouter <|-- EditKeepingJoinRouter
  SearchRules <|-- TrackRules
  SearchRules <|-- PadLatticeRules
  PadLatticeJoinRouter ..> GridSearch
  TrackRouting ..> GridSearch
  TrackRules ..> TrackWeights
  PadLatticeRules ..> JoinWeights
  JoinRouter ..> Join
  ConnectedGroups ..> Join
  PartPlacement ..> Footprint
  PartPlacement ..> Surface
```

### The Surface

`Surface(kind, holes, pitch_mm)` is the shared Value. A group is the holes joined inside the board, as the code's docstring already says for both boards [E scripts/spark/breadboard/drawing.py:107-110]. On a breadboard a group is a row of five or a rail. On a perfboard it is one pad, or a rail where the board has one: the FIT0193's record lists two rails of 34 holes [E the store's shelf/dfrobot-fit0193.json, `facts.holes.rails`, read 2026-11-28].

- `BreadboardSurface(Surface)` stays in `spark.breadboard`. It holds what only a breadboard has: `terminal`, `rails`, `letters_y`, `top_letters`, `by_gap`, `body_gap_columns` and each hole's px [E drawing.py:113-138].
- `PerfboardSurfaceMaker` in `spark.perfboard` makes a `Surface` from a record's `facts.hole_pitch_mm` and `facts.holes` (the grid's columns, rows and first hole in mm; the rails). It names each hole by the board's own print where the record gives it (D18), else by column and row numbers.
- Three shared pieces fail today on a surface with no row letters [E scripts/spark/breadboard/spacing.py:102, wire_routing.py:121, breadboard_scene.py:114]. Each stays breadboard-only: `tall_module_row` becomes part of the breadboard's `allowed` filter, and `TrackGrid` and `SceneGrid` stay in the breadboard's picture.

### The Placer

- The seam is `place_all(parts, ledger, allowed)` (P1199 synthesis S2). A perfboard has no step order, so the strategy owns the order.
- One helper yields the legal candidates in rank order through `why_not_here`. `FirstFitPartPlacement` takes the first. `SpreadPartPlacement` (the perfboard's roomy default, P1199 D7) takes the cheapest by whole-number scores, ties by rank, with no seed.
- `allowed` is the surface kind's own filter, handed in. The breadboard's holds the column bound `after`, the pinned row, the body gap, the tall module's row and the P412 rule that each pin's group keeps a free hole [E drawing.py:276-291, :313-317]. The perfboard's holds "the body lies inside the board" and "every lead is on the pitch". The P412 rule does not go to the perfboard as it is: a group of one hole has no free hole, and one trial refused every part [H brief.md ★C10, one in-memory trial]. Its perfboard form is spike P1239's to measure.
- A goal is a member of the one setting `layout-placement`, never a second axis. A placement scored by a quick route (the routing spike's advice) is a later member of the same seam.
- A part whose leads are off the pitch is refused with a code that names the fact. The JST PH speaker terminal has a 2.0 mm pitch [H brief.md C28; E P1199 ★C14].

### The Router

- `GridSearch.find(rules, budget)` is the loop that names no breadboard word today: the heap, the closed set, the parents and the budget [E wire_routing.py:263-279]. The start legs [E :256-261], the goal test [E :270] and the estimate [E :281-290] are breadboard rules inside or beside that loop, so they move into `TrackRules` (`starts`, `is_goal`, `estimate`) with `_moves` [E :292-318].
- The lift keeps the heap tuple `(f, g) + state` and the push order, because `cut_short` and `expanded` depend on the tie order [E wire_routing.py:261, :276; tests/test_wire_routing.py:194-196]. A mutation row already plants the tie-break [E git 5a34a98a].
- The weights are one named Value per router: `TrackWeights` for the breadboard's picture router and `JoinWeights` for the perfboard's join router. They share no field, so one class for both would be a bag.
  - `TrackWeights` holds today's numbers as defaults: cell 1, outside 2, beside a line 2, bend 4, cross 6, most bends 4, fallback bends 8, band 4, leg clearance 2.5 px, end clearance 5.8 px, budget 60000 states [E wire_routing.py:210-220]. Its `tries()` is computed from its own numbers, because `TRIES` is built once when the class body runs [E :214].
  - `is_beside_an_end` reads `TrackRouting.END_CLEARANCE_PX` from a module function [E wire_routing.py:175]. It takes the clearance as an argument after the move, with the Value's default.
  - `JoinWeights` (names H, values from spike P1239): a pad of bare wire, a bridge, a bend, a pad beside another net, a jumper's fixed part and its part per pitch, the budget. A bare wire never crosses on the back; that is a rule in `PadLatticeRules`, not a weight [H brief.md ★C16, one hobby guide; C29].
- The word is "weights". "Cost" means money in spark's rules [E brief.md C27].
- `PadLatticeRules` needs two things the breadboard's rules do not: a goal of any pad already in the net, and the insulated jumper as one more edge of the same search [H tech-lead TL2-17]. Then one search picks bridge, bare wire or jumper by weight.
- The breadboard's picture router stays in its scene, in px. On a breadboard the join is the jumper's two holes and the drawn way is a picture. On a perfboard the route is the join.

### The joins and the same-pins check

- Today the check joins only the two groups of each jumper [E scripts/spark/breadboard/drawing_match.py:44-45]. A bare wire joins every pad it lies on. So `ConnectedGroups` takes each `Join` as a set of holes and unions all of them.
- A part's inside contacts come from Wokwi's `joined_pins` today [E drawing_match.py:47]. A perfboard part has no Wokwi geometry, so the `Footprint` carries `contacts`, filled by its source: Wokwi's file for a Wokwi part, the record for a record part. Boards already have `physical.header.joined_pads` with one reader [E scripts/spark/records/board_pads.py:38-42].
- `DisjointSets` is the one union-find. `wiring_steps.points` uses it too [E scripts/spark/breadboard/wiring_steps.py:311-323]. The scene's `_joined_groups` asks another question (which groups join anything) and stays a call on `ConnectedGroups`, not a merge of three jobs [E breadboard_scene.py:249-256; H brief.md ★C18].
- The check's three codes are hyphenated strings [E drawing_match.py:18-20]. They become `Code` objects in snake_case in `layout_codes`, once, with docs/guide/agents/scripts.md in the same PR. This is a public change for agents (open question Q2).
- The check has no off switch and no setting.

### The Sheet and the drawing

- For the first done result no sheet and no picture is needed (D7). The plan prints as text and JSON.
- What the perfboard needs from `sheet.py` at once is the read of the build: `_read_build` and its freshness check [E scripts/spark/breadboard/sheet.py:235-253], and from `wiring_steps.py` the ends and the points [E wiring_steps.py:44-50, :311-340]. They move to one module that both kinds import, in `spark.design`, which already imports `spark.records` and `spark.sourcing`. The breadboard's step model (`Anchor`, `RowAnchor`, `RailAnchor`, `BreadboardSteps`) stays [E wiring_steps.py:70-192].
- The step sheet becomes `StepSheetService` with a `SurfaceSheet` per kind when the perfboard's first sheet is built, not before <sub>later</sub>. `sheet.py` has 515 lines and 18 imports.
- The drawing: the scene maker's shared parts (captions, part pictures, pad labels through `LabelMeasure`) serve a perfboard scene; the board marks, the track router and both renderers are the breadboard's [E breadboard_scene.py:194-209]. The perfboard's two faces use the part pictures without pins and with soldered vias (D-e), the back mirrored left to right, with a line that says how to turn the board (D13) <sub>later</sub>.

### What moves where, and what stays breadboard-only

| Today | Goes to | Note |
| --- | --- | --- |
| `drawing.py:543-599`: `WokwiBreadboardDiagram`, `_round_px` | `breadboard/wokwi_diagram.py`, `round_px` public | frees room: `drawing.py` has 599 of 600 lines [E `wc -l`, tools/measure.py:242] |
| `drawing.py:28`, `:106-148`, `:189-217` | `layout/surface.py` | the breadboard's facts stay in `BreadboardSurface` |
| `drawing.py:229-325` | `layout/placement.py`, `layout/footprint.py` | the breadboard's bounds become its `allowed` |
| `wire_routing.py:252-279`, `:352-358`, `:390-391` | `layout/grid_search.py` | tuples and push order kept |
| `wire_routing.py:210-220` | `TrackWeights` in `wire_routing.py` | stays breadboard |
| `drawing_match.py:36-93` | `layout/connected.py` | `DrawnNets` becomes the breadboard's thin caller |
| `sheet.py:235-253`, `wiring_steps.py:44-50`, `:305-340` | one module in `spark.design` | the destination's name is its PR's plan |
| `kept_moves.py` (340 lines) | goes; its Wokwi reader stays as an importer at the edge | P1199 D4 |

Stays breadboard-only: `BreadboardPlanner` with its step order, resistor pass and rail seating [E drawing.py:328-455], `spacing.py`, `rails.py`, `TrackGrid`, `TrackRouting`'s rules, `LaneJumperRouter`, `BoardMarks`, both renderers, `BreadboardSteps`, `bench_changes.py`.

### The Operations and the interfaces

| Op | CLI | Arguments | Effects | Answers |
| --- | --- | --- | --- | --- |
| `show-layout` | `layout.py show` | `--project`, `--surface`, `--json` | `reads` | the surface (kind, holes across and down, pitch in mm, each hole's name and place in mm), each part (pin, hole, turn, its holes, placed by spark or by an edit), each join (kind, every hole, its ends), each edit, kept or its code |
| `plan-layout` | `layout.py plan` | `--project`, `--surface`, `--board RECORD` (a perfboard; the person picks it each time, D9), `--goal`, `--dry-run` | `reads`, `writes` | the plan, and for a perfboard `board`, `parts`, `joins`, `weights`, `pins_kept` and `cut` in holes and mm |
| `edit-layout` | `layout.py edit` | `--project`, `--surface`, `--part ID --pin PIN --hole HOLE --turn`, `--join END END --holes HOLE...`, `--edits FILE` (a payload), `--clear`, `--dry-run` | `reads`, `writes`; with `--dry-run` only `reads` | each refusal as a Finding with its code, the joins that change, `tell`, and the next step |

- The table is `OPERATIONS` in `spark/layout/layout_operations.py`, and `TABLES` gains `("layout", LAYOUT)` [E scripts/spark/operation_catalogue.py:27-28]. The catalogue's tests pin that every Operation is in it and builds with no argument [E tests/test_operation_catalogue.py:114, :122].
- Each Operation takes `surface_for` in its constructor, with the real builder as default. The builder is the one place that lists the surface kinds, so the library never imports a kind.
- `breadboard.py` parses its own arguments and calls `sheet.write` [E scripts/breadboard.py:22-25], and the build calls `sheet.write` too [E scripts/spark/build/kept_files.py:267]. Both become thin over the layout Operation's library when the sheet Service is built <sub>later</sub>.
- A new package cycle is not allowed. Two exist: breadboard and build [E bench_changes.py:26, kept_files.py:16], and breadboard and sourcing [E sheet.py:20]. `spark.layout` imports neither, and a test pins that direction as the catalogue's does.
- The journey: the perfboard is a greyed step today [E scripts/spark/flow/flow_codes.py:573-577]. The PR that lands the text plan updates the README's table and `tools/journey.py`.

### Settings (name, default, layer)

| Choice | Setting | Default | Layer |
| --- | --- | --- | --- |
| how parts use the board | `layout-placement`: `first-fit`, `spread`, later `smallest` | `first-fit` on a breadboard, `spread` on a perfboard (P1199 D7) | project, then user; `--goal` for one run |
| the join router | `layout-join-router`: `step-jumpers`, `pad-lattice` | the surface kind's own | project |
| the breadboard picture router's weights | `breadboard-track-weights` | `TrackWeights()`, today's numbers | spark (a code default) |
| the perfboard join router's weights | `perfboard-join-weights` | `JoinWeights()`, from spike P1239 | spark (a code default) |
| how the dev board sits | `perfboard.board_mount`: `headers`, `direct`, `off-board` | `headers` (D8, the PO's word for the name) | project |
| the breadboard's wire drawing | `breadboard-wire-drawing`: `track`, `lane` | `track` | spark |
| a part's lead span by kind | a table in code, each row marked assumed | none until a source is read | spark |
| which perfboard | no setting: `--board`, required (D9) | none | one run |
| which surface | no setting: `--surface` | `breadboard` | one run |
| the keep of edits, the same-pins check | no setting | always on | none |

Until P1194 #1740 gives the layers, each default is a constructor default in code. That meets the PO's "at least as constants in the code" and not yet the layers rule; the rows go to #1740.

## 2. The drag model

One model for both editors (D11). A drag never becomes px and never becomes a rule in the page.

1. **The editor draws what `show-layout --json` gives.** The scene holds each hole's name and place in mm, each part's holes and each join's holes. The page turns mm into its own px. It snaps a dragged part to a named hole and knows nothing else.
2. **A drop makes a layout edit, a fact in hole names.** `PartEdit(part, pin, hole, turn)` or `JoinEdit(ends, holes)`, the same Values that `edit-layout` takes on the CLI. A part is keyed by its component name. A join is keyed by its two ends, never by its step number, which renumbers; this reuses the step key spark already has [E scripts/spark/breadboard/bench_changes.py:14-16, :57-60].
3. **One Operation judges it.** `edit-layout --dry-run --edits FILE --json` runs `why_not_here` for each edit, plans again with the edits, and answers with: each refusal as a Finding with its code; `changed`, the joins whose holes differ, by their ends; and `tell`, one sentence for Claude.
4. **The first slice is that sentence with Copy** (P1360) <sub>drag</sub>. `tell` names the job and the place in the words the board prints, for example: "Move the buzzer to e12 on the breadboard, turned 90: 3 jumpers change." The words are a constant in `layout_codes`, filled with facts. The answer's next step is the same command without `--dry-run`, which Claude runs ("Spark plans, Claude changes", D-b).
5. **The edit survives a rebuild** through P1237's record and Decorators: `.spark/layout-edits.json` is the only kept layout record (P1199 D4), and only edited parts and joins stay in place (P1199 D6).

```mermaid
sequenceDiagram
  participant P as Person
  participant E as Editor (page)
  participant R as run-request
  participant O as edit-layout
  participant C as Claude
  P->>E: drags the buzzer onto e12
  E->>R: edit-layout, values {surface, edits}, dry run forced
  R->>O: run, effects reads
  O-->>R: findings, changed, tell
  R-->>E: the answer row
  E->>P: "Ask Claude" with the sentence and Copy
  P->>C: pastes the sentence
  C->>O: layout.py edit ... --dry-run, then without it
  O-->>C: the edit is in .spark/layout-edits.json, the plan is made again
```

The interfaces, CLI first:

- **CLI and agents**: `layout.py edit --edits drag.json --dry-run --json`. This is the whole feature. spark's commands, skills and agents name it and its next step.
- **The page**: it sends the edits through its `RequestChannel` [E scripts/spark/flow/page_script.js:128-133]. run-request must then carry values for an allow-listed Operation, checked by that Operation's own `input_schema()`. The PO decided this (P1199 D5), and it changes the rule "The values of the step come from spark's own offers, never from the request" [E scripts/spark/flow/run_request.py:4-5, :46], which P1082 #1587 owns. For the first slice the page's run forces the dry run, so a page never writes a layout.
- **The sentence's box** exists: "Ask Claude", "Copied: paste it in Claude Code." [E scripts/spark/flow/flow_codes.py:364, page_sections.py:374-381]. Today it words the next step; the drag reuses the box, not the offer table.

`edit-layout` keeps `--dry-run`, the word of P1237's card and of P1199's synthesis. The brief's D-q7 said "dry run, then `--apply`"; one word must win, and the filed card's does.

## 3. Room for more surfaces and more controller boards

P1367 [#1960](https://github.com/xmejkal/spark/issues/1960) studies this, and its branch holds no text yet [E `git log p1367-multi-board-discovery`, equal to main]. This design decides none of it. It names two seams.

**The surface id.** A project has two surfaces even with one board: the breadboard it was tested on and the perfboard it is soldered on. So the id is needed now, not only for P1367.

- The layout record: `{"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "parts": [...], "joins": [...]}, "perfboard": {"kind": "perfboard", "board": "<record id>", "parts": [...], "joins": [...]}}}`. A second perfboard is one more key.
- `Layout`, `show-layout`'s JSON and every Operation's `--surface` carry the id. A hole name is unique inside its surface.
- A join belongs to one surface. A link between two surfaces (a cable between two perfboards) would be a new join kind whose ends lie on two surfaces. P1367 decides whether it exists.

**The controller id.** Today one controller is a constant in two places: `THE_BOARD = "board"` [E scripts/spark/breadboard/wiring_steps.py:33] and the circuit's "Mcu" [E scripts/spark/breadboard/sheet.py:41]. One requirements file names one board [E scripts/spark/design/loader.py:307, :466], and the build keeps one `firmware/pins.py` [E scripts/spark/build/kept_files.py:27].

- `spark.layout` imports neither constant. A controller is a part with an id, like any other.
- Each row of `pins_kept` names its controller: `{"controller": "board", "signal": ..., "pad": ...}`.
- Whether two ESP32 boards are two requirements files, two firmware folders and two pin maps is P1367's.

**What leaving them out would cost.** Without the surface id: a schema 2 of the layout record with a migration, a changed `show-layout` JSON (an agents' contract with docs and tests), and a new argument on three Operations. Without the controller id: a changed `pins_kept` shape, and a sweep of `spark.layout` if it had special-cased the board. With them: one dict level and one key, both written in PR 8 and PR 12.

## 4. The stages: an ordered list of PRs

Each PR is small. "9 of 9" means `tests.test_golden_breadboard` keeps all nine files byte for byte [E tests/golden-breadboard/, 9 files]. Builders run only the touched modules' tests; the hook runs the rest.

```mermaid
flowchart LR
  A["1-3: dry-outs in the breadboard area"] --> B["4-5: the layout area, whole holes"]
  B --> C["6-8: the check, the read, P1237's edits and Operations"]
  S["P1239 spike, scratch only"] --> D
  C --> D["9-12: the perfboard skeleton, first done"]
  D --> E["13-14: the drag's sentence"]
  D --> F["later: faces drawn, sheet, page station"]
```

| # | PR | Card | Bytes or tests |
| --- | --- | --- | --- |
| 1 | The Wokwi renderer and `round_px` leave `drawing.py` for `breadboard/wokwi_diagram.py` | P1357 #1946 | 9 of 9; a grep finds no `_round_px` [E wire_routing.py:27 imports it today] |
| 2 | `TrackWeights` as one Value in `wire_routing.py`, `tries()` derived, `is_beside_an_end` takes the clearance | P1356 #1945, PR 1 | 9 of 9; tests/test_wire_routing.py with `cut_short` equal; one test pins each default; one test changes `most_bends` and reads the tries |
| 3 | `GridSearch` and `SearchRules` in `layout/grid_search.py`; `TrackRules` keeps the breadboard's rules; the area's import-direction test | P1356 #1945, PR 2 | 9 of 9; `expanded` and `cut_short` equal on every fixture; the tie-break mutation row |
| 4 | `Hole`, `Surface`, `HoleLedger` to `layout/surface.py`; `BreadboardSurface` keeps the breadboard's facts and px | new N-A (or P1237 #1790, PR 1) | 9 of 9; tests/test_breadboard_layout.py |
| 5 | `Footprint`, `why_not_here`, the candidates, first fit on whole holes; kept moves call the same predicate; rail ties by rank | P1237 #1790, PR 2 | 9 of 9; a kept test of P1199's check: each fixture part and turn gives the same holes as today's px |
| 6 | `DisjointSets` and `ConnectedGroups`; joins as sets of holes; the codes as `Code` objects; scripts.md | P1355 #1944 | 9 of 9; tests/test_breadboard_match.py; a test with a three-hole join over another point's pad; a grep finds one union-find |
| 7 | The built circuit's read and its points move to one module in `spark.design` | new N-B | 9 of 9; tests/test_breadboard_steps.py, tests/test_breadboard.py |
| 8 | `LayoutEdits` with the surface id, its Store, the part Decorator, `show-layout`, `edit-layout`, `layout.py`, the catalogue row, the docs | P1237 #1790, PR 3 | 8 of 9, the rebuild golden's diff read in the PR (P1199 D13); tests/test_operation_catalogue.py; an edit survives a rebuild on the FireBeetle full board |
| - | The spike: Perfboard Designer's licence and router read first (D12), then a scratch pad-lattice search on the console's parts against a pass line set before the run | P1239 #1792 | no tree code; its finding gives `JoinWeights`' defaults and the free-hole rule's form |
| 9 | The perfboard's hole facts: one Operation with a dry run writes `facts.hole_pitch_mm` and `facts.holes`, each with its origin, in the shape the FIT0193's record has | P1358 #1948 | its `--json`; a record with no hole facts is refused by a code, never filled in |
| 10 | `spark.perfboard`: `PerfboardSurfaceMaker`, `SpreadPartPlacement`, the perfboard's `allowed`; `plan-layout --surface perfboard` prints `board`, `parts` and `cut` | P1359 #1949, PR 1 | a golden text plan; same input, same bytes; an off-pitch part refused by its code |
| 11 | `PadLatticeRules`, `JoinWeights`, `PadLatticeJoinRouter`, `PerfboardPlanner` (power nets first) | P1359 #1949, PR 2 | no search cut short on the fixtures; a planted short is caught by `ConnectedGroups`; each net joined or named by a code |
| 12 | The plan's `joins`, `weights` and `pins_kept` in text and JSON; the docs, the journey table and `tools/journey.py` | P1359 #1949, PR 3 | the same-pins check passes on the console; `pins_kept` equals `pins.py`; tests/test_journey.py. **The first done result (D7).** |
| 13 | `edit-layout --dry-run --edits` answers `changed` and `tell` on both surfaces; the commands, skills and agents name it | P1360 #1950, PR 1 | one test per surface; the sentence is a constant filled with facts |
| 14 | The page: run-request carries values for `edit-layout` with the dry run forced; a drag on the picture; the sentence with Copy | P1360 #1950, PR 2, with new N-F and P1082 #1587 | tests of run-request's refusals; the page looked at in Chrome against the canvas's LayoutDrag artboard |

After the first done result, one line each <sub>later</sub>: the perfboard's two faces (N-D); the step sheet Service with the perfboard's sheet (N-E); the build and `breadboard.py` through the Operation, and `kept_moves.py` gone (N-G); join edits and the Wokwi importer (a line in P1199); the `smallest` goal and a second routing pass, only if the spike asks (N-H); the page's station (P275); one half-pitch grid (N-C).

Order rules:

- PRs 1 to 7 change no behaviour, so each takes one refuter. PRs 8 to 14 add logic: one lens and the refuter. PR 14 changes an interface rule, so it adds the architecture lens.
- P1353 #1940 and P1351 #1938 are in Ready and change `wire_routing.py`. Never two open PRs on that file. PRs 2 and 3 land first if they are pulled first, since they move no route; otherwise they rebase.
- D24 holds: PR 8 lands before PR 10. PR 9 and the spike need no tree code from PRs 1 to 8 and can run beside them.

## 5. Risks, claims and open questions

### Risks

| # | Risk | What limits it |
| --- | --- | --- |
| R1 | PR 5 is the unit change, and no whole-hole planner has run end to end (P1199's A2) | it changes the unit alone; 9 of 9 is its gate; P1199's scratch check becomes a kept test |
| R2 | The lift of the search moves a tie and changes `cut_short` or a route | tuples and push order kept; the counters pinned on every fixture; the mutation row |
| R3 | The pad-lattice search does not join the console within the budget, or needs many jumpers | the spike runs before PR 11 with a pass line set first; a second pass is a later member of the same seam |
| R4 | The perfboard's free-hole rule has no measured form (C10, C28) | the spike measures it as a weight along a run; PR 11 takes its numbers |
| R5 | A join plan joins two nets | the check reads every hole of every join; a planted-short test in PR 11 |
| R6 | The console project does not exist when PR 10 is ready (D20: made during the walk) | Q4 |
| R7 | The page slice waits on P1082's rule change | the CLI slice (PR 13) is whole without it |
| R8 | The 8 GB Mac: twelve PRs in one lane | one lane session, at most two test agents, one push slot |
| R9 | He may not solder soon (A1, accepted by D4) | PRs 1 to 8 serve the breadboard by themselves |

### Claims a decision rests on

- E · P1350 is merged; its code is in `wire_routing.py` (`END_CLEARANCE_PX`, `is_beside_an_end`) · scripts/spark/breadboard/wire_routing.py:169-175, :218; #1937 closed. So the discovery's "nothing moves before P1350 merges" no longer blocks.
- E · `drawing.py` has 599 lines, and the cap is 600 · `wc -l`, tools/measure.py:242.
- E · The search loop, its start legs, goal test and estimate · wire_routing.py:252-290.
- E · The weights are class attributes, and `TRIES` is built at class time · wire_routing.py:210-220.
- E · The check joins two groups per jumper and reads Wokwi's `joined_pins` · drawing_match.py:44-51.
- E · The plan ends in the join seam, and the sheet checks the layout before any scene · drawing.py:371-372, sheet.py:300-314.
- E · First fit's rules, and the free-hole rule · drawing.py:265-317.
- E · The breadboard area has no Operation; two callers of `sheet.write` · operation_catalogue.py:27-28, scripts/breadboard.py:25, kept_files.py:267.
- E · run-request takes no values from the request and allows three Operations · run_request.py:4-5, :46.
- E · The "Ask Claude" words and box · flow_codes.py:364, page_sections.py:374-381.
- E · A step is keyed by its subject, a join by its ends · bench_changes.py:14-16, :57-60.
- E · One controller as a constant, one board per requirements file, one `pins.py` · wiring_steps.py:33, sheet.py:41, loader.py:307, kept_files.py:27.
- E · A perfboard record shape exists in the store, and no code reads the kind · the store's shelf/dfrobot-fit0193.json (`kind`, `facts.hole_pitch_mm`, `facts.holes`); a grep of `scripts/` for "perfboard" finds only flow_codes.py:576.
- E · The two blue boards are drawer entries whose hole counts are in prose only · the store's two drawer files, read 2026-11-28.
- E · `spark.design` already imports `spark.records` and `spark.sourcing` · a grep of scripts/spark/design/*.py.
- H · One footprint per part and turn explains every placement; rail ties by rank keep 9 of 9 · P1199 synthesis:84-85, measured there.
- H · The goldens print none of the check's three codes · council/architecture.md:179.
- H · The join kinds and their rules · brief.md ★C16, one hobby guide.
- D · A core on whole holes; edits only in `.spark/layout-edits.json`; only edited parts stay; roomy by default · the PO, 2026-11-26, P1199 D12, D4, D6, D7.
- D · Text and JSON plan first; headers as a setting; he picks the board; both editors at once; P1237 first · the PO, 2026-11-28, D7, D8, D9, D11, D24.
- D · A page's request carries values for an allow-listed Operation · the PO, 2026-11-26, P1199 D5.
- D · Start now · the PO, 2026-11-28, 21:58 CET.

### Open questions for the PO

Each has a recommendation. None blocks PRs 1 to 7.

- **Q1 · May the perfboard's text plan land before `edit-layout`?** Decides whether PR 8 stays before PR 10 (D24). (a) recommended: keep D24, since PR 8 is one PR and the drag needs it · (b) relax it for `edit-layout` only, so the first done result comes one PR sooner.
- **Q2 · May the same-pins check's three codes change for agents** (`not-joined` to `not_joined`, and the two others)? Decides PR 6. (a) recommended: change once, with scripts.md · (b) keep the old strings as they are and add the new ones beside them.
- **Q3 · Is the surface an argument and not a setting?** Decides a row on #1740: P1199's council named `layout-surface` a setting. (a) recommended: `--surface`, because a project has its breadboard and its perfboard at once · (b) keep the setting.
- **Q4 · Which fixture pins the text plan before the walk makes the console?** Decides PR 10's tests (D20, D21). (a) recommended: a fixture from the console's parts as soon as P1361 has a requirements file, and button-light beside it from the start · (b) wait for the walk.
- **Q5 · Are your boards' rails and edge pads joined inside the board?** Decides the groups of the FIT0193's two rails and the blue boards' oblong edge pads. (a) recommended: plan on the grid only and leave rails and edge pads out until a continuity check or a source says, with its origin · (b) you check one board with a multimeter now.
- **Q6 · A part off the pitch, such as the 2.0 mm speaker terminal:** refuse it, or plan a 2.54 mm terminal in its place? Decides PR 10's refusal. (a) recommended: refuse with a code, and the sentence names a 2.54 mm terminal as the way out · (b) spark swaps it.

Delegated, not for the PO: `--dry-run` for `edit-layout`; the names `GridSearch`, `SearchRules`, `TrackWeights`, `JoinWeights`, `ConnectedGroups`, `DisjointSets`; the destination module of PR 7; the join's key.

## Decisions of this design, each with its reason and the option rejected

1. Whole holes with a pitch in mm, mm derived. Reason: the PO's P1199 D12 and its measurements. Rejected: mm floats in the core (P1199 measured goldens changing), and px in the core.
2. `spark.perfboard` as a sibling of `spark.breadboard` over `spark.layout`. Reason: neither kind imports the other. Rejected: the perfboard inside `spark.breadboard`, and a perfboard area that shares only the search (near-duplicates of the check and the sheet).
3. One weights Value per router. Reason: the two share no field. Rejected: one class for both.
4. A bare wire that never crosses is a rule, not a very large weight. Reason: a weight can be outbid; a rule cannot. Rejected: the routing spike's `BARE_CROSS` number.
5. The drag's sentence is `edit-layout`'s dry run, not a new Operation. Reason: one predicate, one plan, nothing twice. Rejected: a `describe` Operation beside it, and a sentence written by the page's script (no CLI path).
6. The page's first drag slice only reads. Reason: "Spark plans, Claude changes". Rejected: a drop that applies at once.
7. The surface is `--surface` and a key in the record. Reason: two surfaces exist per project today. Rejected: the setting `layout-surface`.
8. The perfboard's facts reuse the record shape already in the store. Reason: records grow by need, one fact in one place. Rejected: a new block of holes across, holes down and pitch on the drawer entry beside it.
9. No default perfboard: `--board` is required. Reason: D9, and a null is not a value. Rejected: P1199's `perfboard-pick` (the smallest that fits).
10. The build's read moves to `spark.design` before the perfboard reads it. Reason: the perfboard must not import the breadboard's sheet. Rejected: `spark.perfboard` importing `spark.breadboard.sheet`.
11. D24 kept, P1237 as three small PRs. Reason: his decision, and the drag needs the record. Rejected: the perfboard first.
12. The sheet Service waits for the perfboard's first sheet. Reason: a part with one caller is a guess at its shape. Rejected: the whole shared area first.

## What this design did not check

- No test and no scratch run. Byte-neutral is each PR's gate, not a result here.
- P1199's measurements (the footprint check, the rail ties, the round trip). Cited only.
- Whether `wiring_steps.wiring` splits cleanly between the points and the breadboard's steps (lines 417 to 455 were not read).
- Whether a part record's contacts fit `Footprint.contacts`; only the board's `joined_pads` reader was read.
- `part_captions.py`, `part_pictures.py`, `label_measure.py`, `board_marks.py`, `svg_diagram.py` and `kept_moves.py` line by line.
- The canvas artboards (Perfboard, LayoutPerfboard, LayoutDrag) and the console's parts; C28's numbers come from the brief.
- Perfboard Designer's licence and router, perfwire and stripboard-py: the spike's job.
- Whether the FIT0193's rails and the blue boards' edge pads are joined inside the board.
- The refuter's and the lenses' files beyond the brief's summary of them, and the user lens's JSON keys beyond `pins_kept`.
- P1082 #1587's current state, and what P1194's layers will be.
- No council has reviewed this design.
