# spark

**spark is a Claude Code plugin for gadgets built from an ESP32 dev board and off-the-shelf modules. It turns your idea
into a breadboard you can wire and firmware you can test.**

[![Twenty wires draw themselves, one after another, onto a breadboard that holds a FireBeetle 2 ESP32-S3, a display, a speaker, an amplifier, a microphone and a rotary encoder](docs/guide/wiring-guide.gif)](https://xmejkal.github.io/pixel-games/docs/wiring.html)

*The wiring guide of [pixel-games](https://github.com/xmejkal/pixel-games), small arcade games on an ESP32-S3 with a display, a speaker and a knob. spark's records and the bench photos drew it: the board's record (from DFRobot's dimension drawing), the part records, the pins spark assigned and, for the encoder's wires, its breadboard sheet. Every part is drawn to one scale, and the encoder's size is estimated from a photo. On [the page](https://xmejkal.github.io/pixel-games/docs/wiring.html) the twenty wires play one after another or one step at a time. The buttons in the picture work only there.*

From a list of parts, spark builds and checks the design. It writes a *breadboard sheet*: the parts and the wires, one
step each. It writes a *pin map*: a file that tells your firmware which board pin each part uses. It also makes a
*simulation* for [Wokwi](https://wokwi.com), an online ESP32 simulator that runs your firmware before you flash it.

The top of this page says what spark is, where it stands, what it is built with and how it is made. The rest is the
manual: [spark in 60 seconds](#spark-in-60-seconds), [install](#install), [what works today](#what-works-today) and
[the honest limits](#honest-limits).

## The vision

A person brings a vague idea to a conversation. The AI helps them shape it into what the gadget must do and which
modules do it. It then walks them to a circuit of modules on a breadboard, with firmware that works. When the circuit
is tested and the person wants it, spark offers a printed circuit board to order. A 3D model and a printed enclosure
come later. One conversation then takes a small project, such as an RC cart, from needs to parts, firmware, a board
and a 3D model.

spark is for a hobbyist with an ESP32 dev board and a drawer of modules, not for chip-down boards made in volume. The
vision is the product owner's, in his words, in [scrum/VISION.md](scrum/VISION.md).

## Where it stands

spark is at version 0.9.0, an MVP that is not launched. Measured on 2026-12-01 with `git`, `gh` and the code:

| fact | count | how it was counted |
| --- | --- | --- |
| days since the first commit | 69 (2026-09-23) | `git log --reverse` |
| commits on `main` | 5,469 | `git rev-list --count HEAD` |
| merged pull requests | 698 | `gh pr list --state merged` |
| issues filed, of them open | 1,453, 747 | `gh issue list`, `tools/board.py status` |
| Operations in the catalogue | 58, in 10 areas | `len(CATALOGUE)` in `spark.operation_catalogue` |
| Python test functions | 8,266 | `def test_` in `tests/` |
| mutation rows | 5,946, in 499 files | `tests/mutations/*.json` |
| rows files of review findings | 302 | `docs/observations/rows/` |

The basic journey runs: a goal in words becomes needs, parts, a requirements file, a board that builds, a breadboard
sheet, checks, a Wokwi simulation and a flash to the board. Some steps work only in part.
[What works today](#what-works-today) gives each step's status, with the date of the run that proved it.

## Technologies and interfaces

- **Python 3** holds the core, the areas and the scripts. The scripts in `scripts/` are the CLI. Most answer in JSON with `--json`,
  for a person or an AI agent ([the contract](docs/guide/agents.md)).
- **The Claude Code plugin** is the conversation: 9 commands (`/spark:idea`, `/spark:build`, `/spark:deploy` and
  more), 3 skills and 4 agents of its own, in `commands/`, `skills/` and `agents/`. They reach the core through the CLI.
- **The MCP server** in [`servers/mcp`](servers/mcp/README.md) is the second frontend. It serves `show-layout` and
  `edit-layout` over stdio for Claude Desktop and Claude Code, and over Streamable HTTP for claude.ai through a tunnel
  (P1451). It runs on the official MCP Python SDK.
- **TypeScript** in [`screens/`](screens/README.md) is the viewer: plain TypeScript with no framework, tested with bun
  and checked with `tsc`. It reads the scene that `layout.py show` writes and draws the breadboard sheet step by
  step. Claude Desktop shows it as an MCP App.
- **The project page** is a page that `/spark:page` publishes as a private Claude Artifact. A button on it asks for
  the next step, and spark decides what may run ([the Artifact how-to](docs/guide/artifact-how-to.md)).
- **The hardware side**: ESP32 dev boards (FireBeetle 2 ESP32-S3 and C6, Seeed XIAO ESP32-C6, LilyGO T-Display), MicroPython firmware,
  [tscircuit](https://tscircuit.com) for the board, [Wokwi](https://wokwi.com) for the simulation, and
  `littlefs-python` for the flash image. Two MCP servers help the research agents: Espressif's documentation and a
  JLCPCB part search ([the tools spark calls](docs/guide/how-it-works.md#the-tools-spark-calls)).

## Architecture

One core, many interfaces. Each job is an *Operation*: a small class in one area's library. The Operation catalogue
lists every Operation of every area. The core runs one from an argv for the CLI (`run_cli`) and from JSON values for
the MCP server (`CatalogueRunner`), and both answer with the same envelope. A frontend only parses its input and shows
the answer, with no logic of its own. The plugin reaches the core through the CLI, and the viewer draws what an
Operation answered. The last areas still move onto the core ([#94](https://github.com/xmejkal/spark/issues/94)).

```mermaid
flowchart TB
    subgraph frontends["Frontends, thin over the core"]
        plugin["Claude Code plugin<br/>commands, skills, agents"] --> cli
        page["project page<br/>a Claude Artifact"] --> cli
        cli["CLI<br/>scripts/*.py, --json<br/>run_cli"]
        mcp["MCP server<br/>stdio, Streamable HTTP<br/>CatalogueRunner"]
        app["viewer, an MCP App<br/>screens/, TypeScript"] --- mcp
    end
    cli --> core
    mcp --> cat["Operation catalogue<br/>58 Operations"] --> core["core: Operation, result, envelope"]
    core --> areas
    cat -. lists .-> areas
    subgraph areas["Areas, in the journey's order"]
        direction LR
        idea --> sourcing --> design --> build --> checks --> layout --> breadboard --> firmware --> bench --> flow
    end
    areas --> records["records: JSON facts with sources,<br/>and the person's store"]
```

spark exports facts, never behaviour. It writes only what it derives from a record it holds: a pin and its reason, a
wire, a check's verdict. It never writes thresholds, timings, state tables or drivers. The conversation with Claude
writes the firmware. Where a fact is missing, spark refuses or names a stand-in, and a check that could not look never
reads as a pass. [The map of the code](docs/guide/map.md) lists each area's modules, and
[how spark works underneath](docs/guide/how-it-works.md) follows one run.

## How it is made

spark is made by one person, the product owner (PO), with a team of Claude agents in Claude Code. The PO decides what
to build, in which order, and what counts as done. Claude plans, builds, reviews and merges inside the rules in
[`scrum/`](scrum/README.md). Every rule is a file there. A rule that is not written down is not in force.

### The board and the cards

All work is a card on [spark's GitHub Projects board](https://github.com/users/xmejkal/projects/2). A card is an issue
with a P-number (P1519 is this README), a sub-issue of its epic, a slice of the story map, and a *Needed by* that
names what it unblocks. It moves through seven stages, Kanban style:

```mermaid
flowchart LR
    Idea --> Discovery --> Design --> Ready --> Build --> Review --> Done
```

Discovery and Design decide **whether** to build. The PO orders Ready, and that order is the commitment. Each stage
and each lane has a limit, and the pre-push hook fails a push when a limit is broken or a card in Ready, Build or
Review has no *Needed by* or slice. `tools/board.py` prints the board's state at each session start, moves a card only
when the limits allow it, and posts the day close.
[The flow](scrum/README.md#the-flow--an-items-stages) gives each stage's rules.

### From an idea to a merge

- **Discovery** is a conversation with the PO: journeys, a story map and his answers in batches. The user story maps
  and the journey live on a [Miro board](https://miro.com/app/board/uXjVEavQ4JQ=/?moveToWidget=3458764687094797318).
  An epic also gets an architecture lens, diagrams and a cheap test of its riskiest belief
  ([docs/discovery](docs/discovery/)).
- **Design** writes a spec in `docs/`, reviewed by a council. Screens are drawn in Claude Design first, and every UI
  change is opened in Chrome and compared with that design before its pull request.
- **Plan**: a story gets a plan in plan mode, with its diagrams, then a plan council: one lens and the refuter.
- **Build**: a builder agent works in its own git worktree and branch, test first, and commits and pushes after each
  step. Docs change in the same pull request.
- **Review**, sized by what the change holds: no new code path gets one refuter; new logic gets one lens and the
  refuter; a design, an epic or a rule change gets a full council.
- **Merge**: Claude merges when the hook passed, the agreed findings are fixed and GitHub says mergeable. The PO
  merges the rules, a release and anything that needs his bench.

One card is one branch and one pull request, with a commit for each step. The PR says `Closes #N`:

```mermaid
gitGraph
    commit id: "main"
    branch p1519-readme-showcase
    commit id: "step 1, test first"
    commit id: "step 2"
    commit id: "review fixes"
    checkout main
    merge p1519-readme-showcase id: "merge: Closes #2158"
```

Pull requests and docs carry mermaid diagrams like these where a picture helps.

### The agent team

The agents are files in [`.claude/agents/`](.claude/agents/). Each has one job, and its model is matched to the job
([the token budget](scrum/README.md#the-token-budget)):

| who | job | model |
| --- | --- | --- |
| the main session | the coordinator: a story's plan, the judgment of results, the PO's questions | Opus |
| [`plan-writer`](.claude/agents/plan-writer.md) | writes one story's plan | Opus |
| [`architect`](.claude/agents/architect.md) | a design, an epic's plan, the synthesis of a discovery or a council | Fable, the best model |
| [`tech-lead`](.claude/agents/tech-lead.md) | judges a card or an order of cards against the MVP bar | Opus |
| [`builder`](.claude/agents/builder.md) | builds one plan in a worktree and opens a draft pull request | Sonnet, Opus for new logic |
| [`lens`](.claude/agents/lens.md) | one reviewer with one question set | Sonnet, Opus for the architecture lens and a design or epic council |
| [`refuter`](.claude/agents/refuter.md) | tries to prove a change or a plan wrong, reproducing each claim | Opus, Fable for a design, an epic or a bigger refactoring |
| [`mutation-tester`](.claude/agents/mutation-tester.md) | runs a sweep of mutation rows at a wave or epic end | Sonnet |

A **council** is several lenses at once, with the refuter last. Every finding of a council or a review goes in one
rows file per pull request in [`docs/observations/rows/`](docs/observations/rows/), and each row is fixed, filed as a
card or dropped with its reason ([findings rows](docs/guide/developing.md#findings-rows)).

### The gates

- **The pre-push hook** runs the story run on the tree as committed: the tests of the touched modules with their
  area's golden net. It also checks the board's limits, the mutation rows' anchors and what the suite left behind
  ([the commit gate](docs/guide/developing.md#the-commit-gate-before-every-push)).
- **Mutation testing is the acceptance bar** ([W3](scrum/WORKING_AGREEMENTS.md#w3--mutation-testing-is-the-acceptance-bar)).
  A pull request that adds logic writes its mutation rows, each a defect planted back into the code, and proves their
  anchors with `tools/mutate.py --anchors`. A sweep at a wave or epic end runs them within a time budget, and the suite
  must go red on each.
- **A check that could not look never reads as a pass** ([W1](scrum/WORKING_AGREEMENTS.md#w1--a-check-that-could-not-look-must-never-read-as-a-check-that-passed)), in spark and in the
  team's own tools.

### The rhythm and the limits

- **Day close**: `tools/board.py close` posts what moved, what was proven and what waits, as a status update on the
  board.
- **Retrospectives**: 11 so far, each with the change it made and whether it stuck
  ([RETROSPECTIVES.md](scrum/RETROSPECTIVES.md)). Lessons from mistakes become learned rules, kept in the PO's store
  outside the repository.
- **Constraints**: one 8 GB Mac, so one coordinator session and one lane session at a time, with at most two agents
  that run tests. A token budget that spends the best model only where it pays. Free, local tools first, and a cost
  named before it is spent.

## spark in 60 seconds

Name the dev board and the parts in `requirements.json`:

```json
{"board": "firebeetle2-esp32s3", "parts": ["tactile-button", "led-red-5mm"]}
```

In Claude Code, type `/spark:build`. In a terminal, clone spark and run the same chain from the clone:

```sh
git clone https://github.com/xmejkal/spark
python3 spark/scripts/check_spine.py requirements.json --keep build
```

spark builds the board, checks it, and keeps what it made in `build/`. This run took 7 seconds:

<!-- output: run 2026-11-01, spark 0.9.0 -->
```text
  wrote build/board.tsx
  wrote build/breadboard.md — the parts and how to wire them on a breadboard
  wrote build/firmware/pins.py — the pins the firmware imports
  wrote build/sim — the simulation project: diagram.json, wokwi.toml and the chips
  ...
  [ok  ] build            7 trace(s), 0 errors, tsci 0.0.2600
  ...
  the chain runs end to end
```

`build/breadboard.md` gives one connection per step, by the labels printed on the board. Step 6 of this run:

> 6\. Run a jumper from board D3 to the row of TactileButton A.

Two roads lead to that requirements file:

```mermaid
flowchart LR
    own["What you own<br/>/spark:drawer"] --> idea["A goal in your words<br/>/spark:idea"] --> req["requirements.json"]
    write["A file you write<br/>by hand"] --> req
    req --> build["/spark:build"] --> out["breadboard.md<br/>firmware/pins.py<br/>sim/ for Wokwi"]
    out --> fw["Firmware you write<br/>with Claude"] --> sim["A Wokwi run"] --> bench["/spark:deploy<br/>to the board"]
```

## What it is

spark is for a hobbyist who builds a gadget from an ESP32 *dev board* and off-the-shelf modules. A dev board is a
module such as the DFRobot FireBeetle 2 ESP32-S3. spark is not for chip-down boards made in volume
([the vision](scrum/VISION.md)).

- You describe the gadget. spark turns it into needs and matches them against the parts you own and the parts it
  knows.
- It researches a missing part from the vendor's own documents. It writes the part as a
  [record](GLOSSARY.md#record--and-the-four-places-one-lives): each fact with a source and whether anyone checked it.
- [The chain](GLOSSARY.md#the-spine-or-the-chain--scriptscheck_spinepy) starts from a
  [requirements file](GLOSSARY.md#the-requirements-file). Every pin gets a reason, and the connections come from the
  parts' records.
- The same build is also a printed circuit board that your dev board and modules plug into. Its placement is a first
  draft, which you lay out before you order it.

Where a fact is missing, spark refuses, or it goes on with a [stand-in](GLOSSARY.md#stand-in-placeholder) that it names
in `board.tsx`. A check that was [**unable to look**](docs/guide/agents.md#the-outcomes-and-their-exit-codes) never reads
as a pass. [What never to assume](docs/guide/agents/never-assume.md) lists where that does not hold yet.

## Install

You need Claude Code, Python 3.9 or newer and Node 20 or newer. The runs for these docs were on macOS. In Claude Code:

```
/plugin marketplace add xmejkal/spark
/plugin install spark
```

Then, in a project folder, type `/spark:init` to write the project's files. Type `/spark:setup` to install the tools spark needs. It
installs them after you see the commands and say yes. [Build](docs/guide/journey/build.md) in the journey guide gives the details for
Linux and says what an update replaces.

## Two roads to a board

**From what you own.** Type `/spark:drawer` and say what you own (*a FireBeetle 2 ESP32-S3 and a pack of ten red
LEDs*). Then type `/spark:idea` and say what you want to make (*a button that lights an LED*). Claude turns your words
into needs and matches them against your drawer and spark's records. You pick a part for each need, and spark reserves
what you own. The picks become a requirements file. `/spark:build` builds the board, and the tally ends the run with one
cost line. [A recorded run](docs/guide/journey/recorded-run.md) shows each script and its output.

**From a requirements file you write.** Name the dev board and the parts as in the example above. `boards.py --list`
and `parts.py --list` print their ids. Then type `/spark:build`.
[`/spark:build`'s page](commands/build.md#the-requirements-file) says what else the file takes.

After either road, type `/spark:init` again. It names the rails from the built board, and its last step runs
`check_all.py --project .`. An AI agent adds `--json` and follows [the contract](docs/guide/agents.md#the-contract-first).

## What works today

[![The spark journey in eight steps, and how far each works today](docs/guide/journey.svg)](docs/guide/journey.md)

The same journey is on Miro, beside the plans: [the journey frame](https://miro.com/app/board/uXjVEavQ4JQ=/?moveToWidget=3458764687016851094),
[the story map by release](https://miro.com/app/board/uXjVEavQ4JQ=/?moveToWidget=3458764687094797318), [the roadmap](https://miro.com/app/board/uXjVEavQ4JQ=/?moveToWidget=3458764688467218869) and [the code architecture](https://miro.com/app/board/uXjVEavQ4JQ=/?moveToWidget=3458764687681319899).

Each status comes from runs for these docs and in walks, up to 2026-11-29. [The journey guide](docs/guide/journey.md)
shows the output of each step and gives each status in full. **works**: it ran end to end for these docs or in a walk.
**partly**: it stops before its goal, or part of it was not run here. **not yet**: nothing does it yet.

| step | today | with |
| --- | --- | --- |
| [Drawer](docs/guide/journey/drawer.md) | **partly**: the scripts that list and write what you own ran, and `/spark:drawer` raised a count on your words in walk 4, 2026-11-01. The DFRobot import did not run | `/spark:drawer` |
| [Idea](docs/guide/journey/idea.md) | **works**: the conversation took a goal to needs, picks and a requirements file in the P711 walk 3, 2026-11-16, and in the P934 walk with three of four picks clicked on the page, 2026-11-22 | `/spark:idea` |
| [Research](docs/guide/journey/research.md) | **partly**: the store search (`--need`, owned first), `research.py` (DFRobot wiki docs, geometry questions, 2026-11-11), `--find-documents` (2026-11-21) and `--find-passages` (2026-11-30) run. The parts-researcher ran (walk 4, `/spark:identify`, P934); the part-finder and datasheet-reader did not | `/spark:research`, `/spark:identify` |
| [Build](docs/guide/journey/build.md) | **works**: a board that builds, its breadboard sheet, pin map and Wokwi diagram. SPI and I2C on FireBeetle 2 and XIAO C6 (P512). A XIAO display stops at the simulation. Modules from records, rails (P945, P953). No Wokwi part: exit 0 (P1207). `layout.py edit` keeps a moved part, 2026-11-29 (P1237) | `/spark:build`, `layout.py show`, `layout.py edit` |
| [Checks](docs/guide/journey/checks.md) | **works**: `check_all.py` runs spark's five deterministic checks in one command. A button-and-LED project on the XIAO C6 ends exit 0, with 3 `?` lines, 2026-11-28 (P346) | `check_all.py`, after `/spark:init` again |
| [Firmware](docs/guide/journey/firmware.md) | **partly**: an import check proves the firmware's names, not that it drives every signal | `/spark:build`, `assign_pins.py --emit-pins`, `check_firmware.py` |
| [Simulate](docs/guide/journey/simulate.md) | **works**: `run_scenario.py` runs your firmware in Wokwi on the built diagram and keeps a dated log. A scenario that names a component the diagram lacks stops before the run. `--dry-run` needs no token. On 2026-11-01 the FireBeetle 2's button changed its LED's effect there (walk 4) | `/spark:build --keep .`, then `run_scenario.py` |
| [Bench](docs/guide/journey/bench.md) | **partly**: `deploy.py` flashes the firmware after your yes. A breadboard wired from its sheet ran an e-paper clock on a FireBeetle 2 C6, `ready seen`, 2026-11-22 (P934), with no simulation. A simulation-tested image ran on a FireBeetle 2 alone, 2026-11-01 (walk 4), not yet on a wired breadboard | `/spark:deploy`: `look.py`, `deploy.py`, `grant.py`, `live.py` |

## Commands, skills and agents

**Commands**, typed in Claude Code:

- `/spark:init` sets up a project, `/spark:setup` the tools, and `/spark:drawer` keeps what you own.
- `/spark:idea` turns a goal into needs, a part for each need and a requirements file.
- `/spark:research` finds a missing part, and `/spark:identify` a module from a photo.
- `/spark:build` makes a board from a requirements file, and `/spark:deploy` puts the firmware onto the board.
- `/spark:page` publishes the project's page as a private Artifact and runs the step that a button on it asked for.

**Skills**, which Claude picks up from your words: `spark-design` designs a board, `spark-review` reviews it and gates it
before you order it, and `spark-reverse-engineer` reads a board from its photo.

**Agents**, which the commands and skills launch: `part-finder` and `datasheet-reader` for a commodity part (an LED, a
button, a connector), `parts-researcher` for a module, and `design-reviewer`, one for each review dimension.
[The commands guide](docs/guide/commands.md) gives each one: its use, what it writes and what it refuses.

**Without Claude Code**, spark's scripts run in any terminal, for you or another AI, and most answer in JSON with
`--json`. Read [the outcomes and their exit codes](docs/guide/agents.md#the-outcomes-and-their-exit-codes) before you trust an exit code.
[`AGENTS.md`](AGENTS.md) points to the same guide.

**Underneath**, [tscircuit](https://tscircuit.com) builds the board and Wokwi simulates it on
[MicroPython](https://micropython.org). Your store, `~/.local/share/spark`, keeps what you own outside every repository.
[How spark works underneath](docs/guide/how-it-works.md#the-tools-spark-calls) lists each tool.

## Honest limits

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

- [The glossary](GLOSSARY.md): the words this repository uses its own way, each with the failure that produced it.
- [The journey guide](docs/guide/journey.md): each step on real runs, with a page for each step.
- [Developing spark](docs/guide/developing.md): the tests, the commit gate, and where the work is planned.
- **Found a problem?** [Open an issue](https://github.com/xmejkal/spark/issues/new) with the command you ran, its
  output and spark's version (in `.claude-plugin/plugin.json`).

---

v0.9.0 · [MIT](LICENSE) · built with the tscircuit engine.
