# screens: the shared viewer (spike P1395, never merged)

Plain TypeScript, no framework and no package. bun builds and tests it; `tsc` checks the types.

## The fixtures

Each fixture is the whole answer of spark's own CLI, `show-layout` with the picture, byte for byte. From the
repository's root, with a scratch store:

```
SPARK_HOME=<scratch store> python3 scripts/layout.py show --project tests/data/breadboard/button-light-xiao --svg --json > screens/tests/fixtures/button-light-xiao.scene.json
SPARK_HOME=<scratch store> python3 scripts/layout.py show --project tests/data/breadboard/button-light --svg --json > screens/tests/fixtures/button-light.scene.json
```

Both exited 0 on 2026-11-29 (main at c96b2075), and a second run gave the same bytes. The scene is the answer's
`data`, schema 1 (docs/guide/agents/layout.md).

## Build, test, look

```
bun test screens/tests
tsc --noEmit -p screens
bun build screens/src/page.ts --target browser --outfile screens/dist/page.js
python3 -m http.server 8765 --bind 127.0.0.1 --directory screens
```

Then open `http://127.0.0.1:8765/shells/page.html?scene=fixtures/button-light-xiao.scene.json`. The `scene` path
is read from `tests/`. Back, Next and the arrow keys walk the steps from step 1. The bundle, `dist/page.js`, is
not committed (`.gitignore`). The page caps the picture at 78% of the window's height, so Back and Next stay in
view; the viewer itself only fills the width.

## The parts

- `src/scene.ts`: `sceneOf(answer)` and `readScene(data)` read a scene of schema 1 and refuse any other.
- `src/player.ts`: pure functions. `partsAt(scene, n)` and `joinsAt(scene, n)` give what step n shows.
- `src/viewer.ts`: `mount(root, scene)` puts the scene's SVG in the page at full width; `show(mounted, scene, n)`
  shows step n.
- `src/page.ts` and `shells/page.html`: the page shell.
