# P1483: pick a part in the App by a click or Tab: rows

Card: [P1483 #2112](https://github.com/xmejkal/spark/issues/2112). The plan had a plan check: the refuter on Opus. This
file holds the acted, raised and rejected findings of that check and of the build. 2026-12-03.

| # | claim | source | status | evidence / where it went |
| --- | --- | --- | --- | --- |
| 1 | the scene key is `parts[].words`, not `picked`, and the words hold no "Picked" (the shell's label does) | refuter | acted | `part_words` in `json_scene.py`; the shell's `data-label="Picked"` |
| 2 | a board's 32 pins would fill a live region | refuter | acted | a part with more than 8 pins gives their count (`32 pins`); `MANY_PINS`, a mutation row |
| 3 | arrow keys inside the radiogroup must not step Back and Next | refuter | acted | `inRadiogroup`, tested; seen in Chrome (the arrow moved the pick, the step stayed) |
| 4 | one radio per part, no extra hit shape | refuter | acted | only `g[data-part]` with no `data-pin` is a radio; the click on the LED's own group picked it in Chrome |
| 5 | no host capability says whether `ui/message` or `ui/update-model-context` is allowed | refuter | acted | Tell Claude is always shown; a refusing host gives "Not sent, use Copy" |
| 6 | Copy needs `clipboardWrite` on the resource | refuter | acted | `APP_META` in `calls.py`, `_meta.ui.permissions`; round-trip test and a mutation row |
| 7 | step 5 splits in 5a (the bridge and the sink) and 5b (readout, buttons, permission) | refuter | acted | two commits |
| 8 | the context holds the whole view, because each update replaces the last | plan council | raised | dropped because: the context carries the pick's line only, so no stale step or face stays in it; P1578 #2241 extends `ContextSink` with the view's facts |
| 9 | Tab picks | card | raised | dropped because: step 4 of the plan has Tab reach the part (one tab stop) and click, Space, Enter and the arrows pick, as a native radio does |
| 10 | `watch` (the pointer's JSON dump into `#name`) | build | acted | removed: the readout replaces it; `nameAt` stays for its tests |
| 11 | whether Claude Desktop takes `ui/update-model-context` from a local connector | plan | raised | the PO's check in the PR |
