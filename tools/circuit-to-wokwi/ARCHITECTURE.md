# circuit-to-wokwi

Turns the board design into a Wokwi simulator project, so the simulation cannot drift from the
board it is meant to simulate.

`board.tsx` → `tsci build` → **`circuit.json`** → *this* → `diagram.json`.

## Why this exists

Nothing converts any EDA format to Wokwi's `diagram.json` — checked across npm and GitHub. The
alternative is hand-maintaining a wiring diagram beside a board design and hoping they agree,
which they will not after the third pin change.

## The pipeline

Each stage is a pure function in its own file, and the stage boundaries are where the extension
points are.

```
circuit.json                    or a netlist already written as JSON (--netlist)
     │  lib/netlist.ts          extract what is logically true (buildNetlist), or check the file's two lists (readNetlist)
     │                          and add a second netlist's parts and nets (addNetlist, --add-netlist)
     ▼
  Netlist  ◄── the intermediate representation: every future emitter reads this, and only this
     │
     │  lib/mapping.ts          project data: which Wokwi part stands in for which component
     │  lib/geometry.ts         part sizes and pin names, from Wokwi's own registry
     │  lib/placement.ts        where parts sit (deterministic, grid-snapped)
     ▼
  lib/emitters/wokwi.ts         Netlist + those three → diagram.json
     │
     │  lib/merge.ts            keep the positions a human tuned in the editor
     │  lib/validate.ts         lint offline, and prove every net made it
     ▼
 diagram.json
```

### The intermediate representation is the whole design

```ts
interface Netlist {
  components: Component[];   // { id, name, type, pins: [{ name, portId }] }
  nets: Net[];               // { id, name?, members: [{ componentId, pinName }] }
}
```

Deliberately thin — no geometry, no vendor concepts, nothing Wokwi-specific. A second emitter
(a docs table, a wiring list for the breadboard, a test-point list) reads the same `Netlist` and
knows nothing about the first. That is the only abstraction this tool asks anyone to learn.

**Connectivity is read exactly one way**: `getSourcePortConnectivityMapFromCircuitJson` from
`circuit-json-to-connectivity-map`. Every `source_port` already carries a precomputed net id, so
re-deriving nets from traces by hand would be a second implementation that can disagree with the
first. It is never done here.

## What we reuse, and what we must write

Reused, because someone maintains it better than we would:

| Package | For |
| --- | --- |
| `circuit-json-to-connectivity-map` | nets — the one source of connectivity |
| `@wokwi/diagram-lint` | **twice**: as the offline pin-name oracle (`PartRegistry`, 137 parts with real pin lists) and as the validator of what we emit |

Everything a package imports ships inside `dist/converter.mjs`. So a package enters only when it saves more than a few
lines, and `tests/test_check_spine.py` names the packages that the bundle holds.

Written here, because nothing upstream can know it:

* **the mapping table** — a VL6180X has no Wokwi part; a bicolour LED is two Wokwi LEDs; a
  pushbutton's pins are `1.l`/`2.l`, not `1`/`2`. No tool can guess this, so it is curated data;
* **net → wires** — Wokwi has no concept of a net, only pin-to-pin wires, so each net is expanded
  (star from the board pin where there is one, otherwise a chain);
* **the serial monitor** — the board's `TX` and `RX` wired to `$serialMonitor`. Wokwi stopped making that connection
  by default (CLI 0.28.0, API 2026-10-09), and without it a scenario hears nothing the firmware prints, not even the
  boot line (P190). A board part with no pins of those names gets none, and the spine says so; whether Wokwi prints
  for such a part is unverified (P190 was proven on the S3 devkit);
* **placement** — Wokwi wants absolute pixels.

## Placement, and why it is deliberately dumb

The temptation is a real layout engine (`elkjs` can do it, with fixed port positions). We are not
doing that yet, because **generated files must be diffable**: a deterministic, grid-snapped
heuristic gives a diff you can read when a pin changes, and a force-directed layout gives a
diff where everything moved.

So: the board sits at the origin, other parts are stacked either side of it depending on which
edge their board pin is on, and everything snaps to Wokwi's 9.6 px grid (0.1 inch; `MM_TO_PX` is
96/25.4). `Placer` is an interface, so a better one can be dropped in later without touching the
emitter.

