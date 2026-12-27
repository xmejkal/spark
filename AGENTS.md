# spark — for AI agents

spark is a Claude Code plugin for gadgets built from an ESP32 dev board and modules. From a requirements file it
generates a board that builds, with a breadboard sheet, the pin map the firmware imports and a Wokwi diagram generated from it (each kept with
`--keep`, [P116](https://github.com/xmejkal/spark/issues/50), [P196](https://github.com/xmejkal/spark/issues/155)), and checks the board. `parts.py --requirements` writes the
requirements file from the parts picked for a goal's needs ([P97](https://github.com/xmejkal/spark/issues/18)), and no
simulation runs unless you run one. [What works today](README.md#what-works-today) gives each step's status.

**If you are an AI agent using spark, read [`docs/guide/agents.md`](docs/guide/agents.md) first.** It holds the contract, the commands in Claude Code and the exit codes. Four pages beside it hold the rest:

- [The scripts](docs/guide/agents/scripts.md): how to run spark anywhere else.
- [Their JSON](docs/guide/agents/json.md): the keys of each script's answer.
- [What never to assume](docs/guide/agents/never-assume.md). A `could-not-run` or a `skipped` is not a pass, and a
  `null` is not a value to fill in.
- [Open questions and replies](docs/guide/agents/replies.md): a run that exits 2 with `needs_reply` asks you
  something, and the replies file answers it, except a question asked of the person, which waits for the person.

The rules under what never to assume apply to any work in this repository. To change spark itself, read
[`docs/guide/developing.md`](docs/guide/developing.md). Its patterns, names table and role words are in
[`docs/guide/patterns-and-names.md`](docs/guide/patterns-and-names.md), and the words of one area in
[`docs/guide/words.md`](docs/guide/words.md).

## What spark is and where its code is

The vision, shortened from the PO's words of 2026-10-03 ([the vision](scrum/VISION.md)): a person brings a vague
idea to a conversation. The AI helps them to formulate it and walks them to a circuit of modules on a breadboard,
with firmware that works. If the person wants it and the circuit is tested, spark then offers a PCB to order. A 3D
model and a printed enclosure come later. Also later ([P203](https://github.com/xmejkal/spark/issues/163)): the PCB
with its parts as a 3D model for a CAD program. One conversation then takes a small RC cart from needs to parts,
firmware, PCB and 3D.

The scripts in `scripts/` are the CLIs. A thin one only parses arguments and prints, and the others get there as
each area moves onto the core ([#94](https://github.com/xmejkal/spark/issues/94)). The code is in areas, here in
the journey's order. `scripts/platform_base` is platform-base as a library, with its own names, and spark never edits it
([the copies](docs/guide/platform-copy.md)). Its `core` holds the contract that every area and frontend shares. An Operation is
one job that a frontend runs through the core. The CLI is the frontend of every Operation, and the MCP server
(`servers/mcp`, [P1302](https://github.com/xmejkal/spark/issues/1872)) is the second, for one screen, which `python -m spark_mcp --web` also serves to a browser ([P1687](https://github.com/xmejkal/spark/issues/2409)). `scripts/spark/records`
holds the JSON records and the person's store. `scripts/spark/idea` holds a project's needs.
`scripts/spark/sourcing` holds what the person owns and what spark knows of each part. `scripts/spark/design` holds
the design and the pin of each signal. `scripts/spark/build` holds the run from a requirements file to a board that
builds. `scripts/spark/checks` holds the checks of a built design against facts in records.
`scripts/spark/layout` holds what every board of holes shares, and the layout record with `edit-layout`: its holes, their groups, the claims of one plan, its
joins and which groups they connect, and `show-layout`, which shows a planned layout as data.
`scripts/spark/perfboard` holds the perfboard as a board of holes: its pads and the kind that `show-layout` reads it by ([P1500](https://github.com/xmejkal/spark/issues/2134)).
`scripts/spark/breadboard` holds the sheet that a person wires from. `scripts/spark/firmware` holds the flash
image, the import check and a scenario's run. `scripts/spark/bench` holds the Operations on a board on USB.
`scripts/spark/flow` says where a project stands. `scripts/spark/feedback` binds platform-base's feedback notes (`scripts/platform_base/memory`, a copy) to spark's store: the person's notes to the team ([P2135](https://github.com/xmejkal/spark/issues/3033)). The module `spark.operation_catalogue`, beside the areas and
outside the core, lists every Operation of every area and each area's outside builder: `--describe`, the docs and
the MCP server read this one list. The areas make six modules, and each imports only the ones before it: parts and facts
(`records`, `sourcing`), needs and design (`idea`, `design`), wiring boards (`layout`, `breadboard`, `perfboard`), firmware and bench, build and
checks, and the journey (`flow`). `feedback` stands beside them, on parts and facts alone. `MODULES` in `tests/test_architecture.py` holds the borders. Beside `scripts/`, `screens/` holds the viewer (TypeScript, which reads the scene
that `show-layout` writes and writes no sentence), and `servers/mcp` holds spark's MCP server and the App that shows
the viewer in Claude Desktop ([its README](servers/mcp/README.md)). See [the map](docs/guide/map.md) and [how it works](docs/guide/how-it-works.md).

## Principles for changing spark

These are the PO's standing rules for work on spark itself. Where a decision is written down, its bullet links to it.

- Judge a change by one bar: does it move a basic project closer to a breadboard with working firmware? Every stage
  hands over to the next. Pause tooling that does not serve this bar. Measure progress by walking a real project end
  to end ([P100](https://github.com/xmejkal/spark/issues/6)).
- Spark exports facts, never behaviour. It writes only what it derives from a record it holds, and never thresholds,
  timings, state tables or drivers. The conversation writes the firmware ([the firmware decision](docs/archive/2026-10-01-firmware-and-tests.md)).
- One core, many interfaces. New code is a small class with one job in a library module, and `main()` only parses
  arguments and prints. Every interface is a thin layer over the core, with no logic of its own. Today the frontends are
  the CLI, for people and for agents (with `--json`), and the MCP server. The page and spark's skills, commands and
  agents reach the core through the CLI. Later come an app, a website, an API and code callers. An agent prompt never
  repeats its logic. Every action is a core Operation that the CLI runs, so a page feature with no CLI path is not done.
  A screen offers what its device allows. Where a device cannot do an action one way, look for another way to do it
  there. The person picks which actions a device shows. Each PR names the interfaces it touches and keeps each of them
  current ([P2109](https://github.com/xmejkal/spark/issues/2975), the PO, 2026-12-13). The `--help`, the docs and
  spark's skills, commands and agents name the new command and its next step. Help text is written once and reused by
  each interface. Keep each part ready to add an interface, but build no layer for an interface that does not exist yet
  ([P1254](https://github.com/xmejkal/spark/issues/1812), the PO, 2026-11-26). When a fix touches a script, take the
  small refactor toward this shape if it makes the code simpler
  ([v0.13, #94](https://github.com/xmejkal/spark/issues/94) moves each area onto the core, one PR per area).
- Stay ready for other devices, and build nothing for them yet. A new action is a core Operation, as above. An answer
  carries its meaning as data and as the core's words, never only as a picture. A screen learns what the device can do
  from its host bridge (`screens/src/host_bridge.ts`), which gets a method when a screen first needs one, and never
  asks whether the device is a phone. No screen calls an AI model itself. An Operation may call one, only through a
  `ChatModel` that is handed to it. The key stays in the server process, and a paid run asks the person first
  ([P2158](https://github.com/xmejkal/spark/issues/3066), the PO, 2026-12-15). A call from a screen or the MCP server
  names its absolute project folder (the CLI's `--project` still defaults to the current folder). A write from a preview
  carries its `seen` fingerprint, and the core refuses a stale one (built, P1696). Who made each change goes only
  into the activity log (planned, [P1762](https://github.com/xmejkal/spark/issues/2504)), never into the layout's edit
  history (`EditHistory`) ([P1936](https://github.com/xmejkal/spark/issues/2764), the PO, 2026-12-11).
- Records grow by need. A property enters when a check, a stage or the PO needs it, with its origin. Prefer checks
  that read facts in records to logic written per part ([P94](https://github.com/xmejkal/spark/issues/17)).
- Free, few and local. Use only free tools, one tool per job, and a local CLI before a web service or an MCP server.
  A spark setting lets a person switch a tool to its MCP version. A user installs nothing heavy, so KiCad stays
  optional. Name any cost and ask first.
- Spark is public to read, with all rights reserved ([LICENSE](LICENSE), the PO, 2026-12-26). Never commit a vendor file, because installing spark copies the whole repository.
  Never commit a home path or a photo with GPS data. Cite a source by its URL, printed version, page and sha256
  ([keeping sources](docs/archive/2026-10-01-keeping-sources.md)).
- Spark is the product. A spark change does not update the demo projects or regenerate the examples. Offer that to
  the PO after an epic. A fixture that tests spark is part of the change.
- Plans shrink with distance. Only Ready and the next slice are refined in detail. A later version is one epic with
  the PO's words and one sentence that says when it is done.
- Keep the journey current. A change to a step's status, note or date updates the README's "What works today"
  table and `tools/journey.py`'s picture in the same PR. `tests/test_journey.py` fails on a stale picture. The team
  queues the Miro journey board's update for its next daily batch ([P645](https://github.com/xmejkal/spark/issues/864)).
