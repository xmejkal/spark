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
  `nameAt(scene, partId or step)` returns the part's or join's own record.
  `show` is checked by bun (`walk.test.ts` runs it over the fixture's elements, with plain objects for the DOM elements). `mount` is checked only by the Chrome check, because no DOM library is added.
- `src/faces.ts` (P1524): no DOM. `collectFaces` keeps each `g[data-face]` group with a `data-box` of four finite numbers; `showFace(view, name)` sets the SVG's `viewBox` to that face's box (the whole one for "" or an unknown name) and sets `aria-hidden` on the other face; `wireFaces` shows the faces control when there are two faces, opens on both and wires its three buttons with `onclick`. Checked by bun with plain objects (`faces.test.ts`; `shell.test.ts` checks the buttons' `data-face` against the fixture's faces); the call from `mount` and the control's look are checked in Chrome.
- `src/pick.ts` (P1483): no DOM. `Pick` holds the picked part: `order(n)` the parts a step lets a person pick (each with `words`, shown at n), `choose`, `move` (the arrows, round the ends) and `reconcile` (Back clears a pick the step hides). The words are Python's `parts[].words`.
- `src/picker.ts` (P1483): `wirePicker` makes each part body a `role="radio"` of one radiogroup "Pick a part" (the picture), with a roving tabindex, `aria-checked` and the words as its name; click, Space, Enter and the arrows pick; a 3 px #0F766E ring on a white casing marks the pick and a 1.5 px one the pointer (`svgRing`); `inRadiogroup` lets Back and Next leave the arrows inside the group alone. Checked by bun with plain objects; the ring's look is checked in Chrome.
- `src/context_sink.ts` (P1483): `ContextSink` (`tell(text)`), `HostContextSink` (the bridge's `ui/update-model-context`), `FakeContextSink`, and the pick's line (`pickLine`, `tellPick`).
- `src/tell_copy.ts` (P1483): the Tell Claude (`ui/message`) and Copy buttons over the pick's line; Copy falls back to selecting the readout when the clipboard is refused.
- `src/preview_marks.ts` (P1504): `marksOf(preview)` (no DOM) turns edit-layout's `data.preview` into marks, each in spark's own SVG vocabulary (the old place a dashed #5B6270 box with the part's ghost at 35%, the new place a teal #0F766E box at 15%, a changed jumper 4 wide in #B45309 on a 7 wide white casing, its old way faint and dashed, and Python's tag by each); `drawMarks` measures each part's own drawing with `getBBox` (the ghost for the old place, the live part for the new one; Python's holes box is the fallback) and builds them in one group over the picture, refuses the group whole when anything is outside the vocabulary (`unsafeIn`) and gives it no pointer. `previewOf(envelope)` in `src/envelope.ts` reads and checks `data.preview` (a SceneError when it does not fit); `openingStep` and `marksShown` in `player.ts` say where a preview opens (the last step) and where its marks show (there only). `showPreview` in `screen.ts` hides the marks on every other step, but a move not yet kept (P1594) keeps its strip ("Preview: nothing is kept yet.") and its line "Preview · step N of M" on every step, because the picture is the unkept layout on any step; a kept move shows its strip and marks on the last step, a plain "Step N of M" before it and no strip. The words of the strip are Python's.
- `src/drag.ts` (P1636, shared with P1637): no DOM. `HoleSnap` snaps a point to the nearest pad within half a pitch (the pitch is read from the pads) and steps one pad or five; `DryRuns` runs `edit-layout-preview` one at a time after 150 ms on a pad, keeps at most one waiting run (the latest pad), caches each answer by its key and drops an answer after a cancel; `DragSession` is the state of one drag (idle, picked, held, dropping) for the mouse and the keys (arrows pick a trail, Enter picks it up at its middle pad and then drops it, an arrow moves the through-pad one pad, Shift five, Esc backs out one level); `Mover` is the Strategy of a kind of board. The words are spark's (`preview.words`, `findingWords`) or the shell's labels (`data-grab-label`, `data-enter-label`, `data-back-label`, `data-checking-label` with its `{pad}` filled in, `data-failed-label` on `#sheet`). A trail's line is the picture's name for it with its stop, then the shell's labels: a mouse on a trail reads "name. grab label", a keyboard pick adds the enter label, a held trail on its own pad keeps the grab line (no check runs there), and a runner that throws at once is a failed run, never one left out. The refused ring is #F87171 (3:1 on the black board) while the words stay #B00020.
- `src/trail_mover.ts` (P1636): `TrailMover`, the Mover of a perfboard trail: only the picture's `g.trail[data-ends]` groups (never a `g.jumper`), shown at the step, placed by the back face's `circle[data-hole]` pads; the call's values are `join` (the ends) and `through`.
- `src/drag_view.ts` (P1636): the DOM half: pointer and key events to the session, and one marks group over the picture (`dragMarks`, pure and tested: a #0F766E halo and a hand on a trail, the held trail's ghost at 40%, the rubber band, the 1.5-pitch ring, the faint path of spark's answer, a crossed red ring when refused, a 150 ms spring back that `prefers-reduced-motion` turns off). It is wired only when the host's runner is `available()` (the host announced `serverTools`), the picture has back-face pads and the host gives `drag`; the board is a tab stop in the Back face view only. In both faces and the front, a trail under the pointer says the shell's `data-back-label`. `faces.ts` now keeps the face over a redraw, so a drop's preview stays on the back face. Checked by bun for the data and in Chrome for the DOM.
- `src/step_veil.ts` (P1549): on a breadboard, `veilMarks` (no DOM) gives a #0B0C0E rect at 0.25 over the whole view box (a veil sized to the plate cut a module that hangs past it) and, as a second group, a 5 px ring at each hole of the step's `spotlight`; `drawVeil` first puts the svg's children back in the order `mount` left them (`Mounted.order`), then inserts the veil (`aria-hidden`, no pointer), the step's own part and wire groups raised above it and the rings, all before a preview's marks (no mask, no clone). `veilAt` (`player.ts`) says which step draws one: not the first, not a step with no spotlight, not a preview's last. Checked by bun for the data; the drawing is checked in Chrome.
- `src/screen.ts`: `open(scene, document, host, preview)` draws the scene and walks its steps from step 1, or, with a `preview`, from the last (the finished board, marked, under the `#strip` of Python's words) and Back still walks (the top row's faces control, the pick, Back, Next, the arrow keys); `refuse(document, text)` puts a refusal where the step's words go. `open` first clears the step line and hides the strip, so a draw that throws (an unsafe picture, bad marks) leaves nothing to keep. A refusal then keeps the strip ("Preview: nothing is kept yet.", Python's) only while the step line says "Preview · step N of M" (P1595): the unkept picture on screen is never without its label. Over a kept move, a plain scene or a picture that was not drawn the strip is hidden. Both shells use it.
- `shells/viewer.css` (P1460): the one stylesheet of both shells. The App inlines it (`<!--APP_STYLE-->`, which `build_app.ts` replaces), and the dev page links it. Only a rule of the dev page alone stays in `page.html`. The body is the card (white, a #E4E1D8 rim), and a long title clamps to two lines, its tooltip holding it whole.
- `src/picker.ts` and `src/context_sink.ts`: the optional `hovered` hook of the picker gives the words under a mouse or a pen (`null` off a part, on the picked part, on a part the step refuses, and on leaving; a touch calls nothing). `writeReadout` shows them as `readoutLine` (the shell's `data-hover-label`, "Under the pointer") with the live region off, and the pick's line with it polite again. A hover is never a pick: the sink, Tell Claude and Copy see the pick's line only.
- `src/page.ts` and `shells/page.html`: the dev shell, for the Chrome check only. It reads `?scene=` and calls `open`; with `?answers=e9=fixtures/<allowed>.json,*=fixtures/<refused>.json` it gives the page a runner that answers a dry run by its through pad from those files (`button-light.perfboard.through-e9.answer.json`, `...through-a20.answer.json`, written by `tests/test_screens_contract.py`), so the drag can be driven in Chrome.
- `src/app.ts`, `shells/app.html`, `src/mcp_app_bridge.ts` and `src/envelope.ts`: the App. `mcp_app_bridge.ts` is the host's
  JSON-RPC over `postMessage` (the handshake, the tool-result and the tool-input, by hand, no package); `app.ts` draws the envelope in
  `structuredContent` with `open`, or shows the envelope's finding (`findingWords`) when the call is an error. It calls no
  tool but show-layout, to revalidate (below); it tells Claude a pick (the sink) and Tell Claude's message.
- `src/revalidator.ts` (P1579): `SceneRevalidator` holds the arguments of the show-layout call that opened the App (the host's tool-input) and the
  `fingerprint` of the scene it drew, and runs show-layout again with `seen` set to it, when the window gets focus, when the document turns visible
  and every 30 s (`REVALIDATE_MS`, no setting) while it is visible, one run at a time. Python answers current (`envelope.isCurrent`: ok, `data` null) and the view
  stays as it is, or a new scene, which `app.ts` draws again on the step the person is at, if the new scene still has it (`open`'s `stay`; a redraw clears the pick, as any draw does).
  It runs only while a show-layout scene is on screen (`track`; a move's preview or a written edit calls `untrack`, and so does a refusal), and with no `serverTools` or no tool-input it asks nothing. A run that was out when what is on screen changed draws nothing. A scene that had a finding has no fingerprint: it is asked for with no `seen` and replaced only by a scene that has one. A revalidation that could not run shows its finding as any refusal, drops the fingerprint and asks on with no `seen`, so a fixed record is drawn. `src/app_draw.ts` (`AppDrawer`, `connectApp`) holds what `app.ts` does with each answer, so it is tested.
  A revalidated redraw sends nothing to Claude, not even the clearing of a pick: P1578 (the ContextSink) tells Claude. Not checked in Claude Desktop: that the host sends tool-input, that an App's `tools/call` reaches the local server, and that `focus` and `visibilitychange` reach the frame; where they fail the App is as it was.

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
keys walk the steps from step 1; a click on a part picks it and its words show below the picture. `dist/` is not committed.

## The App's bundle

`bun screens/build_app.ts` writes two committed files in `app/`: `viewer.html`, the App with its script and style inline and no
outside address, and `viewer.sources.json`, the bun version and the sha256 of each source (`src/`, `shells/app.html`, `shells/viewer.css` and
`build_app.ts`; no npm package). The MCP server serves `viewer.html`, so a person with no bun can serve the App.
`tests/test_screens_contract.py` fails when a source changed and the bundle did not (it needs no bun), and rebuilds into a
temp folder to compare bytes when bun is the manifest's version. Rebuild with the command above after any source change.
