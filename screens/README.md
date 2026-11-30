# screens: the viewer package (P1395)

Plain TypeScript, no framework. It **reads** the scene that Python writes (`layout.py show --json --svg`, schema 1) and
nothing more: it writes no sentence, plans nothing and checks no rule. bun tests it; `tsc` checks the types of `src/`.
There is no host yet: the MCP App (A3, P1302) is the first one.

## The contract

- `schema/scene-1.json` is `SCENE_SCHEMA` of `scripts/spark/layout/surface_kind.py`, dumped by Python.
- `tests/fixtures/*.scene.json` are the whole answers of `layout.py show --json --svg` on two golden projects.
- `tests/test_screens_contract.py` fails when any of the three differs from what Python writes today, and names the
  one command that rewrites them (on purpose): `python3 tests/test_screens_contract.py --write`.
- A bun test checks that the keys `readScene` returns are the `properties` of `scene-1.json`.

## The parts

- `src/scene.ts`: `sceneOf(answer)` and `readScene(data)` read a scene of schema 1 and refuse any other.
- `src/player.ts`: pure functions with no DOM. `firstStep`, `lastStep`, `stepFrom`, `partsAt`, `joinsAt` and `wordsAt`. A part shows once its step is at most n, and
  that is the scene's own `step` field of the part, never the SVG's `data-step`.
- `src/viewer.ts`: `mount(root, scene)` puts the scene's SVG in the page; `show(mounted, scene, n)` shows step n;
  `nameAt(scene, partId or step)` returns the part's or join's own record; `watch` calls it from one pointer listener.
  `watch` and `mount` are checked only by the Chrome check, because no DOM library is added. No keyboard focus yet (A3). Words for a record wait for A2 (P1404).
- `src/page.ts` and `shells/page.html`: a dev shell, for the Chrome check only. It is not a host.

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
