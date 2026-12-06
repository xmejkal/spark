# Area: design

Back to [level 1](../README.md). Words are in the [glossary](../glossary.md). The files that move here are in the
[refactor plan](../refactor-plan.md#appendix-what-moves-where-by-name).

New names (proposed): `PinAssigner`, `PinMap`, `BoardEmitter`, `NeedsService`, `ImpossibleError`, the modules
`loader`, `pin_assigner`, `board_emitter`, `board_sections`, `power_rails`, `board_components`, `need_requirements`, `footprint_emitter`, one module per
Operation of `parts.py` since P726 (`find_offers`, `list_needs`, `match_needs`, `show_offer`, `write_requirements`, `tally_cost`,
`set_needs`, `pick_parts`), and the Operation names below.

## Level 2: what design does

Design turns a goal's needs and the requirements file into a design: the parts picked, a pin for each signal and
the board file that wires them. It writes facts only, the pin map and the board file, never firmware behaviour.

### Its operations

| Operation | CLI | Effects |
|---|---|---|
| `need`, `needs`, `match`, `offer`, `requirements`, `tally` | `parts.py` with that flag, on `run_cli` since P726 (`find_offers.FindOffers`, `list_needs.ListNeeds`, `match_needs.MatchNeeds`, `show_offer.ShowOffer`, `write_requirements.WriteRequirements`, `tally_cost.TallyCost`, each on records' `AnswerOperation`) | reads, writes for `requirements` |
| `needs-set`, `pick` | `parts.py` with that flag, on `run_cli` since P726 PR 3 (`set_needs.SetNeeds`, `pick_parts.PickParts`); the CLI adapter reads the JSON payload and hands it in | reads, writes |
| `audit` | `parts.py --audit`, on `run_cli` since P707 (`audit_records.AuditRecords`) | reads |
| `list-boards` | `boards.py --list`, on `run_cli` since P707 (`list_boards.ListBoards`) | reads |
| `assign-pins` | `assign_pins.py requirements.json` | reads, writes `pins.py` with `--out` |
| `emit-board` | `emit_board.py`, over `BoardEmitter` since P706 (`read`, `emit`, `notes`) | reads, writes `board.tsx` |
| `emit-footprint` | `emit_footprint.py` | reads, writes a footprint file |

`audit` and `list-boards` live here because both ask whether a board stops the chain at the footprint
(`footprint_gaps`, `footprint_stop_line`). That is a design fact, so the Operations moved up to it (P707). A callback passed
down into records and sourcing would be a parameter with one value.

### Its components

| Module | Holds |
|---|---|
| `design/loader.py` | `load` and the `Design` Value, moved from `design.py` in P702 (the name avoids `design/design.py`) |
| `design/set_needs.py`, `design/pick_parts.py` | `SetNeeds` (`needs-set`) and `PickParts` (`pick`, with `what_a_pick_wrote`): the two payload writes of the goal (P726 PR 3); `goal_handlers` is gone |
| `design/find_offers.py` | `FindOffers` (`need`): what you own and what spark knows for a need, the words against every record and drawer entry (P743, P726) |
| `design/pin_assignment.py` | `AssignPins` (`assign-pins`, P1436): the pin map as an Operation; `assign_pins.py` is one `run_cli` call over it |
| `design/list_needs.py` | `ListNeeds` (`needs`): a project's needs, one line each (P726) |
| `design/match_needs.py` | `MatchNeeds` (`match`): each need with the store's candidates, paged from `--from` (P726) |
| `design/show_offer.py` | `ShowOffer` (`offer`): what one offer says of itself (P211, P726) |
| `design/write_requirements.py` | `WriteRequirements` (`requirements`): the picks as the project's requirements.json, reads and writes, a dry run reads (P726) |
| `design/tally_cost.py` | `TallyCost` (`tally`): the cost line of the cost group, here because it reads `needs`, which sourcing may not import (P721, P726) |
| `design/needs.py` | a goal's needs, matched against the store, the holds and the pick, moved from `scripts/needs.py` in P704 with the extractions P700 left. Its reason guard `kept_reason` went to `core/text_guards.py` |
| `design/need_requirements.py` | the requirements file from the picks, `unserved_keys` and `parts_left_listed` (P708) |
| `design/restricted_pins.py` | `RestrictedPins`, moved as is in P702 |
| `design/pin_assigner.py` | the pin assignment, moved from `assign_pins.py` in P702. The CLI `assign_pins.py` stays in `scripts/` and defines `main` only |
| `design/netlist.py` | `Netlist`, moved as is in P702 |
| `design/board_emitter.py` | what stops a bad input and gives the board file: `read_inputs`, `BoardInputs`, `RefusedInputError`, `PART_GAPS`, `board_file`, `REFUSED_INPUT_MESSAGE`, the stage names `SCHEMATIC_STAGE` and `FOOTPRINT_STAGE`, and since P706 `design_notes` (the six note loops that were `emit_board.main`'s) and `BoardEmitter`, a Facade of the three (`read`, `emit`, `notes`) that the build calls in process. The file writer moved from `emit_board.py` in P703, and P708 split it. The CLI `emit_board.py` stays in `scripts/` and defines `main` only |
| `design/board_sections.py` | `emit` and every `*_lines` function: each section of the tscircuit file (P708) |
| `design/power_rails.py` | the rails and the power nets: their names, who drives them and what loads them (P708) |
| `design/board_components.py` | the parts: their names, their gaps and their place on the first-draft layout (P708) |
| `design/audit_records.py` | `AuditRecords` (`audit`) and `walk`, the audit of every record and drawer link, moved from `goal_handlers` (P707) |
| `design/list_boards.py` | `ListBoards` (`list-boards`): the boards a project can switch to, each with its layer, the active mark and `stops_why`; it was `boards.py --list`'s branch (P707) |
| `design/design_operations.py` | `OPERATIONS`, the eight Operations by their printed `op` (P707, P726). A module, because the `__init__` imports nothing. `parts.py` routes a flag with a row in its own table to the core by this table |
| `design/footprint_emitter.py` | the footprint writer, with `why_no_footprint`, moved from `emit_footprint.py` in P703. The CLI `emit_footprint.py` stays in `scripts/` with `main` and `_report`, which prints. `footprint_stop` came from `boards.py` in W6-R3a (P718) |
| `design/fab.py`, `design/copper.py` | the fab house's numbers and the copper rules, moved as is in P702 |
| `design/design_codes.py` | the leaf of codes (P700): one per refusal of `load`, `assign_pins`, `emit_board` and `emit_footprint`, moved as it is in P703. A `DesignError`, an `ImpossibleError` and a `RefusedInputError` carry a `code`, and `why_no_footprint`, `why_wrong_kind`, `why_header_disagrees`, `board_file` and `board_to_draw` return a `Refusal`. No CLI writes a code yet |
| not here: `part_shape.py` | it went to `breadboard/part_shape.py` in P703 (P698, the U1 edge) |
| `design/__init__.py` | the index docstring alone since P702: it imports nothing. The area's `OPERATIONS` sit in `design_operations.py` (P707) |

### Its seams

Design runs no outside program, so it has no Adapter. Its only effect is `OutsideWorld.write`; its Operations on `run_cli` take the core's `build_bare_outside_world`, and the six of `parts.py` answer through records' `AnswerOperation` and `Answer.to_result` (P726). It reads part and
board records through records, and offers through sourcing's `Matcher`.

Design imports sourcing, records and core.
No edge goes up since P703: `part_shape`, which imported `spark.breadboard.drawing`, moved to breadboard
([P698 #943](https://github.com/xmejkal/spark/issues/943) planned it).

## Level 3: how design is built

```mermaid
classDiagram
  class Design {
    <<Value>>
    path
    project
    requirements
    board
    parts
    signals
    rules
  }
  class RestrictedPins {
    <<Value>>
    why_refused(gpio, role)
  }
  class PinAssigner {
    <<Service>>
    assign(board, signals) PinMap
  }
  class PinMap {
    <<Value>>
    assignments
    leftover
  }
  class BoardEmitter {
    <<Facade>>
    assume_missing_sizes
    read(path, project) BoardInputs
    emit(inputs)
    notes(inputs) list
  }
  class NeedsService {
    <<Service>>
    match(need, matcher)
    offer(need)
    pick(pairs)
  }
  class Netlist {
    <<Value>>
    elements
  }
  class ImpossibleError {
    <<Error>>
    status$
  }
  PinAssigner ..> Design
  PinAssigner ..> RestrictedPins
  PinAssigner ..> PinMap
  PinAssigner ..> ImpossibleError
  BoardEmitter ..> Design
  BoardEmitter ..> PinMap
  NeedsService ..> Design
```

`Design` exists as a namedtuple (`loader.Design`). `PinMap` exists as a namedtuple too (`pin_assigner.PinMap`, P783):
`assign` returns it, and it unpacks as `assignments, leftover`. It has no `render()` or `pin_module()`: the board is not
the map's, and `source` and `pulled_up` are the module's, so methods would only forward the call. They stay functions,
`render(board, assignments, leftover)` and `pin_module(board, assignments, source, pulled_up)`.

`ImpossibleError` is in `pin_assigner.py` (P709 renamed it from `Impossible`), and its class
attribute `status` is `problems`, because the design asks for something the board cannot do.

The pin map is written as MicroPython's `pins.py` today (`pin_assigner.pin_module`). It stays in design until a second
platform exists. Then the text form moves behind a Renderer per platform, chosen by the platform the requirements name.

### The main flow: requirements to board file

```mermaid
sequenceDiagram
  participant OP as emit-board Operation
  participant LD as loader
  participant PA as PinAssigner
  participant BE as BoardEmitter
  participant OW as OutsideWorld
  OP->>LD: load(requirements, project)
  LD-->>OP: Design, or DesignError code no_board
  OP->>PA: assign(design.board, design.signals)
  PA-->>OP: PinMap, or ImpossibleError
  OP->>BE: emit(design, pin_map)
  BE-->>OP: board.tsx text
  OP->>OW: write(project / board.tsx)
  OP-->>OP: OperationResult with data.wrote
```

### How design is tested alone

- Records from `tests/data/`, read through `RecordFolders(tmp)`. No tool and no network.
- `PinAssigner`, `board_file` and `design_notes` are pure: a `Design` in, a value or a text out. `BoardEmitter.read` reads
  the files, and a build test subclasses `BoardEmitter` to make `read` or `emit` raise (`tests/test_build_service.py`).
- The goldens of `assign_pins.py --json` and `emit_board.py` on fixture projects stay unchanged through the move.
- `no_board` (D16): only when neither the requirements nor `boards/active.json` names a board. Its callers are
  `live.py:91`, `emit_footprint.main` and `design.load`.

### How a new implementation is added

- A new board is one JSON record in `boards/`. `RecordKind` for boards checks it.
- A new part is one record in `parts/`. The design reads its facts and needs no code.
- A pin map for a second platform is a Renderer of `PinMap`, added with that platform.

`pin_assigner.ROLE_PENALTY` stays a named constant in `pin_assigner.py` (the PO, epic #94, 2026-10-26: *"leta go with a then"*). The onboard roles live once in `boards.ONBOARD_ROLES`.
