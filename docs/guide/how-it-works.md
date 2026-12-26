# How spark works underneath

spark is three things:

- a set of Python scripts;
- a library of facts about boards and parts, each a
  [record](../../GLOSSARY.md#record--and-the-four-places-one-lives);
- pages that tell Claude when to run which script.

The [commands](commands.md) and skills are those pages. The scripts do the work, and each one runs on its own. This
page is the map. On Miro, [the code architecture frame](https://miro.com/app/board/uXjVEavQ4JQ=/?moveToWidget=3458764687681319899) draws the modules and classes.

## From a requirements file to a built board, then the checks

`/spark:build` runs one script, [`check_spine.py`](../../scripts/check_spine.py), the chain. It takes a
[requirements file](../../GLOSSARY.md#the-requirements-file) (a dev board and a list of parts) through every stage and
says which stage stopped it, if any:

```mermaid
flowchart LR
    req["requirements.json"] --> board["board"] --> sch["schematic, with the pin map"]
    sch --> fp["footprint"] --> build["build"] --> sim["simulation: the diagram"]
    sim -. you run it next .-> checks["check_all.py: five checks"]
```

A schematic note is a problem, so the run exits 1 though the board builds. `check_spine.py --help` says what each code
means. The build's output prints the stages below, from one table, `stages.BUILD_STAGES` (P852):

<!-- spark:stages build-board -->

| stage | what it is | how it ends when not ok |
|---|---|---|
| requirements | the requirements file, read as a design before any folder is made | could-not-run: a design error, with its own code (design_codes) |
| board | the board record the requirements name, from the project, the store's shelf or spark's library | could-not-run: `board_unusable` |
| parts | the part records the requirements name; listed only when it does not end ok | could-not-run: `board_only_with_parts`, `no_parts`, a design error, with its own code (design_codes); skipped: `board_only` |
| schematic | board.tsx, written by the board emitter with the pin map made inside it | could-not-run: a design error, with its own code (design_codes), `stage_crashed`, `schematic_refused`; problems: pins that cannot be placed, with the design's own code (design_codes); skipped: `board_only` |
| schematic-notes | what the board emitter notes about a board it wrote; listed only when there is a note, and the build goes on | problems: `schematic_noted` |
| footprint | the board's footprint that board.tsx imports, drawn with the design's rules | could-not-run: a design error, with its own code (design_codes), `stage_crashed`; skipped: `board_only` |
| build | the board engine (tsci) builds board.tsx, and the copper is counted | could-not-run: `tool_missing`, `file_refused`, `tools_list_broken`, `stage_timed_out`, `tool_cannot_build`; problems: `design_not_built`, `part_stranded`, `not_routed`; skipped: `board_only` |
| simulation | the Wokwi diagram, its chips and wokwi.toml; no simulation runs | could-not-run: `tool_missing`, `simulation_fact_missing`, `chip_not_compiled`, `stage_timed_out`, `converter_lacks_part`; skipped: `board_not_in_wokwi`, `pin_not_in_wokwi_part`, `stand_in_definition_missing`, `every_part_skipped`; problems: `no_diagram`, `diagram_unwired` |
| check_spine | not a stage the build runs: an error of the run itself that no stage caught | could-not-run: `stage_crashed` |

<!-- /spark:stages build-board -->

`/spark:build` stops after the simulation stage. You run [`check_all.py`](../../scripts/check_all.py) next; it runs the five checks on what was built. The [journey guide](journey/build.md) shows a real run.

The files that join the steps:

| file | written by | read by |
| --- | --- | --- |
| `requirements.json` | you, `parts.py --requirements` from your picks (it keeps a row for each entry it wrote in `.spark/requirements-origin.json`, to name an entry written for a pick that is gone; every real write writes that record, with no row when it wrote no entry), or the `spark-design` skill with you | the chain, `assign_pins.py`, and `check_all.py` for buildability and physics |
| `board.tsx`, and the dev board's footprint beside it | the schematic and footprint stages, kept with `--keep .` | tscircuit |
| `dist/board/circuit.json`, the built netlist | tscircuit's build, kept by `--keep` only when it built (else an earlier one stays, named, P1088) | every check, `init_project.py` (to name the rails), and the Wokwi converter |
| `sim/diagram.json`, `sim/wokwi.toml` and the chips | the simulation stage, kept with `--keep` or `--sim-dir` | `wokwi-cli`, and Wokwi for VS Code |
| `.spark/rules.json` | `init_project.py`, then you | the checks, and the generator, which sizes a rail's traces from its `max_current_a` |
| `.spark/needs.json`, and `.spark/needs-basis.json` beside it: the sha256 of the goal and the must lines the needs were written from, and the ids of the needs | `parts.py --needs-set` (the second only on a write that defines a need, or a review: `[]`), `--pick` for a need's pick, `--needs-drop`, `--move-hold --apply` (which takes a pick off one project's need and keeps the need, and picks the part for another) | `parts.py --match`, and `flow.py`, whose needs phase is out of date when the goal or the must lines changed, and whose idea phase is out of date when a need was dropped |
| `.spark/cache/<variant>.pins_arduino.h`, the vendor's pin header | `check_vendor_pins.py` without `--offline` | `check_vendor_pins.py --offline` and `check_all.py`'s vendor-truth, which fall back to spark's own copy for the variants of the two boards it ships (`dfrobot_firebeetle2_esp32s3`, `XIAO_ESP32C6`) |
| `parts/<id>.json` | research | the chain, which takes a project's own record first |
| `firmware/pins.py` | `check_spine.py --keep`, or `assign_pins.py --emit-pins` | your firmware |
| `.spark/check-firmware.json`, the check record: the free checks' status, counts and result lines, their time and the pin map's names, the sha256 of the files under `firmware/` and `tests/` (secrets files left out); `.spark/check-design.json`, the same of the design checks (P1255) | `check_firmware.py`, when `firmware/` is there (P1209); `check_all.py` in a project | `flow.py show` and the page, for the simulation line and the build's Design checks line; no gate |
| `breadboard.md`, the parts and how to wire them | `check_spine.py --keep .` after a build that finished, or `breadboard.py` | you, at the bench |
| `breadboard.json`, the same steps drawn on a Wokwi half breadboard | the same, when the board is in `data/wokwi-geometry.json` (a board drawn from its own record gets `breadboard.svg` alone, P412) | you, in a new project on wokwi.com |

The converter's own [ARCHITECTURE.md](../../tools/circuit-to-wokwi/ARCHITECTURE.md) shows its part of the path.

## The scripts

Each one is described in its own words, the first line of its docstring. Most checks and chain scripts take `--json`.
[The JSON guide for AI agents](agents/json.md#which-scripts-take---json) lists which do and which do not; `breadboard.py` and `tools.py` do
not.

### The one command for checks

- `check_all.py`: every deterministic check, in one call, with one answer. It prints what `--project` found for each
  input it resolves by convention. The build and the requirements come from the folder that `--project` names. The
  rules, the parts and the boards come from the project that the build reads, the nearest one up from that folder. It
  runs the five checks below. It does not run the generator's CONFLICT test or
  read the notes in `board.tsx` ([P109](https://github.com/xmejkal/spark/issues/43)).

### The checks

Each by its name in check_all's answer:

- **vendor-truth**, `check_vendor_pins.py`: does the board definition match what the vendor says, or only what somebody
  typed? It re-derives the pin map from the vendor's own `pins_arduino.h`.
  - Inside check_all it never fetches. It reads the header a live run kept in the board's project,
    `.spark/cache/`, else spark's own copy of espressif/arduino-esp32's variant header, which spark keeps only for
    the variants of the two boards it ships, `dfrobot_firebeetle2_esp32s3` and `XIAO_ESP32C6` (committed 2026-09-24);
    a board on any other variant needs its own copy, kept by a live run.
  - Run on its own without `--offline`, it fetches through the GitHub CLI `gh` and keeps the header in the board's
    project ([your own dev board](#your-own-dev-board), step 4).
- **buildability**, `check_footprints.py`: will this board be buildable, and will the parts go in it? It checks:
  - a drill against the pin that goes in it;
  - an annular ring against what a board house can make;
  - a via's hole and pad against what a board house can make;
  - a capacitor's value against its package;
  - two identical connectors close together (within 25 mm), whose plugs can be swapped.

  Plated holes it could not read are counted, not dropped.
- **physics**, `check_physics.py`: does the built board obey physics, or only itself? Trace current, capacitor
  derating, resistor dissipation, I²C rise time, and whether each rail's supply covers what it feeds. It needs each
  rail's values from `.spark/rules.json`:
  - With no rail named, it says it could not run.
  - A null `max_current_a`, or `i2c_hz` or `i2c_bus_capacitance_pf` on a named bus (P1981), is a `?` line, no change of outcome.
  - A null `nominal_volts` skips the capacitor check without a word
    ([P107](https://github.com/xmejkal/spark/issues/41)). It also stops a resistor with no stated current from
    clearing, unless a supply pad's `volts` fact states the rail.
  - Only `check_all.py --project` checks whether a rail's supply covers what it feeds, and only it clears a resistor
    by the rail-span bound or names a bus line no physics rule examined (P141), because only it has the records.
- **the-order**, `check_bom.py`: does the fab package order the parts the schematic specifies?
- **rules-vs-netlist**, `compare_design.py`: a written rule against the design that was actually built.

### The chain

- `check_spine.py`: the one thing that has to work, a module list in and a board that builds out. Its libraries are in `spark/build/`.
- `assign_pins.py`: which pin each signal should go on, and why. Scarce pins are spent last. `--emit-pins` writes the
  map for the firmware. It is the Operation `pin_assignment.AssignPins` (op `assign-pins`, P1436) over `pin_assigner.py` (its `assign` refuses unknown needs, sorts the signals, and a `PinPlacementService` places the named ones, then the rest, P2011), with `pin_map_writer.py` for `--emit-pins`.
- `emit_board.py`: a pin map and a module list, as a board file you can build (here, `board.tsx`). Its library is `spark/design/board_emitter.py` with `board_sections.py`, `power_rails.py` and `board_components.py`.
- `emit_footprint.py`: a board definition, turned into the footprint module its design imports.
- `flash_image.py`: a flash image with MicroPython and the project's files, for a headless simulation. It is the Operation `MakeFlashImage` (op `flash-image`) on the core, with `--json` (P1419).
- `run_scenario.py`: one scenario run in Wokwi after the firmware's `ready` text, with a dated log ([P130](https://github.com/xmejkal/spark/issues/64)). Since [P1078](https://github.com/xmejkal/spark/issues/1582) it is the Operation `RunScenario` (op `run-scenario`) on the core: `--dry-run` first, `--json` for an agent.
- `deploy.py`: puts the flash image that passed the simulation onto the board, with esptool ([P192](https://github.com/xmejkal/spark/issues/144)). It looks at the board first and asks the person's yes in their terminal. Before that read it asks the board question of `known_board.py` for a board that spark cannot tell, and stops for another board ([P892](https://github.com/xmejkal/spark/issues/1266)). `deploy_gate.py` is the gate of the token and the yes ([P219](https://github.com/xmejkal/spark/issues/201)). After the flash, `board_facts.py` copies a facts file to the board and reads it back, and `ready_probe.py` checks the board's files against the passed run's sha256s and reads `ready` ([P215](https://github.com/xmejkal/spark/issues/196)). Both talk to the board through `board_connection.py`, the one mpremote connection, which keeps mpremote's own error text.
- `look.py`: reads the board on USB with esptool, without changing it, and compares it with its board record; the board restarts, so the look asks you once per board first, and `known_board.py` remembers it. `board_look.py` is its library ([P219](https://github.com/xmejkal/spark/issues/201)).
- `grant.py`: the live grant, one yes the person types in their own terminal for one board and a time limit, after one look with esptool; `--check` finds it with `mpremote devs` only. The store keeps it as one file per board, named by the MAC with dashes, under `grants/`. `board_grant.py` is its library ([P253](https://github.com/xmejkal/spark/issues/265)). `--scope deploy` gives a deploy grant, a second file (`<MAC>-deploy.json`) that `deploy.py` reads as the yes, through `StandingConsentStrategy`, for a look that matched and not for `--ignore-older-runs` ([P242](https://github.com/xmejkal/spark/issues/249)). A yes that another program collected (a relayed yes) can make a live grant, never a deploy grant, and `deploy_gate.py` refuses it for the erase ([P675](https://github.com/xmejkal/spark/issues/905)). Before its read it asks the board question of `known_board.py`, as the deploy does, and a MAC read that is not the kept board's stops it before its own yes ([P892](https://github.com/xmejkal/spark/issues/1266)).
- `live.py`: the live try. Inside a grant, it runs a short piece of code on the running board with mpremote and restarts the chip at the end. `board_live.py` is its library, and it calls `board_grant.py` and `spark/design/restricted_pins.py` before it sends anything ([P247](https://github.com/xmejkal/spark/issues/267)). Then it asks the board question, as `reach.py` does before its line ([P892](https://github.com/xmejkal/spark/issues/1266)).
- `board_doctor.py`: the board doctor. When esptool or mpremote cannot get into the board, it checks that the port is listed and reads the console with the port's lock, and it names one next step for the person's hands. Each tool's `silent_step` in the tools list sets the step for a silent board ([P282](https://github.com/xmejkal/spark/issues/326)).
- `spark/design/restricted_pins.py`: a library that `board_live.py` calls before a live try. It reads a board record's `usb` and `flash` pin roles and refuses code that writes one of their numbers anywhere, with the pin, its role and the record's sources ([P254](https://github.com/xmejkal/spark/issues/266)).
- `breadboard.py`: the built board as a breadboard sheet: the parts, each resistor they ask for, numbered wiring steps and a mermaid diagram of them by the
  board's printed labels and the parts' legs ([P202](https://github.com/xmejkal/spark/issues/161)), and what each record says to check before power ([P191](https://github.com/xmejkal/spark/issues/143)).

### The facts

- `boards.py`: which board the project is built around, checked against a contract. `--validate` keeps a board
  definition to facts, never decisions. Its library is `spark/records/board_records.py`.
- `parts.py`: what a part asks of the board it plugs into, and what is actually known about it. Every fact carries a
  value, a source and whether anyone checked; `--unverified` lists what nobody has. It also keeps the drawer and the
  needs, writes the picks and the requirements file from them, and marks a project's steps and tallies what they cost
  (`--step`, `--tally`; `cost.py` below does the counting).
- `init_project.py`: everything a project needs before any check can run, with nothing guessed. It is the Operation `project_init.InitProject` (op `init-project`, P1419), with `--dry-run`, and its library is `spark/build/project_setup.py`.
- `tools.py`: the tools spark depends on, found from one merged list. `/spark:setup` runs it. Its libraries are `spark/records/setup_report.py` (the picture: `status`, `to_install`) and `spark/records/tool_finder.py`, whose `ToolFinder(project).find` is the `find_tool` an Operation gets (P725).

### The libraries

Imported by the scripts above, and not run on their own:

- `spark/design/loader.py`: a design, loaded once: the requirements file, its project, the board, the parts and the rules;
- `spark/design/netlist.py`: the built design, as connectivity;
- `spark/design/copper.py`: how much current a piece of copper carries;
- `spark/design/fab.py`: what a board house can make;
- `platform_base/core/outcomes.py`: the exit codes and the three outcomes, defined once;
- `spark/records/store.py`: where spark keeps what it keeps;
- `spark/sourcing/`: the drawer (what you own), the part facts, the datasheets and the part Operations `parts.py` runs on the core;
- `spark/design/needs.py`: what a goal needs, and what the store offers for each (the Operations `find_offers.py`, `list_needs.py`, `match_needs.py`, `show_offer.py`, `write_requirements.py` and `tally_cost.py` answer `parts.py`'s goal flags); `need_requirements.py` beside it builds the requirements file from the picks;
- `spark/sourcing/run_cost.py`: what a project's run cost, read from the transcripts of the sessions its steps ran in,
  tool names and counts only. `parts.py --step` and `--tally` use it. The CLI `cost.py` reads one transcript:
  `cost.py <transcript.jsonl>` says what that run cost;
- `spark/firmware/sim_project.py`: the simulation project a design implies, written by `check_spine.py`'s simulation stage.

## The data

| folder or file | holds |
| --- | --- |
| [`boards/`](../../boards/) | board definitions: the DFRobot FireBeetle 2 ESP32-S3 and the Seeed XIAO ESP32-C6. [`boards/README.md`](../../boards/README.md) has the schema, and the rule that a board definition carries facts, never decisions |
| [`parts/`](../../parts/) | part records, each fact with its source and whether anyone checked it |
| [`data/fabrication.json`](../../data/fabrication.json) | what a board house can make (minimum annular ring, via and drill sizes) and what a physical part is (package power ratings). Every script reads it rather than restating it |

**Your own files win.** A project's own `boards/<id>.json` or `parts/*.json` beats the shipped one of the same name. For
parts, a record on your shelf also beats spark's library, in every project; the project's own record beats both. spark
writes only the project `--project` names. Your board house's numbers go in `.spark/rules.json` under `fabrication`.

### Your own dev board

spark's library defines the FireBeetle 2 ESP32-S3 and the Seeed XIAO ESP32-C6. Another board needs its own definition, a
JSON file in the project's `boards/`. Steps 1–3 and 5 were not run for these docs; step 4's line is from a run on a
definition spark does not ship. [`boards/README.md`](../../boards/README.md) explains the format, but its steps are the
smart bin's, and name a Makefile and files spark does not have ([P127](https://github.com/xmejkal/spark/issues/61)).
With spark's own scripts:

1. **Copy the closest definition** from spark's `boards/` to the project's `boards/<id>.json`, and take the pin map from
   the vendor's own `pins_arduino.h`. In a folder that is not a project yet, run `init_project.py --board <id>` once the
   file is in `boards/`: it writes `.spark/` and `boards/active.json`, which the next steps need. A copy keeps the old
   board's header geometry (`physical.header`, `header_order`, `width_mm`, `height_mm`), and the footprint is made from
   it unchanged, so measure it again from the vendor's drawing.
2. **`boards.py --validate --project .`** checks every board definition against the contract: facts, never decisions.
   The `id` matches the file name and is a plain key: lower-case letters, digits and `-`. The `pins` keys, the
   `power_pads` keys and their rails, and `physical.footprint_export` are names — letters, digits and `_` — because the
   board is written with them as code, and `physical.header.drill_mm` is a number. Anything else is refused, as
   `pins key 'D 3' is not a name — letters, digits and _ (D3, SDA, A0): the board is written with it as code`.
3. **`emit_footprint.py --board <id> --project .`** makes the footprint, or names each field it still needs. With no
   header geometry at all, it names only `physical.header`.
4. **`check_vendor_pins.py boards/<id>.json`** compares the pin map with the vendor's header that
   `vendor.arduino_variant` names, fetched through the GitHub CLI `gh` ([install it](https://cli.github.com), then log
   in once with `gh auth login`). It keeps the header in your project's `.spark/cache/`, where `--offline` and
   `check_all.py` read it later, and its line names the file it wrote. A run on a FireBeetle 2 ESP32-C6 board file:

   <!-- output: run 2026-10-10, spark 0.8.1 -->
   ```text
     firebeetle2-esp32c6      ok  (20 pins against espressif/arduino-esp32 variants/dfrobot_firebeetle2_esp32c6/pins_arduino.h; wrote <your project>/.spark/cache/dfrobot_firebeetle2_esp32c6.pins_arduino.h)
   ```
   Commit that file with the board file: without it, `--offline` and `check_all.py` answer could-not-run for a board
   on a variant spark keeps no header for. A board file that no project owns (no folder above it holds `.spark/` or
   `boards/active.json`) is refused before anything is fetched (step 1).
5. **Name the id as `board`** in the requirements file. The chain takes the project's definition before the library's.

No contract check catches missing header geometry: `boards.py --validate --for-fab` answers ok on a board with a
`footprint_module` name and no header ([P121](https://github.com/xmejkal/spark/issues/55)); the name is trusted, and no
file in this repository draws the XIAO's; `boards.py --list`, `init_project.py --board`, and
`parts.py --audit`, `--match`, `--pick` and `--requirements` say such a board stops at the footprint stage. Nothing
compares copied geometry with the new board either.

## Your store

spark keeps what is yours in one folder outside every repository: `SPARK_HOME`, else `XDG_DATA_HOME/spark`, else
`~/.local/share/spark` ([`store.py`](../../scripts/spark/records/store.py)). It holds:

- the documents research kept;
- the catalog of parts research read and did not choose;
- your drawer;
- your shelf: records that every project then finds. One gets there when a drawer entry links a record from another of
  your projects, or when `parts.py --requirements` writes a file for a pick that came from the catalog or from another
  of your projects (a shelf for every part you choose is [P91](https://github.com/xmejkal/spark/issues/22));
- your boards, `boards/<MAC>.json`: one private record for each physical board that `deploy.py` flashed, with its
  type and each deploy (the project, the image's sha256, the date, the verdict and whose yes it was) ([P215](https://github.com/xmejkal/spark/issues/196)), and `known-boards/`: for each project, the board its looks read after your yes ([P865](https://github.com/xmejkal/spark/issues/1231)). `registered-projects.json` names each project that is not spark's and records its deploys with `bench.py record`, with its origin and its tool, and `launcher/bench.py` is the file such a tool runs to reach `bench.py`. Both are private ([P920](https://github.com/xmejkal/spark/issues/1302));
- your history, `history.jsonl`: one line for each event, appended, and private to you (0600 files in 0700 folders,
  refused inside a git work tree). The events are `step` (a project's step started, with the Claude Code session it
  ran in), `reused` (a pick taken from the library, your store or another project), `passed_over` (a part you passed
  over, with your reason) and `built` (a board that built end to end, with a digest of some of the facts the build read
  from the board and from each part: their pins, power and footprint, and each part's host parts; not a part's size or
  simulation stand-in, nor the board's pin roles). It keeps ids, project names, your reasons, and session ids; URLs and
  prices in their usual forms are taken out of a reason. `parts.py --tally` reads the Claude Code transcripts of those
  sessions (`~/.claude/projects`, tool names and counts only) for the cost line;
- the list of your projects, your tools list and your feedback notes to the team, `feedback/<id>/`, private ([P2135](agents/feedback.md));
- the tools `/spark:setup` downloads (`downloads/`) and what a drawer import brought in (`drawer-import/`).

The bench scripts shorten paths when they print: `<project>` is your project folder, `<store>` is this store, `~/` is your
home folder and `***` is an account token. A line for you to paste keeps its real paths, so it runs as it is.

## The tools spark calls

`/spark:setup` lists them, one job per line, with what fills each job on this machine:
`tools.py --status --project .` ([a real run](journey/build.md)).

`[ok  ]` on an MCP row (chip-docs, parts-search) means only that spark declares the server and Node is on the PATH.
Nothing checks that Claude Code has the server registered or that it answers
([P112](https://github.com/xmejkal/spark/issues/46)), or the Node version; espressif-docs needs Node 20 or newer
([docs/mcp.md](../mcp.md)).

What each job is:

| job | tool |
| --- | --- |
| bench | `sigrok`, off unless you turn it on |
| board-engine | tscircuit, installed into the project at the version spark pins |
| chip-docs | the espressif-docs MCP server, for `datasheet-reader` |
| diagram-converter | spark's own, in `tools/circuit-to-wokwi/` |
| firmware-image | MicroPython for the S3, used when a project names no board. A board's record names its own build, and the list holds the original ESP32, S3 and C6 builds and Seeed's XIAO C6 build. The original ESP32's build starts at 0x1000 inside the image (`flash_offset`, P335) |
| js-runtime | Node: runs the bundled diagram converter, npm (which installs tscircuit) and spark's two MCP servers |
| littlefs | `littlefs-python`: packs the firmware's files into the flash image |
| parts-search | the jlcpcb MCP server, for `part-finder` |
| pdf-text | reads datasheets |
| simulator | `wokwi-cli`. Compiling chips is local and free; a scenario run spends Wokwi CI minutes |
| ts-runtime | bun: runs tscircuit's `tsci`, which starts with `#!/usr/bin/env bun`, and a project's own converter |
| wokwi-mcp | Wokwi's MCP server, off unless you turn it on |

**MCP servers.** spark declares two in [`.mcp.json`](../../.mcp.json), both started with `npx -y` and no pinned version
([P112](https://github.com/xmejkal/spark/issues/46)):

- **jlcpcb** (`@jlcpcb/mcp`, an unofficial community package), part search for `part-finder`;
- **espressif-docs** (`mcp-remote` to Espressif's hosted server), Espressif's own documentation for
  `datasheet-reader`. It needs Node 20 or newer.

Wokwi's and sigrok's servers are one choice each in `/spark:setup`. [`docs/mcp.md`](../mcp.md) says why, and why
KiCad's is not offered.

**Optional.** KiCad's `kicad-cli` is used by the review and design skills for electrical-rule and design-rule checks
when it is installed. The design skill points to the official tscircuit skill for full syntax
(`npx skills add tscircuit/skill`).
