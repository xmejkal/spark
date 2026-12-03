# screens: the viewer package (P1395)

Plain TypeScript, no framework. It **reads** the scene that Python writes (`layout.py show --json --svg`, schema 1) and
nothing more: it writes no sentence, plans nothing and checks no rule. bun tests it; `tsc` checks the types of `src/`.
Two shells host it: the dev page and the MCP App (A3, P1302), which Claude Desktop shows ([the server](../servers/mcp/README.md)).

## The contract

- `schema/scene-1.json` is `SCENE_SCHEMA` of `scripts/spark/layout/surface_kind.py`, dumped by Python.
- `tests/fixtures/*.scene.json` are the whole answers of `layout.py show --json --svg` on two golden projects.
- `tests/test_screens_contract.py` fails when any of the three differs from what Python writes today, and names the
  one command that rewrites them (on purpose): `python3 tests/test_screens_contract.py --write`.
- A bun test checks that the keys `readScene` returns are the `properties` of `scene-1.json`.

## The parts

- `src/scene.ts`: `sceneOf(answer)` and `readScene(data)` read a scene of schema 1 and refuse any other.
- `src/player.ts`: pure functions with no DOM. `firstStep`, `lastStep`, `stepFrom`, `partsAt`, `isShown`, `joinsAt` and `wordsAt`. A part shows once its step and the step of each of its pins are at most n, and
  those are the scene's own `step` fields, never the SVG's `data-step`. A pin dot (`data-pin`) shows from its pin's step (`isShown`); the rest of a part, from the step of its last pin.
- `src/viewer.ts`: `mount(root, scene)` puts the scene's SVG in the page; `show(mounted, scene, n)` shows step n;
  `nameAt(scene, partId or step)` returns the part's or join's own record; `watch` calls it from one pointer listener.
  `show` is checked by bun (`walk.test.ts` runs it over the fixture's elements, with plain objects for the DOM elements). `watch` and `mount` are checked only by the Chrome check, because no DOM library is added. No keyboard focus yet (a card under P1438, after release B). Words for a record wait for A2 (P1404).
- `src/faces.ts` (P1524): no DOM. `collectFaces` keeps each `g[data-face]` group with a `data-box` of four finite numbers; `showFace(view, name)` sets the SVG's `viewBox` to that face's box (the whole one for "" or an unknown name) and sets `aria-hidden` on the other face; `wireFaces` shows the faces control when there are two faces, opens on both and wires its three buttons with `onclick`. Checked by bun with plain objects (`faces.test.ts`; `shell.test.ts` checks the buttons' `data-face` against the fixture's faces); the call from `mount` and the control's look are checked in Chrome.
- `src/screen.ts`: `open(scene, document)` draws the scene and walks its steps from step 1 (the top row's faces control, Back, Next, the arrow keys); `refuse(document, text)` puts a refusal where the step's words go. Both shells use it.
- `src/page.ts` and `shells/page.html`: the dev shell, for the Chrome check only. It reads `?scene=` and calls `open`.
- `src/app.ts`, `shells/app.html`, `src/mcp_app_bridge.ts` and `src/envelope.ts`: the App. `mcp_app_bridge.ts` is the host's
  JSON-RPC over `postMessage` (the handshake and the tool-result, by hand, no package); `app.ts` draws the envelope in
  `structuredContent` with `open`, or shows the envelope's finding (`findingWords`) when the call is an error. It calls no
  tool and sends nothing to Claude.

## Test and look

Run from `screens/`, because the fixtures are paths from the tests' folder:

```
cd screens
bun test
tsc --noEmit -p .
bun build src/page.ts --target browser --outfile dist/page.js
python3 -m http.server 8765 --bind 127.0.0.1
```

Then open `http://127.0.0.1:8765/shells/page.html?scene=fixtures/button-light-xiao.scene.json`. Back, Next and the arrow
keys walk the steps from step 1; the record under the pointer shows below the picture. `dist/` is not committed.

## The App's bundle

`bun screens/build_app.ts` writes two committed files in `app/`: `viewer.html`, the App with its script inline and no
outside address, and `viewer.sources.json`, the bun version and the sha256 of each source (`src/`, `shells/app.html` and
`build_app.ts`; no npm package). The MCP server serves `viewer.html`, so a person with no bun can serve the App.
`tests/test_screens_contract.py` fails when a source changed and the bundle did not (it needs no bun), and rebuilds into a
temp folder to compare bytes when bun is the manifest's version. Rebuild with the command above after any source change.
