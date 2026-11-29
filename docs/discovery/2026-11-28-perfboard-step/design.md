# The perfboard step and the shared layout parts: architecture design

Card P1352 [#1939](https://github.com/xmejkal/spark/issues/1939), under the epic P1199 [#1747](https://github.com/xmejkal/spark/issues/1747). Written by the architect on 2026-11-28, read at 027ee94c, revised the same night after the design council, and revised once more after the refuter's Round 2 and the delegated council's answers. It builds on the discovery in this folder ([brief.md](brief.md), D1 to D24) and on P1199's [synthesis](../2026-11-26-p1199-layout-core/council/synthesis.md). Tags: E is a file and line read for this design or by the council, H is an inference with its source, D is a decision with who and when, and a D marked "delegated" is an answer of the delegated council, the PO's to change. Slice tags are faint, as D16 asks: <sub>refactor</sub>, <sub>skeleton</sub>, <sub>drag</sub>, <sub>later</sub>.

The PO's order, 2026-11-28 at 21:58 CET, verbatim: "yeah, go on fully automatically, make the perfboard and breadboard and dragging, the whoel discovery and implementation, refactoring, make it good, also lets disvover and maybe implement the multiple boards in one project topic, also multiple perfboards, etc." It supersedes this discovery's D5 and D6 (the clock spike first). The team also reads it as superseding P1199's D3 ("after the MVP"); that reading is his to change. D24 (P1237 before the perfboard card) and D7 (the text plan is the first done result) stand.

## The short version

- One new area, `scripts/spark/layout`, holds what every hole surface shares. Its library modules import `spark.core` only. `spark.breadboard` keeps the breadboard's rules and pictures, and a new `spark.perfboard` holds the perfboard's.
- The unit is the whole hole: a hole has a name, a cell (column, row) and a group, and a surface has one pitch in mm. A place in mm comes from the cell, except for a hole that lies off the lattice, which keeps its own offset. Px stay in the breadboard's edges (D, the PO, P1199 D12).
- The shared parts, each one small class with one job: `Surface`, `Footprint`, `PartPlacement` over one predicate, `JoinRouter` with `Join`, `ConnectedGroups`, the layout record with its two Decorators, later `GridSearch` and `StepSheetService`. Three Operations reach them: `show-layout`, `plan-layout`, `edit-layout`.
- A drag is a layout edit in hole names. The page fills spark's own command template with the dropped names and shows it under "Ask Claude" with Copy. Claude runs `edit-layout --dry-run`, then the write. One hop, no request, no rule in the page.
- A surface id, apart from the surface's kind, goes into the layout record, the JSON and the Operations now, because a project already has two surfaces. One entry is one board that holds the whole circuit. No controller id is written in any record: a controller board is a project folder (P318 option A, delegated).
- Eighteen small PRs (1 to 17, with 12b) reach the first done result, the text and JSON perfboard plan on button-light (P1359). The console is the second fixture and stays the example he reads (D20, D22). The drag follows in three more.
- Four facts differ from the discovery: P1350 is merged, a perfboard record shape and its writer (`fact-set`) already exist, the surface is an argument and not a setting, and the search is lifted only when its second caller is known.
- The delegated council answered Q1 to Q6 on 2026-11-28. Each answer is a D row in section 5 (DC1 to DC6), delegated and the PO's to change.

```mermaid
flowchart TB
  subgraph FE["frontends, thin"]
    CLI["layout.py show, plan, edit (--json)"]
    BLD["build-board --keep"]
    PG["page: draws the scene, fills spark's template for Copy"]
    MCP["MCP later, from input_schema"]
  end
  CAT["operation_catalogue: TABLES gains (layout, LAYOUT)"]
  subgraph TOP["spark.layout, the top: no kind imports these"]
    SH["show-layout: reads"]
    PL["plan-layout: reads, writes"]
    ED["edit-layout: reads, writes"]
    KF["kind_for(project, surface id): the one list of kinds, handed in"]
  end
  subgraph LIB["spark.layout library: whole holes, pitch in mm, imports spark.core only"]
    SU["Surface, Hole, HoleLedger, LayoutError"]
    FP["Footprint"]
    WH["why_not_here and the candidates"]
    PP["PartPlacement: first-fit, spread"]
    JR["JoinRouter, Join"]
    CG["ConnectedGroups, DisjointSets"]
    LE["LayoutEdits, LayoutEditsStore, the two Decorators"]
    GS["GridSearch (enters with its second caller)"]
  end
  subgraph KINDS["surface kinds, each a SurfaceKind"]
    BB["spark.breadboard: BreadboardSurfaceKind, BreadboardSurface, step order, rails, step jumpers, TrackRouting and TrackWeights, scene, SVG, Wokwi"]
    PB["spark.perfboard: PerfboardKind, PerfboardSurfaceMaker, PerfboardPlanner, PadLatticeRules and JoinWeights"]
    PCB["PCB draft: a seam only, later"]
  end
  REC["records: board, part shapes in mm, the perfboard's facts.holes (written by fact-set)"]
  BC["spark.design: the built circuit's ends and points"]
  CLI --> CAT --> TOP
  MCP --> CAT
  BLD --> TOP
  PG --> SH
  TOP --> KF
  KF --> BB
  KF --> PB
  BB --> LIB
  PB --> LIB
  PCB -.-> LIB
  REC --> BB
  REC --> PB
  BC --> BB
  BC --> PB
  ED --> LE
```

## Council

The design council read c5e28743 on 2026-11-28: the architecture lens, the UX and AI-UX lens, the tests and feasibility lens (each on Opus) and the refuter (22:24 CET). Their reports are in the store, `councils/p1352-design/`. The refuter's verdict: **the design holds with fixes.** The shared parts, the unit and the area split stand. All 17 fixes went into 503d81fb. The refuter then read 503d81fb (Round 2, 22:34 CET): **not ready yet; two fixes change a PR, three are one line each, and none needs a third round.** This revision applies them. The delegated council (the tech lead, the architect and the PO assistant, 22:36 to 22:41 CET) answered Q1 to Q6, and its answers are the D rows in section 5. In the first three tables the PR numbers in the first columns are the first version's, and "What changed" gives today's.

### The refuter's 17 fixes

| # | Fix | Verdict | What changed |
| --- | --- | --- | --- |
| 1 | The lift of `GridSearch` comes too early; the spike uses a scratch loop; the first move PR creates the area and its import test | accepted | the lift is PR 15, just before the pad-lattice router; PR 4 creates the area |
| 2 | P1351 and P1353 land first; the weights PR pins `expanded` per fixture and proves the tie-break row | accepted | the order rules and PR 3 |
| 3 | The surface move is not a plain move: name the error's home, give `HoleLedger` a role word, say that `Hole` keeps px for now | accepted, corrected in Round 2 (A) | PR 4: `LayoutError`, the role word, the transitional `Hole` |
| 4 | PR 5 is not byte-neutral: split it; the predicate returns a code with its facts; both take a lens | accepted, one step further | PRs 8 and 9. Kept moves call the predicate with their own shorter rule list, so their behaviour stays as today. The rail pick by nearest x stays in the breadboard's planner in px, so no tie rule changes |
| 5 | The check's PR takes a lens and carries `Join`; one named PR turns `JumperPlacement` into `JoinRouter` | accepted | PR 5 and the new PR 6 (card N-J) |
| 6 | The build's read is a split of `wiring()`, not a move; the error and its two codes move with their strings | accepted | PR 7 |
| 7 | Only the library imports `spark.core` alone; the Operations and the builder sit where no kind imports them; name the per-kind planner seam | accepted | "The Operations and the interfaces": the top of the area, `SurfaceKind`, `kind_for` |
| 8 | The edits PR is too big; say which keep wins; kept moves go straight after | accepted | PRs 11, 12, 12b and 13; the precedence is stated; `kept_files.py`'s 600 lines noted |
| 9 | Reuse `fact-set`; add the reader's refusal and no writer | accepted | PR 10; P1358's card needs the same change |
| 10 | The page's drag is one hop; values in a request wait for the slice where the page writes | accepted | section 2; the page slice needs no change to run-request |
| 11 | The scene marks each hole with its name; the page converts nothing; the page slice follows the perfboard's picture | accepted | section 2; PR 19 (the faces) before PR 20 (the page), so D11 is met at PR 20 |
| 12 | `--perfboard RECORD`; `--surface ID` with the kind from the record; the pick stored; words.md rows; no `controller` key yet | accepted | the Operations table, section 3, PR 1 |
| 13 | One exit-code table | accepted, corrected in Round 2 (C) | "Exit codes" |
| 14 | A rail hole keeps its own offset | accepted | "The unit" |
| 15 | Name the source of a resistor's lead span before the perfboard's first PR; button-light is the gate | accepted | card N-I before PR 14; Q4 |
| 16 | Three more risks | accepted | R10 to R12, and the line on P1199's D3 at the top |
| 17 | Re-anchor the mutation rows in each move PR; four package cycles, not two | accepted | the order rules; "The Operations and the interfaces" |

### The lenses' findings

| Finding | Verdict | What changed |
| --- | --- | --- |
| Architecture 1: no core validator for a request's values | accepted | no values travel in the first slices (fix 10); the validator is named for the later slice |
| Architecture 2: two keeps side by side | accepted | fix 8 |
| Architecture 3: the surface move raises the breadboard's error and reads px | accepted, raised to blocking by the refuter | fix 3 |
| Architecture 4: cycles through `surface_for` and through the build's read | accepted | fixes 6 and 7 |
| Architecture 5: `fact-set` already writes these facts | accepted | fix 9 |
| Architecture 6: 74 mutation rows anchor in files that move | accepted | fix 17 |
| Architecture 7: `GridSearch` with one caller | accepted | fix 1 |
| Architecture 8: `--board` and "controller" are taken words; the id is not the kind | accepted | fix 12 |
| Architecture nits: `kept_files.py` at 600 of 600; `round_px` in a Renderer's module; `why_not_here` at five parameters | accepted | PR 2 puts `round_px` in a leaf; the two others are notes on PRs 8 and 13 |
| Architecture: `scripts/breadboard.py:22-25` points into the docstring | accepted | the claim now cites `:64` |
| UX 1: the drag passes through Claude twice, and the sentence is thin | accepted | fix 10: the whole command line is in `tell` and in `next` |
| UX 2: `--board` means the dev board | accepted | fix 12 |
| UX 3: no exit codes | accepted | fix 13 |
| UX 4: the id and the kind are one word; `show` is silent about other surfaces | accepted | `data.surface` and `data.surfaces` |
| UX 5: where the chosen perfboard lives; what `plan` writes | accepted | the layout record's surface entry; the dry run lists the edits a new board loses |
| UX 6: hole names that spark makes up | accepted | `names`, the first hole's corner, `assumptions`; an unknown rail is `null` |
| UX 7: no next step after the write; `changed` repeats `WiringChange` | accepted on the text | the rebuild is the next step; `changed` reuses `WiringChange` (its body was not read, H) |
| UX nit 8: `pins_kept` against `pins_same`, `--goal` against `--placement` | not ruled by the refuter | left as P1359's card has them; delegated to PR 14's names check. The unit of `--turn`, the form of an END and what `--clear` clears are now stated. A wire's drag on the page is a later slice; the CLI's `--join` is PR 12b |
| Tests 1: PR 5 changes behaviour | accepted, with the refuter's second reason | fix 4 |
| Tests 2: no counter baseline for the search | accepted, one part corrected by the refuter (the row was proven once, on 2026-11-20) | fix 2 |
| Tests 3: P1351 and P1353 first | rejected as blocking (either order keeps the bytes), accepted as the order | fix 2 |
| Tests 4: 50 of 50 critical rows taken | accepted for the count | falls away with fix 9: no new store writer |
| Tests 5: PR 8 too big | accepted | fix 8 |
| Tests 6: the baseline only shrinks | accepted | PRs 4 and 8 fix the three keys in the move and add none |
| Tests 7: shared edit sites | accepted | PR 2 owns `wire_routing.py:27`; PR 7 keeps `sheet._read_build` as a thin name; PRs 10 and 12 never open together |
| Tests nit 8: the push order is free | accepted | "The Router": only the tuple `(f, g) + state` must stay |

### The refuter's own findings

| # | Finding | Verdict | What changed |
| --- | --- | --- | --- |
| 1 | No PR makes `JoinRouter` | accepted | PR 6 |
| 2 | The Operations' seam is too thin; what does `plan-layout` do on a breadboard | accepted | `SurfaceKind`; before N-G2 it plans, prints and writes nothing |
| 3 | A drag on the picture needs px, and the perfboard has no picture | accepted | fix 11 |
| 4 | Derived mm is not true on Wokwi's half board | accepted | fix 14 |
| 5 | A request's own text would reach Claude | accepted | fix 10: the page fills only names that spark wrote |
| 6 | The controller key decides before P1367 | accepted | removed |
| 7 | The seams do not carry P1367's part-to-surface split | accepted | said in section 3 and R11 |
| 8 | A resistor has no lead span | accepted | fix 15 |
| 9 | The first done result is tied to a gadget that may not fit | accepted | button-light is the gate; a does-not-fit refusal in PR 14 |
| 10 | A soldered part cannot move | accepted | R10 |
| 11 | Smaller: four cycles; P1199 D3; the review of the logic PRs; the setting's name; `SpreadPartPlacement`'s home | accepted | each in its place below |

### The refuter's Round 2

The refuter found 13 of the 17 fixes applied as meant, and fixes 3, 8 and 13 wrong or incomplete (A, B and C below). PR numbers in this table are today's.

| # | Finding | Verdict | What changed |
| --- | --- | --- | --- |
| A | `LayoutError` as a base class is not caught by the seven sites that catch `NotDrawnError`, and `sheet.py:330` is the fall back to the fresh plan. This corrects the refuter's own fix 3 | accepted | PR 4: one class, `LayoutError`; `drawing.NotDrawnError` is its old name and not a subclass; the rename is N-K |
| B | PR 13 removes the kept jumpers (P287) and nothing replaces them; 37 mutation rows in `kept_moves.py` go with the file, and the other 11 of the p273 and p287 tables' 48 rows anchor on lines that PR 13 removes or changes | accepted | the new PR 12b brings `JoinEdit`, `EditKeepingJoinRouter` and `--join` before PR 13; PR 13's row names the 37 rows and says the other 11 are retired or re-anchored |
| C | One exit rule for one fact: what do `show` and `edit` exit with on a breadboard | accepted | "Exit codes": a difference is exit 1 for the three layout Operations on every surface, and the build's exit is the build's |
| D | "`Hole` loses its px in the library" reads as if the 42 reads in 9 breadboard modules move | accepted | `BreadboardHole` keeps `x`, `y` and `column` in the breadboard area; "The unit" and PR 8 |
| E | The sentence's words before the command come from records too | accepted | section 2: the sentence holds ids only, under the same guard |
| (1) | Kept moves through the one predicate hold, on three conditions; `_keep` has six codes, and four are the predicate's | accepted | PR 9's row names the order, the file's own `left` and `top`, and the count; PR 8 keeps `_covered` and `rotate` reachable in px |
| (2) | The rail pick in px holds; `claim_free_hole` and `claim_free_group` need a home | accepted | a ledger of the breadboard area that extends `HoleLedger`; the parts table and PR 4 |
| stale | R2's "two PRs earlier"; "None blocks PRs 1 to 9" beside Q2; PR 20's "new N-F"; two words for one record; the last line of "What this design did not check" | accepted | twelve; the answers replace the questions; N-F is gone; the word is "the layout record"; the line is rewritten |

### The delegated council

Auto mode, under the PO's rule of 2026-11-17 and 11-20: the tech lead, the architect and the PO assistant answered Q1 to Q6 on 503d81fb. All three took the design council's proposal on each question, with conditions. The answers and their conditions are the D rows in section 5. The seats' reports are in the store, `councils/p1352-p1367-answers-2026-11-28/`. Four things came into this design from the same council's answers to P1367: the three points of the layout record's first write (PR 11), `DisjointSets` with opaque keys and no surface prefix (PR 5), no controller id in any record (section 3), and the amount in the does-not-fit refusal (PR 14).

## 1. The shared layout parts

### The unit

A surface is a lattice. A `Hole` has a name, a cell of two whole numbers and a group. A `Surface` has its holes and one `pitch_mm`. `Surface.at_mm(hole)` is the cell times the pitch plus the first hole's place, except for a hole in the surface's `off_lattice_mm`, which keeps its own offset: the rails of Wokwi's half board lie 1.6 px off the columns and up to 1.3 px off the rows [E the refuter, measured from data/wokwi-geometry.json; P1199 brief.md:70]. spark's full board and the FIT0193's record are on the lattice. Nothing in `spark.layout`'s library holds a px once PR 8 has landed. From then the breadboard's holes keep `x`, `y` and `column` in `BreadboardHole`, the breadboard's own Value over the library's `Hole`, so the breadboard's reads of them stay where they are [E the refuter, Round 2: 42 reads in 9 breadboard modules].

This is P1199's decision (D12, the PO: "a core on whole holes"), and the card's "in mm" is met by the pitch and the derived place. The evidence is P1199's: one footprint per part and turn explained 9,374 of 9,374 placements [E ../2026-11-26-p1199-layout-core/council/synthesis.md:84, measured there, not repeated]. Px stay at the breadboard's edges: the Wokwi geometry reader, the Wokwi diagram, the scene with its picture router and SVG, and the planner's rail pick.

The PCB is a seam only: a tested perfboard's places in mm can seed the PCB draft, which works in free mm from the centre [E scripts/spark/design/board_components.py:143-181, read by P1199; H the link].

### The parts

| Part | Role | Its one job | Module | From today's code | Slice |
| --- | --- | --- | --- | --- | --- |
| `Hole`, `Surface` | Value | the holes, their groups (the holes joined inside the board), the pitch in mm | `layout/surface.py` | `drawing.py:28`, `:106-148` | <sub>refactor</sub> |
| `HoleLedger` | a role word set in PR 4 | the taken holes of one plan | `layout/surface.py` | `drawing.py:189-208`; the pick by nearest x (`:209-217`) and `claim_free_group` (`:219-226`) stay breadboard, in a ledger of the breadboard area that extends this one | <sub>refactor</sub> |
| `LayoutError` | Error | a plan that cannot be made, with its code and subject | `layout/layout_codes.py` | `NotDrawnError`, `drawing.py:85`, under its new name; `drawing.NotDrawnError` stays as the same class's old name until the rename N-K; the codes keep their strings | <sub>refactor</sub> |
| `Footprint` | Value | a part's pins as whole-hole offsets per turn, the cells its body covers, its body in mm, the pins joined inside it (`contacts`) | `layout/footprint.py` | `spacing.py:10-45`, `drawing.py:319-325`, `part_shape.py:35` | <sub>refactor</sub> |
| `why_not_here(footprint, hole, turn, ledger, allowed)` | function | a `NotHereResult(code, facts)` or None: the one rule of "does it fit here" | `layout/placement.py` | `drawing.py:299-317`, and the second copy in `kept_moves.py:186-215` | <sub>refactor</sub> |
| `PartPlacement` | Strategy | `place_all(parts, ledger, allowed)`: where every part goes. Members `FirstFitPartPlacement`, `SpreadPartPlacement` | `layout/placement.py` | `drawing.py:229-297` | <sub>refactor</sub> |
| `Fit` | Value | how many cells the parts' bodies need and how many the surface has, and the axis on which one part is longer than the board | `layout/fit.py` | none today: the refusal says only "does not fit" (`drawing.py:297`) | <sub>skeleton</sub> |
| `Join(kind, holes, ends)` | Value | one join as the set of holes it touches; kinds `jumper`, `bare-wire`, `bridge` | `layout/joins.py` | `Jumper`, `drawing.py:38` (its `role` and `pill_words` stay a view's) | <sub>refactor</sub> |
| `JoinRouter` | Strategy | `route(wanted, ledger) -> [Join]`. Members `StepJumperJoinRouter`, `PadLatticeJoinRouter` | `layout/joins.py` | `JumperPlacement`, `drawing.py:240-246` | <sub>refactor</sub> |
| `DisjointSets` | Value | the one union-find in `scripts/spark`; a key is any hashable value and is never parsed | `layout/connected.py` | `drawing_match.py:53-62`, `wiring_steps.py:318-323` | <sub>refactor</sub> |
| `ConnectedGroups` | Value | the groups that the joins and the contacts connect, and `differences(points)` | `layout/connected.py` | `DrawnNets`, `drawing_match.py:36-93` | <sub>refactor</sub> |
| `LayoutEdits`, `LayoutEditsStore` | Value, Store | the layout record: each surface's kind, its board's record and its edits (`PartEdit`, `JoinEdit`), in `.spark/layout-edits.json`; the reader refuses a record it does not know | `layout/layout_edits.py` | none today; replaces `kept_moves.py` | <sub>skeleton</sub> |
| `EditKeepingPartPlacement`, `EditKeepingJoinRouter` | Decorator | claim each edit first through the predicate, then hand the rest on | `layout/layout_edits.py` | `kept_moves.py:158-230`, `:262-310` | <sub>skeleton</sub> |
| `SurfaceKind` | Strategy | one kind's read of the build, its surface, its plan and its holes' words | `layout/surface_kind.py`; members in each kind's package | `sheet.py:270-335` is the breadboard's member today, private | <sub>skeleton</sub> |
| `GridSearch`, `SearchRules` | Service, Strategy | A* with a budget over any rules; counts `expanded` and `cut_short` | `layout/grid_search.py` | `wire_routing.py:252-279`, `:352-358`, `:390-391` | <sub>skeleton</sub>, with its second caller |
| `StepSheetService`, `SurfaceSheet` | Service, Strategy | the sheet's shared steps, and one kind's words and drawings | `layout/step_sheet.py` | `sheet.py:119-260`, `:476-515` | <sub>later</sub> |

```mermaid
classDiagram
  class Surface {
    <<Value>>
    kind
    holes
    pitch_mm
    off_lattice_mm
    at_mm(hole)
    neighbours(hole)
  }
  class SurfaceKind {
    <<Strategy>>
    read(project)
    plan(project, read)
    scene(read, plan, all_holes, svg)
    findings(plan)
    notes(plan)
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
  SurfaceKind <|-- BreadboardSurfaceKind
  SurfaceKind <|-- PerfboardKind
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
  SurfaceKind ..> Surface
  SurfaceKind ..> PartPlacement
  SurfaceKind ..> JoinRouter
  JoinRouter ..> Join
  ConnectedGroups ..> Join
  PartPlacement ..> Footprint
```

`SurfaceKind` holds L1's five methods (P1237): `read(project)`, `plan(project, read)`, `scene(read, plan, all_holes, svg)`, `findings(plan)` and `notes(plan)`. The other three of this design, `surface(read, entry)`, `plan(read, surface, placement, join_router)` and `hole_words(hole)`, come with row 14, the perfboard.

### The Surface

`Surface(kind, holes, pitch_mm)` is the shared Value. A group is the holes joined inside the board, as the code's docstring already says for both boards [E scripts/spark/breadboard/drawing.py:107-110]. On a breadboard a group is a row of five or a rail. On a perfboard it is one pad.

- `BreadboardSurface(Surface)` stays in `spark.breadboard`. It holds what only a breadboard has: `terminal`, `rails`, `letters_y`, `top_letters`, `by_gap`, `body_gap_columns` and each hole's px, in `BreadboardHole` [E drawing.py:113-138].
- `PerfboardSurfaceMaker` in `spark.perfboard` makes a `Surface` from a record's `facts.hole_pitch_mm` and `facts.holes.grid` (columns, rows, the first hole in mm). A record that lacks them is refused by a code whose fix names `parts.py --fact-set`, the Operation that already writes a record's `facts` with their source [E scripts/spark/sourcing/set_facts.py:1-5, :27-33]. Nothing is filled in.
- Rail holes and edge pads are not offered at all until a fact with its origin says how the copper joins them (DC5, delegated). A rail planned as single pads would short if the copper joins it [H the refuter]. The FIT0193's record holds each rail's name, print, holes and place, and no fact that says how the copper joins them [E the store's shelf/dfrobot-fit0193.json, read by the architect seat]. The plan's text and its `assumptions` say that these holes are not used and why. In the JSON an unknown rail is `null`, never `[]`.
- Hole names: `names` is `printed` when the record holds the board's own print (D18: one of his boards letters its columns X to A from right to left) and `spark` when it does not. With `spark` the plan names the corner where the first hole is.
- Three shared pieces fail today on a surface with no row letters [E scripts/spark/breadboard/spacing.py:102, wire_routing.py:121, breadboard_scene.py:114]. Each stays breadboard-only.

### The Placer

- The seam is `place_all(parts, ledger, allowed)` (P1199 synthesis S2). A perfboard has no step order, so the strategy owns the order. The breadboard's kind keeps a thin `place(part_id, drawn, ledger, after, pinned)` over it while kept moves still subclass first fit [E kept_moves.py:158].
- One helper yields the legal candidates in rank order through `why_not_here`. `FirstFitPartPlacement` takes the first. `SpreadPartPlacement` (the perfboard's roomy default, P1199 D7) takes the cheapest by whole-number scores, ties by rank, with no seed. Both live in `layout/placement.py`.
- `allowed` is the kind's own list of rules, handed in. The breadboard's holds the column bound `after`, the pinned row, the body gap, the tall module's row and the P412 rule that each pin's group keeps a free hole [E drawing.py:276-291, :313-317]. Kept moves hand in a shorter list, because their rule today has none of those four [E kept_moves.py:186-215, the tests lens]. The perfboard's holds "the body lies inside the board" and "every lead is on the pitch".
- The P412 rule does not go to the perfboard as it is: a group of one hole has no free hole [H brief.md ★C10, one in-memory trial]. Its perfboard form is spike P1239's to measure.
- A goal is a member of the one setting `layout-placement`, never a second axis.
- A resistor has no lead span in any record [E brief.md ★C23]. Card N-I reads one source for it before PR 14. The value goes into a table in code with its source, and the plan lists it under `assumptions` until it is verified.
- A part off the pitch is refused alone (DC6, delegated). The perfboard's rule "every lead is on the pitch" answers with the part's code and two facts, the part's pitch and the board's, each from its record. The rest is planned, and the run exits 1. The next step is `parts.py --need`, which exists [E scripts/spark/design/find_offers.py:43]; spark names the fact and no part to buy. When the refused part is the dev board, the whole plan is refused.
- A plan that does not fit says by how much, from its first version (PR 14; P1367's Q3, delegated). `Fit` is arithmetic over the Footprints and the Surface: the cells the bodies need against the cells the board has, said as "at least N holes short", and an axis only when one part is longer than the board on it. It is a lower bound. Whether the parts fit is the placer's own run, never a second formula. When the cells suffice and the placer still finds no place, the refusal says so and names the first part with no place, because first fit stops there [E drawing.py:297].

### The Router

- The weights come first, alone (PR 3). `TrackWeights` holds today's numbers as defaults: cell 1, outside 2, beside a line 2, bend 4, cross 6, most bends 4, fallback bends 8, band 4, leg clearance 2.5 px, end clearance 5.8 px, budget 80000 states (P1351) [E wire_routing.py:210-224]. Its `tries()` is computed from its own numbers, because `TRIES` is built once when the class body runs [E :214]. `is_beside_an_end` takes the clearance as an argument [E :175].
- `GridSearch` is lifted once, in PR 15, when both sets of rules are known. Today's loop holds three assumptions a lift would freeze: one goal [E wire_routing.py:270], a start of one cell's weight [E :260] and `state[:2]` as the cell [E :356]. The perfboard's rules need a goal of any pad already in the net and the insulated jumper as one more edge [H tech-lead TL2-17]. The spike runs on a scratch loop.
- The lift keeps the heap tuple `(f, g) + state`. The push order is free, because every tuple is distinct [E docs/observations/rows/p953-router.md:24, the refuter].
- The counters: the tests pin `cut_short` at 0 per fixture and `expanded` at most 300000 on one fixture only [E tests/test_wire_routing.py:194-201]. PR 3 pins `expanded` for each fixture, before anything moves, and proves the anchor of the tie-break row with `tools/mutate.py --anchors`. Planting the row is the sweep's run (W3).
- `JoinWeights` (names H, values from spike P1239): a pad of bare wire, a bridge, a bend, a pad beside another net along a run, a jumper's fixed part and its part per pitch, the budget. They share no field with `TrackWeights`.
- A bare wire never crosses on the back; that is a rule in `PadLatticeRules`, not a weight [H brief.md ★C16, one hobby guide; C29].
- The word is "weights". "Cost" means money in spark's rules [E brief.md C27].
- The breadboard's picture router stays in its scene, in px. On a perfboard the route is the join.

### The joins and the same-pins check

- Today the check joins only the two groups of each jumper [E scripts/spark/breadboard/drawing_match.py:44-45]. A bare wire joins every pad it lies on. So `ConnectedGroups` takes each `Join` as a set of holes and unions all of them. `Join` enters with this change (PR 5).
- One join seam: `JumperPlacement.place_jumpers(layout, ledger)` [E drawing.py:243] becomes `StepJumperJoinRouter`, a member of `JoinRouter` (PR 6), so two strategy bases never stand side by side.
- A part's inside contacts come from Wokwi's `joined_pins` today [E drawing_match.py:47]. The `Footprint` carries `contacts`, filled by its source: Wokwi's file for a Wokwi part, the record for a record part. Boards already have `physical.header.joined_pads` with one reader [E scripts/spark/records/board_pads.py:38-42].
- `DisjointSets` is the one union-find. `wiring_steps.points` uses it too [E wiring_steps.py:311-323]. It takes any hashable key and never parses it, and one test with tuple keys pins that. The scene's `_joined_groups` asks another question and stays a call on `ConnectedGroups` [E breadboard_scene.py:249-256; H brief.md ★C18].
- The check's three codes are hyphenated strings [E drawing_match.py:18-20]. They become `Code` objects in snake_case, once, with docs/guide/agents/scripts.md in the same PR and no alias (DC2, delegated). No golden prints them [E the refuter's grep of tests/golden-breadboard], and no JSON or md file of the store holds them [E a grep for this revision, the councils' folder left out].
- The check's keys carry no surface prefix now (P1367's Q4, delegated). A key never reaches a printed line: the messages print end names and part pins [E drawing_match.py:22-26]. So on one surface the check reports a net that spans two surfaces as not joined, and a check across surfaces is later one more `DisjointSets` over (surface id, group) pairs.
- The ends of a refused part leave the check (DC6's condition). Today `differences` assumes that every end has a hole, and `end_group` raises when one has none [E drawing_match.py:64-68]. The plan keeps refused parts apart from placed ones, the check gets only the ends of placed parts, and each refused part is reported once, by the part's own code. No net of that part is reported a second time as `not_joined`.

### The Sheet and the drawing

- The first done result needs no sheet and no picture (D7).
- The build's read is split, not moved (PR 7). `wiring_steps._said` builds the ends, the breadboard's `rail` rule and the breadboard's sentence in one function [E wiring_steps.py:417-477, read by the refuter]. The ends per point go to one module in `spark.design`, which already imports `spark.records` and `spark.sourcing`. The `rail` rule and the sentence stay. `NotBuiltError` and its two codes move with their strings [E sheet.py:240-253]. `sheet._read_build` stays as the breadboard's thin name, so its 36 test sites do not change.
- The step sheet becomes `StepSheetService` with a `SurfaceSheet` per kind when the perfboard's first sheet is built <sub>later</sub>.
- The perfboard's two faces use the part pictures without pins and with soldered vias (D-e), the back mirrored left to right, with a line that says how to turn the board (D13). They are PR 19, before the page's drag.

### What moves where, and what stays breadboard-only

| Today | Goes to | Note |
| --- | --- | --- |
| `drawing.py:543-595`: `WokwiBreadboardDiagram` | `breadboard/wokwi_diagram.py` | `drawing.py` has 599 of 600 lines [E `wc -l`, tools/measure.py:242] |
| `drawing.py:596-599`: `_round_px` | a leaf module of the breadboard area, public | the router must not import a Renderer [E wire_routing.py:27] |
| `drawing.py:28`, `:106-148`, `:189-208` | `layout/surface.py` | `Hole` keeps `x y column` until PR 8; from then `BreadboardHole` holds them in the breadboard area. PR 4 (P1378) moved `Hole`, `Surface(holes)` and `HoleLedger` only, and the breadboard's half of `:106-148` stays in `drawing.py` as `BreadboardSurface`, as "The Surface" says |
| `drawing.py:85`: `NotDrawnError` | `layout/layout_codes.py`, as `LayoutError` | one class; the old name stays in `drawing.py` until N-K |
| `drawing.py:209-226`: `claim_free_hole`, `claim_free_group` | a ledger of the breadboard area that extends `HoleLedger` | stays breadboard, with its px and its words "row" and "breadboard" |
| `drawing.py:229-325` | `layout/placement.py`, `layout/footprint.py` | the breadboard's bounds become its `allowed` |
| `wire_routing.py:210-220` | `TrackWeights` in `wire_routing.py` | stays breadboard |
| `wire_routing.py:252-279`, `:352-358`, `:390-391` | `layout/grid_search.py`, in PR 15 | the tuple kept |
| `drawing_match.py:36-93` | `layout/connected.py` | `DrawnNets` becomes the breadboard's thin caller |
| the ends per point in `wiring_steps.py` and `sheet.py:235-253` | one module in `spark.design` | a split |
| `kept_moves.py` (340 lines) | goes in PR 13; its Wokwi reader stays as an importer at the edge | P1199 D4 |

Stays breadboard-only: `BreadboardPlanner` with its step order, resistor pass, rail seating and rail pick [E drawing.py:328-455], `spacing.py`, `rails.py`, `TrackGrid`, `TrackRouting`'s rules, `LaneJumperRouter`, `BoardMarks`, both renderers, `BreadboardSteps`, `bench_changes.py`.

### The Operations and the interfaces

| Op | CLI | Arguments | Effects | Answers |
| --- | --- | --- | --- | --- |
| `show-layout` | `layout.py show` | `--project`, `--surface ID`, `--holes {taken,all}`, `--svg`, `--json` | `reads` | the scene of schema 1, whose keys row 12 lists (P1237, L1); `names`, a hole's place in mm and `assumptions` come with the perfboard, each edit with L3 |
| `plan-layout` | `layout.py plan` | `--project`, `--surface ID`, `--perfboard RECORD`, `--goal`, `--dry-run` | `reads`, `writes` | the plan, with `surface` and, when the parts do not fit, `fit`; for a perfboard `parts`, `joins`, `weights`, `pins_kept` and `cut` in holes and mm |
| `edit-layout` | `layout.py edit` | `--project`, `--surface ID`, `--part ID --pin PIN --hole HOLE --turn {0,90,180,270}` (degrees), `--join END END --holes HOLE...`, `--edits FILE` (a payload), `--clear`, `--dry-run` | `reads`, `writes`; with `--dry-run` only `reads` | each refusal as a Finding with its code, `changed`, `tell`, and the next step |

- **The surface id and its kind are two things.** `--surface` takes an id. The id defaults to `breadboard`. A perfboard surface is made by `plan-layout --perfboard RECORD`: its kind is read from the record's `kind`, and its id defaults to `perfboard`. A second one is `--surface perfboard-2 --perfboard RECORD`.
- **Where the pick lives.** `plan-layout` writes the surface's entry (its kind, and its board's record id under the key `record`) into the layout record, `.spark/layout-edits.json`, beside that surface's edits. `show` and `edit` read it. A plan on another perfboard for the same id first lists, on its dry run, the edits that would not be kept.
- **What an entry means.** One entry is one physical board that holds the whole circuit. So `plan-layout --surface perfboard-2 --perfboard RECORD` plans the whole circuit again on another board. A split of one circuit over surfaces would later add one key that names the surfaces that hold it together, and an entry without that key stands alone.
- **The reader refuses what it does not know.** A layout record with a higher `schema`, or with a key the reader does not know, is refused by a code, exit 2. The reader never uses half a record.
- **`--perfboard`, never `--board`.** `--board` and the key `board` mean the dev board everywhere in spark [E scripts/assign_pins.py:29, emit_board.py:30, the lenses]. The flag stays `--perfboard` and refuses a record of another kind. The key in the record and in the JSON is `record`, because a breadboard's record needs the same key later.
- An END is an end's name as `show-layout` prints it. `--clear` with `--part` or `--join` removes that one edit; alone it removes the surface's edits.
- **The top and the bottom of the area.** The library modules import `spark.core` only, and a test pins it from PR 4. `layout_operations`, the three Operation modules and `kind_for` are the top: they import the kinds, and a second test pins that no module of `spark.breadboard` or `spark.perfboard` imports them. Each Operation takes `kind_for` in its constructor, with the real builder as default, so every catalogue entry builds with no argument [E tests/test_operation_catalogue.py:114, :122].
- **`SurfaceKind` is the planner seam.** `BreadboardSurfaceKind` wraps what `sheet.py` holds privately today: the read, the drawing inputs and the plan [E sheet.py:235-335]. Those functions move to a module of the breadboard area that the sheet and the kind both call, so there is one way to plan.
- **Before N-G2, `plan-layout` on a breadboard plans and prints, and writes nothing.** Its next step is the build, which still writes the sheet. One way to plan, one way to write.
- The table is `OPERATIONS` in `spark/layout/layout_operations.py`, and `TABLES` gains `("layout", LAYOUT)` [E scripts/spark/operation_catalogue.py:27-28].
- `breadboard.py` calls `sheet.write` [E scripts/breadboard.py:64], and so does the build [E scripts/spark/build/kept_files.py:267]. Both become thin over the Operation's library in N-G2 <sub>later</sub>. `kept_files.py` has 600 of 600 lines, so any PR that adds to it first moves a part out.
- Four package cycles exist today: breadboard and build, breadboard and sourcing, build and flow, build and design [E the refuter's import scan; bench_changes.py:26, kept_files.py:16, sheet.py:20]. The layout library joins none.
- The journey: the perfboard is a greyed step today [E scripts/spark/flow/flow_codes.py:573-577]. PR 17 updates the README's table and `tools/journey.py`.

### Exit codes

The same for the three Operations, by the core's rule (`EXIT_FOR[status]`).

| Exit | When |
| --- | --- |
| 0 | the layout is shown, planned or edited, and the same-pins check finds no difference |
| 1 | a problem the person or Claude can act on: an edit refused by the predicate, a part that does not fit the surface, a part off the pitch, a net left unjoined, a short (any difference of the same-pins check, on a breadboard and on a perfboard) |
| 2 | could not run: nothing built, a stale build, a perfboard record with no hole facts, an unknown surface id, a layout record that cannot be read, or one with a higher schema or an unknown key |

One fact has one code and one rule. A difference of the same-pins check is the same Finding with the same code wherever it is reported. For `show-layout`, `plan-layout` and `edit-layout` it is exit 1 on a breadboard and on a perfboard, because the layout is what these three Operations answer for. On a perfboard the route is the join and a short gets soldered. On a breadboard the Finding's next step says to wire from the sheet's steps and not from the drawing, as the agents' page says today.

The build is another Operation with another subject. Its exit says whether the board built. It reports the same difference as a kept entry with the same code, and its exit code stays as it is today [E docs/guide/agents/scripts.md:221-223].

A refused edit writes nothing. The write step after a dry run declares `writes`, and its `needs_yes` is false: the person asked for it, and `--clear` takes it back.

### Settings (name, default, layer)

| Choice | Setting | Default | Layer |
| --- | --- | --- | --- |
| how parts use the board | `layout-placement`: `first-fit`, `spread`, later `smallest` | `first-fit` on a breadboard, `spread` on a perfboard (P1199 D7) | project, then user; `--goal` for one run |
| the join router | `layout-join-router`: `step-jumpers`, `pad-lattice` | the kind's own | project |
| the breadboard picture router's weights | `breadboard-track-weights` | `TrackWeights()`, today's numbers | spark (a code default) |
| the perfboard join router's weights | `perfboard-join-weights` | `JoinWeights()`, from spike P1239 | spark (a code default) |
| how the dev board sits | `perfboard-board-mount`: `headers`, `direct`, `off-board` | `headers` (D8; his answer wrote it `perfboard.board_mount`, and the hyphens follow the 14 roles) | project |
| the breadboard's wire drawing | `breadboard-wire-drawing`: `track`, `lane` | `track` | spark |
| a part's lead span by kind | a table in code, each row with its source | none until N-I reads one | spark |
| which perfboard | no setting: `--perfboard`, kept per surface (D9) | none | the layout record |
| which surface | no setting: `--surface ID` | `breadboard` | one run |
| the keep of edits, the same-pins check | no setting | always on | none |

Until P1194 #1740 gives the layers, each default is a constructor default in code. That meets "at least as constants in the code" and not yet the layers rule; the rows go to #1740.

## 2. The drag model

One model for both editors (D11). A drag never becomes a rule in the page, and no request carries it.

1. **The editor draws what spark wrote.** The page holds the picture and `show-layout`'s scene: each hole's name and its point in the picture's own units, each part's id and holes. The page snaps a dragged part to the nearest named hole and converts nothing. Today the SVG draws every hole as one path with no name [E svg_diagram.py:58-61, the refuter], so the names come from the scene's data, and the SVG's bytes stay.
2. **A drop makes a layout edit, a fact in names.** `PartEdit(part, pin, hole, turn)` or `JoinEdit(ends, holes)`, the Values `edit-layout` takes. A part is keyed by its component name, a join by its two ends, never by a step number [E scripts/spark/breadboard/bench_changes.py:14-16, :57-60].
3. **The page fills spark's own template** <sub>drag</sub>. The words and the command line are constants in `layout_codes`, handed to the page as its other words are. The page puts in only names that spark wrote into the scene: the surface id, the part id, the pin, the hole's name, the turn. The sentence before the command holds the same ids and no other word from a record, because a part's display name is a record's text. Python offers the template for a name only when that name passes the rule of a line a person may paste (`shell_line.copyable`). The result stands under "Ask Claude" with Copy [E scripts/spark/flow/flow_codes.py:364, page_sections.py:374-381]:

   "Move buzzer, pin 1, to hole 12t.e on breadboard, turned 90: `layout.py edit --project . --surface breadboard --part buzzer --pin 1 --hole 12t.e --turn 90 --dry-run`"

4. **Claude runs the dry run.** `edit-layout --dry-run` checks the edit with `why_not_here`, plans again, and answers with each refusal as a Finding, `changed` (the joins that move, as `WiringChange` rows keyed by their ends [E bench_changes.py:11; H its body was not read]), the same `tell`, and `next`: the same line without `--dry-run`.
5. **Claude writes, then rebuilds.** The write's next step is the build, so `breadboard.md` is never stale after an edit.
6. **The edit survives a rebuild** through the record and the Decorators: `.spark/layout-edits.json` is the only kept layout record (P1199 D4), and only edited parts and joins stay (P1199 D6).

```mermaid
sequenceDiagram
  participant P as Person
  participant E as Editor (page)
  participant C as Claude
  participant O as edit-layout
  P->>E: drags buzzer onto 12t.e
  E->>E: fills spark's template with the dropped names
  E->>P: "Ask Claude": the sentence and the command, with Copy
  P->>C: pastes it
  C->>O: layout.py edit ... --dry-run --json
  O-->>C: findings, changed, tell, next
  C->>O: the same line without --dry-run
  O-->>C: the edit is in .spark/layout-edits.json; next: the build
  C->>P: what changed, and the rebuilt sheet
```

Why one hop: a page's request runs only when the person types /spark:page, and Claude then holds the answer before the page shows it [E commands/page.md:79-101]. With values in a request, a request's own text would also reach a sentence the person pastes into Claude, which run-request keeps out today [E scripts/spark/flow/run_request.py:142-143]. A page opened from disk works too, since nothing is sent.

The interfaces, CLI first:

- **CLI and agents** (PR 18): `layout.py edit ... --dry-run --json`, on both surfaces. This is the whole feature. spark's commands, skills and agents name it and its next step.
- **The page** (PR 20): a part's drag on both pictures, after the perfboard's faces exist (PR 19), so both editors come at once (D11). A wire's drag on the page is a later slice. The CLI's `--join` exists from PR 12b, so the page never does what the CLI cannot.
- **Later, when the page itself writes** (P1163, P1082 #1587; the PO's P1199 D5): values travel in a request. That slice needs a small validator in `spark.core` that checks values against `Operation.input_schema()` (none exists: `input_schema` has one reader, which prints it [E core/describe_operations.py:72]). `project` comes from run-request, never from the request. `edits` arrives as an object. A request whose `effects_of(values)` holds `writes` is refused unless that slice's yes rule allows it. No text of a request reaches any answer.

## 3. Room for more surfaces and more controller boards

P1367 [#1960](https://github.com/xmejkal/spark/issues/1960) studies this. Its discovery is on the branch `p1367-multi-board-discovery` (307028cf), and the delegated council answered its Q0 to Q9 on 2026-11-28. The answers that touch this design are named below, each delegated and the PO's to change. This design builds none of P1367.

**The surface id is the one seam written now.** A project has two surfaces even with one board: the breadboard it was tested on and the perfboard it is soldered on. A surface is one physical board of holes.

- The layout record: `{"schema": 1, "surfaces": {"breadboard": {"kind": "breadboard", "parts": [...], "joins": [...]}, "perfboard": {"kind": "perfboard", "record": "<record id>", "parts": [...], "joins": [...]}}}`.
- One entry is one board that holds the whole circuit. A second perfboard is one more key, `perfboard-2`, with the whole circuit planned again. A person types the id, so it is a word and never `s1` or `s2` (P1367's Q4, delegated).
- The key for the board's record is `record`, for every kind. The reader refuses a higher schema or an unknown key by a code, exit 2.
- `Layout`, `show-layout`'s JSON and every Operation's `--surface` carry the id. A hole name is unique inside its surface.

**No controller id is written in any record.** A controller board is a project folder, and a gadget of two boards is later a list of folders above the catalogue (P318 option A; P1367's Q2, delegated). Today one controller is a constant in two places, `THE_BOARD = "board"` [E wiring_steps.py:33] and the circuit's "Mcu" [E sheet.py:41], and a third name is the loader's board id. One requirements file names one board [E scripts/spark/design/loader.py:307, :466], and the build keeps one `firmware/pins.py` [E kept_files.py:27]. The one rule kept: `spark.layout`'s library imports neither constant, and a controller is a part with an id.

**What these seams do not carry.** Nothing says which part goes on which surface. One circuit per project is assumed throughout [E sheet.py:36]. The check's keys carry no surface prefix. A split of one circuit over two surfaces, a net across them and a cable between two perfboards are built only when a project of his needs one, after P1359 (P1367's Q5, delegated). Two requirements files or two firmware folders are two project folders.

**What leaving the surface id out would cost.** A nested record cannot be added later without a schema 2 and a migration, a changed `show-layout` JSON (an agents' contract) and a new argument on three Operations. With it: one dict level, written in PR 11.

## 4. The stages: an ordered list of PRs

Each PR is small. "9 of 9" means `tests.test_golden_breadboard` keeps all nine files byte for byte. Builders run only the touched modules' tests; the hook runs the rest. "was" is the PR's number in the first version, which the design council's reports use. PR 12b carries a letter so that the numbers the two councils' reports use (PR 11, PR 13, PR 14) stay.

```mermaid
flowchart LR
  R["Before PR 3: P1351, P1353"] --> A["1-3: words, the renderer out, TrackWeights"]
  A --> B["4-9: the layout area, joins, the read, whole holes"]
  B --> C["10-13: the facts reader, the layout record, the Operations, join edits, kept moves gone"]
  S["P1239 spike and N-I, scratch only"] --> D
  C --> D["14-17: the perfboard skeleton on button-light, first done"]
  D --> E["18: the drag's sentence on the CLI"]
  E --> F["19: the perfboard's faces"]
  F --> G["20: the page's drag, both editors"]
```

| # | was | PR | Card | Bytes or tests | Review |
| --- | --- | --- | --- | --- | --- |
| 1 | - | words.md rows: surface (one physical board of holes), surface id, layout, layout record, layout edit, join, footprint, weights | P1236 #1789 | docs only | refuter |
| 2 | 1 | The Wokwi renderer leaves `drawing.py`; `round_px` to a leaf, public | P1357 #1946 | 9 of 9; no `_round_px` left; the rows of p287, p412, p947 and p969 re-anchored, those of p1353 and p268 renamed | refuter |
| 3 | 2 | `TrackWeights`, `tries()` derived, `is_beside_an_end` takes the clearance | P1356 #1945, PR 1 | 9 of 9; `expanded` pinned per fixture; a test per default; the tie-break row's anchor proven with `mutate.py --anchors`; p953's 10 rows re-anchored | refuter |
| 4 | 4 | The area is born: `Hole` (with `cell`; `x y column` kept until PR 8), `Surface`, `HoleLedger` with a role word and the breadboard's ledger over it (`claim_free_hole`, `claim_free_group`), `LayoutError` with `drawing.NotDrawnError` as the same class's old name and its strings unchanged; the library's import test | new N-A | 9 of 9; tests/test_breadboard_layout.py; one test that the two names are one class, so the seven catch sites still catch a library raise; no new baseline key | refuter |
| 5 | 6 | `DisjointSets` with opaque keys, `ConnectedGroups`, `Join`; the three codes as `Code` objects in snake_case, with no alias; scripts.md | P1355 #1944 | 9 of 9; tests/test_breadboard_match.py; a three-hole join over another point's pad; one test with tuple keys; one union-find by grep; p279's 8 rows re-anchored | lens and refuter |
| 6 | - | `JumperPlacement` becomes `JoinRouter` with `StepJumperJoinRouter` | new N-J | 9 of 9; tests/test_breadboard_keep_jumpers.py | refuter |
| 7 | 7 | The ends per point split out of `wiring()` into `spark.design`; `NotBuiltError` and its two codes move with their strings; `sheet._read_build` stays a thin name | new N-B | 9 of 9; tests/test_breadboard_steps.py, tests/test_breadboard.py, unchanged | refuter |
| 8 | 5a | Built in P1237 L2, with four changes: `Place(pin, hole, turn)` and `PlaceRules(allowed, joins)` replace the anchor and the five parameters; `Surface.pin_holes`, one cell index and `legal_places` are added; the sentence's word waits for PR 14 (D10); `Hole` keeps its px for a later PR (D12). The plan: `Footprint`, `why_not_here` with its facts, the candidates, first fit on whole holes. `Hole` loses its px in the library, and `BreadboardHole` keeps `x y column` in the breadboard area, so the breadboard's 42 reads stay. `_covered` and `rotate` stay reachable in px for kept moves. The does-not-fit sentence takes its surface's word from the kind and keeps its bytes | P1237 #1790, PR 1 | 9 of 9; a kept test: each fixture part and turn gives today's holes; `_fit`'s R3 entry and the two R6 entries gone, none new | lens and refuter |
| 9 | 5b | Kept moves call `why_not_here` with their own shorter rules. `_keep`'s six codes keep their strings and facts: type and turn are checked before the predicate, and the predicate's four come in kept moves' order (a pin off a hole, the pinned row, a hole taken, a row shared). A kept part keeps the file's own `left` and `top` | P1237 #1790, PR 2 | 9 of 9, the rebuild golden included; tests/test_breadboard_keep.py; a test where two refusals apply and today's code is printed; the rows of p273 and p287 re-anchored | lens and refuter |
| 10 | 9 | The perfboard's facts reader and its refusal; `fact-set` is the writer, unchanged | P1358 #1948 (its card updated) | a record with no hole facts is refused by its code, with `fact-set` as the fix | lens and refuter |
| 11 | 8a | Built in P1237 L3, with three changes: the Decorator lives in `breadboard/kept_edits.py` (D6), a resistor is not editable (D7), and the library reads the record while the top writes it through `store.write_file`, with no Store (D2). The layout record: `LayoutEdits` with the surface id, `PartEdit`, its Store, `EditKeepingPartPlacement`. Its three contract points: an entry is one board that holds the whole circuit; the board's record is under `record`; the reader refuses a higher schema or an unknown key by a code, exit 2 | P1237 #1790, PR 3 | 9 of 9 with no record; an edit holds its part on the FireBeetle full board; a test per refusal of the reader | lens and refuter |
| 12 | 8b | Built in P1237 L3 too, the write half: `edit-layout` (`layout.py edit`) with `changed` from the two scenes (D10), `tell` as one sentence of ids (D11), and `context` moved to P1412 #2025 (D17). `SurfaceKind`, `BreadboardSurfaceKind`, `kind_for`, `show-layout`, `edit-layout`, `layout.py`, the catalogue row, the docs. The read half, L1, is built: `show-layout` gives the scene of schema 1, `schema`, `surface`, `surfaces`, `holes` (`name`, `group`, `at`, `taken_by`), `parts` (`id`, `step`, `turn`, `pins`), `joins` (`kind`, `holes`, `ends`, `step`), `steps` (`number`, `words`), and `view_box` and `svg` with `--svg` (`surface_kind.SCENE_SCHEMA`, docs/guide/agents/layout.md) | P1237 #1790, PR 4 | 9 of 9; tests/test_operation_catalogue.py; the exit-code table as tests, a difference on a breadboard among them; the second import test | lens and refuter, with the architecture lens |
| 12b | - | Join edits: `JoinEdit`, `EditKeepingJoinRouter`, `edit-layout --join END END --holes HOLE...` | P1237 #1790, PR 5 | 9 of 9 with no record; an edit holds a jumper's holes over a rebuild; a join edit on a taken hole is refused by its code | lens and refuter |
| 13 | - | `kept_moves.py` goes; the Wokwi importer feeds `edit-layout` with the moved parts and the moved jumpers; only edited parts and joins stay. A moved jumper keeps its holes and no longer its drawn bends, because the layout record holds holes and no px (P1199 D12); `breadboard.py`'s help and the docs say so | new N-G1 | 8 of 9: the rebuild golden loses kept moves' words, its diff read in the PR (P1199 D13); the 37 rows of p273 (16) and p287 (21) are deleted with the file, and those tables' other 11 rows, which anchor in sheet.py, breadboard.py, kept_files.py and drawing.py, are retired or re-anchored, each with the reason in the PR, which names the rows of PRs 11 and 12b that guard the same rules | lens and refuter |
| - | - | The spike: Perfboard Designer's licence and router read first (D12), then a scratch pad-lattice search on button-light against a pass line set before the run | P1239 #1792 | no tree code; gives `JoinWeights`' defaults and the free-hole rule's form | - |
| - | - | One source for a through-hole resistor's lead span, with its page | new N-I | a finding with its source | - |
| 14 | 10 | `spark.perfboard`: `PerfboardKind`, `PerfboardSurfaceMaker`, the perfboard's `allowed`; `SpreadPartPlacement`; `Fit`; `plan-layout` prints `surface`, `parts`, `cut`, `names`, `assumptions` | P1359 #1949, PR 1 | a golden text plan of button-light on a fixture record with the FIT0193's hole facts; same input, same bytes; does-not-fit (with `fit`, "at least N holes short") and off-pitch refused by their codes, exit 1; a refused part is listed once and apart from the placed parts; `assumptions` names the unused rail and edge holes | lens and refuter |
| 15 | 3 | `GridSearch` and `SearchRules` lifted, `TrackRules` keeps the breadboard's rules | P1356 #1945, PR 2 | 9 of 9; `expanded` and `cut_short` equal on every fixture; the tie-break row | refuter |
| 16 | 11 | `PadLatticeRules`, `JoinWeights`, `PadLatticeJoinRouter`, `PerfboardPlanner` (power nets first) | P1359 #1949, PR 2 | no search cut short; a planted short caught; each net joined or named by a code | lens and refuter |
| 17 | 12 | The plan's `joins`, `weights` and `pins_kept`; the docs, the journey table and `tools/journey.py` | P1359 #1949, PR 3 | the same-pins check passes on button-light; with one part refused, the check names no end of it; `pins_kept` equals `pins.py`; tests/test_journey.py. **The first done result (D7)**: the team's gate. His done is the console's plan (D20, D21) | lens and refuter |
| 18 | 13 | `edit-layout --dry-run` answers `changed`, `tell` and `next` on both surfaces; the write's next step is the build; the commands, skills and agents name it | P1360 #1950, PR 1 | one test per surface; `tell` is a constant filled with facts | lens and refuter |
| 19 | - | The perfboard's two faces, with each hole's point in the scene | new N-D | a golden picture; the back mirrored left to right | lens and refuter |
| 20 | 14 | The page: a part's drag on both pictures, spark's template filled for Copy | P1360 #1950, PR 2 | a test that no name outside the scene reaches the line; the page looked at in Chrome against the canvas's LayoutDrag artboard | UX lens and refuter |

After that, one line each <sub>later</sub>: the console as the second fixture once P1361 has a requirements file, as the does-not-fit golden on the 5 x 7 cm board (its hole facts come with P1358) and the tight-fit golden on the FIT0193 [H the architect seat; the sizes are partly unverified, P1367 ★C9]; the rename of `NotDrawnError` to `LayoutError` at its 9 modules and 41 test lines, after PR 13 (new N-K, a move the tests pin); the step sheet Service with the perfboard's sheet (N-E); the build and `breadboard.py` through the Operation (N-G2); a wire's drag on the page; the no-fit's offers from what he owns and flow's open item (P1367's item 1, a card in Idea); the `smallest` goal and a second routing pass, only if the spike asks (N-H); the page's station (P275); one half-pitch grid (N-C); the page that writes, with the core validator (P1163, P1082).

Order rules:

- P1351 #1938 and P1353 #1940 move routes and `expanded`. They land before PR 3, so no pin is written twice. Never two open PRs on `wire_routing.py`.
- A PR proves the anchors of its mutation rows with `tools/mutate.py --anchors` only, in the same PR: a move PR re-anchors the rows of the lines it moves, and a PR with new logic writes its rows. The run that plants the rows (`--copy`) belongs to the sweep at a wave or epic end (W3). No ledger line exists yet for any file under `scripts/spark/breadboard` [E the refuter's count].
- D24 holds (DC1): P1237's PRs 8, 9, 11, 12 and 12b land before PR 14. PR 13 keeps its place before PR 14, but PR 14 needs nothing from it: if PR 13's golden diff stalls, PR 14 may follow PR 12b. PR 10, the spike and N-I need no tree code from the others and can run beside them.
- PRs 10 and 12 both edit `operation_catalogue.py` only if PR 10 adds an Operation; it adds none now.
- While the edit Decorators and kept moves both exist (PRs 11 to 12b), the edit wins for an edited part or join, and every other part and jumper follows kept moves as today. PR 13 ends it.

## 5. Risks, claims and the council's answers

### Risks

| # | Risk | What limits it |
| --- | --- | --- |
| R1 | PR 8 is the unit change, and no whole-hole planner has run end to end (P1199's A2) | it changes the unit alone; kept moves keep their own rules in PR 9; the rail pick stays in px; P1199's scratch check becomes a kept test |
| R2 | The lift of the search changes `cut_short`, `expanded` or a route | it lands once, with both rule sets known; the counters are pinned per fixture twelve PRs earlier, in PR 3 |
| R3 | The pad-lattice search needs many jumpers, or does not finish within the budget | the spike runs before PR 16 against a pass line set first; a second pass is a later member |
| R4 | The perfboard's free-hole rule has no measured form (C10, C28) | the spike measures it as a weight along a run |
| R5 | A join plan joins two nets | the check reads every hole of every join; a planted-short test; exit 1 |
| R6 | No source gives a resistor's lead span in time | N-I blocks PR 14; without it button-light's resistor is refused and the gate fails loudly |
| R7 | A hole named by spark does not match the board's print | `names` says which; the first hole's corner is in the plan; `assumptions` lists what is assumed |
| R8 | The 8 GB Mac: twenty-one PRs in one lane | one lane session, at most two test agents, one push slot |
| R9 | He may not solder soon (A1, accepted by D4) | PRs 1 to 13 serve the breadboard by themselves |
| R10 | A soldered part cannot move, and only edited parts stay (P1199 D6): a new plan after a circuit change moves every part nobody edited | a plan's dry run on a surface that has a plan lists every part that would move; the rule for a soldered surface is not decided and needs a card |
| R11 | The seams do not carry a split of parts over surfaces | said in section 3; a split is built only when a project of his needs one (P1367's Q5, delegated); the console's fit is P1367's, so button-light is the gate |
| R12 | P1199 D3 ("after the MVP") is read as superseded by the 21:58 order | the reading is recorded on the card, his to change; PRs 1 to 9 change no plan and no golden byte, and PR 5 changes three code strings for agents (DC2) |
| R13 | The first perfboard plan of his own gadget exits 1 for two reasons: the console holds the 2.0 mm speaker terminal and does not fit his 5 x 7 cm board [H the PO assistant seat; brief.md C28, P1367 ★C9] | each refusal names the part, the fact and a next step that runs; the does-not-fit one says by how much; the console's two refusals are goldens once it is the second fixture |

### Claims a decision rests on

- E · P1350 is merged · scripts/spark/breadboard/wire_routing.py:169-175, :218; #1937 closed.
- E · `drawing.py` has 599 lines, the cap is 600; `kept_files.py` has 600 · `wc -l`, tools/measure.py:242, the lenses.
- E · The search loop, its one goal, its start weight and `state[:2]` · wire_routing.py:252-290, :260, :270, :356.
- E · The weights are class attributes, `TRIES` is built at class time · wire_routing.py:210-220.
- E · The counters' pins today · tests/test_wire_routing.py:194-201.
- E · The check joins two groups per jumper and reads Wokwi's `joined_pins` · drawing_match.py:44-51.
- E · `HoleLedger` raises `NotDrawnError` with breadboard codes and reads a px · drawing.py:197-226.
- E · Kept moves' rule has none of first fit's four bounds, and its refusals carry facts · kept_moves.py:186-215 against drawing.py:273-317 (the tests lens, the refuter).
- E · The sheet builds both keep strategies · sheet.py:325-326.
- E · `wiring()` builds ends, the rail rule and the sentence in one function · wiring_steps.py:417-477 (the refuter).
- E · The breadboard area has no Operation; two callers of `sheet.write` · operation_catalogue.py:27-28, scripts/breadboard.py:64, kept_files.py:267.
- E · `fact-set` writes a record's `facts` with their source · sourcing/set_facts.py:1-5, :27-33.
- E · A perfboard record shape exists, and no code reads the kind · the store's shelf/dfrobot-fit0193.json; a grep of `scripts/` finds only flow_codes.py:576.
- E · A page's request runs only on /spark:page, and a request's text never reaches an answer · commands/page.md:79-101, run_request.py:142-143.
- E · `input_schema` has one reader, which prints it · core/describe_operations.py:72 (the refuter's grep).
- E · The SVG draws the holes as one unnamed path · svg_diagram.py:58-61 (the refuter).
- E · `--board` is the dev board · scripts/assign_pins.py:29, emit_board.py:30.
- E · A step is keyed by its subject, a join by its ends · bench_changes.py:14-16, :57-60.
- E · One controller under three names, one board per requirements file, one `pins.py` · wiring_steps.py:33, sheet.py:41, loader.py:307, kept_files.py:27.
- E · One class defines `NotDrawnError`, seven sites catch it, and 41 lines in 11 test files name it · drawing.py:85; sheet.py:308, :330, kept_moves.py:227, drawing.py:415, sourcing/picture_frame.py:36, keep_picture.py:102, picture_makers.py:203 (through the import at part_shape.py:22, a re-export that N-K's rename takes too); a grep of tests/ for this revision.
- E · The ledger's two breadboard claims hold a px and the words "row" and "breadboard" · drawing.py:209-226.
- E · `_keep` has six codes: type and turn first, then a pin off a hole, the pinned row, a hole taken, a row shared · kept_moves.py:186-210.
- E · Kept moves keep a moved jumper's holes and route today · kept_moves.py:262-310; scripts/breadboard.py:25-28.
- E · `differences` assumes that every end has a hole, and the check's messages print no group key · drawing_match.py:64-68, :22-26.
- E · `parts.py --need` exists · scripts/spark/design/find_offers.py:43; sourcing_codes.py:17-18.
- E · `--anchors` proves a row's anchor and a sweep runs the rows · scrum/WORKING_AGREEMENTS.md:56-58; tools/mutate.py:6-11.
- E · No JSON or md file of the store holds the three old code strings · a grep on 2026-11-28, the councils' folder left out.
- H · One footprint per part and turn explains every placement · P1199 synthesis:84, measured there.
- H · Rail ties by rank differ from px floats in 123 of 625 exact-tie pairs, and no golden has one · P1199 synthesis:85. So the rail pick stays in px.
- H · The join kinds and their rules · brief.md ★C16, one hobby guide.
- D · A core on whole holes; edits only in `.spark/layout-edits.json`; only edited parts stay; roomy by default · the PO, 2026-11-26, P1199 D12, D4, D6, D7.
- D · Text and JSON plan first; headers as a setting; he picks the board; both editors at once; P1237 first · the PO, 2026-11-28, D7, D8, D9, D11, D24.
- D · Start now · the PO, 2026-11-28, 21:58 CET.
- D, delegated · The answers to Q1 to Q6, and P1367's Q2, Q3, Q4 and Q5 where this design names them · the delegated council, 2026-11-28 · the store's `councils/p1352-p1367-answers-2026-11-28/`.

### The council's answers to Q1 to Q6

Each row is **D · delegated by the council, the PO's to change** · the tech lead, the architect and the PO assistant · 2026-11-28, 22:36 to 22:41 CET · the store's `councils/p1352-p1367-answers-2026-11-28/`. No row is his word. The rows are named DC1 to DC6 here, because brief.md's D-q1 to D-q6 name the discovery's options. spark-main gives each row its number in [brief.md](brief.md), after D24.

| D | The question | The answer | Seats | Conditions, and what changes it |
| --- | --- | --- | --- | --- |
| DC1 | Q1 · May the perfboard's text plan land before `edit-layout`? | **(a) Keep D24.** P1237's PRs land before PR 14 | 3 of 3 | PR 13 is N-G1 and not P1237, so PR 14 may follow PR 12b if PR 13 stalls (the tech lead, the architect). The morning notes say the cost: the perfboard's first PR waits for fourteen others (the PO assistant). It changes on his word. If PRs 11 to 12b stand blocked for more than a working day, that goes to him as a question |
| DC2 | Q2 · May the same-pins check's three codes change for agents? | **(a) Change once**, in PR 5, with scripts.md in the same PR, a lens, and no alias | 3 of 3 | It changes if a reader of the old strings is found outside the repository's docs. None is in the store's JSON or md files; the walk projects' kept files were not searched |
| DC3 | Q3 · Is the surface an argument and not a setting? | **(a) `--surface ID`**, with the id apart from the kind | 3 of 3 | The three points of the layout record in PR 11 (the architect). The row "no setting, an argument" goes to #1740. If he asks for a default surface per project, a setting supplies the argument's default |
| DC4 | Q4 · Which fixture pins the text plan? | **button-light first**, on a fixture record with the FIT0193's hole facts. **The console is the second fixture**, when P1361 has a requirements file | 3 of 3 | Nobody shows him button-light as the example: the canvas, the docs and the journey picture keep the console (D22), and P1359's "Done when" keeps a console line (D20, D21). The 5 x 7 cm board follows when P1358 writes its hole facts (the tech lead) |
| DC5 | Q5 · Are his boards' rails and edge pads joined inside the board? | **(a) Plan on the grid only.** Rail and edge holes are not offered | 3 of 3 | The plan's `assumptions` say what was left out and why (the PO assistant). It changes when a fact with its origin is written with `fact-set`: his meter on one board, or the maker's document with its page |
| DC6 | Q6 · A part off the pitch, such as the 2.0 mm speaker terminal | **(a) Refuse only that part**, plan the rest, exit 1 | 3 of 3 | The refused part's ends leave the same-pins check, and the part is reported once, by its own code (the architect). A refused dev board refuses the whole plan. The next step is `parts.py --need`; spark names the fact and no part to buy. It changes if he puts such parts on wires as a habit (P1367's Q11 and Q13): "off the board on its cable" is then a placement and not a refusal |

Queued for the PO, one reading: do the edge pads of his blue boards and the rails of the FIT0193 beep through with a meter? The answer opens the rail and edge holes (DC5).

Delegated to a PR's plan or names check, not for the PO: `--dry-run` for `edit-layout` (P1237's card); `pins_kept` and `--goal` against the UX lens's `pins_same` and `--placement`; the plan's `surface.record` against the key `perfboard` on P1359's card; the role word of `HoleLedger` and of the breadboard's ledger; the names `GridSearch`, `SearchRules`, `TrackWeights`, `JoinWeights`, `ConnectedGroups`, `DisjointSets`, `SurfaceKind`, `LayoutError`, `BreadboardHole`, `Fit`; the module names of PRs 2 and 7; whether an accepted edit that adds a difference is written (PR 12; recommended: it is not, and the Finding names the edit).

## Decisions of this design, each with its reason and the option rejected

1. Whole holes with a pitch in mm; an off-lattice hole keeps its offset. Reason: the PO's P1199 D12 and its measurements. Rejected: mm floats in the core, and px in the core.
2. `spark.perfboard` as a sibling of `spark.breadboard` over `spark.layout`. Reason: neither kind imports the other. Rejected: the perfboard inside `spark.breadboard`, and a perfboard area that shares only the search.
3. The search is lifted when its second caller is known. Reason: a part with one caller is a guess at its shape, and today's loop holds three grid assumptions. Rejected: the lift as the third PR.
4. One weights Value per router. Reason: the two share no field. Rejected: one class for both.
5. A bare wire that never crosses is a rule, not a very large weight. Reason: a weight can be outbid. Rejected: a `BARE_CROSS` number.
6. The drag is one hop: the page fills spark's template, and Claude runs the dry run. Reason: a request would pass through Claude twice and carry its own text into a pasted sentence. Rejected: values in a request for the first slice, a new Operation for the sentence, and a sentence the page's script writes by its own rule.
7. The surface is `--surface ID` and a key in the record, apart from its kind. Reason: two surfaces exist per project today, and a second perfboard needs an id. Rejected: the setting `layout-surface`, the kind as the id, and the ids `s1` and `s2`.
8. No controller id in any record. Reason: a controller board is a project folder (P318 option A; P1367's Q2, delegated), and three names compete for the one controller today. Rejected: `"controller": "board"` on each `pins_kept` row, and a `boards` list in one requirements file.
9. The perfboard's facts reuse the record shape and `fact-set`. Reason: one writer, one fact in one place. Rejected: a second writer, and a new block on the drawer entry.
10. The pick is kept in the surface's entry, under `record`; `--perfboard` is required to make a surface. Reason: D9, `show` and `edit` must know the board, a null is not a value, and a breadboard's record needs the same key later. Rejected: P1199's `perfboard-pick`, a pick given on every command, and `perfboard` as the key.
11. One predicate, two rule lists while kept moves live. Reason: kept moves' behaviour stays, and the difference is written in one place. Rejected: the stricter rules for kept moves now (a behaviour change that PR 13 would redo), and two copies of the rule.
12. The rail pick by nearest x stays in the breadboard's planner in px. Reason: ties by rank differ in states no golden pins. Rejected: rail ties by rank in the shared ledger.
13. Kept moves go straight after the Operations and the join edits. Reason: two keeps with two rules are "almost the same" twice, and a moved jumper must have its new home first. Rejected: removal "later", and removal before `--join` exists.
14. D24 kept (DC1). Reason: his decision, and the drag needs the record. Rejected: the perfboard first.
15. button-light is the first fixture and the console the second (DC4). Reason: button-light exists, and the console has no requirements file and may not fit one board. Rejected: waiting for the walk, and showing button-light as the example.
16. The sheet Service waits for the perfboard's first sheet. Reason: one caller. Rejected: the whole shared area first.
17. `LayoutError` is one class, and `NotDrawnError` is its old name until N-K. Reason: an `except` of a subclass does not catch its base, and 41 test lines name the old one. Rejected: a base class that `NotDrawnError` subclasses, and the rename inside PR 4.
18. Join edits land before kept moves go (PR 12b). Reason: PR 13 would drop the kept jumper of P287 with nothing in its place. Rejected: a docs line that says a moved jumper is not kept for a while.
19. A difference is exit 1 for the three layout Operations on every surface, and the build's exit stays. Reason: one fact has one code, and each Operation's exit says its own subject's outcome. Rejected: exit 1 on a perfboard only, and a changed exit for the build.
20. `BreadboardHole` keeps px in the breadboard area. Reason: 42 reads stay where they are. Rejected: moving them, and px on the library's `Hole`.
21. The pasted sentence holds ids only. Reason: a display name is a record's text, and the guard is written for names. Rejected: a second guard for display names.
22. An entry of the layout record is one board that holds the whole circuit, and its reader refuses a schema or a key it does not know. Reason: a kept file is expensive to change, and a split is later one more key. Rejected: an entry with no stated meaning, and a reader that uses the keys it knows.
23. No surface prefix in the check's keys; `DisjointSets` takes opaque keys. Reason: the key is never printed, so qualifying it later costs nothing. Rejected: (surface id, group) now, with one surface written without a prefix.
24. The does-not-fit refusal carries the amount from its first version (`Fit`, PR 14). Reason: nobody writes the sentence twice. Rejected: "does not fit" alone now, and an area formula as the verdict of fit.
25. A PR proves anchors only. Reason: W3 gives the planted run to the sweep. Rejected: a `--copy` run inside a PR.

## What this design did not check

- No test and no scratch run, by the architect, by either council or in the refuter's two rounds. Byte-neutral is each PR's gate, not a result here.
- P1199's measurements (the footprint check, the rail ties, the round trip). Cited only.
- The councils' E lines were read by the councils. For the first revision the architect re-read `set_facts.py:1-33`, `commands/page.md:70-101`, `run_request.py:136-146` and `scripts.md:214-226`. For this one: `drawing_match.py:14-30` and `:60-70`, `kept_moves.py:186-232` and `:258-312`, `drawing.py:189-227` and `:293-298`, the `except` sites of `NotDrawnError`, `shell_line.py:66`, `find_offers.py:43`, W3 and the head of `tools/mutate.py`.
- The three conditions under which kept moves stay 9 of 9 through the predicate (PR 9). They are read from the code, not run.
- The 42 reads of a hole's `x` or `y` in 9 breadboard modules. The refuter's count, not repeated.
- What else the rebuild golden loses in PR 13 beside kept moves' words and a moved jumper's bends. PR 13's diff says it.
- Whether `Footprint` gives a shortfall per axis for a turned part. PR 14's to prove.
- The walk projects' kept files, for the three old code strings.
- `changes_between`'s body, so `changed` as `WiringChange` rows is H.
- Whether `parts.py --need` is the right next step for an off-pitch part. Only that the argument exists was read.
- Whether a part record's contacts fit `Footprint.contacts`; only the board's `joined_pads` reader was read.
- `part_captions.py`, `part_pictures.py`, `label_measure.py` and `board_marks.py` line by line.
- The canvas artboards, and the page's behaviour from disk.
- Perfboard Designer's licence and router, perfwire and stripboard-py: the spike's job. A resistor's lead span: N-I's.
- Whether the FIT0193's rails and the blue boards' edge pads are joined inside the board. Queued for the PO's meter.
- The console's sizes and its fit on either board. They are P1367's ★C9, partly unverified.
- P1082 #1587's state, the stage of P1353 #1940, and what P1194's layers will be.
- The refuter read this revision (its "## Final" in the store's councils/p1352-design/refuter.md) and said to merge after three one-line corrections, made here. The delegated council's seats did not read it. Open from that read: no PR row says where `plan-layout` enters the catalogue (PR 12 or PR 14), and PR 13's moved jumper loses its drawn bends, a change the PO will see.
