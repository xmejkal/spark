# spark

**spark is a Claude Code plugin for gadgets built from an ESP32 dev board and off-the-shelf modules. It turns your idea
into a breadboard you can wire and firmware you can test.**

[![Twenty wires draw themselves, one after another, onto a breadboard that holds a FireBeetle 2 ESP32-S3, a display, a speaker, an amplifier, a microphone and a rotary encoder](docs/guide/wiring-guide.gif)](https://xmejkal.github.io/pixel-games/docs/wiring.html)

*The wiring guide of [pixel-games](https://github.com/xmejkal/pixel-games), small arcade games on an ESP32-S3 with a display, a speaker and a knob. spark's records and the bench photos drew it: the board's record (from DFRobot's dimension drawing), the part records, the pins spark assigned and, for the encoder's wires, its breadboard sheet. Every part is drawn to one scale, and the encoder's size is estimated from a photo. On [the page](https://xmejkal.github.io/pixel-games/docs/wiring.html) the twenty wires play one after another or one step at a time. The buttons in the picture work only there.*

From a list of parts, spark builds and checks the design. It writes a *breadboard sheet*: the parts and the wires, one
step each. It writes a *pin map*: a file that tells your firmware which board pin each part uses. It also makes a
*simulation* for [Wokwi](https://wokwi.com), an online ESP32 simulator that runs your firmware before you flash it.
It researches a missing part from the vendor's own documents, and the same build is a first-draft circuit board.

[<img src="docs/images/readme/miro-story-map.png" width="260" alt="The user story map by release on Miro">](docs/guide/how-spark-is-made.md) [<img src="docs/images/readme/design-viewer.png" width="260" alt="The breadboard viewer designed in Claude Design">](docs/guide/how-spark-is-made.md) [<img src="docs/images/readme/design-perfboard.png" width="260" alt="The perfboard viewer designed in Claude Design">](docs/guide/how-spark-is-made.md)

## The vision

A person brings a vague idea to a conversation. The AI helps them shape it and walks them to a circuit of modules on a
breadboard with working firmware, then, once it is tested, to a board to order, and later a 3D model and an enclosure.
It is for a hobbyist with an ESP32 dev board, not for chip-down boards made in volume ([the vision](scrum/VISION.md)).

## Where it stands

On 2026-12-01, spark was at v0.9.0, an MVP that was not launched. That day, 69 days after the first commit, the repository held 698 merged
pull requests, 1,454 issues (746 open), 58 Operations in the catalogue, 8,266 Python test functions and 5,946
mutation rows ([how each was counted](docs/guide/how-spark-is-made.md#where-it-stands-in-numbers)). Each journey step's
status and the date of its proof are in [What works today](#what-works-today).

## Technologies and interfaces

- **Python 3**: the core, the areas and the CLI in `scripts/`. Most scripts answer in JSON with `--json`.
- **The Claude Code plugin**: the conversation, with commands, skills and agents that reach the core through the CLI.
- **The MCP server** ([`servers/mcp`](servers/mcp/README.md)): `show-layout`, `edit-layout`, `add-surface`, `make-picture`, `undo-layout-edit` and `redo-layout-edit`, and (P1534) `show-flow`, `needs`, `match`, `offer`, `tally`, `requirements`, `pick`, `needs-set` and `build-board`, over stdio for Claude
  Desktop and Claude Code, over Streamable HTTP for claude.ai (P1451), and with `--web` to a browser on one project (P1687), on the official MCP Python SDK.
- **TypeScript** ([`screens/`](screens/README.md)): the viewer and editor of the breadboard sheet, an MCP App in Claude Desktop and a page in a browser (`python -m spark_mcp --web`, P1687), where every served tool has a screen (`deploy` as its dry run alone), from `show-flow` on (P1688); needs and parts are one page with pictures and Keep this pick (P1689); requirements are previewed and kept by one press, and the build shows its stages, each ticking live as the build reaches it, a reload coming back to it, and ends on the board (P1690, P1700); the firmware check, the scenario's dry run and the flash image each have a page (P1691); the look and the deploy's dry run have one too (P1692), and the look's board question is answered there with a Yes (P1727).
- **The project page**: a private Claude Artifact that `/spark:page` publishes, with a button for the next step.
- **Hardware and tools**: ESP32 dev boards, MicroPython, [tscircuit](https://tscircuit.com), [Wokwi](https://wokwi.com)
  and [the tools spark calls](docs/guide/how-it-works.md#the-tools-spark-calls).

## Architecture

One core, many interfaces. Each job is an *Operation*, a small class in one area. The core runs it for the CLI
(`run_cli`) and for the MCP server (`CatalogueRunner`, over the Operation catalogue), with one envelope for both. A
frontend parses and shows, with no logic of its own ([#94](https://github.com/xmejkal/spark/issues/94) moves the last areas).

```mermaid
flowchart LR
    plugin["Claude Code plugin"] --> cli["CLI, --json"]
    page["project page"] --> cli
    app["viewer, MCP App"] --- mcp["MCP server"]
    cli --> core["core: Operation, result, envelope"]
    mcp --> cat["Operation catalogue"] --> core
    core --> areas["areas in the journey's order: idea, sourcing, design, build, checks,<br/>layout, breadboard, firmware, bench, flow"]
    areas --> records["records: JSON facts with sources, and the person's store"]
```

spark exports facts, never behaviour: a pin and its reason, a wire, a check's verdict, but never a threshold, a timing
or a driver. The conversation writes the firmware. [The map of the code](docs/guide/map.md) lists each area.

## How it is made

One person, the product owner, with a team of Claude agents. Every card is an issue on a
[GitHub Projects board](https://github.com/users/xmejkal/projects/2), Kanban from Idea to Done, with limits that the
pre-push hook checks. Discovery draws journeys and story maps on Miro; screens are designed in Claude Design and checked
in Chrome. A story gets a plan, a plan council, a builder in its own worktree, a sized review and a merge. Sonnet builds
and reviews, Opus plans and refutes, and the best model writes designs ([the whole process](docs/guide/how-spark-is-made.md)).
Every push runs the changed modules' tests, and a mutation sweep proves that the suite catches planted defects ([how spark is tested](docs/guide/how-spark-is-made.md#how-spark-is-tested)).

## spark in 60 seconds

Name the dev board and the parts in `requirements.json`:

```json
{"board": "firebeetle2-esp32s3", "parts": ["tactile-button", "led-red-5mm"]}
```

In Claude Code, type `/spark:build`. In a terminal, clone spark and run the same chain from the clone:

```sh
git clone https://github.com/xmejkal/spark
python3 spark/scripts/check_spine.py requirements.json --keep .
```

spark builds the board, checks it, and keeps what it made in the project folder. This run took 7 seconds:

<!-- output: run 2026-11-01, spark 0.9.0 -->
```text
  wrote board.tsx
  wrote breadboard.md — the parts and how to wire them on a breadboard
  wrote firmware/pins.py — the pins the firmware imports
  wrote sim — the simulation project: diagram.json, wokwi.toml and the chips
  ...
  [ok  ] build            7 trace(s), 0 errors, tsci 0.0.2600
  ...
  the chain runs end to end
```

`breadboard.md` gives one connection per step, by the labels printed on the board. Step 6 of this run:

> 6\. Run a jumper from board D3 to the row of 6x6 mm tactile push button A.

## Install

This version is public to read. To use it, ask first ([the license](LICENSE)). You need Claude Code, Python 3.9 or newer and Node 20 or newer. The runs for these docs were on macOS, and every sweep runs setup and the first steps up to the build from an empty home, on Python 3.9 (`/usr/bin/python3`) and the gate's Python (`tools/clean_install.py`). In Claude Code:

```
/plugin marketplace add xmejkal/spark
/plugin install spark
```

Then, in a project folder, type `/spark:init` to write the project's files. Type `/spark:setup` to install the tools spark needs. It
installs them after you see the commands and say yes. [Build](docs/guide/journey/build.md) in the journey guide gives the details for
Linux and says what an update replaces.

## Two roads to a board

**From what you own.** Type `/spark:drawer` and say what you own, then `/spark:idea` and say what you want to make.
Claude turns your words into needs, you pick a part for each, and the picks become a requirements file
([a recorded run](docs/guide/journey/recorded-run.md)). **From a file you write**, as above: `boards.py --list` and
`parts.py --list` print the ids ([what else the file takes](commands/build.md#the-requirements-file)). Then type
`/spark:build`, and after it `/spark:init` again, which names the rails and runs `check_all.py --project .`. An AI agent
adds `--json` and follows [the contract](docs/guide/agents.md#the-contract-first).

## What works today

[![The spark journey in eight steps, and how far each works today](docs/guide/journey.svg)](docs/guide/journey.md)

Each status comes from runs for these docs and in walks, up to 2026-11-29. [The journey guide](docs/guide/journey.md)
shows the output of each step and gives each status in full. **works**: it ran end to end for these docs or in a walk.
**partly**: it stops before its goal, or part of it was not run here. **not yet**: nothing does it yet.

| step | today | with |
| --- | --- | --- |
| [Drawer](docs/guide/journey/drawer.md) | **partly**: the scripts that list and write what you own ran, and `/spark:drawer` raised a count on your words in walk 4, 2026-11-01. The DFRobot import read 106 lines on 2026-10-04 and a re-import changed nothing. AliExpress has no importer | `/spark:drawer` |
| [Idea](docs/guide/journey/idea.md) | **works**: the conversation took a goal to needs, picks and a requirements file in the P711 walk 3, 2026-11-16, and in the P934 walk with three of four picks clicked on the page, 2026-11-22 | `/spark:idea` |
| [Research](docs/guide/journey/research.md) | **partly**: the store search (`--need`, owned first), `research.py` (DFRobot wiki docs, geometry questions, 2026-11-11), `--find-documents` (2026-11-21) and `--find-passages` (2026-11-30) run. The parts-researcher ran (walk 4, `/spark:identify`, P934); the part-finder and datasheet-reader did not | `/spark:research`, `/spark:identify` |
| [Build](docs/guide/journey/build.md) | **works**: a board, sheet, pin map and Wokwi diagram. No Wokwi part: exit 0 (P1207). `layout.py edit` keeps a moved part (P1237) and a perfboard trail (P1552). Perfboard trails, 2 faces (P1385). The App shows and edits the breadboard and the perfboard, 2026-12-06 (P1438, #2372) | `/spark:build`, `layout.py show`, `layout.py edit` |
| [Checks](docs/guide/journey/checks.md) | **works**: `check_all.py` runs spark's five deterministic checks in one command. A button-and-LED project on the XIAO C6 ends exit 0, with 3 `?` lines, 2026-11-28 (P346) | `check_all.py`, after `/spark:init` again |
| [Firmware](docs/guide/journey/firmware.md) | **partly**: an import check proves the firmware's names, not that it drives every signal | `/spark:build`, `assign_pins.py --emit-pins`, `check_firmware.py` |
| [Simulate](docs/guide/journey/simulate.md) | **works**: `run_scenario.py` runs your firmware in Wokwi on the built diagram and keeps a dated log. A scenario that names a component the diagram lacks stops before the run. `--dry-run` needs no token. On 2026-11-01 the FireBeetle 2's button changed its LED's effect there (walk 4) | `/spark:build --keep .`, then `run_scenario.py` |
| [Bench](docs/guide/journey/bench.md) | **partly**: `deploy.py` flashes the firmware after your yes. A breadboard wired from its sheet ran an e-paper clock on a FireBeetle 2 C6, `ready seen`, 2026-11-22 (P934), with no simulation. A simulation-tested image ran on a FireBeetle 2 alone, 2026-11-01 (walk 4), not yet on a wired breadboard | `/spark:deploy`: `look.py`, `deploy.py`, `grant.py`, `live.py` |

## Commands, skills and agents

- **Commands** in Claude Code: `/spark:init`, `/spark:setup`, `/spark:drawer`, `/spark:idea`, `/spark:research`,
  `/spark:identify`, `/spark:build`, `/spark:deploy`, `/spark:page` and `/spark:online`.
- **Skills**: `spark-design` designs a board, `spark-review` reviews and gates it, `spark-reverse-engineer` reads one
  from a photo. **Agents**: `part-finder`, `datasheet-reader`, `parts-researcher` and `design-reviewer`.
- **Without Claude Code**, the scripts run in any terminal; read [the exit codes](docs/guide/agents.md#the-outcomes-and-their-exit-codes)
  first. [The commands guide](docs/guide/commands.md) gives each one's use, what it writes and what it refuses.

## Honest limits

- **spark refuses rather than guesses.** A missing fact stops it, or it goes on with a stand-in that it names, and a
  check that was unable to look never reads as a pass. [What never to assume](docs/guide/agents/never-assume.md) lists the gaps.
- **The generated board is a draft.** No check here is a design-rule check, and tscircuit's autorouter can make
  shorts. [From draft to order](docs/guide/journey/from-draft-to-order.md) gives the steps before you order a board.
- **The reviewer agents in `spark-review` are less proven than the checks.** The only measurements were a few eval
  runs, one to three per arm, against a baseline with no plugin
  ([tabled in the 2026-09-24 audit](docs/archive/audit-2026-09-24/autonomous-agent-readiness.md#on-the-eval-and-the-reprioritisation-it-drove)).
  Each run was graded on what the agent found, not by a script. Commit 066c4af removed the cases. "The reviewers
  help" is plausible, not measured.
- **The bench proved little so far.** `deploy.py` ran on a XIAO ESP32-C6 (2026-10-14 to 10-23), a LilyGO T-Display
  (10-26), a FireBeetle 2 ESP32-S3 (10-31 to 11-19) and a FireBeetle 2 ESP32-C6 wired from its sheet (11-22, P934).
- **Not run for these docs.** The runs here used the scripts. Walks ran the four conversations. Neither ran these:
  - the part-finder and datasheet-reader agents, and the DFRobot order import
  - the agents of `spark-review`, and the `spark-design` and `spark-reverse-engineer` skills, and `check_all.py` on a board written by hand in tscircuit
  - the plugin install above, a tscircuit install that `/spark:setup` made, and any run on Linux or Windows

## More

- [The glossary](GLOSSARY.md): the words this repository uses its own way. Then [the journey guide](docs/guide/journey.md),
  [developing spark](docs/guide/developing.md) and [how spark is made](docs/guide/how-spark-is-made.md).
- **Found a problem?** [Open an issue](https://github.com/xmejkal/spark/issues/new) with the command you ran, its
  output and spark's version (in `.claude-plugin/plugin.json`).

---

v0.11.1 · [All rights reserved](LICENSE) · built with the tscircuit engine. You may read this version, not use, copy or change it. Older versions keep their license: MIT up to tag v0.9.0, then PolyForm Noncommercial 1.0.0. The command line, the plugin and the chat server run on this repository alone. The second start of the chat server, `python -m spark_mcp.app`, needs a package that is not public.
