# P1948: the 3D view follows and highlights the wiring step: rows

Card: [P1948 #2777](https://github.com/xmejkal/spark/issues/2777). Reviews of the plan: the UX lens (Sonnet) and the refuter (Opus). This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | a written Undo, Redo or Keep greys 3D out and sends it back to 2D | refuter | acted | `why` greys 3D for an unwritten preview only; `switch_3d.test.ts` |
| 2 | a 2D pick ring or drag marks would show in the 3D plate | refuter | acted | `plateOf` removes `[data-ring]` and `.drag-marks` |
| 3 | the test "a key does not step the hidden flat board" says the opposite of the goal | refuter | acted | replaced on purpose: in 3D the arrows step the walk; its mutation row is gone |
| 4 | a `leave3d` during a pending show, or a step with no board, draws a stale plate | refuter | acted | `deep()` returns if 3D is not pressed, `step()` returns with no board; tests |
| 5 | the LED's glass is one material on two meshes, so a second save keeps the dimmed colour | refuter | acted | `light` saves a base colour only if none is saved; test |
| 6 | the body is no flex column, so the nav cannot sit under the canvas | refuter | acted | in 3D the body is a flex column and the stage dissolves into it, `order` puts the nav under the canvas |
| 7 | the plate was drawn twice, before and after the veil | lens | acted | `show` draws no plate; `follow` does nothing while a show is pending |
| 8 | the lit part may not stand out in 3D | lens | acted | its own constant `DIM_3D` (0.25), judged by eye: the screenshots `step3-led-lit-900.jpg` and `step6-jumper-lit-*.jpg` in the builder's scratch shots folder |
| 9 | the canvas label does not say the step | lens | acted | it ends with the step line |
| 10 | the caption names parts not yet placed | lens | acted | it names the parts placed by the step |
| 11 | a shaped part shows whole once placed, where 2D can show a pin's dot earlier | plan | rejected | dropped because every scene places a shaped part's pins in the part's own step; a marked shortcut in the plan |
| 12 | `display: contents` on the stage outranks `#view3d[hidden]`, so the no-3D state shows the canvas and tools | review lens, refuter | acted | the rule has `:not([hidden])`; `shell.test.ts` pins it |
| 13 | `trimPlate`, `step()`'s guards and the kept camera have no test | review lens | acted | `trimPlate` split out and tested with plain objects; mutation rows for the guards and the camera (they need WebGL) |
| 14 | the header of `switch_3d.ts` says 3D draws no move preview | review lens | acted | reworded: a kept layout, a written preview included |
| 15 | two overlapping `deep()` calls let the first open `follow` early | review lens | acted | a counter of pending shows; the last one draws; test |
| 16 | the LED's glass keeps its glow when dimmed | review lens | acted | `light` dims and restores `emissive` too; test |
| 17 | after a clear during a pending show a stale board stays | refuter | rejected | dropped because it is harmless: the next show keeps the camera and replaces it |
| 18 | the refuter's other attacks (the data URL image, the one decode on each step, the shaped part's pins, the `preview` flag of `veilAt`) | refuter | rejected | dropped because the plan's risks and shortcuts already name them, and the browser look showed no fault |
