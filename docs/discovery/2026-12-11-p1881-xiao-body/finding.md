# P1881: the XIAO body in spark's own export

Spike [P1881](https://github.com/xmejkal/spark/issues/2695), 2026-12-11.

## Answer

**GLB: yes. STEP: partly.** A `cadModel` prop on the generated footprint is enough to place the body. No export is
edited by hand. The pads agree within 0.064 mm in both formats. But the STEP loses 50 of the body's 90 solids,
the USB-C among them.

**Also found:** the fixture's board record has its two pin rows swapped.

## What ran

- `check_spine.py --keep` on a scratch copy of `button-light-xiao` (tsci 0.0.2600).
- `kicad-cli pcb export step|glb --subst-models --user-origin 108.3977x72.876mm` on Seeed's board file.
- A `cadModel` line added to the generated `XiaoEsp32C6.tsx`, then `tsci export -f step` and `-f glb`.
- [`measure.py`](measure.py): the 14 hole positions in each export, board and body.

The line that worked (the path must be absolute):

```tsx
cadModel={{ stepUrl: "<absolute>/xiao.step", rotationOffset: { x: 0, y: 0, z: -90 } }}
```

## Numbers

| Run | STEP pads, worst | STEP body | GLB pads, worst | GLB body top |
|---|---|---|---|---|
| `stepUrl` only | 0.064 mm | 40 of 90 solids, top 3.79 | 0.064 mm | 5.71, complete |
| plus `modelOriginPosition` 0,0,0, solids flattened first | **2.668 mm** | 88 solids, top 5.39 | **0.000 mm** | 5.71, complete |

The board's own holes are at 0.000 mm. A complete top is 0.8 plus the model's 4.91.

## Where it fails

- **STEP:** tscircuit's writer keeps the solids but drops the assembly placement inside the model. It also centres
  the model by all its points and ignores `modelOriginPosition`. Flattening did not cure it.
- **Relative paths:** STEP reads them. GLB sends them to `registry-api.tscircuit.com`, gets a 404, and still says
  "Exported". An absolute path or `file://` works.
- **`glbUrl` from kicad-cli:** unusable as is. It is in metres and Y-up, so the body shrinks to a dot, or stands on
  edge with `modelUnitToMmScale: 1000`. Give `stepUrl` only: the GLB is then built from the STEP.

## Pin names

`boards/xiao-esp32-c6-fresh.json` in the fixture lists `D6..D0` as the left row and `D7..5V` as the right row. On the
real board they are the other way round. The shipped `boards/xiao-esp32-c6.json`
is right. The pad grid is symmetric, so the distances pass anyway. A PCB made from the fixture's record
would be mirrored. This needs a card or a line on one.

## The change spark needs

1. `scripts/spark/design/footprint_emitter.py`, `render`, line 308: emit `cadModel` before `{...props}` when the
   build has a body file. Pass its absolute path in from `scripts/spark/build/build_service.py`, line 319.
2. A body fact in the board record: source URL, sha256, KiCad origin (here U2's place) and the turn. The turn
   depends on the record's USB end.
3. A step that makes the STEP once with `kicad-cli` and keeps it in the person's store, never in the repository.
4. An absolute path is a home path. So the kept `.tsx` must not be committed, or the export must write the line
   into a temporary copy.
5. For a complete STEP: assemble it with build123d after tscircuit's export, or test a newer writer.

## What a viewer needs

Only the GLB file. It holds its buffers and textures. It is Y-up, and board x is mirrored in its frame:
board (x, y, z) = (-X, Z, Y). It was 3.4 MB.

## Not checked

- The exports with the body were not kept, so a second run is needed to repeat the numbers.
- Fusion, three.js and a real board. The writer 0.0.68 or later.
- The body on pin headers. It now sits flat on the board, as a soldered castellated module does.
- Why build123d reports 68 "Incorrect Syntax" fails on the STEP with the model.