Better still, `lib/merge.ts` means the machine does not have the last word: positions already in
the target file are preserved, so you drag the parts around once in the Wokwi editor and
regeneration keeps your layout. The generator owns *what is connected*; you own *what it looks
like*. `/spark:build` copies the project's kept `sim/diagram.json` in before it runs the converter, so this merge sees it. What stays: part positions by id, wire routes whose two ends are still generated, and parts marked `handAdded` with the wires that touch them. What does not: a hand-drawn wire between two generated parts, a generated part the person deleted (it comes back), and a position whose generated id changed. A hand-added part of a type Wokwi knows passes the converter's lint, and one with no wire yet is a warning in the build output, not a stop; a part type the converter does not know still stops (`unknown-part-type`) ([P497](https://github.com/xmejkal/spark/issues/681)).

## How it proves itself

Three checks, all offline, all in the test suite:

1. **Lint** — `@wokwi/diagram-lint` catches unknown part types, invalid pin names and duplicate
   ids, using Wokwi's own registry.
2. **Coverage** — every net in the `Netlist` must appear in the diagram. This is the guarantee
   the tool exists for: if a net is missing, the simulation is not simulating the board.
3. **Snapshot** — the emitted diagram for a fixture board, so an upstream `0.0.x` bump cannot
   quietly change the output.

Plus `--check` mode: regenerate and compare against the committed file, non-zero on difference.
That is the CI gate that keeps a stale diagram from surviving a pin change.

## Errors

A missing mapping or an unknown pin is a **collected** error, not a thrown one: one run tells you
every component it cannot place, with the component name and the pins involved, rather than
making you fix them one at a time.

## Adding things later

| To add | Do this | Touches |
| --- | --- | --- |
| a new part | one entry in `lib/mapping.ts` | data only |
| a new output (docs, wiring list, KiCad hand-off) | `lib/emitters/<name>.ts` reading `Netlist` | nothing else |
| better layout | implement `Placer` | `lib/placement.ts` |
| another source (a KiCad netlist, say) | a reader producing `Netlist` | nothing else |

The second source exists: `--netlist <file>` takes a `Netlist` written as JSON in place of `--circuit` (exactly one of
the two), through `readNetlist` in `lib/netlist.ts`, which checks only its `components` and `nets` lists. The spark
spine writes one for a board-only build, which has no circuit.json: the board as `Mcu` and its own LED and button,
each wired to its GPIO's pin and to ground ([P484](https://github.com/xmejkal/spark/issues/663)). The emitter, the
merge and the validation treat it as they treat a netlist read from a circuit.

`--add-netlist <file>` adds a second `Netlist` to either source, through `addNetlist`
([P792](https://github.com/xmejkal/spark/issues/1100)). The spark spine gives it the same board and onboard parts for a
full build of a stand-in board. The added board component (type `board`) is the design's component of the same name.
Any other added component must be new, in any capitals, because the emitter names a Wokwi part by its name in lower case.

## Deliberate non-goals

* **Not an npm package.** It is a tool in this repo. tscircuit publishes one package per target;
  we have one target and one consumer, and a package would be ceremony.
* **No pretty wire routing.** Wokwi's route mini-language is hand-tuning territory; the merge
  step preserves what a human wrote.
* **Not a schematic renderer.** `circuit-to-svg` already does that, and `tsci export` calls it.

## Status

Generating the simulation for the real board:

```
$ bun run generate
board: 22 components, 21 nets
diagram: 8 parts, 17 wires, 14/21 nets wired

not simulated, on purpose:
  Mp3Player: no Wokwi part; cues are visible in the serial log
  BinConnector: a connector is wiring, not a part to simulate
  ...
```

24 tests (`bun test`), typechecked, and the output passes **Wokwi's own** `wokwi-cli lint` as
well as the in-process linter — and, since the token arrived, actually runs: see
`firmware/micropython/sim/README.md`.

The seven unwired nets are the skip rules working: they connect capacitors, the connector, the
shunt and the MP3 module, none of which the simulation has parts for.

### What it has caught

* `board-ssd1306` uses pins `SDA`/`SCL`, not `DATA`/`CLK` — rejected before anything ran.
* A wire to `motordriver:PWMA`, which passes `wokwi-cli lint` because that tool cannot resolve
  custom chips. The oracle now reads our own `chip.json` files too.
* A component renamed from `StatusLed` to `PowerLed` vanishing into an unanchored skip rule. The
  skip patterns are anchored now, and a separate check requires every component to become a
  part, a stated omission, or a reported problem.

### Using it

```sh
cd tools/circuit-to-wokwi
bun install
bun run generate    # write the diagram
bun run check       # fail if the committed diagram is out of date  <- the CI gate
bun test
```

Normally you do not: `make` runs it when the board changes, and `make check` verifies it.
