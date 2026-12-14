# P2129 #3019: a signal named like the board's own part stops the build rows

Card: [P2129 #3019](https://github.com/xmejkal/spark/issues/3019). The plan council (a lens on the everyday model and the refuter on Opus) of 2026-12-14. This file holds the acted, raised and rejected findings only.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | `pin_module_of` and `pin_module_for` are near-identical names for two inputs | plan lens | acted | the function is `pin_module_of_design`; both docstrings say which input each takes |
| 2 | `pin_assignment.py` must import the new function, and `pin_module` is then unused there | plan lens, plan refuter | acted | the import names `pin_module_of_design` and drops `pin_module` |
| 3 | `design.path` may not be a `Path` in `read_inputs` | plan writer (not checked) | rejected | `loader.load` builds the Design with `Path(path)` (loader.py:493), so `design.path.name` holds |
| 4 | calling `pin_module` in the build may stop a build that passes today | plan refuter | rejected | `pin_module` over 277 board records and the 16 loadable requirements files: no crash and no refusal |
| 5 | the two p377 direction rows lose their anchors | plan refuter | acted | one row on `pin_module_of_design`; `tools/mutate.py --anchors`: every anchor present, once |
| 6 | a standalone breadboard sheet (`sheet.py:176`) reads `assign` only and still passes an `ONBOARD_` name | plan lens | rejected | dropped: the sheet is drawn from a built design, and the build now refuses the name first; the sheet writes no pins.py |
| 7 | "rename the signal" is wrong when the part's `name` makes the signal | plan writer, plan lens | acted | `onboard_lines` says "rename the signal, or the part whose name gives it"; the two goldens follow |
| 8 | the code's fix text (`design_codes.py:56`) still says only "rename the signal" | PR lens | acted | it says "rename the signal, or the part whose name gives it", as `onboard_lines` does |
| 9 | `assign_pins.py` without `--emit-pins` says "cannot write the pin map" though it writes nothing | PR lens, PR refuter | acted | without `--emit-pins` it says NOT_PLACED ("cannot place every signal on this board"); with it, NOT_WRITTEN, and the golden keeps its first line |
| 10 | `read_inputs`'s docstring has an over-long line | PR lens | acted | rewrapped |
| 11 | the new test checks the flow only by a missing "✓ build" | PR lens | acted | it also asserts "✗ build" |
| 12 | `json.md:136` says exit 1 of `assign_pins.py` means only "no pin can take a signal" | PR refuter | acted | it names the signal-name case, as the `--help` epilog does |
