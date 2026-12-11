# P1873, research C: 3D parts and boards in the viewer

Card: [P1873](https://github.com/xmejkal/spark/issues/2687). Date: 2026-12-11. E = read or measured, with a pointer. H = belief.

## Short answer

- The scene is 2D. It has px positions and an SVG picture. It has no heights and no body rectangles. E
- Slice 1 needs three.js and OrbitControls only. Plain boxes are built in the browser. No GLB, no STL, no loader. H
- The textures come from the scene's own SVG. So the camera from above should show today's picture. H
- Later, real shapes come as GLB written by Python. The viewer never converts a CAD file. H
- Cost: about +570 KB minified, or +950 KB as the bundle is built today. E (measured below)

## 1. What the scene holds

| In the scene | Pointer |
| --- | --- |
| `holes[]`: name, group, `at` [x, y] in the picture's px, `taken_by`. Only taken holes unless `--holes all` | E `scripts/spark/layout/surface_kind.py:131`, `show_layout.py:124` |
| `parts[]`: id, step, turn, pins (name, hole), words, picture (made_by, likeness, credit) | E `surface_kind.py:142`, `screens/src/scene.ts:16` |
| `joins[]`: kind, holes, ends, step | E `scene.ts:24` |
| `view_box`, `svg` (only with `--svg`) | E `surface_kind.py:183` |
| In the SVG: one `g.part[data-part]` per part, with translate and rotate; inside it the picture, scaled from mm | E `screens/tests/fixtures/button-light.scene.json` |
| Units: 96/25.4 px per mm on both boards (9.6 px per 2.54 mm pitch) | E `breadboard/part_shape.py:29`, `perfboard/perfboard_surface.py:17-18` |

What a 3D renderer is missing:

- **Height (z) of a part.** No key. E `surface_kind.py:142`. `body_mm.height` is a size in the plan (y), not z. E `perfboard_surface.py:81-84`. About 3 of 40 records held a z fact on 2026-11-29. E `docs/discovery/2026-12-01-faces-boards-3d/finding.md` section 2.
- **A z rule.** Spark never guesses a height. It asks (D13). E `docs/guide/3d-and-space.md`.
- **Body footprint.** No key. The browser can take it with `getBBox()`, as the viewer does now. E `screens/src/picker.ts:54`, `preview_marks.ts:212-217`. The box may include legs. H
- **Board thickness and board outline.** No key. `view_box` includes margins. E (fixture: x from -12.4)
- **Wire paths.** A join gives holes, not the drawn route. The route is in the SVG. E `surface_kind.py` `join_ways`.
- **Face (front or back).** No key. E faces finding, section 2.
- A key that is added keeps schema 1. E `surface_kind.py:13`.

## 2. The format the viewer reads

| Format | When | Conversion |
| --- | --- | --- |
| Boxes from the scene | Slice 1 | None. TypeScript reads `parts[]`, the SVG, and a new `z_max_mm` |
| GLB | Real shapes later | Python (the Operation `export-board`, P1183) calls the board engine. E `3d-and-space.md` jobs 2 and 3 |
| STL | Not proposed | It has no part names and no texture. A kept maker file is turned into GLB in Python. H |

- A 3D file with big maker models was 33.6 MB and took 41 s. Do not send that to an App. E the store's `finding-p1405-3d-in-the-app.md`.
- **GLB trap.** The App's CSP is `img-src data:; connect-src 'self'`. E `screens/build_app.ts` (the `csp` line). `GLTFLoader` turns an embedded texture into a `blob:` URL and may fetch it. E `GLTFLoader.js` of three 0.187.0, near lines 2705 and 3445. This CSP should block that. H, not run. Plain untextured GLB, parsed from bytes, should work. H

## 3. Bundle size

Measured on 2026-12-11 with bun 1.4.2, `--target browser`. Bytes. gz = gzip -9.

| Bundle | Minified | gz | Unminified | gz |
| --- | --- | --- | --- | --- |
| Today's `screens/app/viewer.html` | n/a | n/a | 259,304 | 64,505 |
| three 0.187.0 + OrbitControls, a box with a texture | 566,188 | 138,757 | 950,419 | 172,457 |
| The same + GLTFLoader | 647,857 | 160,182 | 1,111,269 | 201,008 |
| `<model-viewer>` 4.4.0 (Apache-2.0) | 1,096,026 | 306,608 | | |
| Online3DViewer 0.18.0 (MIT), embedded viewer | 965,967 | 251,403 | | |

All E. The tiny entry files are close to a real use, but not the real renderer.

- The page and the App are the same file, so they pay the same. E `servers/mcp/README.md:109`.
- `build_app.ts` does not minify. E. So the file grows about 4.7 times as built today, or 3.2 times if only the three part is minified.
- The three bundles have no `eval` and no `new Function`. E (grep). So the CSP's script rule is fine.
- This would be the first npm package in `screens/`. There is no `package.json`, and the manifest says `packages: []`. E `build_app.ts`. A bundled package needs its licence notice. E decision 7 in `docs/discovery/2026-11-29-p1391-frontend/decisions.md`.
- I found no size limit for an App resource in `servers/mcp/README.md`. E (grep). The host may have one. H

## 4. Smallest first slice, and alternatives

Already decided: spark's own viewer with three.js. E decision 13, same `decisions.md`. Finding P1497: SVG stays, 3D is a second renderer over the same scene. E.

**Slice 1** (viewer only, no Python change):

1. A new `screens/src/viewer3d.ts` with the same two calls as `viewer.ts`: `mount(root, scene)` and `show(mounted, scene, n)`. E `viewer.ts:24,61`. That is the seam. A "3D" button picks it, like the faces control (`faces.ts`).
2. One flat plane for the board. Its texture is the whole `scene.svg`, drawn to a canvas through a `data:` URL.
3. OrbitControls. Render only on change.

This only tilts the picture. It proves WebGL in Claude Desktop, the texture and the size. WebGL in the App's sandbox is not tested. H

**Slice 2:** `parts[].z_max_mm` from Python (null when unknown; the z key names are P1248's). One box per part with a height. Footprint from `getBBox()`. Top UVs cut the same texture, so no per-part SVG is built. A part with no height stays flat and says "height not known".

| Alternative | Behind which seam | Why or why not |
| --- | --- | --- |
| CSS 3D transforms, no library | the same `mount`/`show` | 0 bytes, SVG stays crisp. Enough for flat boxes. No GLB later. H. It would reopen decision 13 |
| `<model-viewer>` | the same TS seam, fed a GLB | Needs a GLB from Python on day one. Biggest. Its decoders point at gstatic.com (E, grep), which the CSP blocks |
| Online3DViewer | the same seam, fed a file | A file viewer, not a scene renderer. 251 KB gz. It carries its own importers and loaders. H |
| No viewer: export STEP or GLB to a CAD tool | Operation `export-board` | No bundle cost. Nothing to see in the chat. E `3d-and-space.md` job 3 |

Proposed setting: `export-forms` can hold `viewer`, off by default. E `3d-and-space.md` job 6.

## 5. A part picture as the box's top texture

- From straight above, with an orthographic camera, it looks like today's picture. H
- The person recognises the real part: its silkscreen, chips and colours. H
- It needs no new asset. The picture is already in the scene's SVG, in true mm scale. E (fixture, `scale(3.78 3.78)`)
- Pictures are plain shapes, gradients and embedded JPEG only. E `breadboard/part_pictures.py` head. So they should draw from a `data:` URL under `img-src data:`. H

Limits:

- It gives no height and no side faces. Sides are one flat colour.
- Legs and anything outside the body are painted onto the top, or float flat. H
- Text gets soft when the camera is close, unless the canvas is drawn at 3 to 4 times. H
- Cutting from the whole-board texture also paints wires that cross a part onto its top. A clean top needs the part's group alone, with its gradient `defs`. H
- A part with no top view keeps its dashed box. E `part_pictures.py` `NoPicture`.
- Screen readers and picking do not come with WebGL. The SVG view stays for them. H

## The data path

```
records + project
      |
      v
Python: show-layout ----------------> scene (schema 1): holes, parts, joins, svg
      |  new: parts[].z_max_mm            |
      |                                   +--> viewer.ts    --> SVG view (today)
      |                                   |
      |                                   +--> viewer3d.ts  --> svg -> data: URL -> canvas -> texture
      |                                                         getBBox -> box footprint
      |                                                         z_max_mm -> box height
      |                                                         three.js + OrbitControls
      v  (later)
Python: export-board --> board.glb ------------------------> GLTFLoader (same 3D scene)
```

## Not checked

- Nothing ran in a browser or in Claude Desktop: no WebGL, no texture, no CSP test.
- No real part photo was looked at. The fixtures I read show family drawings and a board drawing.
- Host limits on App resource size and tool result size.
- Memory and frame rate on the 8 GB Mac.
- Online3DViewer's runtime loading of extra files. One postinstall was blocked at the measurement.
- The count of z facts was not redone. It is quoted from the 2026-12-01 finding.
