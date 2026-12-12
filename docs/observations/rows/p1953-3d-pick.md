# P1953: hover and pick a part in the 3D view: rows

Card: [P1953 #2782](https://github.com/xmejkal/spark/issues/2782). The plan (the plan writer on Opus), its review (eight
lenses and the refuter on Opus), then the build. This file holds the acted, raised and rejected findings only. 2026-12-12.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `back2d` would call `picker` before it exists, and `wireSwitch3d` can call the hook at once | plan lens 1, refuter 1 | acted | `let switched` before `wireSwitch3d` in `screen.ts`, set after `wirePicker`; `switch_3d.test`: wired with 3D on and a scene with no 3D calls `switched` and does not throw |
| 2 | the readout in 3D showed the 2D drag hints | plan lens 2 | acted | `atRest(..., in3d)`; `breadboard_drag.test` and the mutation row on `in3d` |
| 3 | the ray logic was checked by eye only | plan lens 3 | acted | `hitPart` is pure; `viewer_3d.test` runs a real `Raycaster` (no WebGL) on the XIAO fixture; three rows |
| 4 | rows were missing, and the REACH point sat on the float edge | plan lens 4, refuter 6 | acted | `tests/mutations/p1953-3d-pick.json` (17 rows, anchors proved); the REACH test point is 1.0 mm outside the pins |
| 5 | `parts` in the renderer was extra state | plan lens 5 | acted | `flatPartAt` takes no list of shown parts: `Pick.order` gates the pick; `remove()` sets `board3d` back to null (it sits after `this.size = null`, because a test pins the two lines before it) |
| 6 | no `renderer` variable in `screen.ts`; the parameter style | plan lens 6 | acted | one `const renderer = renderer3d(doc)`; `switched` is a positional last parameter with a default |
| 7 | the ring is a 2D matter | plan lens 7 | acted | `svgRing` makes no ring on an empty box and tries again; Chrome showed `getBBox` gives 0, 0, 0, 0 on the hidden sheet and no ring was made in 3D; the ring is on the pick in 2D with its width |
| 8 | a pinch can count as a tap | plan lens 8 | acted | `wirePick3d` counts pointers; `pick_3d.test`; a Chrome check with synthetic touch events: a pinch picks nothing, a tap does |
| 9 | the existing shell test forbids `nav` in any `:is(` of `body[data-view3d="on"]` | build | acted | the plan's own shape: `nav { order: 2; }` stays, and a second rule gives `#readout` and `#pickbar` the same order; no test was changed to pass |
| 10 | a stale 3D hover line after a wheel zoom, a Turn or a step | plan refuter 8 | raised | a card to file under P1197 #1745: "A stale 3D hover line after a zoom, a Turn or a step -> the hover is read again" |
| 11 | a pick in 3D has no mark | plan open choice 1 | raised | a card to file under P1197 #1745: "A pick in 3D has no mark -> the picked part shows in 3D (not the step's outline)" |
| 12 | no keyboard pick in the 3D view | plan open choice 2 | raised | a card to file under P1197 #1745: "No keyboard pick in the 3D view -> a keyboard path to pick in 3D, while the arrows stay the walk's" |
| 13 | whether a real touch turn fires `click` is unchecked: the browser's touch emulation sends mouse clicks | build | raised | dropped here: `TAP_PX` and the pointer count guard it; the PO's own touch look can show it |
| 14 | the perfboard 3D-to-2D case was not driven in the page: the scratch project has no perfboard | build | raised | dropped because `switch_3d.test` wires 3D on with a scene with no 3D, and `screen.test` opens a perfboard |
