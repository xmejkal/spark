# P1873 research B: modeling tools

Read and measured on 2026-12-11, 03:02 to 03:09 CET. E is read or measured, with its pointer. H is a belief.
This adds to [3d-and-space.md](../../../guide/3d-and-space.md) and the
[P1197 research](../../2026-11-26-p1197-3d/research.md). It does not repeat them.

## Short answer

- **The direction holds.** build123d stays the code CAD tool. No newer tool is clearly better for exact (STEP)
  shapes on this Mac. (H)
- **Spark can already get 3D from what it has.** `tsci export` writes STEP and GLB, and `kicad-cli` does too
  ([probe](../../2026-11-26-p1197-3d/pre-analysis.md)). A newer tscircuit STEP writer (0.0.68) gave named parts and
  real holes in Fusion ([S1](../../2026-11-26-p1197-3d/spikes/s1-writer.md)). (E)
- **So test that writer before spark writes its own STEP assembly with build123d.** (H) S1 also found one wrong
  body, drawn with no error. (E)
- **atopile adds no 3D of its own.** It calls `kicad-cli`. (E)
- **Watch one version trap.** build123d is 0.14.0, but build123d-mcp 0.3.91 requires `build123d<0.14`. And 0.15 will
  swap the kernel binding. Pin the version. (E)

## What changed or was missing since 2026-11-26

| Point | Now | Mark |
|---|---|---|
| build123d | 0.14.0 of 2026-12-04, Apache-2.0, Python 3.11 to 3.14. The next release, 0.15.0, replaces `OCP` with `nanocct` ([release](https://github.com/gumyr/build123d/releases/tag/v0.14.0)). Kernel wheel 63.2 MB ([PyPI](https://pypi.org/project/cadquery-ocp-novtk/)) | E |
| build123d-mcp | 0.3.91 of 2026-10-15, requires `build123d<0.14` and `vtk` ([PyPI](https://pypi.org/pypi/build123d-mcp/json)). So the CAD hand is heavier than build123d alone, and one version behind | E |
| OpenSCAD | Homebrew's stable cask (2021.01) is disabled since 2026-09-01 ([cask](https://formulae.brew.sh/api/cask/openscad.json)). Only the snapshot is practical: universal, 73 MB dmg ([downloads](https://openscad.org/downloads.html)) | E |
| FreeCAD | 26.3 of 2026-12-03, calendar versions, OpenCASCADE 8, arm64 dmg 606 MB ([release](https://github.com/FreeCAD/FreeCAD/releases/tag/26.3)) | E |
| Manifold | 4.0.0 of 2026-12-09, with breaking changes ([release](https://github.com/elalish/manifold/releases/tag/v4.0.0)) | E |
| tscircuit | CLI latest 0.1.2502 (spark pins 0.1.2113). create-fdm-enclosure latest 0.0.7 (installed 0.0.4). Its README still says bosses, fasteners and full body clearance are future work ([README](https://github.com/tscircuit/create-fdm-enclosure)) | E |
| Fusion | The free tier becomes "Fusion Starter" from 2027-01-28 ([Autodesk plans](https://www.autodesk.com/ca-en/campaigns/fusion-plans), read as a search result only). No change to STEP export found. The local MCP address did not answer (curl exit 7), so Fusion or its server was off | E |
| New Claude tooling | [text-to-cad](https://github.com/earthtojake/text-to-cad) (MIT, build123d, STEP, STL, 3MF, GLB, a viewer, Claude Code plugin) | E |

## Measured on this Mac

One run each, not build123d (the coordinator measures it). The test: a plate with holes, ten pins or four holes.

| Tool | Installed size | First import | Next run, whole process | Peak memory | Result |
|---|---|---|---|---|---|
| CadQuery 2.8.0, `uv` venv | 1.3 GB | 149 s | 5.2 s (model and export 0.14 s) | 460 MB | STEP products and the GLB keep the names `PCB` and `J1` |
| manifold3d 4.0.0 | 1 MB wheel | not split | 0.05 s | 15 MB | mesh only |

The long first import is probably macOS checking new libraries. (H)

## Comparison

"Names" means named parts in the export. Sizes are downloads unless "installed". Time for one part is in the table
above where measured. Otherwise it was not measured.

| Tool | Licence, cost | Weight on the Mac | How Claude drives it headless | Exports | A case around an assembly |
|---|---|---|---|---|---|
| build123d | Apache-2.0, free (E) | 63 MB kernel wheel plus more (E). Like CadQuery without vtk (H) | Python code, MCP | STEP with names, GLB, STL, 3MF (E, P1197) | Good: exact solids, shell, fillet, cut-outs (H). OpenCASCADE fillets and shells can fail on hard shapes (H) |
| CadQuery | Apache-2.0, free (E) | 1.3 GB installed, 460 MB peak (E) | Python code, MCP in some projects | STEP, GLB with names (E, measured), STL, 3MF (H) | Same kernel as build123d, no gain (H) |
| OpenSCAD snapshot | GPL-2.0, free (H) | 73 MB dmg (E) | CLI, MCP ([one](https://github.com/jhacksman/OpenSCAD-MCP-Server), MIT) | STL, 3MF, no STEP, no part names (H). Manifold is the default backend in snapshots (E, search result) | Boxes and cut-outs are robust. No true fillet or shell (H) |
| manifold3d / manifold-3d | Apache-2.0, free (E) | 1 MB (E) | Python or JS code | mesh only (H) | Very robust booleans. No fillet or shell (H) |
| JSCAD | MIT, free (E) | 1.6 MB npm (E) | JS code | STL, 3MF, no STEP (E, P1197) | Mesh. Used inside tscircuit (H) |
| SolidPython2 | LGPL-2.1, free (E) | 7 MB plus OpenSCAD (E) | Python code | what OpenSCAD writes (H) | As OpenSCAD (H) |
| Replicad (OpenCascade.js) | MIT, its wasm LGPL-2.1 (E) | 55 MB npm unpacked (E) | JS code in Node (H) | STEP, STL (H) | Exact solids in a browser or Node. Smaller community (H) |
| FreeCAD | LGPL-2.1, free (E) | 606 MB dmg (E) | Python console, MCP ([neka-nat](https://github.com/neka-nat/freecad-mcp), MIT, with FreeCAD open) | STEP, STL, 3MF, GLB (H) | Full CAD. Heavy for 8 GB (H) |
| KiCad StepUp | a FreeCAD add-on ([GitHub](https://github.com/easyw/kicadStepUpMod)) (E) | needs FreeCAD and KiCad (E) | FreeCAD macros (H) | STEP (E) | For hand work with a board in CAD, not for generated cases (H) |
| Fusion, Personal | free for hobby use, closed (E) | installed already | local MCP, app must be open (E, P1197) | STEP, STL (E, 2020 statement) | Strongest CAD. Not scriptable without the app (E) |
| tscircuit | MIT (E) | installed in spark's toolchain | TSX, `tsci export` | STEP, GLB (E, probe). Names: writer 0.0.68 yes, older writer loses the reference (E) | `enclosure.fdm.box`: base, lid, lip, cut-outs. No bosses (E) |
| KiCad `kicad-cli` 10.0.6 | GPL-3.0, free (E, P1197) | 4.8 GB installed app (E) | CLI | STEP, STEPZ, BREP, GLB, STL, VRML, PLY, XAO, U3D, 3D PDF (E, `--help`). Names by reference (E, probe) | None (H) |
| atopile 0.15.9 | MIT, free (E, [PyPI](https://pypi.org/project/atopile/)) | Python 3.14 only, many dependencies, plus KiCad for 3D (E). Installed: 255 MB venv plus 69 MB Python (E, measured) | `ato build` targets `glb`, `3d-models`, `3d-image`. `ato mcp start` ([source](https://github.com/atopile/atopile/tree/main/src/atopile)) (E) | GLB and STEP through `kicad-cli` (E, [artifacts.py](https://github.com/atopile/atopile/blob/main/src/faebryk/exporters/pcb/kicad/artifacts.py)) | None (H) |
| BuildCAD AI, Zoo (KCL) | hosted, account ([guide](https://buildcad.ai/guides/cad-mcp-servers), [Zoo](https://zoo.dev/zookeeper)) | none local | MCP or API | STEP (H) | Not local, so outside "free, few and local". Cost not checked (H) |

### atopile

- It takes a part's model as a STEP file in the part's folder, beside its KiCad footprint
  ([examples](https://github.com/atopile/atopile/tree/main/examples)) (E). The footprint's model line places it (H).
- Its MCP tools build a project, install parts and packages, and read its library (E). None edits a 3D shape (H).
- Its docs now live in its browser editor, and it calls itself a pre-release under heavy development
  ([docs](https://docs.atopile.io)) (E).
- For spark it would be a third board engine. Spark would have to write its design in atopile's own language, and
  would get the same 3D as `kicad-cli` (H). Do not take it for 3D. An experiment belongs to the board engine seam.

### KiCad MCP servers

| Server | Licence | State | 3D tools |
|---|---|---|---|
| [mixelpixx/KiCAD-MCP-Server](https://github.com/mixelpixx/KiCAD-MCP-Server) | MIT | most used, 3875 stars, pushed 2026-12-07 (E) | `export_3d` (STEP, STL, VRML, OBJ), attach or remove a component's model (E) |
| [ProductOfAmerica/mcp-server-kicad](https://github.com/ProductOfAmerica/mcp-server-kicad) | GPL-3.0 | maintenance only (E) | `export_3d`: STEP, STL, GLB, PNG render (E, search result) |
| [tim-programmer/kicad10-mcp](https://github.com/tim-programmer/kicad10-mcp) | MIT | 1 star (E) | STEP, GLB, render (E, search result) |
| [oaslananka/kicad-mcp-pro](https://github.com/oaslananka/kicad-mcp-pro) | AGPL-3.0 | pushed 2026-12-10 (E) | not read |
| [lamaalrajih/kicad-mcp](https://github.com/lamaalrajih/kicad-mcp) | MIT | last push 2025-10 (E) | not read |
| [Seeed-Studio/kicad-mcp-server](https://github.com/Seeed-Studio/kicad-mcp-server) | none found | pushed 2026-10 (E) | not read |

Over `kicad-cli`, the only useful 3D extra seen is attaching a model to a footprint. Spark's own writer can write
that line, so no server is needed. (H) If the PO wants to try one, take mixelpixx for one project only.

## Per job

The seams are those of [3d-and-space.md](../../../guide/3d-and-space.md). The advice is mine (H).

| Job | Default | Other strategies behind the same seam | What decides it |
|---|---|---|---|
| 1. A part's body from record facts | plain box and pin row data in the core, no tool | a kept STEP; build123d for outlines, holes and feature boxes; tscircuit `jscad` | No change. A mesh library adds nothing here |
| 2. An assembly with named parts | tscircuit's STEP writer, upgraded to 0.0.68 or later | build123d labelled compound; `kicad-cli pcb export step` (optional KiCad); later atopile as a board engine | One run on a real spark board: names, holes, wrong bodies. If it fails, build123d |
| 3. The viewer's file | spark's scene plus body data, as the viewer reads now; GLB as the export file | GLB from tscircuit, `kicad-cli`, or build123d | Check that part names reach the GLB nodes before the viewer needs them |
| 4. A case | keep the decided order: tscircuit's solver first, for a base and lid | build123d `CaseMaker` for bosses, fillets, odd cut-outs and a `Space`; OpenSCAD with TurboCase or YAPP_Box | The test print (T2). I expect build123d to become the default once bosses or fillets are needed |
| 5. Claude's CAD hand | build123d-mcp | text-to-cad plugin (try once, same engine); Fusion MCP when the PO has it open; FreeCAD MCP | Version lag of build123d-mcp. Its model code runs with `exec()`: own files only |

Mesh tools (manifold3d, OpenSCAD) fit one later job: a fast overlap or print check. Not before a card needs it.

## Not checked

- build123d itself: size, memory, time and names. The coordinator tries it.
- Fusion: nothing was opened. Whether the MCP server works under Fusion Starter.
- OpenSCAD, FreeCAD, Replicad and JSCAD were not run. atopile was installed in a scratch folder, not run. No dmg was downloaded.
- No KiCad MCP server was installed or run. Most of their tool lists are from READMEs or search results.
- Newer tscircuit and writer versions were not run on a spark board.
- Model libraries (another agent).
